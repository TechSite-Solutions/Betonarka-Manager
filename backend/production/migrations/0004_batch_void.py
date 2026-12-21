import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0003_batches"),("inventory","0003_valuation")]
    operations=[
        migrations.CreateModel(name="BatchVoid",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("expected_version",models.PositiveIntegerField()),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("batch",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="void_record",to="production.productionbatch")),
        ]),
        migrations.RunSQL("CREATE TRIGGER production_batch_void_append_only BEFORE UPDATE OR DELETE ON production_batchvoid FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_batch_void_append_only ON production_batchvoid;"),
    ]
