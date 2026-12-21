from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from core.models import AuditEvent
from core.services import create_organization, add_member, set_module
from .models import Customer

class CRMTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="crm-owner")
        cls.reader=User.objects.create_user(username="crm-reader")
        cls.editor=User.objects.create_user(username="crm-editor")
        cls.manager=User.objects.create_user(username="crm-manager")
        cls.other_owner=User.objects.create_user(username="crm-other")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.other_owner,"Synthetic B")
        add_member(cls.owner,cls.org,cls.reader,permissions=["crm.view","audit.view"])
        add_member(cls.owner,cls.org,cls.editor,permissions=["crm.view","crm.write"])
        add_member(cls.owner,cls.org,cls.manager,permissions=["crm.view","crm.notes"])
        set_module(cls.owner,cls.org,"crm",True,"Test enable")
        set_module(cls.other_owner,cls.other,"crm",True,"Test enable")
        cls.base=f"/api/v1/organizations/{cls.org.pk}/customers/"
        cls.foreign_base=f"/api/v1/organizations/{cls.other.pk}/customers/"
        cls.values={"kind":"company","name":"Synthetic Alpha","ico":"00000001","dic":"","phone":"+420 000 111 222","email":"demo@example.invalid","billing_address":"Demo address"}

    def post(self,path,data,client=None):
        return (client or self.client).post(path,data,content_type="application/json")

    def create(self):
        self.client.force_login(self.owner)
        response=self.post(self.base,self.values)
        self.assertEqual(response.status_code,201,response.content)
        return response.json()

    def test_create_search_and_duplicate(self):
        c=self.create()
        self.assertTrue(c["code"].startswith("ZK-"))
        for q in ["Alpha","00000001","111222",c["code"]]:
            response=self.client.get(self.base,{"q":q})
            self.assertEqual([x["id"] for x in response.json()["customers"]],[c["id"]])
        self.assertEqual(self.post(self.base,self.values).status_code,400)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.post(self.foreign_base,self.values).status_code,201)

    def test_update_version_and_archive(self):
        c=self.create()
        path=self.base+c["id"]+"/"
        payload={**self.values,"name":"Synthetic updated","active":False,"version":c["version"],"reason":"Test archive","code":"tampered"}
        response=self.post(path,payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["code"],c["code"])
        self.assertEqual(self.post(path,payload).status_code,400)
        self.assertEqual(self.client.get(self.base).json()["customers"],[])
        self.assertEqual(len(self.client.get(self.base,{"archived":"1"}).json()["customers"]),1)
        self.assertTrue(AuditEvent.objects.filter(organization=self.org,action="customer.changed").exists())

    def test_permissions_and_module_state(self):
        c=self.create()
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.base).status_code,200)
        self.assertEqual(self.post(self.base,self.values).status_code,403)
        self.assertEqual(self.post(self.base+c["id"]+"/contacts/",{"name":"Demo"}).status_code,403)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"crm",False,"Test disable")
        self.assertEqual(self.client.get(self.base).status_code,403)
        self.assertEqual(self.post(self.base,self.values).status_code,403)
        self.assertTrue(Customer.objects.filter(pk=c["id"]).exists())

    def test_cross_tenant_and_private_notes(self):
        c=self.create()
        path=self.base+c["id"]+"/"
        text="Synthetic confidential management note"
        self.assertEqual(self.post(path+"notes/",{"text":text}).status_code,201)
        self.client.force_login(self.reader)
        self.assertNotContains(self.client.get(path),text)
        self.assertEqual(self.client.get(path+"notes/").status_code,403)
        audit=f"/api/v1/organizations/{self.org.pk}/audit/"
        self.assertNotContains(self.client.get(audit),text)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(path+"notes/").json()["notes"][0]["text"],text)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.get(self.foreign_base+c["id"]+"/").status_code,404)

    def test_contacts_and_sites(self):
        c=self.create()
        path=self.base+c["id"]+"/"
        self.client.force_login(self.editor)
        self.assertEqual(self.post(path+"contacts/",{"name":"Demo contact","phone":"+420 000 333 444"}).status_code,201)
        self.assertEqual(self.post(path+"sites/",{"name":"Demo site","address":"Synthetic location"}).status_code,201)
        detail=self.client.get(path).json()
        self.assertEqual(len(detail["contacts"]),1)
        self.assertEqual(len(detail["sites"]),1)
        self.assertEqual(self.client.get(self.base,{"q":"333444"}).json()["customers"][0]["id"],c["id"])

    def test_csrf_and_validation(self):
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(self.base,self.values,c).status_code,403)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(self.base,{**self.values,"ico":"123"}).status_code,400)
        self.assertEqual(self.post(self.base,{**self.values,"email":"invalid"}).status_code,400)
