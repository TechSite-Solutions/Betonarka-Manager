import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0008_direct_cost_evidence")]
    operations=[
        migrations.CreateModel(name="SharedCostEvidence",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("category",models.CharField(max_length=24)),
            ("period_start",models.DateField()),
            ("period_end",models.DateField()),
            ("source",models.CharField(max_length=80)),
            ("document",models.CharField(max_length=100)),
            ("line_reference",models.CharField(max_length=40)),
            ("amount",models.DecimalField(max_digits=24,decimal_places=2)),
            ("request_id",models.UUIDField()),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="shared_cost_evidence",to="core.plant")),
        ],options={"ordering":["-period_start","-created_at","id"],"constraints":[
            models.CheckConstraint(condition=models.Q(amount__gt=0),name="production_shared_cost_positive"),
            models.CheckConstraint(condition=models.Q(category__in=["energy","labor","fuel","external_transport","direct_service","depreciation","overhead"]),name="production_shared_cost_category"),
            models.CheckConstraint(condition=models.Q(period_end__gt=models.F("period_start")),name="production_shared_cost_period"),
            models.UniqueConstraint(fields=["plant","source","document","line_reference"],name="production_shared_cost_source_line"),
            models.UniqueConstraint(fields=["plant","request_id"],name="production_shared_cost_request"),
        ]}),
        migrations.RunSQL("CREATE TRIGGER production_shared_cost_append_only BEFORE UPDATE OR DELETE ON production_sharedcostevidence FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_shared_cost_append_only ON production_sharedcostevidence;"),
    ]
