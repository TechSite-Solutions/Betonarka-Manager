import uuid
from django.conf import settings
from django.db import migrations,models
from django.db.models import Q
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("inventory","0003_valuation")]
    operations=[
        migrations.CreateModel(name="PurchaseCorrectionEvidence",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("kind",models.CharField(max_length=24)),
            ("document",models.CharField(max_length=100)),
            ("line_reference",models.CharField(max_length=40)),
            ("quantity",models.DecimalField(max_digits=15,decimal_places=3,null=True)),
            ("net_delta",models.DecimalField(max_digits=24,decimal_places=2,null=True)),
            ("unit",models.CharField(max_length=8)),
            ("reason",models.CharField(max_length=500)),
            ("request_id",models.UUIDField()),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("receipt",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="correction_evidence",to="inventory.purchasereceipt")),
        ],options={"constraints":[models.CheckConstraint(condition=(Q(kind="physical_return",quantity__isnull=False,quantity__gt=0,net_delta__isnull=True)|Q(kind="price_only",quantity__isnull=True,net_delta__isnull=False)&~Q(net_delta=0)|Q(kind="erroneous_receipt",quantity__isnull=True,net_delta__isnull=True)),name="inventory_correction_evidence_shape")]}),
        migrations.RunSQL("CREATE TRIGGER inventory_correction_evidence_append_only BEFORE UPDATE OR DELETE ON inventory_purchasecorrectionevidence FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER inventory_correction_evidence_append_only ON inventory_purchasecorrectionevidence;"),
    ]
