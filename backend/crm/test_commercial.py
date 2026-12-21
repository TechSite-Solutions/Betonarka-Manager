from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import TestCase, Client
from core.services import create_organization, add_member, set_module
from core.models import AuditEvent
from .services import create_customer
from .models import CommercialTerms

class CommercialTermsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="terms-owner")
        cls.reader=User.objects.create_user(username="terms-reader")
        cls.editor=User.objects.create_user(username="terms-editor")
        cls.crm=User.objects.create_user(username="terms-crm")
        cls.foreign=User.objects.create_user(username="terms-foreign")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.foreign,"Synthetic B")
        set_module(cls.owner,cls.org,"crm",True,"Enable test")
        set_module(cls.foreign,cls.other,"crm",True,"Enable test")
        add_member(cls.owner,cls.org,cls.reader,permissions=["crm.view","crm.terms.view"])
        add_member(cls.owner,cls.org,cls.editor,permissions=["crm.view","crm.terms.view","crm.terms.write"])
        add_member(cls.owner,cls.org,cls.crm,permissions=["crm.view","crm.write","audit.view"])
        cls.customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer"})
        cls.base=f"/api/v1/organizations/{cls.org.pk}/customers/{cls.customer.pk}/"
        cls.url=cls.base+"terms/"
        cls.payload={"version":0,"discount_kind":"fixed","discount_value":"1250.50","payment_days":30,
            "credit_limit":"150000.00","rating":4,"tier":"gold","priority":True,"reason":"Synthetic commercial policy"}

    def post(self,data,client=None):
        return (client or self.client).post(self.url,data,content_type="application/json")

    def test_revision_and_defaults(self):
        self.client.force_login(self.owner)
        current=self.client.get(self.url).json()["current"]
        self.assertEqual(current["version"],0)
        self.assertIsNone(current["credit_limit"])
        self.assertIsNone(current["rating"])
        self.assertEqual(current["discount_kind"],"none")
        response=self.post(self.payload)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(response.json()["discount_value"],"1250.50")
        self.assertEqual(response.json()["version"],1)
        second={**self.payload,"version":1,"discount_kind":"percent","discount_value":"7.25","rating":5,"tier":"vip"}
        self.assertEqual(self.post(second).status_code,201)
        self.assertEqual(self.post(second).status_code,400)
        rows=self.client.get(self.url).json()
        self.assertEqual(rows["current"]["discount_value"],"7.25")
        self.assertEqual([x["version"] for x in rows["history"]],[2,1])
        self.assertEqual(rows["history"][1]["discount_value"],"1250.50")
        self.assertEqual(AuditEvent.objects.filter(organization=self.org,action="customer.terms_revised").count(),2)

    def test_invalid_values_rejected(self):
        self.client.force_login(self.owner)
        for override in [
            {"discount_value":"-1"},{"discount_value":"NaN"},{"discount_value":"1.001"},
            {"discount_value":1.25},{"discount_kind":"percent","discount_value":"100.01"},
            {"discount_kind":"none","discount_value":"1"},{"rating":6},{"rating":True},
            {"payment_days":366},{"credit_limit":"-1"},{"priority":"true"},{"reason":""},
        ]:
            with self.subTest(override=override):
                self.assertEqual(self.post({**self.payload,**override}).status_code,400)
        self.assertFalse(CommercialTerms.objects.filter(customer=self.customer).exists())

    def test_rights_and_tenant_isolation(self):
        self.client.force_login(self.editor)
        self.assertEqual(self.post(self.payload).status_code,201)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url).status_code,200)
        self.assertEqual(self.post({**self.payload,"version":1}).status_code,403)
        self.client.force_login(self.crm)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(self.post(self.payload).status_code,403)
        self.assertNotContains(self.client.get(self.base),"1250.50")
        self.assertNotContains(self.client.get(f"/api/v1/organizations/{self.org.pk}/audit/"),"Synthetic commercial policy")
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.client.get(f"/api/v1/organizations/{self.other.pk}/customers/{self.customer.pk}/terms/").status_code,404)

    def test_module_disable_archive_and_csrf(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post(self.payload).status_code,201)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post({**self.payload,"version":1},c).status_code,403)
        archived=self.client.post(self.base,{"kind":"company","name":"Synthetic customer","version":1,"active":False,"reason":"Archive test"},content_type="application/json")
        self.assertEqual(archived.status_code,200)
        self.assertEqual(self.post({**self.payload,"version":1}).status_code,400)
        self.assertEqual(self.client.get(self.url).status_code,200)
        set_module(self.owner,self.org,"crm",False,"Disable test")
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertTrue(CommercialTerms.objects.filter(customer=self.customer).exists())

    def test_append_only_database_guard(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.post(self.payload).status_code,201)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                CommercialTerms.objects.filter(customer=self.customer).update(discount_value=1)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                CommercialTerms.objects.filter(customer=self.customer).delete()
        self.assertEqual(CommercialTerms.objects.filter(customer=self.customer).count(),1)
