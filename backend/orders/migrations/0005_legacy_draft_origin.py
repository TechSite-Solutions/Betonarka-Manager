import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("orders","0004_planner_preference")]
    operations=[
        migrations.CreateModel(name="LegacyDraftOrigin",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("namespace",models.UUIDField()),
            ("source_key",models.CharField(max_length=64)),
            ("request_id",models.UUIDField()),
            ("review_fingerprint",models.CharField(max_length=64)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="core.organization")),
            ("order",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="legacy_origin",to="orders.order")),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"constraints":[models.UniqueConstraint(fields=["organization","namespace","source_key"],name="orders_legacy_origin_identity"),models.UniqueConstraint(fields=["organization","request_id"],name="orders_legacy_origin_request")]}),
        migrations.RunSQL("CREATE TRIGGER orders_legacy_origin_append_only BEFORE UPDATE OR DELETE ON orders_legacydraftorigin FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER orders_legacy_origin_append_only ON orders_legacydraftorigin;"),
    ]
