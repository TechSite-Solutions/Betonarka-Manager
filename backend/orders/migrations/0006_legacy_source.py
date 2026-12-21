import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies=[("orders","0005_legacy_draft_origin")]
    operations=[
        migrations.CreateModel(name="LegacySource",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("namespace",models.UUIDField(default=uuid.uuid4)),
            ("label",models.CharField(max_length=120)),
            ("label_key",models.CharField(max_length=360)),
            ("request_id",models.UUIDField()),
            ("creation_fingerprint",models.CharField(max_length=64)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="core.organization")),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["label_key","id"],"constraints":[
            models.UniqueConstraint(fields=["organization","namespace"],name="orders_legacy_source_namespace"),
            models.UniqueConstraint(fields=["organization","label_key"],name="orders_legacy_source_label"),
            models.UniqueConstraint(fields=["organization","request_id"],name="orders_legacy_source_request"),
        ]}),
        migrations.RunSQL(
            "CREATE TRIGGER orders_legacy_source_append_only BEFORE UPDATE OR DELETE ON orders_legacysource FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();",
            "DROP TRIGGER orders_legacy_source_append_only ON orders_legacysource;",
        ),
    ]
