import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0006_batch_waste_observation")]
    operations=[
        migrations.CreateModel(name="RawWasteObservation",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("request_id",models.UUIDField()),
            ("reference",models.CharField(max_length=80)),
            ("quantity",models.DecimalField(max_digits=15,decimal_places=3)),
            ("unit",models.CharField(max_length=8)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="raw_waste_observations",to="core.plant")),
            ("storage",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="raw_waste_observations",to="inventory.storage")),
        ],options={"ordering":["-created_at","id"],"constraints":[
            models.CheckConstraint(condition=models.Q(quantity__gt=0),name="production_raw_waste_positive"),
            models.CheckConstraint(condition=models.Q(unit__in=["kg","t","m3"]),name="production_raw_waste_unit"),
            models.UniqueConstraint(fields=["plant","reference"],name="production_raw_waste_reference_unique"),
            models.UniqueConstraint(fields=["plant","request_id"],name="production_raw_waste_request_unique"),
        ]}),
        migrations.RunSQL("CREATE TRIGGER production_raw_waste_append_only BEFORE UPDATE OR DELETE ON production_rawwasteobservation FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_raw_waste_append_only ON production_rawwasteobservation;"),
    ]
