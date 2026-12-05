"""Record authenticated changes and selected sensitive views without request content."""
import logging

from django.db import DatabaseError

from django.urls import Resolver404, resolve

from .models import Membership, UserAction

logger = logging.getLogger(__name__)

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SENSITIVE_GET = (
    "members/<int:member_id>/profile/", "customers/<uuid:customer_id>/terms/",
    "customers/<uuid:customer_id>/notes/", "/audit/", "/actions/",
)
SESSION_ROUTES = {"api/v1/session/login/", "api/v1/session/logout/"}


class UserActionAudit:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        actor_id = request.user.pk if request.method in WRITE_METHODS and request.user.is_authenticated else None
        response = self.get_response(request)
        match = request.resolver_match
        if match is None and actor_id is not None and request.path_info.startswith("/api/v1/"):
            try:
                match = resolve(request.path_info)
            except Resolver404:
                return response
        if match is None:
            return response
        route = match.route
        if not route.startswith("api/v1/"):
            return response
        if request.method not in WRITE_METHODS and not (
            request.method == "GET" and route.endswith(SENSITIVE_GET)
        ):
            return response
        if actor_id is None and request.user.is_authenticated:
            actor_id = request.user.pk

        organization_id = match.kwargs.get("organization_id")
        try:
            self.record(actor_id, organization_id, route, request.method, response.status_code)
        except DatabaseError:
            logger.exception("Could not store user action on route %s (status %s)", route, response.status_code)
        return response

    @staticmethod
    def record(actor_id, organization_id, route, method, status):
        fields = {"actor_id": actor_id, "route": route, "method": method, "status": status}
        memberships = Membership.objects.filter(user_id=actor_id, active=True)
        if organization_id is not None:
            allowed = actor_id is not None and memberships.filter(organization_id=organization_id).exists()
            if actor_id is not None:
                UserAction.objects.create(organization_id=organization_id if allowed else None, **fields)
        elif route in SESSION_ROUTES or (actor_id is not None and route.startswith("api/v1/account/")):
            organizations = list(memberships.values_list("organization_id", flat=True)) if actor_id is not None else []
            UserAction.objects.bulk_create([
                UserAction(organization_id=org_id, **fields) for org_id in organizations or [None]
            ])
