from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import TestCase, Client
from core.services import create_organization, add_member, set_module
from core.models import AuditEvent
from crm.services import create_customer
from crm.commercial import revise
from .services import create_product, revise_price
from .models import Calculation
from uuid import uuid4

class CalculationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="calc-owner")
        cls.staff=User.objects.create_user(username="calc-staff")
        cls.reader=User.objects.create_user(username="calc-reader")
        cls.foreign=User.objects.create_user(username="calc-foreign")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.foreign,"Synthetic B")
        for org,user in [(cls.org,cls.owner),(cls.other,cls.foreign)]:
            for module in ["crm","catalog","pricing"]:
                set_module(user,org,module,True,"Test enable")
        grants=["crm.view","crm.terms.view","catalog.view","pricing.view"]
        add_member(cls.owner,cls.org,cls.staff,permissions=grants+["pricing.calculate"])
        add_member(cls.owner,cls.org,cls.reader,permissions=grants)
        cls.customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer"})
        cls.foreign_customer=create_customer(cls.foreign,cls.other,{"kind":"company","name":"Other synthetic customer"})
        cls.p=create_product(cls.owner,cls.org,{"sku":"DEMO-C25","name":"Demo concrete","category":"concrete","unit":"m3"})
        cls.q=create_product(cls.owner,cls.org,{"sku":"DEMO-TRIP","name":"Demo delivery","category":"transport","unit":"trip"})
        cls.foreign_product=create_product(cls.foreign,cls.other,{"sku":"DEMO-OTHER","name":"Demo other","category":"concrete","unit":"m3"})
        for product,customer,price in [(cls.p,None,"3200.00"),(cls.p,cls.customer,"2850.50"),(cls.q,None,"1000.00")]:
            revise_price(cls.owner,cls.org,product.pk,customer.pk if customer else None,{"version":0,"unit_price":price,"reason":"Test price"})
        revise(cls.owner,cls.org,cls.customer.pk,{"version":0,"discount_kind":"percent","discount_value":"10",
            "payment_days":30,"credit_limit":None,"rating":None,"tier":"new","priority":False,"reason":"Test terms"})
        cls.url=f"/api/v1/organizations/{cls.org.pk}/calculations/"
        cls.data={"customer_id":str(cls.customer.pk),"lines":[{"product_id":str(cls.p.pk),"quantity":"2.5"},{"product_id":str(cls.q.pk),"quantity":"2"}],"mode":"default"}
    def post(self,data,client=None):
        return (client or self.client).post(self.url,data,content_type="application/json")
    def preview(self,data=None):
        response=self.post(data or self.data)
        self.assertEqual(response.status_code,200,response.content)
        return response.json()
    def save_payload(self,preview,key=None):
        return {**self.data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(key or uuid4())}
    def test_exact_decimal_default_no_stacking(self):
        self.client.force_login(self.staff)
        s=self.preview()["snapshot"]
        self.assertEqual(s["subtotal"],"9126.25")
        self.assertEqual(s["eligible_subtotal"],"2000.00")
        self.assertEqual(s["adjustment"],"-200.00")
        self.assertEqual(s["total"],"8926.25")
        self.assertEqual(s["lines"][0]["price_source"],"individual")
        self.assertIsNotNone(s["terms_revision_id"])
    def test_manual_modes_and_permissions(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.post({**self.data,"mode":"agreed_total","value":"5000","reason":"Test"}).status_code,403)
        self.client.force_login(self.owner)
        for mode,value,total in [("none","0","9126.25"),("percent","5","9026.25"),("fixed","99999","7126.25"),("agreed_total","8000","8000.00"),("agreed_total","10000","10000.00")]:
            s=self.preview({**self.data,"mode":mode,"value":value,"reason":"Test override"})["snapshot"]
            self.assertEqual(s["total"],total)
        self.assertEqual(self.post({**self.data,"mode":"fixed","value":"10","reason":""}).status_code,400)
        self.assertEqual(self.post({**self.data,"mode":"percent","value":"100.01","reason":"Test"}).status_code,400)
    def test_stale_price_snapshot_and_retry(self):
        self.client.force_login(self.owner)
        old=self.preview()
        revise_price(self.owner,self.org,self.q.pk,None,{"version":1,"unit_price":"1200","reason":"Change"})
        self.assertEqual(self.post(self.save_payload(old)).status_code,400)
        fresh=self.preview()
        payload=self.save_payload(fresh)
        response=self.post(payload)
        self.assertEqual(response.status_code,201,response.content)
        saved=response.json()
        revise_price(self.owner,self.org,self.q.pk,None,{"version":2,"unit_price":"1300","reason":"Change again"})
        self.assertEqual(self.post(payload).json()["id"],saved["id"])
        self.assertEqual(Calculation.objects.count(),1)
        self.assertEqual(self.client.get(self.url+saved["id"]+"/").json()["snapshot"],fresh["snapshot"])
        self.assertEqual(AuditEvent.objects.filter(action="calculation.saved",organization=self.org).count(),1)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Calculation.objects.filter(pk=saved["id"]).update(snapshot={})
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Calculation.objects.filter(pk=saved["id"]).delete()
    def test_invalid_inputs_and_isolation(self):
        self.client.force_login(self.owner)
        for qty in ["0","-1","1.0001","NaN",2]:
            self.assertEqual(self.post({**self.data,"lines":[{"product_id":str(self.p.pk),"quantity":qty}]}).status_code,400)
        self.assertEqual(self.post({**self.data,"lines":[{"product_id":str(self.q.pk),"quantity":"1.5"}]}).status_code,400)
        self.assertEqual(self.post({**self.data,"lines":[self.data["lines"][0]]*2}).status_code,400)
        self.assertEqual(self.post({**self.data,"customer_id":str(self.foreign_customer.pk)}).status_code,404)
        self.assertEqual(self.post({**self.data,"lines":[{"product_id":str(self.foreign_product.pk),"quantity":"1"}]}).status_code,404)
        self.assertEqual(self.post({**self.data,"action":"save","request_id":str(uuid4()),"fingerprint":"0"*64}).status_code,400)
        preview=self.preview()
        saved=self.post(self.save_payload(preview)).json()
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.url+saved["id"]+"/").status_code,404)
        foreign_url=f"/api/v1/organizations/{self.other.pk}/calculations/{saved['id']}/"
        self.assertEqual(self.client.get(foreign_url).status_code,404)
    def test_unpriced_disabled_and_csrf(self):
        self.client.force_login(self.owner)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(self.data,c).status_code,403)
        revise_price(self.owner,self.org,self.q.pk,None,{"version":1,"unit_price":None,"reason":"Withdraw"})
        self.assertEqual(self.post(self.data).status_code,400)
        set_module(self.owner,self.org,"pricing",False,"Disable")
        self.assertEqual(self.post(self.data).status_code,403)
