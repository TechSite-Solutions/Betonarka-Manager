from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from .models import AuditEvent, AuthThrottle, Membership
from .services import create_organization, create_plant, add_member, require_plant_access
from django.core.exceptions import PermissionDenied

class ScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user(username="scope-owner")
        cls.staff = User.objects.create_user(username="scope-staff")
        cls.deputy = User.objects.create_user(username="scope-deputy")
        cls.foreign = User.objects.create_user(username="scope-other")
        cls.org = create_organization(cls.owner,"Demo A")
        cls.other = create_organization(cls.foreign,"Demo B")
        cls.a = create_plant(cls.owner,cls.org,"Plant A")
        cls.b = create_plant(cls.owner,cls.org,"Plant B")
        cls.c = create_plant(cls.foreign,cls.other,"Plant C")
        cls.member = add_member(cls.owner,cls.org,cls.staff)
        cls.deputy_member = add_member(cls.owner,cls.org,cls.deputy,"deputy",["members.manage"])
        cls.prefix = f"/api/v1/organizations/{cls.org.pk}/"
    def post(self,path,data):
        return self.client.post(self.prefix+path,data,content_type="application/json")
    def test_owner_limits_scope_and_audits(self):
        self.client.force_login(self.owner)
        response=self.post(f"members/{self.member.pk}/scope/",{"all_plants":False,"plant_ids":[str(self.a.pk)],"reason":"test"})
        self.assertEqual(response.status_code,200)
        self.client.force_login(self.staff)
        self.assertEqual([p["id"] for p in self.client.get(self.prefix).json()["plants"]],[str(self.a.pk)])
        with self.assertRaises(PermissionDenied):
            require_plant_access(self.staff,self.org,self.b.pk)
        with self.assertRaises(PermissionDenied):
            require_plant_access(self.staff,self.org,self.c.pk)
        self.assertTrue(AuditEvent.objects.filter(organization=self.org,action="membership.plant_scope_changed").exists())
    def test_invalid_scope_and_non_owner(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post(f"members/{self.member.pk}/scope/",{"all_plants":False,"plant_ids":[str(self.c.pk)],"reason":"test"}).status_code,400)
        self.assertEqual(self.post(f"members/{self.deputy_member.pk}/scope/",{"all_plants":False,"plant_ids":[str(self.a.pk)],"reason":"test"}).status_code,400)
        owner_member=Membership.objects.get(organization=self.org,user=self.owner)
        self.assertEqual(self.post(f"members/{owner_member.pk}/scope/",{"all_plants":False,"plant_ids":[],"reason":"test"}).status_code,403)
        self.client.force_login(self.deputy)
        self.assertEqual(self.post(f"members/{self.member.pk}/scope/",{"all_plants":False,"plant_ids":[],"reason":"test"}).status_code,403)
    def test_invitation_scope_applies_at_activation(self):
        self.client.force_login(self.owner)
        r=self.post("invitations/",{"username":"scope-invite","role":"staff","permissions":[],"all_plants":False,"plant_ids":[str(self.b.pk)]})
        self.assertEqual(r.status_code,201)
        token=r.json()["token"]
        self.client.logout()
        r=self.client.post("/api/v1/invitations/accept/",{"token":token,"password":"Unique-demo-pass-657!"},content_type="application/json")
        self.assertEqual(r.status_code,201)
        user=get_user_model().objects.get(username="scope-invite")
        self.client.force_login(user)
        self.assertEqual([p["id"] for p in self.client.get(self.prefix).json()["plants"]],[str(self.b.pk)])
    def test_deputy_cannot_grant_all_plants(self):
        self.client.force_login(self.deputy)
        self.assertEqual(self.post("invitations/",{"username":"scope-new","role":"staff","permissions":[],"all_plants":True,"plant_ids":[]}).status_code,403)

class ThrottleTests(TestCase):
    def test_login_throttle_and_expiry(self):
        for i in range(5):
            r=self.client.post("/api/v1/session/login/",{"username":"unknown","password":"wrong"},content_type="application/json")
            self.assertEqual(r.status_code,401)
        r=self.client.post("/api/v1/session/login/",{"username":"UNKNOWN","password":"wrong"},content_type="application/json",HTTP_X_FORWARDED_FOR="192.0.2.50")
        self.assertEqual(r.status_code,429)
        self.assertEqual(r["Retry-After"],"600")
        AuthThrottle.objects.update(window_start=timezone.now()-timedelta(minutes=11))
        self.assertEqual(self.client.post("/api/v1/session/login/",{"username":"unknown","password":"wrong"},content_type="application/json").status_code,401)
