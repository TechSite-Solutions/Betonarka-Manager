import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0004_batch_void")]
    operations=[
        migrations.CreateModel(name="JobClosure",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("expected_version",models.PositiveIntegerField()),
            ("request_id",models.UUIDField()),
            ("planned_m3",models.DecimalField(max_digits=15,decimal_places=3)),
            ("produced_m3",models.DecimalField(max_digits=15,decimal_places=3)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("job",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="closure",to="production.productionjob")),
        ],options={"constraints":[models.CheckConstraint(condition=models.Q(produced_m3__gt=0,produced_m3__lt=models.F("planned_m3")),name="production_closure_partial")]}),
        migrations.RunSQL("CREATE TRIGGER production_job_closure_append_only BEFORE UPDATE OR DELETE ON production_jobclosure FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_job_closure_append_only ON production_jobclosure;"),
    ]
