import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q,F

class Migration(migrations.Migration):
    initial = True
    dependencies = [("orders","0001_initial")]
    operations = [
        migrations.CreateModel(name="Resource",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("code",models.CharField(max_length=40)),
            ("name",models.CharField(max_length=200)),
            ("kind",models.CharField(choices=[("mixer","Autodomíchávač"),("driver","Řidič"),("pump","Čerpadlo")],max_length=16)),
            ("capacity_m3",models.DecimalField(blank=True,decimal_places=3,max_digits=7,null=True)),
            ("boom_m",models.DecimalField(blank=True,decimal_places=1,max_digits=5,null=True)),
            ("active",models.BooleanField(default=True)),
            ("version",models.PositiveIntegerField(default=1)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="transport_resources",to="core.plant")),
        ],options={"ordering":["kind","name","id"],"constraints":[
            models.UniqueConstraint(fields=("plant","code"),name="transport_plant_code_unique"),
            models.CheckConstraint(condition=Q(kind="mixer",capacity_m3__gt=0,capacity_m3__isnull=False,boom_m__isnull=True)|Q(kind="driver",capacity_m3__isnull=True,boom_m__isnull=True)|Q(kind="pump",capacity_m3__isnull=True,boom_m__gt=0,boom_m__isnull=False),name="transport_resource_specs"),
        ]}),
        migrations.CreateModel(name="Trip",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("starts_at",models.DateTimeField()),
            ("ends_at",models.DateTimeField()),
            ("quantity_m3",models.DecimalField(decimal_places=3,max_digits=7)),
            ("cancelled",models.BooleanField(default=False)),
            ("version",models.PositiveIntegerField(default=1)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("created_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("order",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="trips",to="orders.order")),
            ("mixer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="mixer_trips",to="transport.resource")),
            ("driver",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="driver_trips",to="transport.resource")),
            ("pump",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="pump_trips",to="transport.resource")),
        ],options={"ordering":["starts_at","id"],"indexes":[models.Index(fields=["order","cancelled","starts_at"],name="transport_order_time_idx")],"constraints":[
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")),name="transport_trip_interval"),
            models.CheckConstraint(condition=Q(quantity_m3__gt=0),name="transport_trip_positive"),
        ]}),
    ]
