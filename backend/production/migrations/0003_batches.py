import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0002_jobs")]
    operations=[
        migrations.AddField(model_name="productionjob",name="produced_m3",field=models.DecimalField(decimal_places=3,default=0,max_digits=15)),
        migrations.AddConstraint(model_name="productionjob",constraint=models.CheckConstraint(condition=models.Q(produced_m3__gte=0,produced_m3__lte=models.F("quantity_m3")) & (models.Q(cancelled=False)|models.Q(produced_m3=0)),name="production_job_output_valid")),
        migrations.CreateModel(name="ProductionBatch",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("reference",models.CharField(max_length=80)),
            ("request_id",models.UUIDField()),
            ("fingerprint",models.CharField(max_length=64)),
            ("quantity_m3",models.DecimalField(decimal_places=3,max_digits=15)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("job",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="batches",to="production.productionjob")),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="production_batches",to="core.plant")),
        ],options={"ordering":["-created_at","id"],"constraints":[models.UniqueConstraint(fields=("plant","reference"),name="production_batch_reference_unique"),models.UniqueConstraint(fields=("job","request_id"),name="production_batch_request_unique"),models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_batch_positive")]}),
        migrations.CreateModel(name="BatchInput",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("batch",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="inputs",to="production.productionbatch")),
            ("movement",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="production_input",to="inventory.movement")),
        ],options={"ordering":["id"]}),
        migrations.RunSQL("CREATE TRIGGER production_batch_append_only BEFORE UPDATE OR DELETE ON production_productionbatch FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation(); CREATE TRIGGER production_input_append_only BEFORE UPDATE OR DELETE ON production_batchinput FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_input_append_only ON production_batchinput; DROP TRIGGER production_batch_append_only ON production_productionbatch;"),
    ]
