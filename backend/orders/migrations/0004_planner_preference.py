import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("orders","0003_planner_item")]
    operations=[
        migrations.CreateModel(name="PlannerPreference",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("mode",models.CharField(default="week",max_length=8)),
            ("status",models.CharField(default="active",max_length=12)),
            ("version",models.PositiveIntegerField(default=1)),
            ("updated_at",models.DateTimeField(auto_now=True)),
            ("organization",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="core.organization")),
            ("user",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
            ("plant",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,to="core.plant")),
        ],options={"constraints":[
            models.UniqueConstraint(fields=["organization","user"],name="orders_planner_preference_user"),
            models.CheckConstraint(condition=models.Q(mode__in=["day","week","month"]),name="orders_planner_preference_mode"),
            models.CheckConstraint(condition=models.Q(status__in=["active","all","draft","planned","cancelled"]),name="orders_planner_preference_status"),
            models.CheckConstraint(condition=models.Q(version__gte=1),name="orders_planner_preference_version"),
        ]}),
    ]
