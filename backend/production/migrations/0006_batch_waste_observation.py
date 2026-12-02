import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0005_job_closure")]
    operations=[
        migrations.CreateModel(name="BatchWasteObservation",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("request_id",models.UUIDField()),
            ("expected_version",models.PositiveIntegerField()),
            ("quantity_m3",models.DecimalField(max_digits=15,decimal_places=3)),
            ("reference",models.CharField(max_length=80)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("batch",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="waste_observation",to="production.productionbatch")),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_waste_positive")]}),
        migrations.RunSQL("CREATE TRIGGER production_batch_waste_append_only BEFORE UPDATE OR DELETE ON production_batchwasteobservation FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_batch_waste_append_only ON production_batchwasteobservation;"),
    ]
