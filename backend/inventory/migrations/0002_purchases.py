import uuid
from django.conf import settings
from django.db import migrations,models
from django.db.models import Q
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("inventory","0001_initial")]
    operations=[
        migrations.CreateModel(name="Supplier",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("name",models.CharField(max_length=200)),
            ("ico",models.CharField(blank=True,max_length=8)),
            ("contact",models.CharField(blank=True,max_length=250)),
            ("active",models.BooleanField(default=True)),
            ("version",models.PositiveIntegerField(default=1)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="suppliers",to="core.plant")),
        ],options={"ordering":["name","id"],"constraints":[models.UniqueConstraint(fields=("plant","ico"),condition=~Q(ico=""),name="inventory_supplier_ico_unique")]}),
        migrations.CreateModel(name="PurchaseReceipt",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("document",models.CharField(max_length=100)),
            ("line_reference",models.CharField(max_length=40)),
            ("unit_price",models.DecimalField(decimal_places=4,max_digits=15)),
            ("net_total",models.DecimalField(decimal_places=2,max_digits=24)),
            ("supplier_snapshot",models.JSONField()),
            ("fingerprint",models.CharField(max_length=64)),
            ("request_id",models.UUIDField()),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("supplier",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="receipts",to="inventory.supplier")),
            ("movement",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="purchase_receipt",to="inventory.movement")),
        ],options={"ordering":["-created_at","id"],"constraints":[models.UniqueConstraint(fields=("supplier","document","line_reference"),name="inventory_purchase_document_line"),models.UniqueConstraint(fields=("supplier","request_id"),name="inventory_purchase_request"),models.CheckConstraint(condition=Q(unit_price__gte=0,net_total__gte=0),name="inventory_purchase_nonnegative")]}),
        migrations.RunSQL("CREATE TRIGGER inventory_purchase_append_only BEFORE UPDATE OR DELETE ON inventory_purchasereceipt FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER inventory_purchase_append_only ON inventory_purchasereceipt;"),
    ]
