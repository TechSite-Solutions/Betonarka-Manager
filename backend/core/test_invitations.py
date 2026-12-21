from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import Client, TestCase
from django.utils import timezone
from .models import Invitation, AuditEvent, Membership
from .services import create_organization, add_member, change_member
from . import invitations

class InvitationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user(username="owner-invite")
        cls.other = User.objects.create_user(username="other-invite")
        cls.deputy = User.objects.create_user(username="deputy-invite")
        cls.org = create_organization(cls.owner, "Demo A")
        cls.foreign = create_organization(cls.other, "Demo B")
        cls.member = add_member(cls.owner, cls.org, cls.deputy, "deputy", ["members.manage"])
        cls.prefix = f"/api/v1/organizations/{cls.org.pk}/"
        cls.password = "Unique-demo-password-984!"

    def post(self, url, data, client=None):
        return (client or self.client).post(url, data, content_type="application/json")

    def issue(self, username="new-worker"):
        self.client.force_login(self.owner)
        response = self.post(self.prefix+"invitations/", {"username":username,"role":"staff","permissions":[]})
        self.assertEqual(response.status_code, 201)
        return response.json()

    def test_hash_single_use_and_audit(self):
        issued = self.issue()
        token = issued["token"]
        row = Invitation.objects.get(pk=issued["invitation"]["id"])
        self.assertEqual(row.token_digest, invitations.digest(token))
        self.assertNotEqual(row.token_digest, token)
        self.assertNotIn(token, self.client.get(self.prefix+"invitations/").content.decode())
        self.assertNotIn(token, str(list(AuditEvent.objects.values("before","after"))))
        self.client.logout()
        data = {"token":token,"password":self.password}
        self.assertEqual(self.post("/api/v1/invitations/accept/",data).status_code,201)
        self.assertEqual(self.post("/api/v1/invitations/accept/",data).status_code,400)
        user = get_user_model().objects.get(username="new-worker")
        self.assertTrue(user.check_password(self.password))
        self.assertTrue(Membership.objects.filter(organization=self.org,user=user,active=True).exists())
        self.assertTrue(AuditEvent.objects.filter(actor=user,action="invitation.accepted").exists())

    def test_revoked_and_expired(self):
        a = self.issue("revoked-worker")
        b = self.issue("expired-worker")
        self.assertEqual(self.post(self.prefix+"invitations/"+a["invitation"]["id"]+"/revoke/",{}).status_code,200)
        Invitation.objects.filter(pk=b["invitation"]["id"]).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.client.logout()
        for token in [a["token"],b["token"]]:
            self.assertEqual(self.post("/api/v1/invitations/accept/",{"token":token,"password":self.password}).status_code,400)

    def test_deputy_invitation_invalid_after_revocation(self):
        self.client.force_login(self.deputy)
        r=self.post(self.prefix+"invitations/",{"username":"bad-deputy","role":"deputy","permissions":[]})
        self.assertEqual(r.status_code,403)
        r=self.post(self.prefix+"invitations/",{"username":"worker-from-deputy","role":"staff","permissions":[]})
        self.assertEqual(r.status_code,201)
        change_member(self.owner,self.org,self.member.pk,active=False,role="staff",permissions=[],reason="test")
        self.client.logout()
        self.assertEqual(self.post("/api/v1/invitations/accept/",{"token":r.json()["token"],"password":self.password}).status_code,400)

    def test_foreign_org_and_existing_account(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.prefix+"invitations/").status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(self.prefix+"invitations/",{"username":self.other.username,"role":"staff","permissions":[]}).status_code,400)

    def test_csrf_and_weak_password_do_not_consume_invite(self):
        issued=self.issue()
        c=Client(enforce_csrf_checks=True)
        data={"token":issued["token"],"password":"123"}
        self.assertEqual(self.post("/api/v1/invitations/accept/",data,c).status_code,403)
        c.get("/api/v1/session/")
        response=c.post("/api/v1/invitations/accept/",data,content_type="application/json",HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)
        self.assertEqual(response.status_code,400)
        self.assertIsNone(Invitation.objects.get(pk=issued["invitation"]["id"]).consumed_at)

    def test_audit_database_guard(self):
        event=AuditEvent.objects.filter(organization=self.org).first()
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditEvent.objects.filter(pk=event.pk).update(reason="changed")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditEvent.objects.filter(pk=event.pk).delete()
        self.assertTrue(AuditEvent.objects.filter(pk=event.pk).exists())

    def test_direct_creation_disabled(self):
        self.client.force_login(self.owner)
        response=self.post(self.prefix+"members/",{"username":"direct","password":self.password,"role":"staff","permissions":[]})
        self.assertEqual(response.status_code,403)
