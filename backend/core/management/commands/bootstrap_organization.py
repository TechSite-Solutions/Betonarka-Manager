from getpass import getpass
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.services import create_organization

class Command(BaseCommand):
    help = "Create a new organization and its individual owner account (trusted local administrator only)."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--organization", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        username = options["username"].strip()
        name = options["organization"].strip()
        User = get_user_model()
        if not username or not name or User.objects.filter(username=username).exists():
            raise CommandError("Neplatný název nebo uživatelské jméno již existuje.")
        password = getpass("Heslo majitele: ")
        if password != getpass("Opakujte heslo: "):
            raise CommandError("Hesla se neshodují.")
        user = User(username=username)
        try:
            user.full_clean(exclude=["password"])
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        user.set_password(password)
        user.save()
        org = create_organization(user, name)
        self.stdout.write(self.style.SUCCESS(f"Organizace vytvořena: {org.pk}"))
