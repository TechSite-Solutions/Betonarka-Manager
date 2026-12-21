import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [("catalog","0002_calculation"),("core","0004_mfa_device")]
    operations = [
        migrations.CreateModel(name="Order",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("scheduled_at",models.DateTimeField()),
            ("delivery",models.JSONField()),
            ("status",models.CharField(choices=[("draft","Rozpracováno"),("planned","Interně naplánováno"),("cancelled","Zrušeno")],default="draft",max_length=16)),
            ("version",models.PositiveIntegerField(default=1)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("calculation",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="order",to="catalog.calculation")),
            ("created_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="orders",to="core.organization")),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="orders",to="core.plant")),
        ],options={"ordering":["scheduled_at","id"],"indexes":[models.Index(fields=["organization","plant","scheduled_at"],name="orders_org_plant_time_idx")]}),
    ]
