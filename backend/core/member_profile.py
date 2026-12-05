"""Read a member's profile in the current organization."""
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .admin_views import fail, scoped
from .models import AuditEvent, UserAction
from .services import PERMISSIONS, PLANT_PERMISSIONS, has_permission, require


@never_cache
@require_GET
def profile(request, organization_id, member_id):
    organization, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, organization, "members.manage")
    except PermissionDenied as exc:
        return fail(exc)
    member = organization.memberships.select_related("user").prefetch_related("grants", "plant_access").filter(pk=member_id).first()
    if member is None:
        return JsonResponse({"error": "Člen nenalezen."}, status=404)
    user = member.user
    locations = organization.plants.order_by("name", "id")
    if not member.all_plants:
        locations = locations.filter(plantaccess__membership=member)
    active = member.active and user.is_active
    effective = []
    if active and member.role == member.Role.OWNER and user.pk == organization.owner_id:
        effective = sorted(PERMISSIONS)
    elif active and member.role != member.Role.OWNER:
        allowed = PERMISSIONS if member.all_plants else PLANT_PERMISSIONS
        effective = sorted(grant.permission for grant in member.grants.all() if grant.permission in allowed)

    history = None
    if has_permission(request.user, organization, "audit.view"):
        raw_page = request.GET.get("page", "1")
        if not raw_page.isascii() or not raw_page.isdecimal() or len(raw_page) > 4 or int(raw_page) < 1:
            return JsonResponse({"error": "Neplatná stránka."}, status=400)
        page = int(raw_page)
        start, stop = (page - 1) * 25, page * 25 + 1
        associated = Q(actor=user) | Q(object_type="membership", object_id=str(member.pk))
        events = list(AuditEvent.objects.filter(associated, organization=organization).select_related("actor")[start:stop])
        actions = list(UserAction.objects.filter(organization=organization, actor=user)[start:stop])
        history = {
            "page": page, "has_next": len(events) > 25 or len(actions) > 25,
            "changes": [{"action": event.action, "actor": event.actor.get_username(),
                         "at": event.created_at.isoformat()} for event in events[:25]],
            "requests": [action_json(row) for row in actions[:25]],
        }

    return JsonResponse({
        "username": user.get_username(), "name": user.get_full_name(), "email": user.email,
        "role": member.role, "active": active, "organization": organization.name,
        "all_plants": member.all_plants, "plants": list(locations.values_list("name", flat=True)),
        "permissions": effective, "history": history,
    })


def action_json(row):
    return {"method": row.method, "route": row.route, "status": row.status,
            "at": row.created_at.isoformat()}


@never_cache
@require_GET
def organization_actions(request, organization_id):
    organization, error = scoped(request, organization_id)
    if error is not None:
        return error
    try:
        require(request.user, organization, "audit.view")
    except PermissionDenied as exc:
        return fail(exc)
    raw_page = request.GET.get("page", "1")
    if not raw_page.isascii() or not raw_page.isdecimal() or len(raw_page) > 4 or int(raw_page) < 1:
        return JsonResponse({"error": "Neplatná stránka."}, status=400)
    page = int(raw_page)
    rows = UserAction.objects.filter(organization=organization).select_related("actor")
    if actor := request.GET.get("actor", "").strip()[:150]:
        rows = rows.filter(actor__username__icontains=actor)
    if request.GET.get("failed") == "1":
        rows = rows.filter(status__gte=400)
    events = list(rows[(page - 1) * 25:page * 25 + 1])
    return JsonResponse({
        "requests": [{**action_json(row), "actor": row.actor.get_username() if row.actor else ""}
                     for row in events[:25]],
        "page": page, "has_next": len(events) > 25,
    })
