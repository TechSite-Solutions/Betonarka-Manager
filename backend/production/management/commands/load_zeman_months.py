import json
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from production.zeman import load_months


class Command(BaseCommand):
    help = "Preview or apply a reconciled ZEMAN monthly dataset from standard input."

    def add_arguments(self, parser):
        parser.add_argument("--organization", required=True, type=UUID)
        parser.add_argument("--plant", required=True, type=UUID)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        import sys

        raw = sys.stdin.buffer.read(10_000_001)
        if len(raw) > 10_000_000:
            raise CommandError("Report dataset is too large.")
        try:
            dataset = json.loads(raw)
            new, existing = load_months(options["organization"], options["plant"], dataset, apply=options["apply"])
        except (ValueError, ValidationError) as exc:
            raise CommandError(str(exc)) from exc
        status = "Imported" if options["apply"] else "Validated (preview)"
        self.stdout.write(f"{status}: {new} new months, {existing} already present.")
