import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("orders","0002_confirmation")]
    operations=[
        migrations.CreateModel(name="PlannerItem",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("day",models.DateField()),
            ("kind",models.CharField(max_length=8)),
            ("priority",models.CharField(max_length=12)),
            ("text",models.CharField(max_length=1000)),
            ("closed",models.BooleanField(default=False)),
            ("version",models.PositiveIntegerField(default=1)),
            ("request_id",models.UUIDField()),
            ("creation_fingerprint",models.CharField(max_length=64)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="planner_items",to="core.plant")),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="created_planner_items",to=settings.AUTH_USER_MODEL)),
            ("updated_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="updated_planner_items",to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["day","closed","-priority","id"],"constraints":[
            models.CheckConstraint(condition=models.Q(kind__in=["note","task"]),name="orders_planner_item_kind"),
            models.CheckConstraint(condition=models.Q(priority__in=["normal","reminder","urgent"]),name="orders_planner_item_priority"),
            models.CheckConstraint(condition=models.Q(version__gte=1),name="orders_planner_item_version"),
            models.UniqueConstraint(fields=["plant","request_id"],name="orders_planner_item_request"),
        ],
            "indexes":[models.Index(fields=["plant","day"],name="orders_planner_plant_day_idx")]}),
    ]
