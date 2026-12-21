from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase
from .models import AuditEvent, Membership, ModuleState
from .services import add_member, change_member, create_organization, create_plant, has_permission, set_module

class CoreTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        U = get_user_model()
        cls.owner = U.objects.create_user(username="owner", password="Example-test-pass-934")
        cls.deputy = U.objects.create_user(username="deputy")
        cls.staff = U.objects.create_user(username="staff")
        cls.outside = U.objects.create_user(username="outside")
        cls.org = create_organization(cls.owner, "Demo A")
        cls.other = create_organization(cls.outside, "Demo B")
        cls.member = add_member(cls.owner, cls.org, cls.deputy, Membership.Role.DEPUTY, ["members.manage", "plants.manage"])

    def test_owner_has_known_permissions_only(self):
        self.assertTrue(has_permission(self.owner, self.org, "members.manage"))
        self.assertFalse(has_permission(self.owner, self.org, "unknown.permission"))
        self.assertFalse(has_permission(self.owner, self.other, "members.manage"))

    def test_deputy_delegated_only(self):
        self.assertTrue(has_permission(self.deputy, self.org, "plants.manage"))
        self.assertFalse(has_permission(self.deputy, self.org, "modules.manage"))
        self.assertFalse(has_permission(self.deputy, self.other, "plants.manage"))

    def test_no_escalation(self):
        with self.assertRaises(PermissionDenied):
            add_member(self.deputy, self.org, self.staff, Membership.Role.DEPUTY)
        with self.assertRaises(PermissionDenied):
            add_member(self.deputy, self.org, self.staff, permissions=["members.manage"])
        with self.assertRaises(PermissionDenied):
            change_member(self.deputy, self.org, self.member.pk, active=True,
                role="deputy", permissions=["modules.manage"], reason="test")
        self.assertFalse(Membership.objects.filter(organization=self.org, user=self.staff).exists())

    def test_owner_cannot_be_disabled(self):
        owner_member = Membership.objects.get(organization=self.org, user=self.owner)
        with self.assertRaises(PermissionDenied):
            change_member(self.owner, self.org, owner_member.pk, active=False,
                role="staff", permissions=[], reason="test")

    def test_revoke_and_audit(self):
        change_member(self.owner, self.org, self.member.pk, active=False,
            role="staff", permissions=[], reason="Test revocation")
        self.assertFalse(has_permission(self.deputy, self.org, "plants.manage"))
        event = AuditEvent.objects.get(organization=self.org, action="membership.changed")
        self.assertEqual(event.before["role"], "deputy")
        self.assertEqual(event.after["active"], False)
        self.assertEqual(event.actor, self.owner)

    def test_plant_scoped(self):
        plant = create_plant(self.deputy, self.org, "Demo plant")
        self.assertEqual(plant.organization, self.org)
        with self.assertRaises(PermissionDenied):
            create_plant(self.deputy, self.other, "Forbidden")

    def test_module_requires_permission_and_audit(self):
        with self.assertRaises(PermissionDenied):
            set_module(self.deputy, self.org, "crm", True, "test")
        self.assertFalse(ModuleState.objects.filter(organization=self.org).exists())
        set_module(self.owner, self.org, "crm", True, "Test enable")
        self.assertTrue(ModuleState.objects.get(organization=self.org, key="crm").enabled)
        self.assertTrue(AuditEvent.objects.filter(organization=self.org, action="module.changed").exists())

    def test_detail_isolation(self):
        self.client.force_login(self.deputy)
        self.assertEqual(self.client.get(f"/api/v1/organizations/{self.other.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/organizations/{self.org.pk}/").status_code, 200)

    def test_login_csrf_and_logout(self):
        c = Client(enforce_csrf_checks=True)
        credentials = {"username": "owner", "password": "Example-test-pass-934"}
        self.assertEqual(c.post("/api/v1/session/login/", credentials, content_type="application/json").status_code, 403)
        self.assertFalse(c.get("/api/v1/session/").json()["authenticated"])
        token = c.cookies["csrftoken"].value
        response = c.post("/api/v1/session/login/", credentials, content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(c.get("/api/v1/session/").json()["authenticated"])
        token = c.cookies["csrftoken"].value
        self.assertEqual(c.post("/api/v1/session/logout/", HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertFalse(c.get("/api/v1/session/").json()["authenticated"])
