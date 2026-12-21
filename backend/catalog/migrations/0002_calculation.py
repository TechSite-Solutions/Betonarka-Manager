import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("catalog","0001_initial")]
    operations = [
        migrations.CreateModel(name="Calculation",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("request_id",models.UUIDField()),
            ("fingerprint",models.CharField(max_length=64)),
            ("snapshot",models.JSONField()),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="calculations",to="crm.customer")),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="calculations",to="core.organization")),
        ],options={"ordering":["-created_at","id"],"constraints":[models.UniqueConstraint(fields=("organization","request_id"),name="catalog_unique_calc_request")]}),
        migrations.RunSQL(
            "CREATE TRIGGER catalog_calculation_append_only BEFORE UPDATE OR DELETE ON catalog_calculation FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();",
            "DROP TRIGGER catalog_calculation_append_only ON catalog_calculation;",
        ),
    ]
