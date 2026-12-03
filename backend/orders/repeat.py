"""Read-only repeat-order suggestions: no copied prices, quantity, delivery or approval."""
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from core.admin_views import scoped
from core.models import Organization
from catalog.calculation import calculation_access,uuid_value
from catalog.models import Product
from .models import Order
from .services import authorize,get_order
from .views import failure

@transaction.atomic
def suggestions(actor,org,order_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    authorize(actor,org,"orders.write")
    calculation_access(actor,org)
    order=get_order(actor,org,order_id)
    customer=order.calculation.customer
    if customer.organization_id!=org.pk or not customer.active:
        raise ValidationError("Zákazník již není dostupný.")
    lines=order.calculation.snapshot["lines"]
    ids=[uuid_value(line["product_id"]) for line in lines]
    products=Product.objects.filter(organization=org,pk__in=ids,active=True).in_bulk()
    if len(products)!=len(ids):
        raise ValidationError("Některé původní produkty již nejsou dostupné. Vytvořte novou kalkulaci ručně.")
    return {"source_order_id":str(order.pk),"customer":{"id":str(customer.pk),"name":customer.name,"code":customer.code},
        "products":[{"id":str(products[key].pk),"name":products[key].name,"sku":products[key].sku,"unit":products[key].unit} for key in ids]}

@never_cache
@require_GET
def view(request,organization_id,order_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        return JsonResponse(suggestions(request.user,org,order_id))
    except (PermissionDenied,ValidationError,Order.DoesNotExist) as exc:
        return failure(exc)
