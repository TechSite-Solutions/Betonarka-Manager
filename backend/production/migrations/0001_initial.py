import uuid
from django.conf import settings
from django.db import migrations,models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial=True
    dependencies=[("inventory","0001_initial"),("orders","0002_confirmation")]
    operations=[
        migrations.CreateModel(name="RecipeRevision",fields=[
            ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
            ("version",models.PositiveIntegerField()),
            ("active",models.BooleanField(default=True)),
            ("ingredients",models.JSONField()),
            ("reason",models.CharField(max_length=500)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("author",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
            ("plant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="recipes",to="core.plant")),
            ("product",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="recipes",to="catalog.product")),
        ],options={"ordering":["-version"],"constraints":[models.UniqueConstraint(fields=("plant","product","version"),name="production_recipe_version_unique")]}),
        migrations.RunSQL("CREATE TRIGGER production_recipe_append_only BEFORE UPDATE OR DELETE ON production_reciperevision FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();","DROP TRIGGER production_recipe_append_only ON production_reciperevision;"),
    ]
