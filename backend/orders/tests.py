from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from core.services import create_organization, create_plant, add_member, set_module, has_permission
from core.models import AuditEvent
from crm.services import create_customer, add_child
from catalog.services import create_product, revise_price
from catalog.calculation import process
from .models import Order
from uuid import uuid4

class OrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="order-owner")
        cls.staff=User.objects.create_user(username="order-plant-staff")
        cls.reader=User.objects.create_user(username="order-reader")
        cls.planner=User.objects.create_user(username="order-planner")
        cls.other_owner=User.objects.create_user(username="order-other")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.other_owner,"Synthetic B")
        cls.a=create_plant(cls.owner,cls.org,"Plant A")
        cls.b=create_plant(cls.owner,cls.org,"Plant B")
        cls.c=create_plant(cls.other_owner,cls.other,"Plant C")
        for org,user in [(cls.org,cls.owner),(cls.other,cls.other_owner)]:
            for module in ["crm","catalog","pricing","orders"]:
                set_module(user,org,module,True,"Test enable")
        add_member(cls.owner,cls.org,cls.staff,permissions=["orders.view","orders.write"],all_plants=False,plant_ids=[str(cls.a.pk)])
        add_member(cls.owner,cls.org,cls.reader,permissions=["orders.view"],all_plants=False,plant_ids=[str(cls.a.pk)])
        add_member(cls.owner,cls.org,cls.planner,permissions=["orders.view","orders.write","orders.plan"],all_plants=False,plant_ids=[str(cls.a.pk)])
        cls.customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer","phone":"000000001"})
        cls.other_customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Other customer"})
        cls.site=add_child(cls.owner,cls.org,cls.customer.pk,"sites",{"name":"Demo site","address":"Synthetic delivery address"})
        cls.contact=add_child(cls.owner,cls.org,cls.customer.pk,"contacts",{"name":"Demo contact","phone":"000000002"})
        cls.foreign_site=add_child(cls.owner,cls.org,cls.other_customer.pk,"sites",{"name":"Other site","address":"Other synthetic address"})
        cls.product=create_product(cls.owner,cls.org,{"sku":"DEMO-C25","name":"Demo concrete","category":"concrete","unit":"m3"})
        revise_price(cls.owner,cls.org,cls.product.pk,None,{"version":0,"unit_price":"3000","reason":"Test price"})
        cls.calc_data={"customer_id":str(cls.customer.pk),"lines":[{"product_id":str(cls.product.pk),"quantity":"2.5"}],"mode":"default"}
        cls.url=f"/api/v1/organizations/{cls.org.pk}/orders/"
    def new_calculation(self):
        preview=process(self.owner,self.org,self.calc_data)
        return process(self.owner,self.org,{**self.calc_data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})["id"]
    def payload(self,plant=None):
        return {"calculation_id":self.new_calculation(),"plant_id":str((plant or self.a).pk),
            "scheduled_local":"2027-01-05T08:30","site_id":str(self.site.pk),"contact_id":str(self.contact.pk)}
    def post(self,data,url=None,client=None):
        return (client or self.client).post(url or self.url,data,content_type="application/json")
    def create(self,plant=None):
        self.client.force_login(self.owner)
        response=self.post(self.payload(plant))
        self.assertEqual(response.status_code,201,response.content)
        return response.json()
    def test_create_saved_price_and_no_duplicate(self):
        self.client.force_login(self.owner)
        payload=self.payload()
        response=self.post(payload)
        self.assertEqual(response.status_code,201,response.content)
        order=response.json()
        self.assertEqual(order["status"],"draft")
        self.assertEqual(order["scheduled_local"],"2027-01-05T08:30")
        self.assertEqual(order["delivery"]["address"],self.site.address)
        self.assertEqual(order["delivery"]["phone"],self.contact.phone)
        self.assertEqual(order["total"],"7500.00")
        self.assertEqual(self.post(payload).status_code,400)
        revise_price(self.owner,self.org,self.product.pk,None,{"version":1,"unit_price":"4000","reason":"Change"})
        self.assertEqual(self.client.get(self.url+order["id"]+"/").json()["total"],"7500.00")
        self.assertEqual(Order.objects.count(),1)
    def test_scoped_list_detail_and_mutations(self):
        a=self.create()
        b=self.create(self.b)
        self.client.force_login(self.staff)
        self.assertTrue(has_permission(self.staff,self.org,"orders.write"))
        self.assertFalse(has_permission(self.staff,self.org,"members.manage"))
        self.assertEqual([x["id"] for x in self.client.get(self.url).json()["orders"]],[a["id"]])
        self.assertEqual(self.client.get(self.url+b["id"]+"/").status_code,404)
        self.assertEqual(self.post({"version":1,"scheduled_local":"2027-01-06T09:00","reason":"Test"},self.url+b["id"]+"/").status_code,404)
        self.assertEqual(self.post(self.payload()).status_code,403)
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Test"},self.url+a["id"]+"/").status_code,403)
        r=self.post({"version":1,"scheduled_local":"2027-01-06T09:00","reason":"Moved"},self.url+a["id"]+"/")
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(r.json()["scheduled_local"],"2027-01-06T09:00")
        self.assertEqual(r.json()["history"][0]["actor"],self.staff.username)
        self.assertEqual(self.post({"version":1,"reason":"Stale"},self.url+a["id"]+"/").status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.post({"version":2,"reason":"Forbidden"},self.url+a["id"]+"/").status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertEqual(self.client.get(f"/api/v1/organizations/{self.other.pk}/orders/{a['id']}/").status_code,404)
    def test_plan_and_cancel(self):
        order=self.create()
        url=self.url+order["id"]+"/"
        self.client.force_login(self.planner)
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Internal plan"},url).status_code,200)
        self.client.force_login(self.staff)
        self.assertEqual(self.post({"version":2,"status":"cancelled","reason":"Test"},url).status_code,403)
        self.client.force_login(self.planner)
        self.assertEqual(self.post({"version":2,"status":"cancelled","reason":"Cancelled"},url).status_code,200)
        self.assertEqual(self.post({"version":3,"status":"draft","reason":"Reopen"},url).status_code,400)
        self.assertEqual(AuditEvent.objects.filter(action="order.changed",object_id=order["id"]).count(),2)
    def test_invalid_inputs_and_module_gate(self):
        self.client.force_login(self.owner)
        p=self.payload()
        for changes in [{"plant_id":str(self.c.pk)},{"site_id":str(self.foreign_site.pk)},
                        {"scheduled_local":"2027-03-28T02:30"},{"scheduled_local":"2027-10-31T02:30"},
                        {"calculation_id":str(uuid4())}]:
            self.assertIn(self.post({**p,**changes}).status_code,[400,403,404])
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(p,client=c).status_code,403)
        self.assertEqual(self.post(p).status_code,201)
        set_module(self.owner,self.org,"orders",False,"Disable")
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.assertEqual(Order.objects.count(),1)
