"""Organization-wide registration of reviewed planner identities; no file upload."""
import unicodedata
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction,IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from core.admin_views import scoped,body,fail
from core.models import Organization
from core.services import _audit
from catalog.calculation import calculation_access,fingerprint,uuid_value
from catalog.views import page_number
from crm.services import text_field
from .models import LegacySource,LegacyDraftOrigin
from .services import authorize


def access(actor,org):
    for permission in ("orders.view","orders.write","orders.legacy_import"):
        authorize(actor,org,permission)
    calculation_access(actor,org)


def source_json(source):
    return {"id":str(source.pk),"namespace":str(source.namespace),"label":source.label,
        "author":source.author.username,"created_at":source.created_at.isoformat()}


@transaction.atomic
def listing(actor,org,page):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    access(actor,org)
    sources=LegacySource.objects.filter(organization=org)
    start=(page-1)*50
    registered=list(sources.select_related("author")[start:start+51])
    # Old immutable origins are not rewritten or silently vouched for by a migration.
    pending=list(LegacyDraftOrigin.objects.filter(organization=org)
        .exclude(namespace__in=sources.values("namespace"))
        .order_by("namespace").values_list("namespace",flat=True).distinct()[start:start+51])
    return {"sources":[source_json(s) for s in registered[:50]],
        "unregistered_namespaces":[str(n) for n in pending[:50]],"page":page,
        "has_next":len(registered)>50 or len(pending)>50}


@transaction.atomic
def register(actor,org,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    access(actor,org)
    authorize(actor,org,"orders.legacy_sources.manage")
    if set(data)!={"label","existing_namespace","reason","request_id","confirm_identity"} or data["confirm_identity"] is not True:
        raise ValidationError("Potvrďte identitu původního plánovače a zkontrolujte již registrované zdroje.")
    label=text_field(data,"label",120,True)
    label_key=" ".join(unicodedata.normalize("NFKC",label).casefold().split())
    if not label_key or len(label_key)>360:
        raise ValidationError("Neplatný název zdroje.")
    reason=text_field(data,"reason",500,True)
    request_id=uuid_value(data["request_id"])
    namespace=uuid_value(data["existing_namespace"]) if data["existing_namespace"] is not None else None
    digest=fingerprint({"label":label,"existing_namespace":str(namespace) if namespace else None,"reason":reason})
    replay=LegacySource.objects.filter(organization=org,request_id=request_id).select_related("author").first()
    if replay is not None:
        if replay.author_id==actor.pk and replay.creation_fingerprint==digest:
            return source_json(replay),False
        raise ValidationError("Identifikátor požadavku byl již použit.")
    if LegacySource.objects.filter(organization=org,label_key=label_key).exists():
        raise ValidationError("Zdroj s tímto názvem je již registrován. Použijte existující zdroj.")
    if namespace is not None:
        if LegacySource.objects.filter(organization=org,namespace=namespace).exists():
            raise ValidationError("Tento zdroj je již registrován.")
        if not LegacyDraftOrigin.objects.filter(organization=org,namespace=namespace).exists():
            raise ValidationError("Dřívější zdroj nebyl v této organizaci nalezen.")
    values={"namespace":namespace} if namespace else {}
    source=LegacySource.objects.create(organization=org,label=label,label_key=label_key,request_id=request_id,
        creation_fingerprint=digest,author=actor,**values)
    _audit(org,actor,"order.legacy_source_registered",source,
        after={"namespace":str(source.namespace),"adopted_existing":namespace is not None},reason=reason)
    return source_json(source),True


def origin_json(order):
    origin=LegacyDraftOrigin.objects.filter(organization=order.organization,order=order).select_related("author").first()
    if origin is None:
        return None
    source=LegacySource.objects.filter(organization=order.organization,namespace=origin.namespace).first()
    return {"id":str(origin.pk),"namespace":str(origin.namespace),"source_key":origin.source_key,
        "source_label":source.label if source else None,"source_registered":source is not None,
        "author":origin.author.username,"created_at":origin.created_at.isoformat()}


@never_cache
@csrf_protect
@require_http_methods(["GET","POST"])
def view(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        if request.method=="GET":
            return JsonResponse(listing(request.user,org,page_number(request)))
        result,created=register(request.user,org,body(request))
        return JsonResponse(result,status=201 if created else 200)
    except (PermissionDenied,ValidationError,IntegrityError) as exc:
        return fail(exc)
