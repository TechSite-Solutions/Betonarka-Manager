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
        self.order(self.c20,"2",when="2027-01-05T08:01")
        self.order(self.c25,"100","draft",when="2027-01-05T08:02")
        self.order(self.c25,"100","cancelled",when="2027-01-05T08:03")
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
        self.order(self.c20,"2",when="2027-01-05T08:01")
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
        b=self.order(self.c25,"2",when="2027-01-05T08:01")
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
        draft=self.order(self.c25,"1",status="draft",when="2027-01-05T08:01")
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

    def prepare_batch(self):
        self.client.force_login(self.owner)
        recipe=self.recipe().json()
        cement=self.stock(self.cement,"4000")
        sand=self.stock(self.sand,"10")
        order=self.order(self.c25,"10")
        result=self.reserve_job(self.job_payload(order,recipe))
        self.assertEqual(result.status_code,201,result.content)
        job=result.json()
        url=self.base+"jobs/"+job["id"]+"/"
        payload={"reference":"DEMO-BATCH-1","quantity_m3":"4","reason":"Measured synthetic production",
            "version":1,"request_id":str(uuid4()),"inputs":[
            {"storage_id":str(cement.pk),"quantity":"1250","sequence":1},
            {"storage_id":str(sand.pk),"quantity":"2.900","sequence":1}]}
        return job,url,payload,cement,sand

    def record_batch(self,url,payload):
        return self.client.post(url+"batches/",payload,content_type="application/json")

    def test_partial_and_complete_batch_with_stock_and_variance(self):
        from .models import ProductionBatch,BatchInput,ProductionJob
        job,url,payload,cement,sand=self.prepare_batch()
        self.assertEqual(self.client.get(url+"batch-options/").json()["remaining_m3"],"10.000")
        before=Movement.objects.count()
        response=self.record_batch(url,payload)
        self.assertEqual(response.status_code,201,response.content)
        b=response.json()
        self.assertEqual(b["quantity_m3"],"4.000")
        variance={v["product_id"]:v for v in b["variances"]}
        self.assertEqual(variance[str(self.cement.pk)]["difference"],"50.000000")
        self.assertEqual(variance[str(self.sand.pk)]["difference"],"-0.100000")
        self.assertEqual(self.record_batch(url,payload).json()["id"],b["id"])
        self.assertEqual(Movement.objects.count(),before+2)
        row=self.availability()["DEMO-CEMENT"]
        self.assertEqual(row["known_stock"],"2750.000")
        self.assertEqual(row["reserved"],"1800.000")
        self.assertEqual(row["available"],"950.000")
        self.assertEqual(self.client.get(url+"batch-options/").json()["remaining_m3"],"6.000")
        self.assertEqual(self.client.post(url+"cancel/",{"version":2,"reason":"Cancel"},content_type="application/json").status_code,400)
        self.assertEqual(self.record_batch(url,{**payload,"request_id":str(uuid4()),"version":2}).status_code,400)
        movement=BatchInput.objects.filter(batch_id=b["id"],movement__storage=cement).get().movement
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            post_movement(self.owner,self.org,self.a.pk,cement.pk,{"kind":"reversal","sequence":2,
                "reverses":str(movement.pk),"request_id":str(uuid4()),"reason":"Standalone reversal"})
        payload2={**payload,"reference":"DEMO-BATCH-2","quantity_m3":"6","version":2,"request_id":str(uuid4()),
            "inputs":[{"storage_id":str(cement.pk),"quantity":"1750","sequence":2},
                      {"storage_id":str(sand.pk),"quantity":"4.6","sequence":2}]}
        r=self.record_batch(url,payload2)
        self.assertEqual(r.status_code,201,r.content)
        row=self.availability()["DEMO-CEMENT"]
        self.assertEqual(row["known_stock"],"1000.000")
        self.assertEqual(row["reserved"],"0.000")
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,10)
        self.assertEqual(len(self.client.get(url+"batches/").json()["batches"]),2)
        self.assertEqual(self.client.get(self.base+"jobs/?active=1").json()["jobs"],[])
        self.assertEqual(ProductionBatch.objects.count(),2)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                ProductionBatch.objects.filter(pk=b["id"]).update(quantity_m3=2)

    def test_batch_atomic_validation_and_permissions(self):
        from .models import ProductionBatch,ProductionJob
        job,url,payload,cement,sand=self.prepare_batch()
        before=Movement.objects.count()
        invalid={**payload,"inputs":[payload["inputs"][0],{**payload["inputs"][1],"quantity":"11"}]}
        self.assertEqual(self.record_batch(url,invalid).status_code,400)
        self.assertEqual(self.record_batch(url,{**payload,"inputs":payload["inputs"][:1]}).status_code,400)
        self.assertEqual(self.record_batch(url,{**payload,"quantity_m3":"10.001"}).status_code,400)
        self.assertEqual(self.record_batch(url,{**payload,"version":2}).status_code,400)
        foreign=self.stock(self.cement,"5000",plant=self.b)
        self.assertEqual(self.record_batch(url,{**payload,"inputs":[{**payload["inputs"][0],"storage_id":str(foreign.pk)},payload["inputs"][1]]}).status_code,400)
        self.assertEqual(ProductionBatch.objects.count(),0)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,0)
        self.assertEqual(Movement.objects.count(),before+1)
        self.client.force_login(self.worker)
        self.assertEqual(self.record_batch(url,payload).status_code,403)
        self.assertEqual(self.client.get(url.replace(self.base,self.other_base)+"batches/").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.record_batch(url,payload).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url+"batches/",payload,content_type="application/json").status_code,403)

    def test_inventory_overview_shows_production_commitments_without_production_access(self):
        self.client.force_login(self.owner)
        recipe=self.recipe().json()
        self.stock(self.cement,"4000")
        self.stock(self.sand,"10")
        order=self.order(self.c25,"10")
        r=self.reserve_job(self.job_payload(order,recipe))
        self.assertEqual(r.status_code,201,r.content)
        worker=get_user_model().objects.create_user(username="synthetic-stock-only")
        add_member(self.owner,self.org,worker,permissions=["inventory.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(worker)
        url=f"/api/v1/organizations/{self.org.pk}/inventory/{self.a.pk}/overview/"
        response=self.client.get(url)
        self.assertEqual(response.status_code,200,response.content)
        rows={m["sku"]:m for m in response.json()["materials"]}
        self.assertEqual(rows["DEMO-CEMENT"]["known_stock"],"4000.000")
        self.assertEqual(rows["DEMO-CEMENT"]["reserved"],"3000.000")
        self.assertEqual(rows["DEMO-CEMENT"]["available"],"1000.000")
        self.assertNotIn("jobs",response.json())
        self.assertEqual(self.client.get(self.base+"jobs/").status_code,403)
        set_module(self.owner,self.org,"production",False,"Disable production")
        self.assertEqual({m["sku"]:m for m in self.client.get(url).json()["materials"]}["DEMO-CEMENT"]["reserved"],"3000.000")

    def cost_fixture(self):
        from inventory.purchases import save_supplier,receive
        self.client.force_login(self.owner)
        recipe=self.recipe().json()
        cement=self.stock(self.cement,"100")
        sand=self.stock(self.sand,"10")
        supplier=save_supplier(self.owner,self.org,self.a.pk,{"name":"Synthetic price supplier"})
        def purchase(storage,doc,price,seq):
            return receive(self.owner,self.org,storage.plant_id,{"supplier_id":str(supplier.pk),
                "storage_id":str(storage.pk),"sequence":seq,"document":doc,"line_reference":"1",
                "quantity":"1","unit_price":price,"request_id":str(uuid4())})
        purchase(cement,"DEMO-OLD","2.0000",1)
        latest=purchase(cement,"DEMO-NEW","2.5000",2)
        purchase(sand,"DEMO-SAND","400",1)
        payload={"recipe_id":recipe["id"],"volume_m3":"10","per_m3":{
            "electricity":"10","labor":"20","fuel":"5","maintenance":"5","transport":"30","waste":"3","overhead":"7","other":"0"},
            "fixed_cost":"200","sale_per_m3":"1500"}
        return self.base+"costs/"+str(self.c25.pk)+"/",payload,latest

    def cost_post(self,url,payload):
        return self.client.post(url,payload,content_type="application/json")

    def test_cost_estimate_exact_and_latest_price_no_writes(self):
        from inventory.models import PurchaseReceipt
        from inventory.purchases import save_supplier,receive
        from core.models import AuditEvent
        url,payload,latest=self.cost_fixture()
        foreign_storage=self.stock(self.cement,"100",plant=self.b)
        foreign_supplier=save_supplier(self.owner,self.org,self.b.pk,{"name":"Synthetic other plant"})
        receive(self.owner,self.org,self.b.pk,{"supplier_id":str(foreign_supplier.pk),
            "storage_id":str(foreign_storage.pk),"sequence":1,"document":"OTHER-PLANT","line_reference":"1",
            "quantity":"1","unit_price":"99","request_id":str(uuid4())})
        before=(Movement.objects.count(),PurchaseReceipt.objects.count(),AuditEvent.objects.count())
        r=self.cost_post(url,payload)
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertTrue(data["complete"])
        self.assertEqual(data["material_cost"],"10500.00")
        self.assertEqual(data["additional_cost"],"1000.00")
        self.assertEqual(data["estimated_cost"],"11500.00")
        self.assertEqual(data["estimated_cost_per_m3"],"1150.00")
        self.assertEqual(data["scenario_revenue"],"15000.00")
        self.assertEqual(data["scenario_difference"],"3500.00")
        self.assertEqual(data["scenario_margin_percent"],"23.33")
        lines={m["product_id"]:m for m in data["materials"]}
        self.assertEqual(lines[str(self.cement.pk)]["receipt_id"],str(latest.pk))
        self.assertEqual(lines[str(self.cement.pk)]["unit_price"],"2.5000")
        self.assertEqual(lines[str(self.sand.pk)]["quantity"],"7.500000")
        self.assertEqual((Movement.objects.count(),PurchaseReceipt.objects.count(),AuditEvent.objects.count()),before)
        zero=self.cost_post(url,{**payload,"sale_per_m3":"0"}).json()
        self.assertIsNone(zero["scenario_margin_percent"])
        self.assertEqual(zero["scenario_difference"],"-11500.00")
        no_sale=self.cost_post(url,{**payload,"sale_per_m3":None}).json()
        self.assertIsNone(no_sale["scenario_revenue"])
        self.assertIsNone(no_sale["scenario_difference"])

    def test_cost_missing_prices_and_stale_recipe(self):
        self.client.force_login(self.owner)
        recipe=self.recipe().json()
        from .costs import CATEGORIES
        payload={"recipe_id":recipe["id"],"volume_m3":"1","per_m3":{k:"0" for k in CATEGORIES},
            "fixed_cost":"0","sale_per_m3":"1000"}
        url=self.base+"costs/"+str(self.c25.pk)+"/"
        r=self.cost_post(url,payload)
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertFalse(data["complete"])
        self.assertEqual(len(data["missing_prices"]),2)
        self.assertIsNone(data["material_cost"])
        self.assertIsNone(data["estimated_cost"])
        self.assertIsNone(data["scenario_difference"])
        self.assertEqual(self.recipe(version=1).status_code,201)
        self.assertEqual(self.cost_post(url,payload).status_code,400)

    def test_cost_explicit_expenses_scope_and_permissions(self):
        url,payload,_=self.cost_fixture()
        for change in [{"volume_m3":"0"},{"volume_m3":"1000001"},{"fixed_cost":"-1"},
                       {"per_m3":{}},{"sale_per_m3":"-100"},{"fixed_cost":0}]:
            self.assertEqual(self.cost_post(url,{**payload,**change}).status_code,400)
        self.client.force_login(self.worker)
        self.assertEqual(self.cost_post(url,payload).status_code,403)
        reader=get_user_model().objects.create_user(username="synthetic-cost-reader")
        add_member(self.owner,self.org,reader,permissions=["production.view","production.cost.view","inventory.view","inventory.purchase.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.cost_post(url,payload).status_code,200)
        self.assertEqual(self.cost_post(url.replace(self.base,self.other_base),payload).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.cost_post(url,payload).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url,payload,content_type="application/json").status_code,403)

    def initialize_material_value(self,product,value,quantity):
        from inventory.valuation import latest,checkpoint
        previous=latest(self.a,product.pk)
        return checkpoint(self.owner,self.org,self.a.pk,product.pk,{"sequence":previous.sequence if previous else 0,
            "quantity":quantity,"value":value,"reason":"Verified synthetic opening valuation"})

    def test_historical_material_cost_report_and_price_change(self):
        from inventory.models import ValuationEvent
        from inventory.purchases import save_supplier,receive
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        report_url=self.base+"orders/"+job["order_id"]+"/actual-costs/"
        before=self.client.get(report_url).json()
        self.assertIsNone(before["actual_cost"])
        self.assertFalse(before["production_complete"])
        self.assertFalse(before["valuation_complete"])
        response=self.record_batch(url,payload)
        self.assertEqual(response.status_code,201,response.content)
        count=ValuationEvent.objects.count()
        r=self.client.get(report_url)
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertEqual(data["planned_m3"],"10.000")
        self.assertEqual(data["produced_m3"],"4.000")
        self.assertTrue(data["valuation_complete"])
        self.assertFalse(data["production_complete"])
        self.assertEqual(data["actual_cost"],"3660.00")
        self.assertEqual(data["cost_per_m3"],"915.00")
        batch=data["batches"][0]
        self.assertEqual(batch["norm_at_actual_price"],"3600.00")
        self.assertEqual(batch["consumption_variance"],"60.00")
        self.assertEqual(batch["materials"][0]["actual_cost"],"2500.00")
        self.assertEqual(batch["materials"][0]["consumption_variance"],"100.00")
        self.assertEqual(batch["materials"][1]["consumption_variance"],"-40.00")
        self.assertEqual(ValuationEvent.objects.count(),count)
        supplier=save_supplier(self.owner,self.org,self.a.pk,{"name":"Synthetic later supplier"})
        receive(self.owner,self.org,self.a.pk,{"supplier_id":str(supplier.pk),"storage_id":str(cement.pk),
            "sequence":2,"document":"LATER-PRICE","line_reference":"1","quantity":"1000",
            "unit_price":"4","request_id":str(uuid4())})
        self.assertEqual(self.client.get(report_url).json()["actual_cost"],"3660.00")
        second={**payload,"reference":"DEMO-BATCH-2","quantity_m3":"6","version":2,"request_id":str(uuid4()),
            "inputs":[{"storage_id":str(cement.pk),"quantity":"1750","sequence":3},
                      {"storage_id":str(sand.pk),"quantity":"4.6","sequence":2}]}
        r=self.record_batch(url,second)
        self.assertEqual(r.status_code,201,r.content)
        final=self.client.get(report_url).json()
        self.assertTrue(final["production_complete"])
        self.assertTrue(final["valuation_complete"])
        self.assertEqual(final["actual_cost"],"9933.33")
        self.assertEqual(final["cost_per_m3"],"993.33")
        self.assertEqual(len(final["batches"]),2)
        self.assertEqual(final["products"][0]["actual_cost"],"9933.33")

    def test_actual_cost_unknown_stays_unknown_and_permission(self):
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        r=self.record_batch(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        report_url=self.base+"orders/"+job["order_id"]+"/actual-costs/"
        before=self.client.get(report_url).json()
        self.assertFalse(before["valuation_complete"])
        self.assertEqual(before["known_cost"],"2500.00")
        self.assertEqual(before["unknown_issues"],1)
        self.assertIsNone(before["actual_cost"])
        self.assertIsNone(before["batches"][0]["consumption_variance"])
        self.initialize_material_value(self.sand,"2840","7.1")
        self.assertIsNone(self.client.get(report_url).json()["actual_cost"])
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(report_url).status_code,403)
        ordinary=self.client.get(url+"batches/").json()["batches"][0]
        self.assertNotIn("actual_cost",ordinary)
        reader=get_user_model().objects.create_user(username="synthetic-actual-cost-reader")
        add_member(self.owner,self.org,reader,permissions=["production.view","orders.view","inventory.view",
            "production.actual_cost.view","inventory.valuation.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.client.get(report_url).status_code,200)
        self.assertEqual(self.client.get(report_url.replace(self.base,self.other_base)).status_code,403)
        other=self.order(self.c25,"1",plant=self.b)
        self.assertEqual(self.client.get(self.base+"orders/"+str(other.pk)+"/actual-costs/").status_code,404)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(report_url).status_code,404)

    def test_batch_void_restores_stock_value_and_reservations(self):
        from .models import BatchVoid,ProductionJob,ProductionBatch
        from inventory.valuation import latest
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        r=self.record_batch(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        batch=r.json()
        self.assertIsNone(batch["void"])
        path=url+"batches/"+batch["id"]+"/void/"
        data={"version":2,"reason":"Duplicate entry; no physical production","confirm_not_produced":True}
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        self.assertIsNotNone(response.json()["void"])
        self.assertEqual(self.client.post(path,data,content_type="application/json").json()["void"]["id"],response.json()["void"]["id"])
        self.assertEqual(BatchVoid.objects.count(),1)
        self.assertEqual(ProductionBatch.objects.count(),1)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,0)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).version,3)
        row=self.availability()["DEMO-CEMENT"]
        self.assertEqual(row["known_stock"],"4000.000")
        self.assertEqual(row["reserved"],"3000.000")
        self.assertEqual(row["available"],"1000.000")
        self.assertEqual(str(latest(self.a,self.cement.pk).value),"8000.00")
        self.assertEqual(str(latest(self.a,self.sand.pk).value),"4000.00")
        self.assertEqual(Movement.objects.filter(kind="reversal").count(),2)
        report=self.client.get(self.base+"orders/"+job["order_id"]+"/actual-costs/").json()
        self.assertEqual(report["produced_m3"],"0.000")
        self.assertIsNone(report["actual_cost"])
        self.assertEqual(report["batches"],[])
        self.assertEqual(self.client.get(url+"batches/").json()["batches"][0]["void"]["reason"],data["reason"])
        self.assertEqual(self.record_batch(url,payload).json()["void"]["id"],response.json()["void"]["id"])
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                BatchVoid.objects.all().update(reason="Rewrite")
        replacement={**payload,"reference":"REPLACEMENT","version":3,"request_id":str(uuid4()),
            "inputs":[{**i,"sequence":3} for i in payload["inputs"]]}
        r=self.record_batch(url,replacement)
        self.assertEqual(r.status_code,201,r.content)

    def test_batch_void_rejects_later_pool_movement_and_unauthorized_requests(self):
        from .models import BatchVoid,ProductionJob
        job,url,payload,cement,sand=self.prepare_batch()
        r=self.record_batch(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        path=url+"batches/"+r.json()["id"]+"/void/"
        data={"version":2,"reason":"Synthetic correction","confirm_not_produced":True}
        for change in [{"version":1},{"confirm_not_produced":False},{"reason":""}]:
            self.assertEqual(self.client.post(path,{**data,**change},content_type="application/json").status_code,400)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        self.client.force_login(self.owner)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(path,data,content_type="application/json").status_code,403)
        self.stock(self.cement,"10",code="ADDITIONAL-SILO")
        count=Movement.objects.count()
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,400)
        self.assertEqual(BatchVoid.objects.count(),0)
        self.assertEqual(Movement.objects.count(),count)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,4)
        self.assertEqual(self.client.post(path.replace(self.base,self.other_base),data,content_type="application/json").status_code,404)

    def test_batch_void_does_not_invent_unknown_value(self):
        from inventory.valuation import latest
        job,url,payload,cement,sand=self.prepare_batch()
        r=self.record_batch(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        path=url+"batches/"+r.json()["id"]+"/void/"
        r=self.client.post(path,{"version":2,"reason":"Synthetic incorrect entry","confirm_not_produced":True},content_type="application/json")
        self.assertEqual(r.status_code,200,r.content)
        self.assertIsNone(latest(self.a,self.cement.pk).value)
        self.assertIsNone(latest(self.a,self.sand.pk).value)
        self.assertEqual(self.availability()["DEMO-CEMENT"]["known_stock"],"4000.000")

    def test_batch_void_rejects_new_uninitialized_location_after_valued_issue(self):
        from .models import BatchVoid
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        r=self.record_batch(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        self.stock(self.cement,code="UNINITIALIZED")
        before=Movement.objects.count()
        path=url+"batches/"+r.json()["id"]+"/void/"
        r=self.client.post(path,{"version":2,"reason":"Synthetic correction","confirm_not_produced":True},content_type="application/json")
        self.assertEqual(r.status_code,400,r.content)
        self.assertEqual(BatchVoid.objects.count(),0)
        self.assertEqual(Movement.objects.count(),before)

    def test_batch_reference_normalization_rejects_expansion(self):
        from .models import ProductionBatch
        job,url,payload,cement,sand=self.prepare_batch()
        before=Movement.objects.count()
        r=self.record_batch(url,{**payload,"reference":"ß"*80})
        self.assertEqual(r.status_code,400,r.content)
        self.assertEqual(ProductionBatch.objects.count(),0)
        self.assertEqual(Movement.objects.count(),before)

    def test_partial_job_closure_releases_reservation_without_stock_or_cost_change(self):
        from .models import JobClosure,ProductionJob
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        batch=self.record_batch(url,payload)
        self.assertEqual(batch.status_code,201,batch.content)
        report_url=self.base+"orders/"+job["order_id"]+"/actual-costs/"
        report=self.client.get(report_url).json()
        counts=(Movement.objects.count(),ValuationEvent.objects.count())
        self.assertEqual(self.availability()["DEMO-CEMENT"]["reserved"],"1800.000")
        data={"version":2,"reason":"Synthetic partial closure","request_id":str(uuid4()),"confirm_partial":True}
        response=self.client.post(url+"close/",data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual((row["quantity_m3"],row["produced_m3"],row["remaining_m3"],row["unmet_m3"]),("10.000","4.000","0.000","6.000"))
        self.assertFalse(row["cancelled"])
        self.assertFalse(row["closure_eligible"])
        self.assertEqual(row["version"],3)
        self.assertEqual(self.availability()["DEMO-CEMENT"]["reserved"],"0.000")
        self.assertEqual(self.availability()["DEMO-CEMENT"]["known_stock"],"2750.000")
        self.assertEqual(self.availability()["DEMO-CEMENT"]["available"],"2750.000")
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count()),counts)
        self.assertEqual(self.client.get(report_url).json(),report)
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").json()["closure"]["id"],row["closure"]["id"])
        self.assertEqual(JobClosure.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="production.job_partially_closed").count(),1)
        self.assertEqual(self.client.post(url+"close/",{**data,"request_id":str(uuid4())},content_type="application/json").status_code,400)
        self.assertFalse(self.client.get(url+"batch-options/").json()["eligible"])
        self.assertEqual(self.client.get(self.base+"jobs/?active=1").json()["jobs"],[])
        self.assertEqual(self.record_batch(url,{**payload,"version":3,"reference":"AFTER-CLOSE","request_id":str(uuid4())}).status_code,400)
        self.assertEqual(self.client.post(url+"batches/"+batch.json()["id"]+"/void/",{"version":3,"reason":"Synthetic","confirm_not_produced":True},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(url+"cancel/",{"version":3,"reason":"Synthetic"},content_type="application/json").status_code,400)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,4)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                JobClosure.objects.all().update(reason="Rewrite")

    def test_partial_closure_requires_explicit_permission_version_and_confirmation(self):
        from .models import JobClosure
        job,url,payload,cement,sand=self.prepare_batch()
        data={"version":1,"reason":"Synthetic closure","request_id":str(uuid4()),"confirm_partial":True}
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,400)
        self.assertEqual(self.record_batch(url,payload).status_code,201)
        data["version"]=2
        for changes in ({"version":1},{"confirm_partial":False},{"reason":""}):
            self.assertEqual(self.client.post(url+"close/",{**data,**changes},content_type="application/json").status_code,400)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url.replace(self.base,self.other_base)+"close/",data,content_type="application/json").status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url+"close/",data,content_type="application/json").status_code,403)
        self.assertEqual(JobClosure.objects.count(),0)
        from orders.models import Order
        from django.utils import timezone
        Order.objects.filter(pk=job["order_id"]).update(confirmed_at=timezone.now(),confirmed_by=self.owner)
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,400)
        Order.objects.filter(pk=job["order_id"]).update(confirmed_at=None,confirmed_by=None)
        closer=get_user_model().objects.create_user(username="synthetic-closer")
        add_member(self.owner,self.org,closer,permissions=["production.view","production.close","orders.view","inventory.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(closer)
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,200)
        self.assertEqual(JobClosure.objects.count(),1)
        from transport.execution import confirm_order
        from django.core.exceptions import ValidationError
        set_module(self.owner,self.org,"transport",True,"Synthetic enable")
        order=Order.objects.get(pk=job["order_id"])
        with self.assertRaisesMessage(ValidationError,"částečně uzavřenou výrobu"):
            confirm_order(self.owner,self.org,order.pk,{"version":order.version,"confirmed":True,"reason":"Synthetic"})

    def test_partial_closure_blocks_duplicate_reservation_and_preserves_warehouse_overview(self):
        from .models import JobClosure, ProductionJob
        from orders.models import Order
        job,url,payload,cement,sand=self.prepare_batch()
        self.assertEqual(self.record_batch(url,payload).status_code,201)
        order=Order.objects.get(pk=job["order_id"])
        recipe=RecipeRevision.objects.get(plant=self.a,product=self.c25,version=1)
        overview=f"/api/v1/organizations/{self.org.pk}/inventory/{self.a.pk}/overview/"
        def cement_overview():
            response=self.client.get(overview)
            self.assertEqual(response.status_code,200,response.content)
            return next(m for m in response.json()["materials"] if m["sku"]=="DEMO-CEMENT")
        before=cement_overview()
        self.assertEqual(before["reserved"],"1800.000")
        data={"version":2,"reason":"Synthetic closure","request_id":str(uuid4()),"confirm_partial":True}
        response=self.client.post(url+"close/",data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        after=cement_overview()
        self.assertEqual(after["known_stock"],before["known_stock"])
        self.assertEqual(after["reserved"],"0.000")
        self.assertEqual(after["available"],"2750.000")
        self.assertEqual(self.reserve_job(self.job_payload(order,{"id":str(recipe.pk)})).status_code,400)
        self.assertEqual(ProductionJob.objects.count(),1)
        self.assertEqual(JobClosure.objects.count(),1)
        options=self.client.get(self.base+"jobs/options/"+str(order.pk)+"/").json()
        self.assertEqual(options["lines"][0]["job_id"],job["id"])
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                JobClosure.objects.all().delete()

    def test_partial_closure_denies_completed_job_and_disabled_module(self):
        from .models import JobClosure
        job,url,payload,cement,sand=self.prepare_batch()
        self.assertEqual(self.record_batch(url,payload).status_code,201)
        data={"version":2,"reason":"Synthetic closure","request_id":str(uuid4()),"confirm_partial":True}
        set_module(self.owner,self.org,"production",False,"Synthetic disable")
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,403)
        set_module(self.owner,self.org,"production",True,"Synthetic enable")
        second={**payload,"reference":"DEMO-COMPLETE","quantity_m3":"6","version":2,"request_id":str(uuid4()),
            "inputs":[{"storage_id":str(cement.pk),"quantity":"1750","sequence":2},
                      {"storage_id":str(sand.pk),"quantity":"4.6","sequence":2}]}
        response=self.record_batch(url,second)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(self.client.post(url+"close/",{**data,"version":3},content_type="application/json").status_code,400)
        self.assertEqual(JobClosure.objects.count(),0)
        self.assertEqual(self.availability()["DEMO-CEMENT"]["reserved"],"0.000")

    def test_partial_closure_denies_cancelled_job(self):
        from .models import JobClosure
        job,url,payload,cement,sand=self.prepare_batch()
        response=self.client.post(url+"cancel/",{"version":1,"reason":"Synthetic cancel"},content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        before=Movement.objects.count()
        data={"version":2,"reason":"Synthetic closure","request_id":str(uuid4()),"confirm_partial":True}
        self.assertEqual(self.client.post(url+"close/",data,content_type="application/json").status_code,400)
        self.assertEqual(JobClosure.objects.count(),0)
        self.assertEqual(Movement.objects.count(),before)

    def test_batch_waste_observation_preserves_stock_production_and_cost(self):
        from .models import BatchWasteObservation,ProductionJob
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        from orders.models import Order
        from django.core.exceptions import ValidationError
        from transport.execution import confirm_order
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        batch=self.record_batch(url,payload)
        self.assertEqual(batch.status_code,201,batch.content)
        bid=batch.json()["id"]
        path=url+"batches/"+bid+"/waste/"
        report_url=self.base+"orders/"+job["order_id"]+"/actual-costs/"
        report=self.client.get(report_url).json()
        counts=(Movement.objects.count(),ValuationEvent.objects.count())
        available=self.availability()
        data={"version":2,"request_id":str(uuid4()),"quantity_m3":"0.300","reference":"DEMO-WASTE-1","reason":"Measured synthetic waste","confirm_measured":True}
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual(row["quantity_m3"],"4.000")
        self.assertEqual(row["waste_observation"]["quantity_m3"],"0.300")
        self.assertEqual(self.client.post(path,data,content_type="application/json").json()["waste_observation"]["id"],row["waste_observation"]["id"])
        self.assertEqual(self.client.post(path,{**data,"quantity_m3":"0.400"},content_type="application/json").status_code,400)
        self.assertEqual(BatchWasteObservation.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="production.batch_waste_observed").count(),1)
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count()),counts)
        self.assertEqual(self.availability(),available)
        self.assertEqual(self.client.get(report_url).json(),report)
        self.assertEqual(ProductionJob.objects.get(pk=job["id"]).produced_m3,4)
        self.assertEqual(self.client.post(url+"batches/"+bid+"/void/",{"version":3,"reason":"Synthetic","confirm_not_produced":True},content_type="application/json").status_code,400)
        set_module(self.owner,self.org,"transport",True,"Synthetic enable")
        order=Order.objects.get(pk=job["order_id"])
        with self.assertRaisesMessage(ValidationError,"evidovaný odpad"):
            confirm_order(self.owner,self.org,order.pk,{"version":order.version,"confirmed":True,"reason":"Synthetic"})
        for mutate in (lambda: BatchWasteObservation.objects.all().update(reason="Rewrite"),lambda: BatchWasteObservation.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_batch_waste_observation_validation_and_scope(self):
        from .models import BatchWasteObservation
        from orders.models import Order
        from django.utils import timezone
        job,url,payload,cement,sand=self.prepare_batch()
        batch=self.record_batch(url,payload)
        self.assertEqual(batch.status_code,201,batch.content)
        path=url+"batches/"+batch.json()["id"]+"/waste/"
        data={"version":2,"request_id":str(uuid4()),"quantity_m3":"0.300","reference":"DEMO-WASTE-2","reason":"Measured synthetic waste","confirm_measured":True}
        before=Movement.objects.count()
        for change in ({"quantity_m3":"0"},{"quantity_m3":"4.001"},{"quantity_m3":"0.0001"},{"quantity_m3":0.3},{"version":1},{"confirm_measured":False},{"reference":""},{"reference":"ß"*80},{"reason":""}):
            self.assertEqual(self.client.post(path,{**data,**change},content_type="application/json").status_code,400)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(path.replace(self.base,self.other_base),data,content_type="application/json").status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(path,data,content_type="application/json").status_code,403)
        Order.objects.filter(pk=job["order_id"]).update(confirmed_at=timezone.now(),confirmed_by=self.owner)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,400)
        Order.objects.filter(pk=job["order_id"]).update(confirmed_at=None,confirmed_by=None)
        self.assertEqual(BatchWasteObservation.objects.count(),0)
        self.assertEqual(Movement.objects.count(),before)
        recorder=get_user_model().objects.create_user(username="synthetic-waste-recorder")
        add_member(self.owner,self.org,recorder,permissions=["production.view","production.waste.record","orders.view","inventory.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(recorder)
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(BatchWasteObservation.objects.count(),1)
        self.assertEqual(Movement.objects.count(),before)

    def test_raw_waste_observation_is_evidence_only_and_idempotent(self):
        from .models import RawWasteObservation
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        storage=self.stock(self.cement,"100")
        path=self.base+"raw-waste/"
        data={"storage_id":str(storage.pk),"request_id":str(uuid4()),"quantity":"5.125","unit":"kg",
              "reference":"DEMO-RAW-LOSS-1","reason":"Measured synthetic loss","confirm_measured":True}
        counts=(Movement.objects.count(),ValuationEvent.objects.count())
        available=self.availability()
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual((row["quantity"],row["unit"],row["reconciliation_status"]),("5.125","kg","pending"))
        self.assertFalse(row["ledger_posted_by_observation"])
        self.assertEqual(self.client.post(path,data,content_type="application/json").json()["id"],row["id"])
        self.assertEqual(self.client.post(path,{**data,"quantity":"6"},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(path,{**data,"request_id":str(uuid4()),"reference":"demo-raw-loss-1"},content_type="application/json").status_code,400)
        self.assertEqual(self.client.get(path).json()["observations"],[row])
        self.assertEqual(RawWasteObservation.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="production.raw_waste_observed").count(),1)
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count()),counts)
        self.assertEqual(self.availability(),available)
        for mutate in (lambda: RawWasteObservation.objects.all().update(reason="Rewrite"),lambda: RawWasteObservation.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_raw_waste_observation_scope_permissions_and_validation(self):
        from .models import RawWasteObservation
        self.client.force_login(self.owner)
        storage=self.stock(self.cement,"100")
        other=self.stock(self.cement,"50",plant=self.b)
        path=self.base+"raw-waste/"
        data={"storage_id":str(storage.pk),"request_id":str(uuid4()),"quantity":"5","unit":"kg",
              "reference":"DEMO-RAW-LOSS-2","reason":"Measured synthetic loss","confirm_measured":True}
        for change in ({"quantity":"0"},{"quantity":"-1"},{"quantity":"0.0001"},{"quantity":5},{"unit":"t"},
                       {"unit":[]},{"reference":"ß"*80},{"reason":""},{"confirm_measured":False}):
            self.assertEqual(self.client.post(path,{**data,**change},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(path,{**data,"storage_id":str(other.pk)},content_type="application/json").status_code,404)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(self.client.get(path+"options/").status_code,403)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,404)
        self.client.force_login(self.owner)
        csrf=Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(path,data,content_type="application/json").status_code,403)
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        set_module(self.owner,self.org,"inventory",True,"Synthetic enable")
        self.assertEqual(RawWasteObservation.objects.count(),0)
        recorder=get_user_model().objects.create_user(username="synthetic-raw-loss-recorder")
        add_member(self.owner,self.org,recorder,permissions=["production.view","production.raw_waste.record","inventory.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(recorder)
        self.assertEqual(self.client.get(path+"options/").json()["storages"][0]["id"],str(storage.pk))
        self.assertEqual(self.client.get(self.other_base+"raw-waste/").status_code,403)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,200)
        self.assertEqual(RawWasteObservation.objects.count(),1)

    def test_raw_waste_ledger_review_is_read_only_scoped_and_not_a_match(self):
        from .models import RawWasteObservation
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        storage=self.stock(self.cement,"100")
        other=self.stock(self.cement,"80",code="OTHER-RAW-SOURCE")
        path=self.base+"raw-waste/"
        data={"storage_id":str(storage.pk),"request_id":str(uuid4()),"quantity":"5.125","unit":"kg",
              "reference":"DEMO-REVIEW","reason":"Measured synthetic loss","confirm_measured":True}
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        oid=response.json()["id"]
        issue=post_movement(self.owner,self.org,self.a.pk,storage.pk,{"kind":"issue","quantity":"5.125",
            "sequence":1,"request_id":str(uuid4()),"reason":"Unrelated equal quantity"})
        reversal=post_movement(self.owner,self.org,self.a.pk,storage.pk,{"kind":"reversal","reverses":str(issue.pk),
            "sequence":2,"request_id":str(uuid4()),"reason":"Synthetic reversal"})
        count=post_movement(self.owner,self.org,self.a.pk,storage.pk,{"kind":"count","quantity":"94.875",
            "sequence":3,"request_id":str(uuid4()),"reason":"Unrelated count decrease"})
        receipt=post_movement(self.owner,self.org,self.a.pk,storage.pk,{"kind":"receipt","quantity":"1",
            "sequence":4,"request_id":str(uuid4()),"reason":"Synthetic receipt"})
        before=(Movement.objects.count(),ValuationEvent.objects.count(),RawWasteObservation.objects.count(),AuditEvent.objects.count())
        review=path+oid+"/ledger-review/"
        response=self.client.get(review)
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual(row["basis"],"manual_ledger_review_only")
        self.assertEqual(row["book_balance"],"95.875")
        self.assertTrue(row["unit_matches"])
        self.assertEqual(row["observation"]["reconciliation_status"],"pending")
        moves=row["movements"]
        self.assertEqual([m["sequence"] for m in moves],[5,4,3,2,1])
        self.assertEqual(moves[0]["id"],str(receipt.pk))
        self.assertEqual(moves[1]["id"],str(count.pk))
        self.assertFalse(moves[1]["same_issue_quantity"])
        self.assertEqual(moves[2]["id"],str(reversal.pk))
        self.assertEqual(moves[3]["id"],str(issue.pk))
        self.assertTrue(moves[3]["same_issue_quantity"])
        self.assertTrue(moves[3]["is_reversed"])
        self.assertFalse(moves[3]["batch_linked"])
        self.assertFalse(moves[3]["purchase_linked"])
        self.assertNotIn("issue_cost",moves[3])
        self.assertNotIn("value",moves[3])
        self.assertEqual(self.client.get(review+"?page=2").json()["movements"],[])
        self.assertEqual(self.client.get(review+"?page=0").status_code,400)
        self.assertEqual(self.client.get(path+str(uuid4())+"/ledger-review/").status_code,404)
        self.assertEqual(self.client.get(review.replace(self.base,self.other_base)).status_code,404)
        self.assertEqual(self.client.post(review,{},content_type="application/json").status_code,405)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(review).status_code,200)
        self.assertEqual(self.client.get(review.replace(self.base,self.other_base)).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(review).status_code,404)
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count(),RawWasteObservation.objects.count(),AuditEvent.objects.count()),before)

    def test_raw_waste_ledger_review_identifies_batch_inputs_and_unknown_balance(self):
        self.client.force_login(self.owner)
        job,url,payload,cement,sand=self.prepare_batch()
        batch=self.record_batch(url,payload)
        self.assertEqual(batch.status_code,201,batch.content)
        path=self.base+"raw-waste/"
        data={"storage_id":str(cement.pk),"request_id":str(uuid4()),"quantity":"1250","unit":"kg",
              "reference":"DEMO-REVIEW-BATCH","reason":"Measured synthetic loss","confirm_measured":True}
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        review=path+response.json()["id"]+"/ledger-review/"
        row=self.client.get(review).json()
        self.assertTrue(row["movements"][0]["batch_linked"])
        self.assertTrue(row["movements"][0]["same_issue_quantity"])
        self.assertEqual(row["observation"]["reconciliation_status"],"pending")
        uninitialized=self.stock(self.sand,code="UNINITIALIZED-RAW")
        response=self.client.post(path,{**data,"storage_id":str(uninitialized.pk),"unit":"t",
            "quantity":"0.125","reference":"DEMO-REVIEW-UNKNOWN","request_id":str(uuid4())},content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        unknown=self.client.get(path+response.json()["id"]+"/ledger-review/").json()
        self.assertIsNone(unknown["book_balance"])
        self.assertEqual(unknown["movements"],[])


    def test_direct_cost_evidence_separate_from_materials_and_missing_categories(self):
        from .models import DirectCostEvidence
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        self.assertEqual(self.record_batch(url,payload).status_code,201)
        path=self.base+"orders/"+job["order_id"]+"/direct-costs/"
        material_path=self.base+"orders/"+job["order_id"]+"/actual-costs/"
        material=self.client.get(material_path).json()
        before=(Movement.objects.count(),ValuationEvent.objects.count())
        empty=self.client.get(path).json()
        self.assertIsNone(empty["known_subtotal"])
        self.assertFalse(empty["complete"])
        data={"category":"energy","source":"DEMO-METER","document":"DEMO-COST","line_reference":"1",
            "amount":"123.45","reason":"Synthetic directly attributable expense","order_version":empty["order_version"],
            "request_id":str(uuid4()),"confirm_direct_nonoverlap":True}
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        retry=self.client.post(path,data,content_type="application/json")
        self.assertEqual(retry.status_code,200,retry.content)
        self.assertEqual(retry.json(),response.json())
        self.assertEqual(self.client.post(path,{**data,"amount":"123.46"},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(path,{**data,"category":"labor","line_reference":"2","amount":"200.00","request_id":str(uuid4())},content_type="application/json").status_code,201)
        result=self.client.get(path).json()
        self.assertEqual(result["known_subtotal"],"323.45")
        self.assertFalse(result["complete"])
        categories={x["category"]:x for x in result["categories"]}
        self.assertEqual(categories["energy"]["known_amount"],"123.45")
        self.assertIsNone(categories["fuel"]["known_amount"])
        self.assertEqual(self.client.get(material_path).json(),material)
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count()),before)
        self.assertEqual(AuditEvent.objects.filter(action="production.direct_cost_recorded").count(),2)
        for mutate in (lambda:DirectCostEvidence.objects.all().update(reason="Rewrite"),lambda:DirectCostEvidence.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_direct_cost_validation_scope_and_duplicate_source(self):
        from .models import DirectCostEvidence
        self.client.force_login(self.owner)
        order=self.order(self.c25,"10")
        other=self.order(self.c25,"1",when="2027-01-05T08:01")
        path=self.base+"orders/"+str(order.pk)+"/direct-costs/"
        other_path=self.base+"orders/"+str(other.pk)+"/direct-costs/"
        data={"category":"fuel","source":"DEMO-SOURCE","document":"DEMO-COST","line_reference":"1","amount":"1.01",
            "reason":"Synthetic direct expense","order_version":self.client.get(path).json()["order_version"],
            "request_id":str(uuid4()),"confirm_direct_nonoverlap":True}
        for change in ({"category":"material"},{"amount":"0"},{"amount":"-1"},{"amount":"1.001"},{"amount":1},
            {"source":"ß"*80},{"document":""},{"reason":""},{"confirm_direct_nonoverlap":False},{"order_version":0}):
            self.assertEqual(self.client.post(path,{**data,**change},content_type="application/json").status_code,400)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(path).status_code,403)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(path).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(path.replace(self.base,self.other_base)).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(path,data,content_type="application/json").status_code,403)
        self.assertEqual(DirectCostEvidence.objects.count(),0)
        reader=get_user_model().objects.create_user(username="synthetic-direct-reader")
        recorder=get_user_model().objects.create_user(username="synthetic-direct-recorder")
        grants=["production.view","orders.view","inventory.view","production.direct_cost.view"]
        add_member(self.owner,self.org,reader,permissions=grants,all_plants=False,plant_ids=[str(self.a.pk)])
        add_member(self.owner,self.org,recorder,permissions=grants+["production.direct_cost.record"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(self.client.post(path,data,content_type="application/json").status_code,403)
        self.assertEqual(self.client.get(path.replace(self.base,self.other_base)).status_code,403)
        self.assertEqual(self.client.get(path,{"page":0}).status_code,400)
        self.client.force_login(recorder)
        response=self.client.post(path,data,content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        version=self.client.get(other_path).json()["order_version"]
        self.assertEqual(self.client.post(other_path,{**data,"order_version":version,"source":"demo-source","request_id":str(uuid4())},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(other_path,{**data,"order_version":version,"document":"DEMO-OTHER"},content_type="application/json").status_code,400)
        self.assertEqual(DirectCostEvidence.objects.count(),1)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"production",False,"Synthetic disable")
        self.assertEqual(self.client.get(path).status_code,403)


    def test_cost_review_distinguishes_empty_partial_and_verified_zero(self):
        from .models import DirectCostEvidence
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        job,url,payload,cement,sand=self.prepare_batch()
        path=self.base+"orders/"+job["order_id"]+"/cost-review/"
        direct_path=self.base+"orders/"+job["order_id"]+"/direct-costs/"
        empty=self.client.get(path)
        self.assertEqual(empty.status_code,200,empty.content)
        empty=empty.json()
        self.assertIsNone(empty["material"]["known_amount"])
        self.assertEqual(empty["material"]["issue_count"],0)
        self.assertIsNone(empty["direct"]["known_amount"])
        self.assertFalse(empty["complete"])
        self.initialize_material_value(self.cement,"0","4000")
        response=self.record_batch(url,payload)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(self.client.post(direct_path,{"category":"energy","source":"DEMO-METER",
            "document":"DEMO-REVIEW-COST","line_reference":"1","amount":"123.45","reason":"Synthetic direct cost",
            "order_version":empty["order_version"],"request_id":str(uuid4()),"confirm_direct_nonoverlap":True},
            content_type="application/json").status_code,201)
        counts=lambda:(Movement.objects.count(),ValuationEvent.objects.count(),DirectCostEvidence.objects.count(),AuditEvent.objects.count())
        before=counts()
        response=self.client.get(path)
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual(row["produced_m3"],"4.000")
        self.assertFalse(row["production_complete"])
        self.assertEqual(row["material"],{"known_amount":"0.00","recorded_batches_amount":None,
            "valuation_complete":False,"issue_count":2,"known_issues":1,"unknown_issues":1})
        self.assertEqual(row["direct"]["known_amount"],"123.45")
        self.assertEqual(row["direct"]["missing_categories"],["labor","fuel","external_transport","direct_service"])
        self.assertIn("material_valuation_incomplete",row["blockers"])
        self.assertIn("production_incomplete",row["blockers"])
        self.assertFalse(row["nonoverlap_verified"])
        for key in ("combined_cost","full_cost","cost_per_m3","margin"):
            self.assertIsNone(row[key])
        self.assertEqual(self.client.post(path,{},content_type="application/json").status_code,405)
        self.assertEqual(counts(),before)
        # A later valuation checkpoint cannot fill a historically unknown issue.
        self.initialize_material_value(self.sand,"2840","7.1")
        self.assertEqual(self.client.get(path).json(),row)

    def test_cost_review_requires_both_grants_and_withholds_total_even_with_all_categories(self):
        from .models import DirectCostEvidence
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        job,url,payload,cement,sand=self.prepare_batch()
        self.initialize_material_value(self.cement,"8000","4000")
        self.initialize_material_value(self.sand,"4000","10")
        self.assertEqual(self.record_batch(url,payload).status_code,201)
        second={**payload,"reference":"DEMO-REVIEW-SECOND","quantity_m3":"6","version":2,
            "request_id":str(uuid4()),"inputs":[{"storage_id":str(cement.pk),"quantity":"1750","sequence":2},
                {"storage_id":str(sand.pk),"quantity":"4.6","sequence":2}]}
        response=self.record_batch(url,second)
        self.assertEqual(response.status_code,201,response.content)
        path=self.base+"orders/"+job["order_id"]+"/cost-review/"
        direct_path=self.base+"orders/"+job["order_id"]+"/direct-costs/"
        version=self.client.get(direct_path).json()["order_version"]
        for index,category in enumerate(("energy","labor","fuel","external_transport","direct_service")):
            response=self.client.post(direct_path,{"category":category,"source":"DEMO-SOURCE",
                "document":"DEMO-ALL-COST","line_reference":str(index+1),"amount":"0.01",
                "reason":"Synthetic direct expense","order_version":version,"request_id":str(uuid4()),
                "confirm_direct_nonoverlap":True},content_type="application/json")
            self.assertEqual(response.status_code,201,response.content)
        counts=lambda:(Movement.objects.count(),ValuationEvent.objects.count(),DirectCostEvidence.objects.count(),AuditEvent.objects.count())
        common=["production.view","orders.view","inventory.view"]
        material_grants=["production.actual_cost.view","inventory.valuation.view"]
        direct_grants=["production.direct_cost.view"]
        readers=[]
        for index,grants in enumerate((material_grants,direct_grants,material_grants+direct_grants)):
            reader=get_user_model().objects.create_user(username=f"synthetic-cost-review-{index}")
            add_member(self.owner,self.org,reader,permissions=common+grants,all_plants=False,plant_ids=[str(self.a.pk)])
            readers.append(reader)
        # Membership creation legitimately appends audit events. Snapshot after setup.
        before=counts()
        for index,reader in enumerate(readers):
            self.client.force_login(reader)
            response=self.client.get(path)
            self.assertEqual(response.status_code,200 if index==2 else 403,response.content)
            self.assertEqual(counts(),before)
        row=response.json()
        self.assertTrue(row["production_complete"])
        self.assertTrue(row["material"]["valuation_complete"])
        self.assertEqual(row["material"]["known_amount"],"9000.00")
        self.assertEqual(row["material"]["known_issues"],4)
        self.assertEqual(row["direct"]["known_amount"],"0.05")
        self.assertEqual(row["direct"]["missing_categories"],[])
        self.assertFalse(row["direct"]["coverage_verified"])
        self.assertFalse(row["complete"])
        self.assertIsNone(row["combined_cost"])
        self.assertIsNone(row["full_cost"])
        self.assertIsNone(row["margin"])
        self.assertIn("nonoverlap_unverified",row["blockers"])
        self.assertEqual(self.client.get(path.replace(self.base,self.other_base)).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(path).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(path.replace(self.base,self.other_base)).status_code,404)
        self.assertEqual(counts(),before)
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.get(path).status_code,403)


    def test_allocation_preview_conserves_cents_and_excludes_other_orders(self):
        from .models import DirectCostEvidence
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        orders=[self.order(self.c25,"1",when=f"2027-01-05T08:{minute:02d}") for minute in range(3)]
        self.order(self.c25,"100","draft",when="2027-01-05T08:03")
        self.order(self.c25,"100","cancelled",when="2027-01-05T08:04")
        self.order(self.c25,"100",plant=self.b)
        self.order(self.c25,"100",when="2027-01-11T00:00")
        self.order(self.c25,"100",when="2027-01-03T23:59")
        url=self.base+"allocation-preview/"
        data={"from":"2027-01-04","days":7,"amount":"10.00","confirm_preview_only":True}
        counts=lambda:(Movement.objects.count(),ValuationEvent.objects.count(),DirectCostEvidence.objects.count(),AuditEvent.objects.count())
        before=counts()
        response=self.client.post(url,data,content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual(row["planned_m3"],"3.000")
        self.assertEqual(row["order_count"],3)
        self.assertEqual(row["allocated"],"10.00")
        self.assertEqual(row["unallocated"],"0.00")
        self.assertFalse(row["persisted"])
        self.assertFalse(row["actual_cost"])
        self.assertEqual([x["order_id"] for x in row["rows"]],sorted(str(o.pk) for o in orders))
        self.assertEqual([x["amount"] for x in row["rows"]],["3.34","3.33","3.33"])
        self.assertEqual(self.client.post(url,data,content_type="application/json").json(),row)
        self.assertEqual(self.client.get(url).status_code,405)
        empty=self.client.post(url,{**data,"from":"2027-02-01"},content_type="application/json").json()
        self.assertEqual(empty["rows"],[])
        self.assertEqual(empty["allocated"],"0.00")
        self.assertEqual(empty["unallocated"],"10.00")
        self.assertEqual(counts(),before)

    def test_allocation_preview_validation_and_scope(self):
        from .allocation_preview import split
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        url=self.base+"allocation-preview/"
        data={"from":"2027-01-04","days":7,"amount":"10.00","confirm_preview_only":True}
        for change in ({"amount":"0"},{"amount":"-1"},{"amount":"1.001"},{"amount":10},
            {"days":0},{"days":32},{"days":True},{"from":"2027-02-30"},{"from":"20270104"},{"confirm_preview_only":False}):
            self.assertEqual(self.client.post(url,{**data,**change},content_type="application/json").status_code,400,change)
        shares,left=split(999999999999999999999999,{"a":1,"b":2,"c":3})
        self.assertEqual(sum(shares.values())+left,999999999999999999999999)
        self.assertEqual(split(1,{"c":1,"b":1,"a":1}),({"c":0,"b":0,"a":1},0))
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url,data,content_type="application/json").status_code,403)
        reader=get_user_model().objects.create_user(username="synthetic-allocation-reader")
        add_member(self.owner,self.org,reader,permissions=["production.view","orders.view","inventory.view","production.direct_cost.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        before=AuditEvent.objects.count()
        self.client.force_login(self.worker)
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,403)
        self.client.force_login(reader)
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,200)
        self.assertEqual(self.client.post(self.other_base+"allocation-preview/",data,content_type="application/json").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,404)
        self.assertEqual(AuditEvent.objects.count(),before)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,403)


    def test_shared_cost_evidence_periods_replay_and_cross_registry_duplicates(self):
        from .models import SharedCostEvidence,DirectCostEvidence
        from inventory.models import ValuationEvent
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        order=self.order(self.c25,"10")
        direct=self.base+"orders/"+str(order.pk)+"/direct-costs/"
        url=self.base+"shared-costs/"
        cost_before=self.client.get(self.base+"orders/"+str(order.pk)+"/cost-review/").json()
        counts=lambda:(Movement.objects.count(),ValuationEvent.objects.count(),DirectCostEvidence.objects.count())
        before=counts()
        data={"category":"energy","period_start":"2027-01-01","period_end":"2027-02-01","source":"DEMO-ENERGY",
            "document":"DEMO-SHARED","line_reference":"1","amount":"12345.67","reason":"Synthetic period expense",
            "request_id":str(uuid4()),"confirm_evidence_only":True}
        response=self.client.post(url,data,content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        row=response.json()
        self.assertEqual(row["amount"],"12345.67")
        self.assertEqual(row["status"],"pending")
        self.assertFalse(row["allocated"])
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,200)
        self.assertEqual(self.client.post(url,{**data,"amount":"1"},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(url,{**data,"source":"demo-energy","request_id":str(uuid4())},content_type="application/json").status_code,400)
        for start,end,expected in (("2027-01-15","2027-02-15",1),("2027-02-01","2027-03-01",0),("2026-12-01","2027-01-01",0)):
            result=self.client.get(url,{"from":start,"until_exclusive":end}).json()
            self.assertEqual(len(result["entries"]),expected)
        self.assertEqual(self.client.get(url).json()["entries"],[row])
        self.assertFalse(self.client.get(url).json()["complete"])
        self.assertEqual(self.client.get(url,{"page":2}).json()["entries"],[])
        d={"category":"energy","source":"DEMO-ENERGY","document":"DEMO-SHARED","line_reference":"1",
            "amount":"10","reason":"Synthetic direct expense","order_version":self.client.get(direct).json()["order_version"],
            "request_id":str(uuid4()),"confirm_direct_nonoverlap":True}
        self.assertEqual(self.client.post(direct,d,content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(direct,{**d,"document":"DEMO-OTHER","request_id":data["request_id"]},content_type="application/json").status_code,400)
        self.assertEqual(counts(),before)
        self.assertEqual(self.client.get(self.base+"orders/"+str(order.pk)+"/cost-review/").json(),cost_before)
        self.assertEqual(self.client.post(direct,{**d,"document":"DEMO-DIRECT"},content_type="application/json").status_code,201)
        self.assertEqual(self.client.post(url,{**data,"document":"DEMO-DIRECT","request_id":str(uuid4())},content_type="application/json").status_code,400)
        self.assertEqual(self.client.post(url,{**data,"document":"DEMO-OTHER","request_id":d["request_id"]},content_type="application/json").status_code,400)
        self.assertEqual(SharedCostEvidence.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="production.shared_cost_recorded").count(),1)
        for mutate in (lambda:SharedCostEvidence.objects.all().update(reason="Rewrite"),lambda:SharedCostEvidence.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_shared_cost_validation_permissions_and_no_read_mutation(self):
        from .models import SharedCostEvidence
        from core.models import AuditEvent
        self.client.force_login(self.owner)
        url=self.base+"shared-costs/"
        data={"category":"overhead","period_start":"2027-01-01","period_end":"2027-02-01","source":"DEMO-SOURCE",
            "document":"DEMO-OVERHEAD","line_reference":"1","amount":"10.00","reason":"Synthetic overhead",
            "request_id":str(uuid4()),"confirm_evidence_only":True}
        for change in ({"category":"material"},{"amount":"0"},{"amount":"-1"},{"amount":"1.001"},{"amount":10},
            {"period_start":"2027-02-30"},{"period_end":"2027-01-01"},{"period_end":"2028-02-01"},
            {"source":"ß"*80},{"document":""},{"reason":""},{"confirm_evidence_only":False}):
            self.assertEqual(self.client.post(url,{**data,**change},content_type="application/json").status_code,400,change)
        self.assertEqual(self.client.get(url,{"from":"2027-01-01"}).status_code,400)
        self.assertEqual(self.client.get(url,{"page":0}).status_code,400)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url,data,content_type="application/json").status_code,403)
        self.assertEqual(SharedCostEvidence.objects.count(),0)
        reader=get_user_model().objects.create_user(username="synthetic-shared-reader")
        recorder=get_user_model().objects.create_user(username="synthetic-shared-recorder")
        grants=["production.view","orders.view","inventory.view","production.shared_cost.view"]
        add_member(self.owner,self.org,reader,permissions=grants,all_plants=False,plant_ids=[str(self.a.pk)])
        add_member(self.owner,self.org,recorder,permissions=grants+["production.shared_cost.record"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(recorder)
        response=self.client.post(url,data,content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        self.client.force_login(reader)
        before=AuditEvent.objects.count()
        self.assertEqual(self.client.get(url).json()["entries"],[response.json()])
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,403)
        self.assertEqual(self.client.get(self.other_base+"shared-costs/").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(AuditEvent.objects.count(),before)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.other_base+"shared-costs/").json()["entries"],[])
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.get(url).status_code,403)


    def test_delivery_correction_does_not_change_reserved_or_produced_order(self):
        from orders.models import Order
        from .models import ProductionJob,MaterialReservation
        job,batch_url,payload,cement,sand=self.prepare_batch()
        order=Order.objects.get(pk=job["order_id"])
        url=f"/api/v1/organizations/{self.org.pk}/orders/{order.pk}/delivery/"
        data={"version":order.version,"address_mode":"manual","contact_mode":"keep","address":"Synthetic corrected address",
            "reason":"Synthetic correction","confirm_delivery_change":True}
        before=(Movement.objects.count(),ProductionJob.objects.count(),MaterialReservation.objects.count())
        self.assertFalse(self.client.get(url).json()["eligible"])
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,400)
        self.assertEqual((Movement.objects.count(),ProductionJob.objects.count(),MaterialReservation.objects.count()),before)
        self.assertEqual(self.record_batch(batch_url,payload).status_code,201)
        self.assertFalse(self.client.get(url).json()["eligible"])
        self.assertEqual(self.client.post(url,data,content_type="application/json").status_code,400)
        order.refresh_from_db()
        self.assertEqual(order.delivery["address"],"Synthetic address")
