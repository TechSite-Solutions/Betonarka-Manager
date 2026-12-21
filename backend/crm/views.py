from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped, body, fail
from core.services import has_permission
from .models import Customer
from . import services

def basic(c):
    return {"id":str(c.pk),"code":c.code,"active":c.active,"version":c.version,
        **{k:getattr(c,k) for k in services.FIELDS}}

def contact(c):
    return {"id":str(c.pk),"name":c.name,"phone":c.phone,"email":c.email}

def site(s):
    return {"id":str(s.pk),"name":s.name,"address":s.address}

def note(n):
    return {"id":str(n.pk),"text":n.text,"author":n.author.username,"created_at":n.created_at.isoformat()}

def handle_error(exc):
    if isinstance(exc,Customer.DoesNotExist):
        return JsonResponse({"error":"Zákazník nenalezen."},status=404)
    return fail(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def customers(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        services.authorize(request.user,org,"crm.view")
        if request.method=="POST":
            return JsonResponse(basic(services.create_customer(request.user,org,body(request))),status=201)
        q=request.GET.get("q","").strip()[:200]
        archived=request.GET.get("archived")=="1"
        try:
            page=int(request.GET.get("page","1"))
            if not 1<=page<=10000:
                raise ValueError()
        except ValueError:
            raise ValidationError("Neplatná stránka.")
        rows=list(services.customer_query(org,q,archived)[(page-1)*50:page*50+1])
        return JsonResponse({"customers":[basic(c) for c in rows[:50]],"page":page,"has_next":len(rows)>50})
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return handle_error(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def detail(request,organization_id,customer_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        services.authorize(request.user,org,"crm.view")
        c=services.update_customer(request.user,org,customer_id,body(request)) if request.method=="POST" else services.get_customer(org,customer_id)
        return JsonResponse({**basic(c),"contacts":[contact(x) for x in c.contacts.order_by("name","id")[:200]],
            "sites":[site(x) for x in c.sites.order_by("name","id")[:200]]})
    except (PermissionDenied,ValidationError,IntegrityError,Customer.DoesNotExist) as exc:
        return handle_error(exc)

@never_cache
@csrf_protect
@require_http_methods(["POST"])
def child(request,organization_id,customer_id,kind):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        services.authorize(request.user,org,"crm.view")
        obj=services.add_child(request.user,org,customer_id,kind,body(request))
        return JsonResponse(contact(obj) if kind=="contacts" else site(obj),status=201)
    except (PermissionDenied,ValidationError,IntegrityError,Customer.DoesNotExist) as exc:
        return handle_error(exc)

@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def notes(request,organization_id,customer_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        services.authorize(request.user,org,"crm.view")
        services.authorize(request.user,org,"crm.notes")
        if request.method=="POST":
            return JsonResponse(note(services.add_note(request.user,org,customer_id,body(request))),status=201)
        c=services.get_customer(org,customer_id)
        return JsonResponse({"notes":[note(x) for x in c.internal_notes.select_related("author")[:200]]})
    except (PermissionDenied,ValidationError,IntegrityError,Customer.DoesNotExist) as exc:
        return handle_error(exc)
