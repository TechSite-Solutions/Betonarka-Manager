from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0006_legacy_source")]

    operations = [
        migrations.AddField(
            model_name="planneritem",
            name="time",
            field=models.TimeField(blank=True, null=True),
        ),
    ]
