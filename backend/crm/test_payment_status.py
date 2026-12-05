from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from core.models import AuditEvent
from core.services import add_member, create_organization, set_module
from .models import PaymentStatusSnapshot
from .payment_status import COLUMNS, load_snapshot
from .services import create_customer


class PaymentStatusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.owner = user.objects.create_user(username="synthetic-payment-owner")
        cls.reader = user.objects.create_user(username="synthetic-payment-reader")
        cls.foreign = user.objects.create_user(username="synthetic-payment-other")
        cls.org = create_organization(cls.owner, "Synthetic payer organization")
        cls.other = create_organization(cls.foreign, "Synthetic other")
        set_module(cls.owner, cls.org, "crm", True, "Synthetic setup")
        set_module(cls.foreign, cls.other, "crm", True, "Synthetic setup")
        add_member(cls.owner, cls.org, cls.reader, permissions=["crm.view", "crm.terms.view"])
        cls.customers = [create_customer(cls.owner, cls.org, {"kind":"company","name":f"Synthetic {i}"}) for i in range(5)]
        cls.other_customer = create_customer(cls.foreign, cls.other, {"kind":"company","name":"Synthetic outsider"})
        cls.as_of = date(2026, 1, 31)

    @staticmethod
    def csv(rows):
        return StringIO(",".join(COLUMNS) + "\n" + "\n".join(",".join(row) for row in rows) + "\n")

    def test_preview_apply_replay_and_payment_colors(self):
        on_time, late, overdue, pending, _ = self.customers
        rows = [
            (on_time.code, "invoice-one", "2026-01-10", "2026-01-10"),
            (on_time.code, "invoice-two", "2026-01-04", "2026-01-05"),
            (late.code, "invoice-three", "2026-01-10", "2026-01-11"),
            (overdue.code, "invoice-four", "2026-01-30", ""),
            (overdue.code, "invoice-five", "2026-01-31", "2026-01-31"),
            (pending.code, "invoice-six", "2026-01-31", ""),
        ]
        self.assertEqual(load_snapshot(self.owner, self.org, self.csv(rows), self.as_of), (6, 3, False))
        self.assertFalse(PaymentStatusSnapshot.objects.exists())
        self.assertEqual(load_snapshot(self.owner, self.org, self.csv(rows), self.as_of, apply=True), (6, 3, False))
        self.assertEqual(load_snapshot(self.owner, self.org, self.csv(rows[::-1]), self.as_of, apply=True), (6, 3, True))
        snapshot = PaymentStatusSnapshot.objects.get()
        self.assertEqual(snapshot.statuses, {str(on_time.pk): "on_time", str(late.pk): "late", str(overdue.pk): "overdue"})
        event = AuditEvent.objects.get(action="customer.payment_status_imported")
        self.assertEqual(event.after["invoice_count"], 6)
        self.assertNotIn("invoice-one", str(event.after))

    def test_incomplete_or_foreign_exports_fail_without_writes(self):
        code = self.customers[0].code
        row = (code, "duplicate", "2026-01-20", "")
        for rows in ([row, row], [(code, "future", "2026-01-20", "2026-02-01")],
                     [(self.other_customer.code, "foreign", "2026-01-20", "")]):
            with self.assertRaises(ValidationError):
                load_snapshot(self.owner, self.org, self.csv(rows), self.as_of, apply=True)
        with self.assertRaises(PermissionDenied):
            load_snapshot(self.reader, self.org, self.csv([row]), self.as_of, apply=True)
        self.assertFalse(PaymentStatusSnapshot.objects.exists())
