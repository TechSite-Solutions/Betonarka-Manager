import uuid
from django.conf import settings
from django.db import migrations,models
from django.db.models import Q,F
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("transport","0002_trip_execution"),("core","0002_invitation_and_audit_guard")]
    operations=[
        migrations.CreateModel(name="TripReturnObservation",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("request_id",models.UUIDField()),
            ("expected_version",models.PositiveIntegerField()),
            ("quantity_m3",models.DecimalField(max_digits=7,decimal_places=3)),
            ("discrepancy_m3",models.DecimalField(max_digits=7,decimal_places=3)),
            ("reference",models.CharField(max_length=80)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("trip",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="return_observation",to="transport.trip")),
        ],options={"constraints":[models.CheckConstraint(condition=Q(discrepancy_m3__gt=0,quantity_m3__gte=0,quantity_m3__lte=F("discrepancy_m3")),name="transport_return_observation_range")]}),
        migrations.RunSQL("CREATE TRIGGER transport_return_observation_append_only BEFORE UPDATE OR DELETE ON transport_tripreturnobservation FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER transport_return_observation_append_only ON transport_tripreturnobservation;"),
    ]
