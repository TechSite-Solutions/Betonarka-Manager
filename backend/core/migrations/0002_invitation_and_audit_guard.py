import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="Invitation",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("username", models.CharField(max_length=150)),
                ("role", models.CharField(choices=[("owner", "Majitel"), ("deputy", "Zástupce"), ("staff", "Zaměstnanec")], default="staff", max_length=16)),
                ("permissions", models.JSONField(default=list)),
                ("token_digest", models.CharField(max_length=64, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("expires_at", models.DateTimeField()),
                ("consumed_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invitations", to="core.organization")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION core_reject_audit_mutation() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'Audit events are append-only';
                END;
                $$;
                CREATE TRIGGER core_audit_append_only
                BEFORE UPDATE OR DELETE ON core_auditevent
                FOR EACH ROW EXECUTE FUNCTION core_reject_audit_mutation();
            """,
            reverse_sql="""
                DROP TRIGGER core_audit_append_only ON core_auditevent;
                DROP FUNCTION core_reject_audit_mutation();
            """,
        ),
    ]
