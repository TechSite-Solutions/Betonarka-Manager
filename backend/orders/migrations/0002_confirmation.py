from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("orders","0001_initial")]
    operations=[
        migrations.AddField(model_name="order",name="confirmed_at",field=models.DateTimeField(blank=True,null=True)),
        migrations.AddField(model_name="order",name="confirmed_by",field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="confirmed_orders",to=settings.AUTH_USER_MODEL)),
        migrations.AddConstraint(model_name="order",constraint=models.CheckConstraint(condition=models.Q(confirmed_at__isnull=True,confirmed_by__isnull=True)|models.Q(confirmed_at__isnull=False,confirmed_by__isnull=False,status="planned"),name="orders_confirmation_valid")),
    ]
