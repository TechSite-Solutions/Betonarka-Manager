"""Import verified payment dates and expose only a customer status."""
import csv
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.timezone import localdate

from core.models import Organization
from core.services import _audit
from .models import Customer, PaymentStatusSnapshot
from .services import authorize

COLUMNS = ["customer_code", "invoice_reference", "due_on", "paid_in_full_on"]
MAX_ROWS = 50_000


def calendar_date(value):
    parsed = date.fromisoformat(value)
    if value != parsed.isoformat():
        raise ValueError("Dates must use YYYY-MM-DD.")
    return parsed


def read_rows(source, as_of):
    reader = csv.reader(source, strict=True)
    if next(reader, None) != COLUMNS:
        raise ValidationError("Unexpected columns. Use " + ", ".join(COLUMNS) + ".")
    rows = {}
    for number, line in enumerate(reader, start=2):
        if number > MAX_ROWS + 1:
            raise ValidationError("Too many invoice rows.")
        try:
            code, reference, due, paid = (value.strip() for value in line)
            if not (0 < len(code) <= 32 and 0 < len(reference) <= 100) or reference in rows:
                raise ValueError("Missing or repeated invoice reference or invalid customer code.")
            due_on = calendar_date(due)
            paid_on = calendar_date(paid) if paid else None
            if paid_on and paid_on > as_of:
                raise ValueError("Payment date is after the export date.")
        except ValueError as exc:
            raise ValidationError(f"Invalid invoice data on row {number}.") from exc
        rows[reference] = (code, due_on, paid_on)
    return rows


def derive_statuses(rows, customers, as_of):
    paid = defaultdict(list)
    overdue = set()
    for code, due_on, paid_on in rows.values():
        key = str(customers[code])
        if paid_on:
            paid[key].append((paid_on, paid_on > due_on))
        elif due_on < as_of:
            overdue.add(key)
    statuses = {key: ("late" if max(payments)[1] else "on_time") for key, payments in paid.items()}
    statuses.update(dict.fromkeys(overdue, "overdue"))
    return statuses


@transaction.atomic
def load_snapshot(actor, organization, source, as_of, *, apply=False):
    authorize(actor, organization, "crm.view")
    authorize(actor, organization, "crm.terms.view")
    authorize(actor, organization, "crm.terms.write")
    if as_of > localdate():
        raise ValidationError("The export date cannot be in the future.")
    organization = Organization.objects.select_for_update().get(pk=organization.pk)
    try:
        rows = read_rows(source, as_of)
    except csv.Error as exc:
        raise ValidationError("Invalid CSV file.") from exc
    codes = {code for code, _, _ in rows.values()}
    customers = dict(Customer.objects.filter(organization=organization, code__in=codes).values_list("code", "pk"))
    if codes - customers.keys():
        raise ValidationError("The export contains a customer code outside this organization.")
    statuses = derive_statuses(rows, customers, as_of)
    digest = sha256(json.dumps(rows, default=str, sort_keys=True).encode("utf-8")).hexdigest()
    existing = PaymentStatusSnapshot.objects.filter(organization=organization, as_of=as_of, fingerprint=digest).exists()
    if apply and not existing:
        snapshot = PaymentStatusSnapshot.objects.create(
            organization=organization, as_of=as_of, fingerprint=digest, statuses=statuses, author=actor,
        )
        _audit(organization, actor, "customer.payment_status_imported", snapshot,
               after={"as_of": as_of.isoformat(), "invoice_count": len(rows), "resolved_customers": len(statuses)},
               reason="Verified receivables export")
    return len(rows), len(statuses), existing
