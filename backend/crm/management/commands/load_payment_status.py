from pathlib import Path
import sys
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.models import Organization
from crm.payment_status import calendar_date, load_snapshot


class Command(BaseCommand):
    help = "Preview or apply a complete, verified receivables CSV as of a given date."

    def add_arguments(self, parser):
        parser.add_argument("file", help="Path to a UTF-8 CSV, or - for standard input.")
        parser.add_argument("--organization", required=True, type=UUID)
        parser.add_argument("--actor", required=True)
        parser.add_argument("--as-of", required=True)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        user_model = get_user_model()
        try:
            actor = user_model.objects.get(username=options["actor"], is_active=True)
            organization = Organization.objects.get(pk=options["organization"])
            as_of = calendar_date(options["as_of"])
            if options["file"] == "-":
                from io import TextIOWrapper

                source = TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig", newline="")
                invoices, statuses, existing = load_snapshot(actor, organization, source, as_of, apply=options["apply"])
            else:
                with Path(options["file"]).open(encoding="utf-8-sig", newline="") as source:
                    invoices, statuses, existing = load_snapshot(actor, organization, source, as_of, apply=options["apply"])
        except (Organization.DoesNotExist, user_model.DoesNotExist, PermissionDenied, ValidationError, ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc

        result = "Already recorded" if existing else "Recorded" if options["apply"] else "Validated (preview)"
        self.stdout.write(f"{result}: {invoices} invoice rows and {statuses} customer statuses.")
