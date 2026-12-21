import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("core","0004_mfa_device")]
    operations = [
        migrations.CreateModel(name="Customer",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("code",models.CharField(editable=False,max_length=32)),
            ("kind",models.CharField(choices=[("company","Firma / podnikatel"),("person","Soukromá osoba")],max_length=16)),
            ("name",models.CharField(max_length=200)),
            ("ico",models.CharField(blank=True,max_length=8)),
            ("dic",models.CharField(blank=True,max_length=32)),
            ("phone",models.CharField(blank=True,max_length=64)),
            ("phone_search",models.CharField(blank=True,editable=False,max_length=64)),
            ("email",models.EmailField(blank=True,max_length=254)),
            ("billing_address",models.CharField(blank=True,max_length=500)),
            ("active",models.BooleanField(default=True)),
            ("version",models.PositiveIntegerField(default=1)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="customers",to="core.organization")),
        ],options={"ordering":["name","id"],"constraints":[models.UniqueConstraint(fields=("organization","code"),name="crm_unique_customer_code"),models.UniqueConstraint(condition=~models.Q(ico=""),fields=("organization","ico"),name="crm_unique_customer_ico")],"indexes":[models.Index(fields=["organization","active","name"],name="crm_org_active_name_idx")]}),
        migrations.CreateModel(name="Contact",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("name",models.CharField(max_length=200)),
            ("phone",models.CharField(blank=True,max_length=64)),
            ("phone_search",models.CharField(blank=True,editable=False,max_length=64)),
            ("email",models.EmailField(blank=True,max_length=254)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="contacts",to="crm.customer")),
        ]),
        migrations.CreateModel(name="Site",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("name",models.CharField(max_length=200)),
            ("address",models.CharField(max_length=500)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="sites",to="crm.customer")),
        ]),
        migrations.CreateModel(name="InternalNote",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("text",models.TextField(max_length=2000)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="internal_notes",to="crm.customer")),
        ],options={"ordering":["-created_at","id"]}),
    ]
