import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

class Migration(migrations.Migration):
    dependencies = [("crm","0001_initial")]
    operations = [
        migrations.CreateModel(name="CommercialTerms",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("version",models.PositiveIntegerField()),
            ("discount_kind",models.CharField(choices=[("none","Bez slevy"),("percent","Procenta"),("fixed","Kč")],default="none",max_length=16)),
            ("discount_value",models.DecimalField(decimal_places=2,default=0,max_digits=12)),
            ("payment_days",models.PositiveSmallIntegerField(blank=True,null=True)),
            ("credit_limit",models.DecimalField(blank=True,decimal_places=2,max_digits=12,null=True)),
            ("rating",models.PositiveSmallIntegerField(blank=True,null=True)),
            ("tier",models.CharField(choices=[("new","Nový zákazník"),("standard","Standard"),("silver","Silver"),("gold","Gold"),("vip","VIP")],default="new",max_length=16)),
            ("priority",models.BooleanField(default=False)),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="commercial_terms",to="crm.customer")),
        ],options={"ordering":["-version"],"constraints":[
            models.UniqueConstraint(fields=("customer","version"),name="crm_unique_terms_version"),
            models.CheckConstraint(condition=Q(discount_value__gte=0),name="crm_terms_discount_positive"),
            models.CheckConstraint(condition=Q(discount_kind="none",discount_value=0)|Q(discount_kind="percent",discount_value__lte=100)|Q(discount_kind="fixed"),name="crm_terms_discount_valid"),
            models.CheckConstraint(condition=Q(rating__isnull=True)|Q(rating__gte=1,rating__lte=5),name="crm_terms_rating_valid"),
            models.CheckConstraint(condition=Q(credit_limit__isnull=True)|Q(credit_limit__gte=0),name="crm_terms_credit_valid"),
            models.CheckConstraint(condition=Q(payment_days__isnull=True)|Q(payment_days__lte=365),name="crm_terms_payment_valid"),
        ]}),
        migrations.RunSQL(
            "CREATE TRIGGER crm_terms_append_only BEFORE UPDATE OR DELETE ON crm_commercialterms FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();",
            "DROP TRIGGER crm_terms_append_only ON crm_commercialterms;",
        ),
    ]
