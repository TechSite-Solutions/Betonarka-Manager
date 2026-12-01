from django.db import connection, DatabaseError
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.http import require_GET

@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})

from core import views

urlpatterns = [
    path("api/v1/health/", health),
    path("api/v1/session/", views.session),
    path("api/v1/session/login/", views.sign_in),
    path("api/v1/session/logout/", views.sign_out),
    path("api/v1/organizations/<uuid:organization_id>/", views.organization_detail),
]
