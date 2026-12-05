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

from core import views, admin_views, invitation_views, account_views
from core.activity import activity as workspace_activity
from core.member_profile import organization_actions, profile as member_profile
from crm import views as crm_views, commercial
from catalog import views as catalog_views, calculation
from orders import views as order_views, calendar as dispatch_calendar, planner_views, print_plan, preferences as planner_preferences, repeat as order_repeat, legacy_review, legacy_draft, legacy_sources
from orders.attention import reminders as dispatch_reminders
from transport import views as transport_views, routing, timeline, grade_review
from inventory import views as inventory_views, purchase_views, valuation_views
from production import views as production_views, job_views, raw_waste_views

urlpatterns = [
    path("api/v1/health/", health),
    path("api/v1/session/", views.session),
    path("api/v1/session/login/", views.sign_in),
    path("api/v1/session/logout/", views.sign_out),
    path("api/v1/organizations/<uuid:organization_id>/", views.organization_detail),
    path("api/v1/organizations/<uuid:organization_id>/activity/", workspace_activity),
    path("api/v1/organizations/<uuid:organization_id>/members/", admin_views.members),
    path("api/v1/organizations/<uuid:organization_id>/members/<int:member_id>/profile/", member_profile),
    path("api/v1/organizations/<uuid:organization_id>/members/<int:member_id>/", admin_views.member_change),
    path("api/v1/organizations/<uuid:organization_id>/members/<int:member_id>/scope/", admin_views.member_scope),
    path("api/v1/organizations/<uuid:organization_id>/plants/", admin_views.plants),
    path("api/v1/organizations/<uuid:organization_id>/modules/", admin_views.modules),
    path("api/v1/organizations/<uuid:organization_id>/audit/", admin_views.audit),
    path("api/v1/organizations/<uuid:organization_id>/actions/", organization_actions),
    path("api/v1/organizations/<uuid:organization_id>/invitations/", invitation_views.manage),
    path("api/v1/organizations/<uuid:organization_id>/invitations/<uuid:invitation_id>/revoke/", invitation_views.revoke),
    path("api/v1/invitations/accept/", invitation_views.accept),
    path("api/v1/account/security/", account_views.status),
    path("api/v1/account/password/", account_views.change_password),
    path("api/v1/account/mfa/begin/", account_views.begin),
    path("api/v1/account/mfa/confirm/", account_views.confirm),
    path("api/v1/account/mfa/disable/", account_views.disable),
    path("api/v1/organizations/<uuid:organization_id>/customers/", crm_views.customers),
    path("api/v1/organizations/<uuid:organization_id>/customers/<uuid:customer_id>/", crm_views.detail),
    path("api/v1/organizations/<uuid:organization_id>/customers/<uuid:customer_id>/notes/", crm_views.notes),
    path("api/v1/organizations/<uuid:organization_id>/customers/<uuid:customer_id>/terms/", commercial.terms),
    path("api/v1/organizations/<uuid:organization_id>/customers/<uuid:customer_id>/<str:kind>/", crm_views.child),
    path("api/v1/organizations/<uuid:organization_id>/products/", catalog_views.products),
    path("api/v1/organizations/<uuid:organization_id>/products/<uuid:product_id>/", catalog_views.product),
    path("api/v1/organizations/<uuid:organization_id>/products/<uuid:product_id>/prices/", catalog_views.prices),
    path("api/v1/organizations/<uuid:organization_id>/products/<uuid:product_id>/prices/<uuid:customer_id>/", catalog_views.prices),
    path("api/v1/organizations/<uuid:organization_id>/calculations/", calculation.calculations),
    path("api/v1/organizations/<uuid:organization_id>/calculations/<uuid:calculation_id>/", calculation.calculation_detail),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/week/", dispatch_calendar.calendar),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/calendar/", dispatch_calendar.period_calendar),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/print/", print_plan.print_calendar),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/preferences/", planner_preferences.view),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/reminders/", dispatch_reminders),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/planner-board/", planner_views.board),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/planner-items/", planner_views.items),
    path("api/v1/organizations/<uuid:organization_id>/dispatch/<uuid:plant_id>/planner-items/<uuid:item_id>/", planner_views.item),
    path("api/v1/organizations/<uuid:organization_id>/orders/", order_views.orders),
    path("api/v1/organizations/<uuid:organization_id>/orders/legacy-review/", legacy_review.view),
    path("api/v1/organizations/<uuid:organization_id>/orders/legacy-draft/", legacy_draft.view),
    path("api/v1/organizations/<uuid:organization_id>/orders/legacy-sources/", legacy_sources.view),
    path("api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/confirmation/", transport_views.confirmation),
    path("api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/delivery/", order_views.delivery),
    path("api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/repeat-suggestions/", order_repeat.view),
    path("api/v1/organizations/<uuid:organization_id>/orders/<uuid:order_id>/", order_views.order),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/route-preview/", routing.route_preview),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/grade-review/", grade_review.view),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/resource-schedule/", timeline.view),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/resources/", transport_views.resources),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/resources/<uuid:resource_id>/", transport_views.resource),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/", transport_views.trips),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/<uuid:trip_id>/edit/", transport_views.edit_trip),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/<uuid:trip_id>/execute/", transport_views.execute),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/<uuid:trip_id>/return-observation/", transport_views.observe_return),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/return-review/", transport_views.return_review),
    path("api/v1/organizations/<uuid:organization_id>/transport/<uuid:plant_id>/trips/<uuid:trip_id>/cancel/", transport_views.cancel),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/overview/", inventory_views.overview),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/products/", inventory_views.products),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/storages/", inventory_views.storages),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/storages/<uuid:storage_id>/movements/", inventory_views.movements),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/products/", production_views.products),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/zeman-history/", production_views.zeman_history),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/recipes/<uuid:product_id>/", production_views.recipes),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/demand/", production_views.demand),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/availability/", job_views.availability),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/raw-waste/", raw_waste_views.observations),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/raw-waste/options/", raw_waste_views.options),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/raw-waste/<uuid:observation_id>/ledger-review/", raw_waste_views.ledger_review),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/", job_views.jobs),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/options/<uuid:order_id>/", job_views.options),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/cancel/", job_views.cancel),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/close/", job_views.close_partial),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/batches/", job_views.batches),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/batch-options/", job_views.batch_options),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/suppliers/", purchase_views.suppliers),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/suppliers/<uuid:supplier_id>/", purchase_views.supplier),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/receipts/", purchase_views.receipts),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/receipts/<uuid:receipt_id>/review/", purchase_views.receipt_review),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/receipts/<uuid:receipt_id>/correction-evidence/", purchase_views.correction_evidence),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/costs/<uuid:product_id>/", production_views.cost_estimate),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/valuation/", valuation_views.overview),
    path("api/v1/organizations/<uuid:organization_id>/inventory/<uuid:plant_id>/valuation/<uuid:product_id>/checkpoint/", valuation_views.checkpoint),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/orders/<uuid:order_id>/actual-costs/", job_views.actual_costs),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/orders/<uuid:order_id>/direct-costs/", job_views.direct_costs),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/orders/<uuid:order_id>/cost-review/", job_views.cost_review),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/allocation-preview/", job_views.allocation_preview),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/shared-costs/", job_views.shared_costs),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/batches/<uuid:batch_id>/void/", job_views.void_batch),
    path("api/v1/organizations/<uuid:organization_id>/production/<uuid:plant_id>/jobs/<uuid:job_id>/batches/<uuid:batch_id>/waste/", job_views.observe_waste),
]
