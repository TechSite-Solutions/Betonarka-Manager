import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0002_invitation_and_audit_guard")]
    operations = [
        migrations.AddField(model_name="membership",name="all_plants",field=models.BooleanField(default=True)),
        migrations.AddField(model_name="invitation",name="all_plants",field=models.BooleanField(default=False)),
        migrations.AddField(model_name="invitation",name="plant_ids",field=models.JSONField(default=list)),
        migrations.CreateModel(
            name="PlantAccess",
            fields=[
                ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                ("membership",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="plant_access",to="core.membership")),
                ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="core.plant")),
            ],
            options={"constraints":[models.UniqueConstraint(fields=("membership","plant"),name="unique_member_plant")]},
        ),
        migrations.CreateModel(
            name="AuthThrottle",
            fields=[
                ("key",models.CharField(max_length=64,primary_key=True,serialize=False)),
                ("window_start",models.DateTimeField(db_index=True)),
                ("attempts",models.PositiveIntegerField(default=0)),
            ],
        ),
    ]
