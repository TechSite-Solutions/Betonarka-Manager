import uuid
from django.conf import settings
from django.db import migrations,models
from django.db.models import Q
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("inventory","0002_purchases")]
    operations=[
        migrations.CreateModel(name="ValuationEvent",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("sequence",models.PositiveIntegerField()),
            ("quantity",models.DecimalField(decimal_places=3,max_digits=24,null=True)),
            ("value",models.DecimalField(decimal_places=2,max_digits=34,null=True)),
            ("issue_cost",models.DecimalField(decimal_places=2,max_digits=34,null=True)),
            ("method",models.CharField(max_length=32)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="valuation_events",to="core.plant")),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="valuation_events",to="catalog.product")),
            ("movement",models.OneToOneField(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="valuation",to="inventory.movement")),
        ],options={"ordering":["-sequence"],"constraints":[
            models.UniqueConstraint(fields=("plant","product","sequence"),name="inventory_valuation_sequence"),
            models.CheckConstraint(condition=(Q(quantity__isnull=True)|Q(quantity__gte=0))&(Q(value__isnull=True)|Q(quantity__isnull=False,value__gte=0))&(Q(issue_cost__isnull=True)|Q(issue_cost__gte=0)),name="inventory_valuation_valid"),
        ]}),
        migrations.RunSQL("CREATE TRIGGER inventory_valuation_append_only BEFORE UPDATE OR DELETE ON inventory_valuationevent FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER inventory_valuation_append_only ON inventory_valuationevent;"),
    ]
