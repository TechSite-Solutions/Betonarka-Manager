from uuid import uuid4
from django.contrib.auth import get_user_model
from django.db import DatabaseError,transaction
from django.test import TestCase,Client
from core.services import create_organization,create_plant,add_member,set_module
from catalog.services import create_product
from .models import Movement,Storage

class InventoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="inventory-owner")
        cls.worker=User.objects.create_user(username="inventory-worker")
        cls.manager=User.objects.create_user(username="inventory-manager")
        cls.foreign=User.objects.create_user(username="inventory-foreign")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.foreign,"Synthetic B")
        cls.a=create_plant(cls.owner,cls.org,"Plant A")
        cls.b=create_plant(cls.owner,cls.org,"Plant B")
        for org,user in [(cls.org,cls.owner),(cls.other,cls.foreign)]:
            for module in ["catalog","inventory"]:
                set_module(user,org,module,True,"Test enable")
        add_member(cls.owner,cls.org,cls.worker,permissions=["inventory.view","inventory.move"],all_plants=False,plant_ids=[str(cls.a.pk)])
        add_member(cls.owner,cls.org,cls.manager,permissions=["inventory.view","inventory.manage","inventory.move","inventory.adjust"],all_plants=False,plant_ids=[str(cls.a.pk)])
        cls.product=create_product(cls.owner,cls.org,{"sku":"DEMO-CEMENT","name":"Synthetic cement","category":"material","unit":"t"})
        cls.pieces=create_product(cls.owner,cls.org,{"sku":"DEMO-BLOCK","name":"Synthetic block","category":"precast","unit":"ks"})
        cls.other_product=create_product(cls.foreign,cls.other,{"sku":"DEMO-FOREIGN","name":"Synthetic foreign","category":"material","unit":"t"})
        cls.base=f"/api/v1/organizations/{cls.org.pk}/inventory/{cls.a.pk}/"
        cls.other_base=f"/api/v1/organizations/{cls.org.pk}/inventory/{cls.b.pk}/"
        cls.payload={"product_id":str(cls.product.pk),"code":"SILO1","name":"Synthetic silo","kind":"silo","capacity":"100"}

    def post(self,url,data,client=None):
        return (client or self.client).post(url,data,content_type="application/json")

    def storage(self,base=None,**changes):
        self.client.force_login(self.owner)
        r=self.post((base or self.base)+"storages/",{**self.payload,**changes})
        self.assertEqual(r.status_code,201,r.content)
        return r.json()

    def move(self,url,kind,seq,quantity=None,**extra):
        return self.post(url,{"kind":kind,"sequence":seq,"quantity":quantity,
            "request_id":str(uuid4()),"reason":"Synthetic movement",**extra})

    def test_initial_count_receipt_issue_capacity_and_retry(self):
        s=self.storage()
        self.assertIsNone(s["balance"])
        self.assertIsNone(s["free"])
        url=self.base+"storages/"+s["id"]+"/movements/"
        self.assertEqual(self.move(url,"receipt",0,"1").status_code,400)
        r=self.move(url,"count",0,"62.125")
        self.assertEqual(r.status_code,201,r.content)
        self.client.force_login(self.worker)
        self.assertEqual(self.move(url,"count",1,"1").status_code,403)
        key=str(uuid4())
        r=self.move(url,"receipt",1,"40.125",request_id=key)
        self.assertEqual(r.status_code,201,r.content)
        retry=self.move(url,"receipt",1,"40.125",request_id=key)
        self.assertEqual(retry.json()["id"],r.json()["id"])
        self.assertEqual(self.move(url,"receipt",1,"41",request_id=key).status_code,400)
        state=self.client.get(url).json()["storage"]
        self.assertEqual(state["balance"],"102.250")
        self.assertEqual(state["over"],"2.250")
        self.assertEqual(state["free"],"0.000")
        self.assertEqual(self.move(url,"issue",1,"10").status_code,400)
        self.assertEqual(self.move(url,"issue",2,"103").status_code,400)
        self.assertEqual(self.move(url,"issue",2,"15.250").status_code,201)
        state=self.client.get(url).json()["storage"]
        self.assertEqual(state["balance"],"87.000")
        self.assertEqual(state["free"],"13.000")
        self.assertEqual(Movement.objects.count(),3)

    def test_reversal_and_count_boundary(self):
        s=self.storage()
        url=self.base+"storages/"+s["id"]+"/movements/"
        self.client.force_login(self.manager)
        self.assertEqual(self.move(url,"count",0,"0").status_code,201)
        receipt=self.move(url,"receipt",1,"20").json()
        issue=self.move(url,"issue",2,"8").json()
        self.assertEqual(self.move(url,"reversal",3,reverses=receipt["id"]).status_code,400)
        r=self.move(url,"reversal",3,reverses=issue["id"])
        self.assertEqual(r.status_code,201,r.content)
        self.assertEqual(r.json()["balance"],"20.000")
        self.assertEqual(self.move(url,"reversal",4,reverses=issue["id"]).status_code,400)
        self.assertEqual(self.move(url,"count",4,"19").status_code,201)
        self.assertEqual(self.move(url,"reversal",5,reverses=receipt["id"]).status_code,400)
        self.assertEqual(self.client.get(url).json()["storage"]["balance"],"19.000")
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Movement.objects.filter(pk=receipt["id"]).update(balance=1)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Movement.objects.filter(pk=receipt["id"]).delete()

    def test_scope_units_and_module_gate(self):
        s=self.storage()
        b=self.storage(self.other_base)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(self.other_base+"storages/").status_code,403)
        self.assertEqual(self.client.get(self.base+"storages/"+b["id"]+"/movements/").status_code,404)
        self.assertEqual(self.post(self.base+"storages/",{**self.payload,"code":"X","product_id":str(self.other_product.pk)}).status_code,400)
        self.assertEqual(self.post(self.base+"storages/",self.payload).status_code,400)
        self.assertEqual(self.post(self.base+"storages/",{**self.payload,"code":"KS","product_id":str(self.pieces.pk),"capacity":"1.5"}).status_code,400)
        r=self.post(self.base+"storages/",{**self.payload,"code":"KS","product_id":str(self.pieces.pk),"capacity":None})
        self.assertEqual(r.status_code,201,r.content)
        url=self.base+"storages/"+r.json()["id"]+"/movements/"
        self.assertEqual(self.move(url,"count",0,"1.5").status_code,400)
        self.assertEqual(self.move(url,"count",0,"5").status_code,201)
        self.assertIsNone(self.client.get(url).json()["storage"]["free"])
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.base+"storages/").status_code,404)
        set_module(self.owner,self.org,"inventory",False,"Disable")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.base+"storages/").status_code,403)
        self.assertEqual(Storage.objects.count(),3)

    def test_csrf_and_invalid_decimal(self):
        s=self.storage()
        url=self.base+"storages/"+s["id"]+"/movements/"
        for value in ["-1","1.0001","NaN",1]:
            self.assertEqual(self.move(url,"count",0,value).status_code,400)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(url,{"kind":"count","sequence":0,"quantity":"0","reason":"Test","request_id":str(uuid4())},c).status_code,403)

    def test_single_plant_warehouse_overview_groups_materials(self):
        a=self.storage()
        b=self.storage(code="SILO2",capacity="50")
        foreign=self.storage(self.other_base)
        pieces=self.storage(code="BLOCK",product_id=str(self.pieces.pk),capacity=None)
        for storage,qty,base in [(a,"110",self.base),(b,"20",self.base),(foreign,"99",self.other_base),(pieces,"5",self.base)]:
            self.assertEqual(self.move(base+"storages/"+storage["id"]+"/movements/","count",0,qty).status_code,201)
        self.client.force_login(self.worker)
        r=self.client.get(self.base+"overview/")
        self.assertEqual(r.status_code,200,r.content)
        data=r.json()
        self.assertEqual(data["plant_id"],str(self.a.pk))
        materials={m["sku"]:m for m in data["materials"]}
        self.assertEqual(len(materials),2)
        cement=materials["DEMO-CEMENT"]
        self.assertEqual(cement["known_stock"],"130.000")
        self.assertEqual(cement["capacity"],"150.000")
        self.assertEqual(cement["free_capacity"],"30.000")
        self.assertEqual(cement["known_over_capacity"],"10.000")
        self.assertEqual(cement["available"],"130.000")
        self.assertEqual(cement["reserved"],"0.000")
        self.assertTrue(cement["stock_complete"])
        self.assertEqual({p["id"] for p in cement["places"]},{a["id"],b["id"]})
        self.assertIsNone(materials["DEMO-BLOCK"]["capacity"])
        self.assertIsNone(materials["DEMO-BLOCK"]["free_capacity"])
        self.assertEqual(materials["DEMO-BLOCK"]["known_stock"],"5.000")
        self.assertEqual(len(self.client.get(self.base+"overview/",{"q":"cement"}).json()["materials"]),1)
        self.assertEqual(self.client.get(self.other_base+"overview/").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.base+"overview/").status_code,404)

    def test_overview_unknown_location_never_counts_as_zero(self):
        known=self.storage()
        self.storage(code="UNKNOWN",capacity=None)
        self.assertEqual(self.move(self.base+"storages/"+known["id"]+"/movements/","count",0,"22.5").status_code,201)
        row=self.client.get(self.base+"overview/").json()["materials"][0]
        self.assertEqual(row["known_stock"],"22.500")
        self.assertFalse(row["stock_complete"])
        self.assertEqual(row["unknown_locations"],1)
        self.assertIsNone(row["available"])
        self.assertIsNone(row["capacity"])
        self.assertIsNone(row["free_capacity"])
        set_module(self.owner,self.org,"inventory",False,"Disable")
        self.assertEqual(self.client.get(self.base+"overview/").status_code,403)
