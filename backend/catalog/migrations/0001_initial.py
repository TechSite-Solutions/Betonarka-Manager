import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

class Migration(migrations.Migration):
    initial = True
    dependencies = [("crm","0002_commercial_terms"),("core","0004_mfa_device")]
    operations = [
        migrations.CreateModel(name="Product",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("sku",models.CharField(max_length=40)),
            ("name",models.CharField(max_length=200)),
            ("category",models.CharField(choices=[("concrete","Beton"),("screed","Potěr"),("material","Materiál"),("precast","Betonové výrobky"),("transport","Doprava"),("pump","Čerpání"),("service","Služba"),("other","Ostatní")],max_length=16)),
            ("unit",models.CharField(choices=[("m3","m³"),("t","t"),("kg","kg"),("ks","ks"),("hod","hod"),("km","km"),("trip","jízda"),("prms","PRMS")],max_length=8)),
            ("active",models.BooleanField(default=True)),
            ("version",models.PositiveIntegerField(default=1)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="products",to="core.organization")),
        ],options={"ordering":["name","id"],"constraints":[models.UniqueConstraint(fields=("organization","sku"),name="catalog_unique_org_sku")]}),
        migrations.CreateModel(name="PriceRevision",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("version",models.PositiveIntegerField()),
            ("unit_price",models.DecimalField(blank=True,decimal_places=2,max_digits=12,null=True)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("customer",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="product_prices",to="crm.customer")),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="price_revisions",to="catalog.product")),
        ],options={"ordering":["-version"],"constraints":[
            models.UniqueConstraint(condition=Q(customer__isnull=True),fields=("product","version"),name="catalog_unique_base_revision"),
            models.UniqueConstraint(condition=Q(customer__isnull=False),fields=("product","customer","version"),name="catalog_unique_customer_revision"),
            models.CheckConstraint(condition=Q(unit_price__isnull=True)|Q(unit_price__gte=0),name="catalog_price_nonnegative"),
        ]}),
        migrations.RunSQL(
            "CREATE TRIGGER catalog_prices_append_only BEFORE UPDATE OR DELETE ON catalog_pricerevision FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();",
            "DROP TRIGGER catalog_prices_append_only ON catalog_pricerevision;",
        ),
    ]
