from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("transport", "0003_return_observation"), ("catalog", "0002_calculation")]
    operations = [
        migrations.AddField(
            model_name="trip", name="planned_product",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                    related_name="planned_trips", to="catalog.product"),
        ),
    ]
