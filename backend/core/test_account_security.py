import secrets
from types import SimpleNamespace
from unittest.mock import patch
from cryptography.fernet import Fernet
import pyotp
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from .models import AuditEvent, MFADevice
from .services import create_organization
from . import mfa

@override_settings(MFA_ENCRYPTION_KEY=Fernet.generate_key().decode())
class AccountSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password=secrets.token_urlsafe(24)
        cls.user=get_user_model().objects.create_user(username="synthetic-user",password=cls.password)
        cls.org=create_organization(cls.user,"Synthetic organization")

    def post(self,path,data,client=None):
        return (client or self.client).post("/api/v1/"+path,data,content_type="application/json")

    def enroll(self):
        self.client.force_login(self.user)
        response=self.post("account/mfa/begin/",{"current_password":self.password})
        self.assertEqual(response.status_code,200)
        secret=response.json()["secret"]
        code=pyotp.TOTP(secret).now()
        self.assertNotIn(secret,str(self.client.session["mfa_pending"]))
        response=self.post("account/mfa/confirm/",{"current_password":self.password,"code":code})
        self.assertEqual(response.status_code,200)
        return secret,code,response.json()["recovery_codes"]

    def test_password_change_invalidates_other_sessions(self):
        self.client.force_login(self.user)
        other=Client()
        other.force_login(self.user)
        new=secrets.token_urlsafe(24)
        response=self.post("account/password/",{"current_password":self.password,"new_password":new})
        self.assertEqual(response.status_code,200)
        self.assertTrue(self.client.get("/api/v1/session/").json()["authenticated"])
        self.assertFalse(other.get("/api/v1/session/").json()["authenticated"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new))
        self.assertTrue(AuditEvent.objects.filter(actor=self.user,action="account.password_changed").exists())
        self.assertNotIn(new,str(list(AuditEvent.objects.values("before","after"))))

    def test_mfa_enrollment_and_one_time_recovery(self):
        other=Client()
        other.force_login(self.user)
        secret,code,codes=self.enroll()
        self.assertEqual(len(codes),10)
        device=MFADevice.objects.get(user=self.user)
        self.assertEqual(mfa.decrypt(device.secret_encrypted),secret)
        self.assertNotEqual(device.secret_encrypted,secret)
        self.assertFalse(other.get("/api/v1/session/").json()["authenticated"])
        self.client.logout()
        data={"username":self.user.username,"password":self.password}
        self.assertEqual(self.post("session/login/",data).status_code,401)
        self.assertEqual(self.post("session/login/",{**data,"code":code}).status_code,401)
        self.assertEqual(self.post("session/login/",{**data,"code":codes[0]}).status_code,200)
        self.assertEqual(self.client.get("/api/v1/account/security/").json()["recovery_remaining"],9)
        self.client.logout()
        self.assertEqual(self.post("session/login/",{**data,"code":codes[0]}).status_code,401)
        self.assertNotIn(secret,str(list(AuditEvent.objects.values("before","after"))))

    def test_mfa_required_for_password_change(self):
        _,_,codes=self.enroll()
        data={"current_password":self.password,"new_password":secrets.token_urlsafe(24)}
        self.assertEqual(self.post("account/password/",data).status_code,400)
        self.assertEqual(self.post("account/password/",{**data,"code":codes[0]}).status_code,200)

    def test_disable_requires_verification(self):
        _,_,codes=self.enroll()
        self.assertEqual(self.post("account/mfa/disable/",{"current_password":self.password}).status_code,400)
        self.assertEqual(self.post("account/mfa/disable/",{"current_password":self.password,"code":codes[0]}).status_code,200)
        self.assertFalse(MFADevice.objects.filter(user=self.user).exists())

    @override_settings(MFA_ENCRYPTION_KEY="")
    def test_enrollment_without_key_is_disabled(self):
        self.client.force_login(self.user)
        self.assertFalse(self.client.get("/api/v1/account/security/").json()["mfa_available"])
        self.assertEqual(self.post("account/mfa/begin/",{"current_password":self.password}).status_code,400)

    def test_next_totp_interval_and_csrf(self):
        secret,_,_=self.enroll()
        device=MFADevice.objects.get(user=self.user)
        next_step=device.last_step+1
        self.client.logout()
        data={"username":self.user.username,"password":self.password,
            "code":pyotp.TOTP(secret).at(next_step*30)}
        with patch("core.mfa.time",SimpleNamespace(time=lambda:next_step*30)):
            self.assertEqual(self.post("session/login/",data).status_code,200)
        c=Client(enforce_csrf_checks=True)
        self.user.refresh_from_db()
        c.force_login(self.user)
        self.assertEqual(self.post("account/mfa/disable/",{},c).status_code,403)
