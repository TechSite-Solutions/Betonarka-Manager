"""Explicit mapped legacy-row review only. No import, saved calculation or inferred identity."""
from decimal import Decimal
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from core.admin_views import scoped,body,fail
from core.models import Organization
from core.services import require_plant_access
from catalog.calculation import calculation_access,calculate,uuid_value
from catalog.models import Product
from crm.models import Customer
from .services import authorize,rows,schedule

@transaction.atomic
def review(actor,org,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"orders.view")
    authorize(actor,org,"orders.write")
    calculation_access(actor,org)
    if set(data)!={"plant_id","customer_id","product_id","quantity","scheduled_local","confirm_review_only"} or data["confirm_review_only"] is not True:
        raise ValidationError("Potvrďte pouze kontrolu přiřazeného řádku.")
    plant=require_plant_access(actor,org,uuid_value(data["plant_id"]))
    when=schedule(data["scheduled_local"],plant)
    customer_id=uuid_value(data["customer_id"])
    product_id=uuid_value(data["product_id"])
    product=Product.objects.filter(organization=org,pk=product_id,active=True,category="concrete",unit="m3").first()
    if product is None:
        raise ValidationError("Vyberte dostupný beton v m³ z katalogu.")
    customer,snapshot=calculate(actor,org,{"customer_id":str(customer_id),"lines":[{"product_id":str(product_id),"quantity":data["quantity"]}],"mode":"default"})
    quantity=Decimal(snapshot["lines"][0]["quantity"])
    candidates=list(rows(actor,org).filter(plant=plant,scheduled_at=when,calculation__customer=customer).order_by("id")[:101])
    if len(candidates)>100:
        raise ValidationError("Příliš mnoho objednávek ve stejném termínu. Proveďte ruční kontrolu.")
    matches=[]
    for order in candidates:
        same_line=any(line["product_id"]==str(product_id) and line["unit"]=="m3" and Decimal(line["quantity"])==quantity for line in order.calculation.snapshot["lines"])
        matches.append({"order_id":str(order.pk),"status":order.status,"same_product_quantity":same_line})
    return {"basis":"mapped_legacy_row_review_only","persisted":False,"import_eligible":False,
        "customer":{"id":str(customer.pk),"name":customer.name,"code":customer.code},
        "product":{"id":str(product.pk),"name":product.name,"sku":product.sku},
        "plant_id":str(plant.pk),"scheduled_local":data["scheduled_local"],
        "quantity":snapshot["lines"][0]["quantity"],"current_net_total":snapshot["total"],
        "currency":"CZK","candidates":matches,"duplicate_check":"same_plant_customer_exact_time_only"}

@never_cache
@csrf_protect
@require_POST
def view(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(review(request.user,org,body(request)))
    except (Customer.DoesNotExist,Product.DoesNotExist):
        return JsonResponse({"error":"Zákazník nebo produkt nenalezen."},status=404)
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
