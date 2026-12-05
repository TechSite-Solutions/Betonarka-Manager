"""Explicit single-row concrete-only draft transfer, never historical fulfillment."""
import re
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction,IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from core.admin_views import scoped,body,fail
from core.models import Organization
from core.services import require_plant_access,_audit
from catalog.calculation import calculation_access,calculate,process,fingerprint,uuid_value
from catalog.models import Product,Calculation
from crm.models import Customer
from crm.services import text_field
from .models import LegacyDraftOrigin,LegacySource,Order
from .services import authorize,rows,schedule,delivery_snapshot,create_order,get_order,require_free_order_time

BASE={"action","namespace","source_key","plant_id","customer_id","product_id","quantity","scheduled_local","address","reason","confirm_concrete_only"}

@transaction.atomic
def transfer(actor,org,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"orders.view")
    authorize(actor,org,"orders.write")
    authorize(actor,org,"orders.legacy_import")
    calculation_access(actor,org)
    action=data.get("action")
    if action not in ("preview","save") or set(data)!=(BASE if action=="preview" else BASE|{"fingerprint","request_id"}) or data["confirm_concrete_only"] is not True:
        raise ValidationError("Potvrďte převod pouze samostatného betonu bez dalších služeb a historie.")
    namespace=uuid_value(data["namespace"])
    key=data["source_key"]
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key):
        raise ValidationError("Neplatný otisk původního ID.")
    plant=require_plant_access(actor,org,uuid_value(data["plant_id"]))
    when=schedule(data["scheduled_local"],plant)
    customer_id=uuid_value(data["customer_id"])
    product_id=uuid_value(data["product_id"])
    address=text_field(data,"address",500,True)
    reason=text_field(data,"reason",500,True)
    # Bind the reviewed input separately from the price/delivery snapshot; exact retries
    # are identifiable even after directory changes. No raw source ID is persisted.
    if not isinstance(data["quantity"],str) or not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,3})?",data["quantity"]):
        raise ValidationError("Neplatné množství.")
    input_data={"namespace":str(namespace),"source_key":key,"plant_id":str(plant.pk),
        "customer_id":str(customer_id),"product_id":str(product_id),"quantity":data["quantity"],
        "scheduled_local":data["scheduled_local"],"address":address,"reason":reason}
    input_digest=fingerprint(input_data)
    origin=LegacyDraftOrigin.objects.filter(organization=org,namespace=namespace,source_key=key).select_related("order").first()
    request_id=None
    if action=="save":
        request_id=uuid_value(data["request_id"])
        expected=data["fingerprint"]
        if not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}:[a-f0-9]{64}",expected):
            raise ValidationError("Nejprve vytvořte aktuální náhled převodu.")
        if origin is not None:
            if origin.author_id==actor.pk and origin.request_id==request_id and origin.review_fingerprint==fingerprint({"review":expected,"input":input_digest}):
                order=get_order(actor,org,origin.order_id)
                return {"order_id":str(order.pk),"status":order.status,"persisted":True},False
            raise ValidationError("Tento zdrojový řádek již byl převeden.")
        if LegacyDraftOrigin.objects.filter(organization=org,request_id=request_id).exists() or Calculation.objects.filter(organization=org,request_id=request_id).exists():
            raise ValidationError("Identifikátor požadavku byl již použit.")
    elif origin is not None:
        raise ValidationError("Tento zdrojový řádek již byl převeden.")
    if not LegacySource.objects.filter(organization=org,namespace=namespace).exists():
        raise ValidationError("Vyberte registrovaný zdroj původního plánovače.")
    product=Product.objects.filter(organization=org,pk=product_id,active=True,category="concrete",unit="m3").first()
    if product is None:
        raise ValidationError("Vyberte dostupný beton v m³.")
    payload={"customer_id":str(customer_id),"lines":[{"product_id":str(product_id),"quantity":data["quantity"]}],"mode":"default"}
    customer,snapshot=calculate(actor,org,payload)
    delivery=delivery_snapshot(customer,{"address":address})
    if rows(actor,org).filter(plant=plant,scheduled_at=when,calculation__customer=customer).exists():
        raise ValidationError("Ve stejném termínu již existuje objednávka tohoto zákazníka. Vyřešte ji ručně; převod není povolen.")
    require_free_order_time(plant,when)
    price_digest=fingerprint(snapshot)
    reviewed=input_digest+":"+fingerprint({"price":price_digest,"delivery":delivery})
    if action=="preview":
        return {"fingerprint":reviewed,"customer_name":customer.name,"product_name":product.name,
            "quantity":snapshot["lines"][0]["quantity"],"current_net_total":snapshot["total"],
            "delivery":delivery,"scheduled_local":data["scheduled_local"],"persisted":False},False
    if data["fingerprint"]!=reviewed:
        raise ValidationError("Cena, údaje dodání nebo zadání se změnily. Vytvořte nový náhled.")
    saved=process(actor,org,{**payload,"action":"save","fingerprint":price_digest,"request_id":str(request_id)})
    order=create_order(actor,org,{"calculation_id":saved["id"],"plant_id":str(plant.pk),
        "scheduled_local":data["scheduled_local"],"address":address})
    origin=LegacyDraftOrigin.objects.create(organization=org,order=order,namespace=namespace,source_key=key,
        request_id=request_id,review_fingerprint=fingerprint({"review":reviewed,"input":input_digest}),author=actor)
    _audit(org,actor,"order.legacy_draft_created",order,after={"origin_id":str(origin.pk),"plant_id":str(plant.pk),"status":"draft"},reason=reason)
    return {"order_id":str(order.pk),"status":order.status,"persisted":True},True

@never_cache
@csrf_protect
@require_POST
def view(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        result,created=transfer(request.user,org,body(request))
        return JsonResponse(result,status=201 if created else 200)
    except (Customer.DoesNotExist,Product.DoesNotExist,Order.DoesNotExist):
        return JsonResponse({"error":"Zákazník, produkt nebo objednávka nenalezena."},status=404)
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return fail(exc)
