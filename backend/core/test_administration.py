from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from .models import Membership, AuditEvent
from .services import create_organization, add_member

@override_settings(DEBUG=True, ALLOW_LOCAL_ACCOUNT_CREATION=True)
class AdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user(username="admin-a")
        cls.outside = User.objects.create_user(username="admin-b")
        cls.deputy = User.objects.create_user(username="deputy-a")
        cls.org = create_organization(cls.owner, "Demo A")
        cls.other = create_organization(cls.outside, "Demo B")
        cls.deputy_member = add_member(cls.owner, cls.org, cls.deputy, "deputy", ["members.manage"])
        cls.prefix = f"/api/v1/organizations/{cls.org.pk}/"

    def post(self, path, data):
        return self.client.post(self.prefix + path, data, content_type="application/json")

    def test_owner_creates_new_member_and_changes_permissions(self):
        self.client.force_login(self.owner)
        response = self.post("members/", {"username":"new-staff", "password":"Strong-demo-936!pass", "role":"deputy", "permissions":["audit.view"]})
        self.assertEqual(response.status_code, 201)
        member = response.json()
        self.assertEqual(member["role"], "deputy")
        self.assertNotIn("password", member)
        response = self.post(f"members/{member['id']}/", {"active":False, "role":"staff", "permissions":[], "reason":"Test revocation"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["active"])
        self.assertTrue(AuditEvent.objects.filter(organization=self.org, action="membership.changed").exists())

    def test_no_attach_existing_account(self):
        self.client.force_login(self.owner)
        response = self.post("members/", {"username":"admin-b", "password":"Strong-demo-936!pass", "role":"staff", "permissions":[]})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Membership.objects.filter(organization=self.org, user=self.outside).exists())

    def test_deputy_cannot_escalate_or_read_audit(self):
        self.client.force_login(self.deputy)
        self.assertEqual(self.post("members/", {"username":"forbidden", "password":"Strong-demo-936!pass", "role":"deputy", "permissions":[]}).status_code, 403)
        self.assertEqual(self.post(f"members/{self.deputy_member.pk}/", {"active":True,"role":"deputy","permissions":["audit.view"],"reason":"test"}).status_code, 403)
        self.assertEqual(self.client.get(self.prefix+"audit/").status_code, 403)

    def test_other_org_hidden(self):
        self.client.force_login(self.outside)
        for endpoint in ["members/", "modules/", "audit/"]:
            self.assertEqual(self.client.get(self.prefix+endpoint).status_code, 404)
        self.assertEqual(self.post("plants/", {"name":"Forbidden"}).status_code, 404)

    def test_dependencies_and_audit(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post("modules/", {"key":"orders", "enabled":True, "reason":"test"}).status_code, 400)
        for key in ["crm","catalog","orders"]:
            self.assertEqual(self.post("modules/", {"key":key, "enabled":True, "reason":"test"}).status_code, 200)
        self.assertEqual(self.post("modules/", {"key":"catalog", "enabled":False, "reason":"test"}).status_code, 400)
        result = self.client.get(self.prefix+"audit/?action=module.changed").json()
        self.assertEqual(len(result["events"]), 3)

    def test_csrf_required_for_mutations(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(self.prefix+"plants/", {"name":"Demo"}, content_type="application/json").status_code, 403)
        c.get("/api/v1/session/")
        self.assertEqual(c.post(self.prefix+"plants/", {"name":"Demo"}, content_type="application/json", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value).status_code, 201)

    def test_invalid_boolean_and_foreign_member(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post("modules/", {"key":"crm", "enabled":"false", "reason":"test"}).status_code, 400)
        foreign = Membership.objects.get(organization=self.other, user=self.outside)
        self.assertEqual(self.post(f"members/{foreign.pk}/", {"active":False,"role":"staff","permissions":[],"reason":"test"}).status_code, 400)
        foreign.refresh_from_db()
        self.assertTrue(foreign.active)
