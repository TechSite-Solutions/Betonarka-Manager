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

    def purchase_fixture(self):
        s=self.storage()
        path=self.base+"storages/"+s["id"]+"/movements/"
        self.assertEqual(self.move(path,"count",0,"10").status_code,201)
        r=self.post(self.base+"suppliers/",{"name":"Synthetic supplier","ico":"12345678","contact":"Synthetic contact"})
        self.assertEqual(r.status_code,201,r.content)
        supplier=r.json()
        return s,supplier,path,{"supplier_id":supplier["id"],"storage_id":s["id"],"sequence":1,
            "document":"DL-DEMO-1","line_reference":"1","quantity":"12.345","unit_price":"100.1250",
            "request_id":str(uuid4())}

    def test_purchase_receipt_exact_and_idempotent(self):
        from .models import PurchaseReceipt
        s,supplier,path,payload=self.purchase_fixture()
        url=self.base+"receipts/"
        r=self.post(url,payload)
        self.assertEqual(r.status_code,201,r.content)
        row=r.json()
        self.assertEqual(row["net_total"],"1236.04")
        self.assertEqual(row["quantity"],"12.345")
        self.assertEqual(row["unit_price"],"100.1250")
        self.assertEqual(self.post(url,payload).json()["id"],row["id"])
        self.assertEqual(self.post(url,{**payload,"unit_price":"101"}).status_code,400)
        self.assertEqual(self.post(url,{**payload,"request_id":str(uuid4()),"sequence":2}).status_code,400)
        self.assertEqual(self.client.get(path).json()["storage"]["balance"],"22.345")
        self.assertEqual(Movement.objects.count(),2)
        self.assertEqual(PurchaseReceipt.objects.count(),1)
        self.assertEqual(self.move(path,"reversal",2,reverses=row["movement_id"]).status_code,400)
        self.assertEqual(self.post(self.base+"suppliers/"+supplier["id"]+"/",
            {"name":"Changed synthetic supplier","ico":"12345678","contact":"","active":False,"version":1,"reason":"Archive"}).status_code,200)
        saved=self.client.get(url).json()["receipts"][0]
        self.assertEqual(saved["supplier"]["name"],"Synthetic supplier")
        self.assertEqual(self.post(url,{**payload,"document":"DL-DEMO-2","request_id":str(uuid4()),"sequence":2}).status_code,400)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                PurchaseReceipt.objects.filter(pk=row["id"]).update(unit_price=1)

    def test_purchase_permission_scope_and_validation(self):
        from .models import PurchaseReceipt
        s,supplier,path,payload=self.purchase_fixture()
        url=self.base+"receipts/"
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.get(self.base+"suppliers/").status_code,403)
        self.assertEqual(self.post(url,payload).status_code,403)
        reader=get_user_model().objects.create_user(username="purchase-reader")
        add_member(self.owner,self.org,reader,permissions=["inventory.view","inventory.purchase.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.get(self.other_base+"receipts/").status_code,403)
        self.assertEqual(self.post(url,payload).status_code,403)
        self.client.force_login(self.owner)
        for changes in [{"sequence":0},{"quantity":"0"},{"unit_price":"-1"},{"unit_price":"1.00001"},{"unit_price":100},{"supplier_id":str(uuid4())}]:
            self.assertIn(self.post(url,{**payload,**changes}).status_code,[400,404])
        foreign=self.storage(self.other_base)
        self.assertEqual(self.post(url,{**payload,"storage_id":foreign["id"]}).status_code,404)
        self.assertEqual(PurchaseReceipt.objects.count(),0)
        self.assertEqual(Movement.objects.count(),1)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(url,payload,c).status_code,403)

    def test_pooled_weighted_average_and_immutable_issue_cost(self):
        from .models import ValuationEvent
        from .purchases import save_supplier,receive
        a=self.storage()
        b=self.storage(code="SECOND")
        pa=self.base+"storages/"+a["id"]+"/movements/"
        pb=self.base+"storages/"+b["id"]+"/movements/"
        self.assertEqual(self.move(pa,"count",0,"40").status_code,201)
        self.assertEqual(self.move(pb,"count",0,"0").status_code,201)
        url=self.base+"valuation/"
        row=self.client.get(url).json()["materials"][0]
        self.assertEqual(row["quantity"],"40.000")
        self.assertIsNone(row["value"])
        cp=url+str(self.product.pk)+"/checkpoint/"
        payload={"sequence":row["sequence"],"quantity":"40","value":"108000","reason":"Verified synthetic opening"}
        self.assertEqual(self.post(cp,payload).status_code,201)
        self.assertEqual(self.post(cp,payload).status_code,400)
        supplier=save_supplier(self.owner,self.org,self.a.pk,{"name":"Synthetic supplier"})
        receipt=receive(self.owner,self.org,self.a.pk,{"supplier_id":str(supplier.pk),"storage_id":b["id"],
            "sequence":1,"document":"DEMO-COST","line_reference":"1","quantity":"20","unit_price":"3000",
            "request_id":str(uuid4())})
        row=self.client.get(url).json()["materials"][0]
        self.assertEqual(row["quantity"],"60.000")
        self.assertEqual(row["value"],"168000.00")
        self.assertEqual(row["average"],"2800.0000")
        r=self.move(pa,"issue",1,"10")
        self.assertEqual(r.status_code,201,r.content)
        event=ValuationEvent.objects.get(movement_id=r.json()["id"])
        self.assertEqual(str(event.issue_cost),"28000.00")
        row=self.client.get(url).json()["materials"][0]
        self.assertEqual(row["quantity"],"50.000")
        self.assertEqual(row["value"],"140000.00")
        self.assertEqual(row["average"],"2800.0000")
        self.assertEqual(ValuationEvent.objects.filter(movement=receipt.movement).count(),1)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                ValuationEvent.objects.filter(pk=event.pk).update(value=1)
        self.client.force_login(self.worker)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertNotIn("value",self.client.get(self.base+"overview/").json()["materials"][0])

    def test_unknown_valuation_and_empty_pool_recovery(self):
        from .models import ValuationEvent
        from .purchases import save_supplier,receive
        s=self.storage()
        path=self.base+"storages/"+s["id"]+"/movements/"
        url=self.base+"valuation/"
        self.assertIsNone(self.client.get(url).json()["materials"][0]["quantity"])
        self.assertEqual(self.move(path,"count",0,"0").status_code,201)
        self.assertEqual(self.client.get(url).json()["materials"][0]["value"],"0.00")
        supplier=save_supplier(self.owner,self.org,self.a.pk,{"name":"Synthetic supplier"})
        def purchase(seq,doc):
            return receive(self.owner,self.org,self.a.pk,{"supplier_id":str(supplier.pk),"storage_id":s["id"],
                "sequence":seq,"document":doc,"line_reference":"1","quantity":"3","unit_price":"10.125",
                "request_id":str(uuid4())})
        purchase(1,"P1")
        self.assertEqual(self.client.get(url).json()["materials"][0]["value"],"30.38")
        self.assertEqual(self.move(path,"receipt",2,"2").status_code,201)
        self.assertIsNone(self.client.get(url).json()["materials"][0]["value"])
        r=self.move(path,"issue",3,"5")
        self.assertEqual(r.status_code,201,r.content)
        self.assertIsNone(ValuationEvent.objects.get(movement_id=r.json()["id"]).issue_cost)
        self.assertEqual(self.client.get(url).json()["materials"][0]["value"],"0.00")
        purchase(4,"P2")
        self.assertEqual(self.client.get(url).json()["materials"][0]["value"],"30.38")
        self.storage(code="UNKNOWN")
        self.assertIsNone(self.client.get(url).json()["materials"][0]["value"])

    def test_valuation_checkpoint_scope_and_permissions(self):
        s=self.storage()
        path=self.base+"storages/"+s["id"]+"/movements/"
        self.assertEqual(self.move(path,"count",0,"5").status_code,201)
        row=self.client.get(self.base+"valuation/").json()["materials"][0]
        url=self.base+"valuation/"+str(self.product.pk)+"/checkpoint/"
        payload={"sequence":row["sequence"],"quantity":"5","value":"123.45","reason":"Synthetic evidence"}
        for change in [{"quantity":"4"},{"value":"-1"},{"sequence":0},{"value":100},{"reason":""}]:
            self.assertEqual(self.post(url,{**payload,**change}).status_code,400)
        reader=get_user_model().objects.create_user(username="valuation-reader")
        add_member(self.owner,self.org,reader,permissions=["inventory.view","inventory.valuation.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.client.get(self.base+"valuation/").status_code,200)
        self.assertEqual(self.client.get(self.other_base+"valuation/").status_code,403)
        self.assertEqual(self.post(url,payload).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(self.base+"valuation/").status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(url,payload,c).status_code,403)

    def test_purchase_net_total_single_rounding_at_precision_boundary(self):
        from decimal import Decimal,localcontext
        from .purchases import net_line_total
        with localcontext() as ctx:
            ctx.prec=28
            quantity=Decimal("99999999999.501")
            price=Decimal("99999999999.9499")
            self.assertEqual(net_line_total(quantity,price),Decimal("9999999999945090000000.02"))
            self.assertEqual(net_line_total(Decimal("1"),Decimal("0.005")),Decimal("0.01"))
        s,supplier,path,payload=self.purchase_fixture()
        response=self.post(self.base+"receipts/",{**payload,"quantity":"99999999999.501","unit_price":"99999999999.9499"})
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(response.json()["net_total"],"9999999999945090000000.02")

    def test_purchase_normalized_reference_length_and_storage_kind(self):
        s,supplier,path,payload=self.purchase_fixture()
        before=Movement.objects.count()
        for change in [{"document":"ß"*100},{"line_reference":"ß"*40}]:
            self.assertEqual(self.post(self.base+"receipts/",{**payload,**change}).status_code,400)
        self.assertEqual(Movement.objects.count(),before)
        self.assertEqual(self.post(self.base+"storages/",{**self.payload,"code":"INVALID","kind":[]}).status_code,400)

    def test_purchase_rejects_nonrepresentable_json_without_side_effects(self):
        import json
        from .models import PurchaseReceipt, ValuationEvent
        s, supplier, path, payload = self.purchase_fixture()
        url = self.base + "receipts/"
        before = (Movement.objects.count(), ValuationEvent.objects.count(), PurchaseReceipt.objects.count())
        for changes in [
            {"document": "A\x00B"},
            {"line_reference": "\ud800"},
            {"nested": [{"\udfff": "x"}]},
            {"quantity": float("nan")},
            {"unit_price": float("inf")},
        ]:
            with self.subTest(changes=repr(changes)):
                raw = json.dumps({**payload, **changes}, ensure_ascii=True)
                response = self.client.post(url, raw, content_type="application/json")
                self.assertEqual(response.status_code, 400, response.content)
                self.assertEqual((Movement.objects.count(), ValuationEvent.objects.count(), PurchaseReceipt.objects.count()), before)
        for depth in (32, 1200):
            deep = '{"nested":' + '[' * depth + '0' + ']' * depth + '}'
            response = self.client.post(url, deep, content_type="application/json")
            self.assertEqual(response.status_code, 400, response.content)
            self.assertEqual((Movement.objects.count(), ValuationEvent.objects.count(), PurchaseReceipt.objects.count()), before)
        # A valid supplementary Unicode character (JSON surrogate pair) is accepted.
        raw = json.dumps({**payload, "document": "DODÁVKA-\U0001f600"}, ensure_ascii=True)
        response = self.client.post(url, raw, content_type="application/json")
        self.assertEqual(response.status_code, 201, response.content)


    def test_purchase_review_tracks_location_and_pool_without_mutation(self):
        from .models import PurchaseReceipt,ValuationEvent
        from core.models import AuditEvent
        s,supplier,path,payload=self.purchase_fixture()
        receipt=self.post(self.base+"receipts/",payload)
        self.assertEqual(receipt.status_code,201,receipt.content)
        r=receipt.json()
        self.assertEqual(self.move(path,"issue",2,"2").status_code,201)
        second=self.storage(code="SILO2")
        second_path=self.base+"storages/"+second["id"]+"/movements/"
        self.assertEqual(self.move(second_path,"count",0,"0").status_code,201)
        response=self.post(self.base+"receipts/",{**payload,"storage_id":second["id"],"sequence":1,
            "document":"DL-DEMO-2","quantity":"1","request_id":str(uuid4())})
        self.assertEqual(response.status_code,201,response.content)
        url=self.base+"receipts/"+r["id"]+"/review/"
        counts=lambda:(Movement.objects.count(),PurchaseReceipt.objects.count(),ValuationEvent.objects.count(),AuditEvent.objects.count())
        before=counts()
        response=self.client.get(url)
        self.assertEqual(response.status_code,200,response.content)
        review=response.json()
        self.assertEqual(review["receipt"]["net_total"],"1236.04")
        self.assertEqual(review["original_movement"]["id"],r["movement_id"])
        self.assertEqual(review["current_location_balance"],"20.345")
        self.assertEqual(review["current_pool"]["quantity"],"21.345")
        self.assertIsNone(review["current_pool"]["value"])
        self.assertTrue(review["pool_history_known"])
        self.assertEqual([m["kind"] for m in review["later_location_movements"]],["issue"])
        self.assertEqual([e["storage_code"] for e in review["later_pool_events"]],["SILO1","SILO2","SILO2"])
        self.assertEqual(review["basis"],"read_only_review_not_return_eligibility")
        self.assertEqual(self.client.get(url,{"page":2}).json()["later_pool_events"],[])
        self.assertEqual(counts(),before)

    def test_purchase_review_requires_both_permissions_and_plant_scope(self):
        from .models import PurchaseReceipt,ValuationEvent
        from core.models import AuditEvent
        s,supplier,path,payload=self.purchase_fixture()
        receipt=self.post(self.base+"receipts/",payload)
        self.assertEqual(receipt.status_code,201,receipt.content)
        url=self.base+"receipts/"+receipt.json()["id"]+"/review/"
        purchase_reader=get_user_model().objects.create_user(username="purchase-only-reader")
        add_member(self.owner,self.org,purchase_reader,permissions=["inventory.view","inventory.purchase.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        review_reader=get_user_model().objects.create_user(username="purchase-review-reader")
        add_member(self.owner,self.org,review_reader,permissions=["inventory.view","inventory.purchase.view","inventory.valuation.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(purchase_reader)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(review_reader)
        before=(Movement.objects.count(),PurchaseReceipt.objects.count(),ValuationEvent.objects.count(),AuditEvent.objects.count())
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.get(url,{"page":0}).status_code,400)
        self.assertEqual(self.client.get(url.replace(self.base,self.other_base)).status_code,403)
        self.assertEqual(self.client.get(self.base+"receipts/"+str(uuid4())+"/review/").status_code,404)
        self.assertEqual(self.post(url,{}).status_code,405)
        self.assertEqual((Movement.objects.count(),PurchaseReceipt.objects.count(),ValuationEvent.objects.count(),AuditEvent.objects.count()),before)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url.replace(self.base,self.other_base)).status_code,404)
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.get(url).status_code,403)


    def test_purchase_correction_evidence_types_and_no_posting(self):
        from .models import PurchaseReceipt,PurchaseCorrectionEvidence,ValuationEvent
        from core.models import AuditEvent
        s,supplier,path,payload=self.purchase_fixture()
        receipts=[]
        for i in range(3):
            response=self.post(self.base+"receipts/",{**payload,"sequence":i+1,"document":f"DEMO-ORIGINAL-{i}","request_id":str(uuid4())})
            self.assertEqual(response.status_code,201,response.content)
            receipts.append(response.json())
        counts=(Movement.objects.count(),PurchaseReceipt.objects.count(),ValuationEvent.objects.count())
        for i,(kind,quantity,delta) in enumerate((("physical_return","1.250",None),("price_only",None,"-12.34"),("erroneous_receipt",None,None))):
            url=self.base+"receipts/"+receipts[i]["id"]+"/correction-evidence/"
            data={"kind":kind,"quantity":quantity,"net_delta":delta,"document":f"DEMO-CORR-{i}","line_reference":"1",
                "reason":"Synthetic evidence","request_id":str(uuid4()),"confirm_evidence_only":True}
            self.assertIsNone(self.client.get(url).json()["evidence"])
            response=self.post(url,data)
            self.assertEqual(response.status_code,201,response.content)
            row=response.json()["evidence"]
            self.assertEqual(row["kind"],kind)
            self.assertEqual(row["quantity"],quantity)
            self.assertEqual(row["net_delta"],delta)
            self.assertEqual(row["status"],"pending")
            retry=self.post(url,data)
            self.assertEqual(retry.status_code,200,retry.content)
            self.assertEqual(retry.json()["evidence"],row)
            self.assertEqual(self.client.get(url).json()["evidence"],row)
            self.assertEqual(self.post(url,{**data,"reason":"Different evidence"}).status_code,400)
            self.assertEqual((Movement.objects.count(),PurchaseReceipt.objects.count(),ValuationEvent.objects.count()),counts)
        self.assertEqual(AuditEvent.objects.filter(action="inventory.purchase_correction_evidence_recorded").count(),3)
        self.assertEqual(PurchaseCorrectionEvidence.objects.count(),3)
        self.assertEqual(self.client.get(path).json()["storage"]["balance"],"47.035")
        self.assertEqual(self.post(self.base+"receipts/",{**payload,"sequence":4,"document":"DEMO-CORR-0","request_id":str(uuid4())}).status_code,400)
        for mutate in (lambda:PurchaseCorrectionEvidence.objects.all().update(reason="Rewrite"),lambda:PurchaseCorrectionEvidence.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_purchase_correction_evidence_validation_scope_and_duplicate_document(self):
        from .models import PurchaseCorrectionEvidence
        s,supplier,path,payload=self.purchase_fixture()
        original=self.post(self.base+"receipts/",payload).json()
        other=self.post(self.base+"receipts/",{**payload,"sequence":2,"document":"DEMO-SECOND","request_id":str(uuid4())}).json()
        url=self.base+"receipts/"+original["id"]+"/correction-evidence/"
        other_url=self.base+"receipts/"+other["id"]+"/correction-evidence/"
        data={"kind":"physical_return","quantity":"1","net_delta":None,"document":"DEMO-CORR","line_reference":"1",
            "reason":"Synthetic measured evidence","request_id":str(uuid4()),"confirm_evidence_only":True}
        for change in ({"quantity":"0"},{"quantity":"12.346"},{"quantity":1},{"net_delta":"1"},{"confirm_evidence_only":False},
            {"document":payload["document"]},{"document":"ß"*100},{"reason":""},{"kind":"invalid"},{"kind":"price_only"},
            {"kind":"price_only","quantity":None,"net_delta":"0"},{"kind":"erroneous_receipt"}):
            self.assertEqual(self.post(url,{**data,**change}).status_code,400,change)
        reader=get_user_model().objects.create_user(username="synthetic-correction-reader")
        add_member(self.owner,self.org,reader,permissions=["inventory.view","inventory.purchase.view"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(reader)
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.post(url,data).status_code,403)
        self.assertEqual(self.client.get(url.replace(self.base,self.other_base)).status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(url.replace(self.base,self.other_base),data).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(url,data,c).status_code,403)
        self.assertEqual(PurchaseCorrectionEvidence.objects.count(),0)
        recorder=get_user_model().objects.create_user(username="synthetic-correction-recorder")
        add_member(self.owner,self.org,recorder,permissions=["inventory.view","inventory.purchase.view","inventory.purchase.correct"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(recorder)
        response=self.post(url,data)
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(self.post(other_url,{**data,"document":"demo-corr","request_id":str(uuid4())}).status_code,400)
        self.assertEqual(self.post(other_url,{**data,"document":"DEMO-OTHER"}).status_code,400)
        self.assertEqual(PurchaseCorrectionEvidence.objects.count(),1)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"inventory",False,"Synthetic disable")
        self.assertEqual(self.client.get(url).status_code,403)
