import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("production","0001_initial")]
    operations=[
        migrations.CreateModel(name="ProductionJob",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("quantity_m3",models.DecimalField(decimal_places=3,max_digits=15)),
            ("cancelled",models.BooleanField(default=False)),
            ("version",models.PositiveIntegerField(default=1)),
            ("request_id",models.UUIDField()),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("order",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="production_jobs",to="orders.order")),
            ("recipe",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="jobs",to="production.reciperevision")),
        ],options={"ordering":["-created_at","id"],"constraints":[models.UniqueConstraint(fields=("order","request_id"),name="production_job_request_unique"),models.CheckConstraint(condition=models.Q(quantity_m3__gt=0),name="production_job_positive")]}),
        migrations.CreateModel(name="MaterialReservation",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("quantity",models.DecimalField(decimal_places=3,max_digits=15)),
            ("job",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="reservations",to="production.productionjob")),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="material_reservations",to="catalog.product")),
        ],options={"ordering":["product_id"],"constraints":[models.UniqueConstraint(fields=("job","product"),name="production_reservation_unique"),models.CheckConstraint(condition=models.Q(quantity__gt=0),name="production_reservation_positive")]}),
        migrations.RunSQL("CREATE TRIGGER production_reservation_append_only BEFORE UPDATE OR DELETE ON production_materialreservation FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_reservation_append_only ON production_materialreservation;"),
    ]
