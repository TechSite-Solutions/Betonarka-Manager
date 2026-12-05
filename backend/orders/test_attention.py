from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase

from core.models import AuditEvent
from core.services import set_module
from production.models import BatchVoid, ProductionBatch, ProductionJob, RecipeRevision
from transport.models import Resource, Trip
from . import tests as order_fixtures
from .models import Order
from .services import change_order, create_order


class DispatchReminderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        order_fixtures.OrderTests.setUpTestData.__func__(cls)
        set_module(cls.owner, cls.org, "dispatch", True, "Synthetic setup")

    def order_at(self, day, time, plant=None):
        data = order_fixtures.OrderTests.payload(self, plant)
        return create_order(self.owner, self.org, {**data, "scheduled_local": day + "T" + time})

    new_calculation = order_fixtures.OrderTests.new_calculation

    def test_reminders_are_scoped_and_exclude_recorded_work(self):
        day = "2027-01-05"
        checked_at = datetime.fromisoformat("2027-01-05T07:30:00+00:00")
        old = self.order_at("2026-12-30", "08:00")
        produced = self.order_at(day, "08:26")
        departed = self.order_at(day, "08:27")
        cancelled = self.order_at(day, "08:28")
        due = self.order_at(day, "08:30")
        future = self.order_at(day, "08:31")
        self.order_at(day, "08:30", self.b)
        change_order(self.owner, self.org, cancelled.pk, {
            "version": cancelled.version, "status": "cancelled", "reason": "Synthetic cancellation",
        })

        mixer = Resource.objects.create(plant=self.a, kind="mixer", code="DEMO-M", name="Synthetic mixer", capacity_m3=8)
        driver = Resource.objects.create(plant=self.a, kind="driver", code="DEMO-D", name="Synthetic driver")
        for order, work in ((departed, {"departed_at": checked_at, "loaded_m3": 2}), (due, {})):
            Trip.objects.create(
                order=order, mixer=mixer, driver=driver, quantity_m3=2, starts_at=order.scheduled_at,
                ends_at=order.scheduled_at + timedelta(hours=1), created_by=self.owner, **work,
            )

        recipe = RecipeRevision.objects.create(plant=self.a, product=self.product, version=1, ingredients=[],
                                               reason="Synthetic", author=self.owner)
        job = ProductionJob.objects.create(order=produced, recipe=recipe, quantity_m3=2.5, produced_m3=1,
                                           request_id=uuid4(), reason="Synthetic", author=self.owner)
        batch = ProductionBatch.objects.create(
            job=job, plant=self.a, reference="SYNTHETIC-BATCH", quantity_m3=1, request_id=uuid4(),
            fingerprint="a" * 64, reason="Synthetic", author=self.owner,
        )

        url = f"/api/v1/organizations/{self.org.pk}/dispatch/{self.a.pk}/reminders/"
        calendar = f"/api/v1/organizations/{self.org.pk}/dispatch/calendar/"
        self.client.force_login(self.reader)
        audit_count = AuditEvent.objects.count()
        with patch("orders.attention.now", return_value=checked_at), patch("orders.calendar.now", return_value=checked_at):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, response.content)
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertEqual(response.json()["count"], 2)
            self.assertEqual([o["id"] for o in response.json()["orders"]], [str(old.pk), str(due.pk)])
            self.assertNotContains(response, self.contact.phone)
            result = self.client.get(calendar, {"plant": self.a.pk, "date": day, "view": "day"}).json()
            entries = {item["id"]: item["due_unstarted"] for item in result["days"][0]["orders"]}
            self.assertEqual(entries, {str(due.pk):True, str(future.pk):False, str(produced.pk):False,
                                       str(departed.pk):False, str(cancelled.pk):False})
            self.assertEqual(AuditEvent.objects.count(), audit_count)

            BatchVoid.objects.create(batch=batch, expected_version=1, reason="Synthetic mistaken batch", author=self.owner)
            after_void = self.client.get(url).json()
            self.assertEqual(after_void["count"], 3)
            self.assertIn(str(produced.pk), [order["id"] for order in after_void["orders"]])
            self.assertEqual(self.client.get(url.replace(str(self.a.pk), str(self.b.pk))).status_code, 403)
            self.client.force_login(self.other_owner)
            self.assertEqual(self.client.get(url).status_code, 404)
