from django.db import migrations,models
from django.db.models import Q,F

class Migration(migrations.Migration):
    dependencies=[("transport","0001_initial"),("orders","0002_confirmation")]
    operations=[
        migrations.AddField(model_name="trip",name="departed_at",field=models.DateTimeField(blank=True,null=True)),
        migrations.AddField(model_name="trip",name="loaded_m3",field=models.DecimalField(blank=True,decimal_places=3,max_digits=7,null=True)),
        migrations.AddField(model_name="trip",name="delivered_at",field=models.DateTimeField(blank=True,null=True)),
        migrations.AddField(model_name="trip",name="delivered_m3",field=models.DecimalField(blank=True,decimal_places=3,max_digits=7,null=True)),
        migrations.AddField(model_name="trip",name="returned_at",field=models.DateTimeField(blank=True,null=True)),
        migrations.AddConstraint(model_name="trip",constraint=models.CheckConstraint(condition=Q(departed_at__isnull=True,loaded_m3__isnull=True)|Q(departed_at__isnull=False,loaded_m3__isnull=False,loaded_m3__gt=0,loaded_m3__lte=F("quantity_m3"),cancelled=False),name="transport_departure_valid")),
        migrations.AddConstraint(model_name="trip",constraint=models.CheckConstraint(condition=Q(delivered_at__isnull=True,delivered_m3__isnull=True)|Q(delivered_at__isnull=False,delivered_m3__isnull=False,departed_at__isnull=False,delivered_at__gte=F("departed_at"),delivered_m3__gte=0,delivered_m3__lte=F("loaded_m3")),name="transport_delivery_valid")),
        migrations.AddConstraint(model_name="trip",constraint=models.CheckConstraint(condition=Q(returned_at__isnull=True)|Q(delivered_at__isnull=False,returned_at__gte=F("delivered_at")),name="transport_return_valid")),
    ]
