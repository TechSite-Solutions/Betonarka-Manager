import uuid
from django.conf import settings
from django.db import migrations,models
from django.db.models import Q
import django.db.models.deletion

class Migration(migrations.Migration):
    initial=True
    dependencies=[("catalog","0002_calculation"),("core","0004_mfa_device")]
    operations=[
        migrations.CreateModel(name="Storage",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("code",models.CharField(max_length=40)),
            ("name",models.CharField(max_length=200)),
            ("kind",models.CharField(choices=[("silo","Silo"),("tank","Nádrž"),("yard","Venkovní sklad"),("warehouse","Sklad")],max_length=16)),
            ("capacity",models.DecimalField(blank=True,decimal_places=3,max_digits=15,null=True)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="storages",to="core.plant")),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="storages",to="catalog.product")),
        ],options={"ordering":["code","id"],"constraints":[models.UniqueConstraint(fields=("plant","code"),name="inventory_storage_code_unique"),models.CheckConstraint(condition=Q(capacity__isnull=True)|Q(capacity__gt=0),name="inventory_capacity_positive")]}),
        migrations.CreateModel(name="Movement",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("sequence",models.PositiveIntegerField()),
            ("request_id",models.UUIDField()),
            ("kind",models.CharField(choices=[("count","Inventura"),("receipt","Příjem"),("issue","Výdej"),("reversal","Storno pohybu")],max_length=16)),
            ("delta",models.DecimalField(decimal_places=3,max_digits=15)),
            ("balance",models.DecimalField(decimal_places=3,max_digits=15)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("storage",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="movements",to="inventory.storage")),
            ("reverses",models.OneToOneField(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="reversal",to="inventory.movement")),
        ],options={"ordering":["-sequence"],"constraints":[
            models.UniqueConstraint(fields=("storage","sequence"),name="inventory_sequence_unique"),
            models.UniqueConstraint(fields=("storage","request_id"),name="inventory_request_unique"),
            models.CheckConstraint(condition=Q(balance__gte=0),name="inventory_balance_nonnegative"),
            models.CheckConstraint(condition=Q(kind="count",reverses__isnull=True)|Q(kind="receipt",delta__gt=0,reverses__isnull=True)|Q(kind="issue",delta__lt=0,reverses__isnull=True)|(Q(kind="reversal",reverses__isnull=False)&~Q(delta=0)),name="inventory_movement_valid"),
        ]}),
        migrations.RunSQL("CREATE TRIGGER inventory_movement_append_only BEFORE UPDATE OR DELETE ON inventory_movement FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER inventory_movement_append_only ON inventory_movement;"),
    ]
