import uuid
from django.conf import settings
from django.db import models

class Order(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Rozpracováno"
        PLANNED = "planned", "Interně naplánováno"
        CANCELLED = "cancelled", "Zrušeno"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("core.Organization",on_delete=models.PROTECT,related_name="orders")
    plant = models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="orders")
    calculation = models.OneToOneField("catalog.Calculation",on_delete=models.PROTECT,related_name="order")
    scheduled_at = models.DateTimeField()
    delivery = models.JSONField()
    status = models.CharField(max_length=16,choices=Status.choices,default=Status.DRAFT)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True,related_name="confirmed_orders")
    pump_confirmed_at = models.DateTimeField(null=True, blank=True)
    pump_confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="confirmed_order_pumps"
    )
    version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ["scheduled_at","id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(confirmed_at__isnull=True,confirmed_by__isnull=True)|models.Q(confirmed_at__isnull=False,confirmed_by__isnull=False,status="planned"),name="orders_confirmation_valid"),
            models.CheckConstraint(
                condition=models.Q(pump_confirmed_at__isnull=True, pump_confirmed_by__isnull=True)
                | models.Q(pump_confirmed_at__isnull=False, pump_confirmed_by__isnull=False),
                name="orders_pump_confirmation_valid",
            ),
        ]
        indexes = [models.Index(fields=["organization","plant","scheduled_at"],name="orders_org_plant_time_idx")]


class PlannerItem(models.Model):
    """Plant-local internal notes and tasks, independent of order confirmation."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    plant=models.ForeignKey("core.Plant",on_delete=models.PROTECT,related_name="planner_items")
    day=models.DateField()
    time=models.TimeField(null=True, blank=True)
    kind=models.CharField(max_length=8)
    priority=models.CharField(max_length=12)
    text=models.CharField(max_length=1000)
    description=models.CharField(max_length=2000, blank=True, default="")
    category=models.CharField(max_length=40, blank=True, default="")
    color=models.CharField(max_length=8, default="none")
    closed=models.BooleanField(default=False)
    version=models.PositiveIntegerField(default=1)
    request_id=models.UUIDField()
    creation_fingerprint=models.CharField(max_length=64)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="created_planner_items")
    updated_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="updated_planner_items")
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=["day","closed","-priority","id"]
        constraints=[
            models.CheckConstraint(condition=models.Q(kind__in=["note","task"]),name="orders_planner_item_kind"),
            models.CheckConstraint(condition=models.Q(priority__in=["normal","reminder","urgent"]),name="orders_planner_item_priority"),
            models.CheckConstraint(condition=models.Q(version__gte=1),name="orders_planner_item_version"),
            models.UniqueConstraint(fields=["plant","request_id"],name="orders_planner_item_request"),
            models.CheckConstraint(condition=models.Q(color__in=["none","green","orange","pink","yellow"]),
                name="orders_planner_item_color"),
        ]
        indexes=[models.Index(fields=["plant","day"],name="orders_planner_plant_day_idx")]


class PlannerBoardCell(models.Model):
    """One shared note or checklist line, independently versioned."""

    plant = models.ForeignKey("core.Plant", on_delete=models.PROTECT, related_name="planner_board_cells")
    day = models.DateField()
    slot = models.CharField(max_length=16)
    text = models.CharField(max_length=4000, blank=True)
    done = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plant", "day", "slot"], name="orders_board_unique_cell"),
        ]


class PlannerPreference(models.Model):
    """Own UI defaults only, never order content or authorization."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization=models.ForeignKey("core.Organization",on_delete=models.CASCADE)
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)
    plant=models.ForeignKey("core.Plant",on_delete=models.SET_NULL,null=True)
    mode=models.CharField(max_length=8,default="week")
    status=models.CharField(max_length=12,default="active")
    version=models.PositiveIntegerField(default=1)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=["organization","user"],name="orders_planner_preference_user"),
            models.CheckConstraint(condition=models.Q(mode__in=["day","week","month"]),name="orders_planner_preference_mode"),
            models.CheckConstraint(condition=models.Q(status__in=["active","all","draft","planned","cancelled"]),name="orders_planner_preference_status"),
            models.CheckConstraint(condition=models.Q(version__gte=1),name="orders_planner_preference_version"),
        ]


class LegacyDraftOrigin(models.Model):
    """Immutable linkage to one explicitly identified legacy source row."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization=models.ForeignKey("core.Organization",on_delete=models.PROTECT)
    order=models.OneToOneField(Order,on_delete=models.PROTECT,related_name="legacy_origin")
    namespace=models.UUIDField()
    source_key=models.CharField(max_length=64)
    request_id=models.UUIDField()
    review_fingerprint=models.CharField(max_length=64)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=["organization","namespace","source_key"],name="orders_legacy_origin_identity"),models.UniqueConstraint(fields=["organization","request_id"],name="orders_legacy_origin_request")]


class LegacySource(models.Model):
    """Immutable registration; repeated backups reuse the same namespace."""
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    organization=models.ForeignKey("core.Organization",on_delete=models.PROTECT)
    namespace=models.UUIDField(default=uuid.uuid4)
    label=models.CharField(max_length=120)
    label_key=models.CharField(max_length=360)
    request_id=models.UUIDField()
    creation_fingerprint=models.CharField(max_length=64)
    author=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering=["label_key","id"]
        constraints=[
            models.UniqueConstraint(fields=["organization","namespace"],name="orders_legacy_source_namespace"),
            models.UniqueConstraint(fields=["organization","label_key"],name="orders_legacy_source_label"),
            models.UniqueConstraint(fields=["organization","request_id"],name="orders_legacy_source_request"),
        ]
