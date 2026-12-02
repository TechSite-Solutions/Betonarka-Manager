import uuid
from django.conf import settings
from django.db import models

class RecipeRevision(models.Model):
    """Approved planning recipe snapshot per plant and concrete SKU."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="recipes")
    product=models.ForeignKey("catalog.Product",on_delete=models.PROTECT,related_name="recipes")
    version=models.PositiveIntegerField()
    active=models.BooleanField(default=True)
    ingredients=models.JSONField()
    reason=models.CharField(max_length=500)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["-version"]
        constraints=[models.UniqueConstraint(fields=["plant","product","version"],name="production_recipe_version_unique")]
