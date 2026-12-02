from uuid import uuid4
from django.contrib.auth import get_user_model
from django.db import DatabaseError,transaction
from django.test import TestCase,Client
from core.services import create_organization,create_plant,add_member,set_module
from crm.services import create_customer
from catalog.services import create_product,revise_price
from catalog.calculation import process
from inventory.services import create_storage,post_movement
from inventory.models import Movement
from orders.services import create_order,change_order
from .models import RecipeRevision

class ProductionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="production-owner")
        cls.worker=User.objects.create_user(username="production-worker")
        cls.reader=User.objects.create_user(username="production-reader")
        cls.foreign=User.objects.create_user(username="production-foreign")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.foreign,"Synthetic B")
        cls.a=create_plant(cls.owner,cls.org,"Plant A")
        cls.b=create_plant(cls.owner,cls.org,"Plant B")
        for module in ["crm","catalog","pricing","orders","inventory","production"]:
            set_module(cls.owner,cls.org,module,True,"Test enable")
        add_member(cls.owner,cls.org,cls.worker,permissions=["production.view","production.manage","production.plan","orders.view","inventory.view"],all_plants=False,plant_ids=[str(cls.a.pk)])
        add_member(cls.owner,cls.org,cls.reader,permissions=["production.view"],all_plants=False,plant_ids=[str(cls.a.pk)])
        cls.cement=create_product(cls.owner,cls.org,{"sku":"DEMO-CEMENT","name":"Synthetic cement","category":"material","unit":"kg"})
        cls.sand=create_product(cls.owner,cls.org,{"sku":"DEMO-SAND","name":"Synthetic sand","category":"material","unit":"t"})
        cls.c25=create_product(cls.owner,cls.org,{"sku":"DEMO-C25","name":"Synthetic concrete A","category":"concrete","unit":"m3"})
        cls.c20=create_product(cls.owner,cls.org,{"sku":"DEMO-C20","name":"Synthetic concrete B","category":"concrete","unit":"m3"})
        set_module(cls.foreign,cls.other,"catalog",True,"Test enable foreign catalog")
        cls.foreign_product=create_product(cls.foreign,cls.other,{"sku":"DEMO-OTHER","name":"Other synthetic material","category":"material","unit":"kg"})
        cls.customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer"})
        for p in (cls.c25,cls.c20):
            revise_price(cls.owner,cls.org,p.pk,None,{"version":0,"unit_price":"100","reason":"Test price"})
        cls.base=f"/api/v1/organizations/{cls.org.pk}/production/{cls.a.pk}/"
        cls.other_base=f"/api/v1/organizations/{cls.org.pk}/production/{cls.b.pk}/"
    def recipe(self,product=None,version=0,active=True,ingredients=None):
        p=product or self.c25
        if ingredients is None:
            ingredients=[{"product_id":str(self.cement.pk),"per_m3":"300"},{"product_id":str(self.sand.pk),"per_m3":"0.750"}] if active else []
        return self.client.post(self.base+"recipes/"+str(p.pk)+"/",{"version":version,"active":active,"ingredients":ingredients,"reason":"Synthetic planning norm"},content_type="application/json")
    def stock(self,product,quantity=None,plant=None,code=None):
        p=plant or self.a
        storage=create_storage(self.owner,self.org,p.pk,{"product_id":str(product.pk),"code":code or product.sku,"name":"Synthetic storage","kind":"warehouse","capacity":None})
        if quantity is not None:
            post_movement(self.owner,self.org,p.pk,storage.pk,{"kind":"count","sequence":0,"quantity":quantity,"request_id":str(uuid4()),"reason":"Synthetic count"})
        return storage
    def order(self,product,quantity,status="planned",plant=None,when="2027-01-05T08:00"):
        payload={"customer_id":str(self.customer.pk),"lines":[{"product_id":str(product.pk),"quantity":quantity}],"mode":"default"}
        p=process(self.owner,self.org,payload)
        c=process(self.owner,self.org,{**payload,"action":"save","fingerprint":p["fingerprint"],"request_id":str(uuid4())})
        o=create_order(self.owner,self.org,{"calculation_id":c["id"],"plant_id":str((plant or self.a).pk),"scheduled_local":when,"address":"Synthetic address"})
        if status!="draft":
            change_order(self.owner,self.org,o.pk,{"version":1,"status":status,"reason":"Synthetic plan"})
        return o
    def demand(self,base=None,day="2027-01-04",days=7):
        return self.client.get((base or self.base)+"demand/",{"from":day,"days":days})
    def test_exact_gross_demand_stock_and_no_writes(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.recipe().status_code,201)
        r=self.recipe(self.c20,ingredients=[{"product_id":str(self.cement.pk),"per_m3":"250"},{"product_id":str(self.sand.pk),"per_m3":"0.600"}])
        self.assertEqual(r.status_code,201,r.content)
        self.stock(self.cement,"2000",code="S1")
        self.stock(self.cement,"500",code="S2")
        self.stock(self.sand,"10")
        self.stock(self.cement,"9000",plant=self.b)
        self.order(self.c25,"10")
        self.order(self.c20,"2")
        self.order(self.c25,"100","draft")
        self.order(self.c25,"100","cancelled")
        self.order(self.c25,"100",plant=self.b)
        self.order(self.c25,"100",when="2027-01-11T00:00")
        before=Movement.objects.count()
        r=self.demand()
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertTrue(data["complete"])
        self.assertEqual(data["order_count"],2)
        m={x["sku"]:x for x in data["materials"]}
        self.assertEqual(m["DEMO-CEMENT"]["required"],"3500.000")
        self.assertEqual(m["DEMO-CEMENT"]["known_stock"],"2500.000")
        self.assertEqual(m["DEMO-CEMENT"]["shortage"],"1000.000")
        self.assertEqual(m["DEMO-SAND"]["required"],"8.700")
        self.assertEqual(m["DEMO-SAND"]["shortage"],"0.000")
        self.assertEqual(Movement.objects.count(),before)
    def test_missing_recipe_and_unknown_stock(self):
        self.client.force_login(self.worker)
        self.assertEqual(self.recipe().status_code,201)
        self.order(self.c25,"1.001")
        self.order(self.c20,"2")
        self.stock(self.cement,"100")
        self.stock(self.cement,code="UNKNOWN")
        r=self.demand()
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertFalse(data["complete"])
        self.assertEqual(data["missing_recipes"][0]["product_id"],str(self.c20.pk))
        materials={m["sku"]:m for m in data["materials"]}
        self.assertEqual(materials["DEMO-SAND"]["required"],"0.751")
        self.assertIsNone(materials["DEMO-SAND"]["shortage"])
        self.assertEqual(materials["DEMO-CEMENT"]["unknown_locations"],1)
        self.assertIsNone(materials["DEMO-CEMENT"]["shortage"])
    def test_revision_and_scope(self):
        self.client.force_login(self.worker)
        first=self.recipe()
        self.assertEqual(first.status_code,201,first.content)
        self.assertEqual(self.recipe().status_code,400)
        self.assertEqual(self.recipe(version=1,ingredients=[{"product_id":str(self.foreign_product.pk),"per_m3":"1"}]).status_code,400)
        self.assertEqual(self.recipe(version=1,active=False).status_code,201)
        self.order(self.c25,"1")
        self.assertEqual(len(self.demand().json()["missing_recipes"]),1)
        self.assertEqual(self.recipe(version=2).status_code,201)
        history=self.client.get(self.base+"recipes/"+str(self.c25.pk)+"/").json()
        self.assertEqual(history["current"]["version"],3)
        self.assertEqual(len(history["history"]),3)
        self.assertEqual(self.demand(self.other_base).status_code,403)
        self.assertEqual(self.demand(days=32).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.recipe(version=3).status_code,403)
        self.assertEqual(self.demand().status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.demand().status_code,404)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                RecipeRevision.objects.filter(pk=first.json()["id"]).update(active=False)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                RecipeRevision.objects.filter(pk=first.json()["id"]).delete()
    def test_validation_csrf_and_module_gate(self):
        self.client.force_login(self.owner)
        for qty in ["0","-1","1.0001",1]:
            self.assertEqual(self.recipe(ingredients=[{"product_id":str(self.cement.pk),"per_m3":qty}]).status_code,400)
        self.assertEqual(self.recipe(ingredients=[{"product_id":str(self.cement.pk),"per_m3":"1"}]*2).status_code,400)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(self.base+"recipes/"+str(self.c25.pk)+"/",{},content_type="application/json").status_code,403)
        set_module(self.owner,self.org,"production",False,"Disable")
        self.assertEqual(self.demand().status_code,403)

    def job_payload(self,order,recipe,product=None,**changes):
        return {"order_id":str(order.pk),"order_version":2,"recipe_id":recipe["id"],
            "product_id":str((product or self.c25).pk),"reason":"Synthetic allocation",
            "request_id":str(uuid4()),**changes}

    def reserve_job(self,payload,base=None):
        return self.client.post((base or self.base)+"jobs/",payload,content_type="application/json")

    def availability(self):
        r=self.client.get(self.base+"availability/")
        self.assertEqual(r.status_code,200,r.content)
        return {x["sku"]:x for x in r.json()["materials"]}

    def test_job_reservation_exact_retry_and_release(self):
        from .models import ProductionJob,MaterialReservation
        self.client.force_login(self.worker)
        recipe=self.recipe().json()
        self.stock(self.cement,"3500")
        self.stock(self.sand,"10")
        a=self.order(self.c25,"10")
        b=self.order(self.c25,"2")
        before=Movement.objects.count()
        payload=self.job_payload(a,recipe)
        options=self.client.get(self.base+"jobs/options/"+str(a.pk)+"/").json()
        self.assertTrue(options["eligible"])
        self.assertEqual(options["order_version"],2)
        r=self.reserve_job(payload)
        self.assertEqual(r.status_code,201,r.content)
        job=r.json()
        self.assertEqual(job["recipe_version"],1)
        self.assertEqual(self.reserve_job(payload).json()["id"],job["id"])
        self.assertEqual(self.reserve_job({**payload,"reason":"Different"}).status_code,400)
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe)).status_code,400)
        available=self.availability()
        self.assertEqual(available["DEMO-CEMENT"]["known_stock"],"3500.000")
        self.assertEqual(available["DEMO-CEMENT"]["reserved"],"3000.000")
        self.assertEqual(available["DEMO-CEMENT"]["available"],"500.000")
        self.assertEqual(self.reserve_job(self.job_payload(b,recipe)).status_code,400)
        self.assertEqual(ProductionJob.objects.count(),1)
        self.assertEqual(MaterialReservation.objects.count(),2)
        self.assertEqual(Movement.objects.count(),before)
        self.assertEqual(self.recipe(version=1,ingredients=[{"product_id":str(self.cement.pk),"per_m3":"200"}]).status_code,201)
        saved=self.client.get(self.base+"jobs/").json()["jobs"][0]
        self.assertEqual(saved["recipe_version"],1)
        self.assertEqual({m["name"]:m["quantity"] for m in saved["materials"]}[self.cement.name],"3000.000")
        self.assertEqual(self.reserve_job(self.job_payload(b,recipe)).status_code,400)
        r=self.client.post(self.base+"jobs/"+job["id"]+"/cancel/",{"version":1,"reason":"Release"},content_type="application/json")
        self.assertEqual(r.status_code,200,r.content)
        self.assertTrue(r.json()["cancelled"])
        self.assertEqual(self.availability()["DEMO-CEMENT"]["available"],"3500.000")
        self.assertEqual(Movement.objects.count(),before)
        self.assertEqual(self.client.get(self.base+"jobs/?active=1").json()["jobs"],[])
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                MaterialReservation.objects.filter(job_id=job["id"]).update(quantity=1)

    def test_stock_count_can_reveal_uncovered_reservations(self):
        self.client.force_login(self.worker)
        recipe=self.recipe().json()
        storage=self.stock(self.cement,"4000")
        self.stock(self.sand,"10")
        o=self.order(self.c25,"10")
        r=self.reserve_job(self.job_payload(o,recipe))
        self.assertEqual(r.status_code,201,r.content)
        post_movement(self.owner,self.org,self.a.pk,storage.pk,{"kind":"count","sequence":1,"quantity":"2500","request_id":str(uuid4()),"reason":"Synthetic recount"})
        row=self.availability()["DEMO-CEMENT"]
        self.assertEqual(row["known_stock"],"2500.000")
        self.assertEqual(row["reserved"],"3000.000")
        self.assertEqual(row["available"],"0.000")
        self.assertEqual(row["deficit"],"500.000")

    def test_job_scope_stale_and_unknown_stock(self):
        self.client.force_login(self.worker)
        recipe=self.recipe().json()
        self.stock(self.cement,"4000")
        self.stock(self.sand)
        a=self.order(self.c25,"10")
        other=self.order(self.c25,"1",plant=self.b)
        draft=self.order(self.c25,"1",status="draft")
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe)).status_code,400)
        self.assertIsNone(self.availability()["DEMO-SAND"]["available"])
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe,order_version=1)).status_code,400)
        self.assertEqual(self.reserve_job(self.job_payload(other,recipe)).status_code,404)
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe),self.other_base).status_code,403)
        self.assertEqual(self.reserve_job(self.job_payload(draft,recipe,order_version=1)).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.base+"availability/").status_code,403)
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe)).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.reserve_job(self.job_payload(a,recipe)).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.worker)
        self.assertEqual(c.post(self.base+"jobs/",self.job_payload(a,recipe),content_type="application/json").status_code,403)

    def test_order_change_requires_job_release(self):
        self.client.force_login(self.owner)
        recipe=self.recipe().json()
        self.stock(self.cement,"4000")
        self.stock(self.sand,"10")
        o=self.order(self.c25,"10")
        r=self.reserve_job(self.job_payload(o,recipe))
        self.assertEqual(r.status_code,201,r.content)
        job=r.json()
        url=f"/api/v1/organizations/{self.org.pk}/orders/{o.pk}/"
        payload={"version":2,"scheduled_local":"2027-01-06T09:00","reason":"Move"}
        self.assertEqual(self.client.post(url,payload,content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(self.base+"jobs/"+job["id"]+"/cancel/",{"version":2,"reason":"Stale"},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(self.base+"jobs/"+job["id"]+"/cancel/",{"version":1,"reason":"Release"},content_type="application/json").status_code,200)
        self.assertEqual(self.client.post(url,payload,content_type="application/json").status_code,200)
