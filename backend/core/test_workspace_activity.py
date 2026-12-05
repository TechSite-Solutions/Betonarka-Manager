from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import Client, TestCase

from orders import tests as order_tests
from orders.models import Order

from .models import AuditEvent, UserAction
from .services import _audit, add_member, change_member, set_module


class WorkspaceActivityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        order_tests.OrderTests.setUpTestData.__func__(cls)
        for module in ("dispatch", "transport", "production", "inventory"):
            set_module(cls.owner, cls.org, module, True, "Synthetic test")
        cls.base = f"/api/v1/organizations/{cls.org.pk}/"
        cls.other_base = f"/api/v1/organizations/{cls.other.pk}/"

    new_calculation = order_tests.OrderTests.new_calculation
    payload = order_tests.OrderTests.payload
    post = order_tests.OrderTests.post
    create = order_tests.OrderTests.create

    def test_activity_counts_only_other_actors_and_visible_plants(self):
        reader = Client()
        reader.force_login(self.reader)
        feed = self.base + "activity/"
        self.assertEqual(reader.get(feed).json(), {"cursor": 0, "counts": {}})

        order = self.create(self.a)
        self.create(self.b)
        subject = Order.objects.get(pk=order["id"])
        _audit(self.org, self.reader, "order.changed", subject)
        _audit(self.other, self.other_owner, "order.changed", subject)
        _audit(self.org, self.owner, "planner_item_created", subject.plant,
               after={"plant_id": str(self.a.pk)})

        result = reader.get(feed, {"after": 0}).json()
        self.assertEqual(result["counts"], {"plan": 1})
        self.assertEqual(reader.get(feed, {"after": result["cursor"]}).json()["counts"], {})
        self.assertEqual(reader.get(feed, {"after": "invalid"}).status_code, 400)
        self.assertEqual(reader.get(self.other_base + "activity/").status_code, 404)
        _audit(self.org, self.staff, "transport.trip_created", self.a,
               after={"order_id": str(subject.pk)})
        self.assertEqual(self.client.get(feed, {"after": 0}).json()["counts"],
                         {"plan": 1, "doprava": 1})
        self.assertEqual(reader.get(feed, {"after": 0}).json()["counts"], {"plan": 1})

    def test_profile_enforces_membership_and_separate_audit_permission(self):
        member = self.org.memberships.get(user=self.reader)
        member_url = self.base + f"members/{member.pk}/profile/"
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(member_url).status_code, 403)

        delegate = get_user_model().objects.create_user(username="synthetic-delegate")
        add_member(self.owner, self.org, delegate, permissions=["members.manage"])
        self.client.force_login(delegate)
        profile = self.client.get(member_url).json()
        self.assertIsNone(profile["history"])
        self.assertEqual(profile["permissions"], ["orders.view"])
        self.assertEqual(profile["plants"], [self.a.name])
        self.assertEqual(self.client.get(self.base + "actions/").status_code, 403)

        self.client.force_login(self.owner)
        profile = self.client.get(member_url).json()
        self.assertEqual(profile["history"]["changes"][0]["actor"], self.owner.username)
        self.assertEqual(profile["history"]["changes"][0]["action"], "membership.created")
        foreign = self.other.memberships.get(user=self.other_owner)
        self.assertEqual(self.client.get(self.base + f"members/{foreign.pk}/profile/").status_code, 404)

        change_member(self.owner, self.org, member.pk, active=False, role=member.role,
                      permissions=["orders.view"], reason="Synthetic test")
        blocked = self.client.get(member_url).json()
        self.assertFalse(blocked["active"])
        self.assertEqual(blocked["permissions"], [])

    def test_request_log_records_outcome_without_payload_and_is_append_only(self):
        url = self.base + "plants/"
        self.client.force_login(self.reader)
        denied = self.client.post(url, {"name": "synthetic input"}, content_type="application/json")
        self.assertEqual(denied.status_code, 403)
        row = UserAction.objects.get(organization=self.org, actor=self.reader, status=403)
        self.assertEqual(row.route, "api/v1/organizations/<uuid:organization_id>/plants/")
        self.assertEqual(row.method, "POST")
        for mutation in (lambda: UserAction.objects.filter(pk=row.pk).update(status=200),
                         lambda: UserAction.objects.filter(pk=row.pk).delete()):
            with self.assertRaises(DatabaseError), transaction.atomic():
                mutation()

        other = Client()
        other.force_login(self.other_owner)
        self.assertEqual(other.post(self.other_base + "plants/", {
            "name": "Other synthetic plant",
        }, content_type="application/json").status_code, 201)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url, {"name": "New synthetic plant"},
                                         content_type="application/json").status_code, 201)
        audit = self.client.get(self.base + "actions/")
        self.assertEqual([x["status"] for x in audit.json()["requests"]], [201, 403])
        self.assertNotContains(audit, "synthetic input")
        self.assertNotContains(audit, "New synthetic plant")
        failures = self.client.get(self.base + "actions/", {"failed": "1"}).json()["requests"]
        self.assertEqual([(x["actor"], x["status"]) for x in failures], [(self.reader.username, 403)])
        self.assertTrue(AuditEvent.objects.filter(organization=self.org, action="plant.created",
                                                  after={"name": "New synthetic plant"}).exists())
