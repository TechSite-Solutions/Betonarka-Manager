from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from core.services import create_organization, create_plant, add_member, set_module, has_permission
from core.models import AuditEvent
from crm.services import create_customer, add_child
from catalog.services import create_product, revise_price
from catalog.calculation import process
from catalog.models import Calculation
from .models import Order
from uuid import uuid4
from datetime import date
from unittest.mock import patch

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
    def create(self,plant=None,when="2027-01-05T08:30"):
        self.client.force_login(self.owner)
        response=self.post({**self.payload(plant),"scheduled_local":when})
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
    def test_dispatch_quick_order_validates_and_replays_atomically(self):
        self.client.force_login(self.owner)
        price = process(self.owner, self.org, self.calc_data)
        data = {"plant_id": str(self.a.pk), "scheduled_local": "2027-01-05T08:30",
            "address": "Synthetic dispatch site", "dispatch": {
                "customer_id": str(self.customer.pk), "product_id": str(self.product.pk), "quantity": "2.5",
                "request_id": str(uuid4()), "fingerprint": price["fingerprint"], "phone": "000000003",
                "contact_name": "Synthetic contact", "email": "dispatch@example.invalid",
                "pump_type": "large", "pump_length": 42, "fraction": "8/16", "winter_mix": True, "notes": "Synthetic gate note",
            }}
        self.assertEqual(self.post({**data, "plant_id": str(self.c.pk)}).status_code, 403)
        self.client.force_login(self.reader)
        self.assertEqual(self.post(data).status_code, 403)
        self.client.force_login(self.owner)
        for override in ({"pump_length": 35}, {"phone": ""}, {"fingerprint": "0"*64}, {"winter_mix": "yes"}):
            response = self.post({**data, "dispatch": {**data["dispatch"], **override}})
            self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(Calculation.objects.filter(request_id=data["dispatch"]["request_id"]).exists())
        self.assertFalse(Order.objects.filter(organization=self.org).exists())
        response = self.post(data)
        self.assertEqual(response.status_code, 201, response.content)
        result = response.json()
        self.assertEqual(result["status"], "draft")
        self.assertEqual(result["total"], "7500.00")
        self.assertEqual(result["delivery"]["pump_length"], 42)
        self.assertIs(result["delivery"]["winter_mix"],True)
        self.assertEqual(result["delivery"]["notes"], "Synthetic gate note")
        self.assertNotIn("_dispatch_submission", result["delivery"])
        self.assertNotIn("Synthetic gate note", str(result["history"]))
        self.assertEqual(self.post(data).status_code, 200)
        self.assertEqual(self.post({**data, "address": "Changed retry"}).status_code, 400)
        self.assertEqual(Order.objects.filter(organization=self.org).count(), 1)
        self.assertEqual(Calculation.objects.filter(organization=self.org).count(), 1)
        self.assertEqual(self.client.get(self.url, {"q": "gate note"}).json()["orders"][0]["id"], result["id"])
        correction = {"address_mode":"keep", "contact_mode":"keep", "version":result["version"],
            "confirm_delivery_change":True, "reason":"Synthetic update", "dispatch_fields":{
                "fraction":"8/16", "pump_type":"small", "pump_length":None, "notes":"Synthetic corrected note",
            }}
        updated = self.post(correction,self.url+result["id"]+"/delivery/")
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["delivery"]["pump_type"], "small")
        self.assertIs(updated.json()["delivery"]["winter_mix"],True)
        self.assertIsNone(updated.json()["delivery"]["pump_length"])
        event=updated.json()["history"][0]
        self.assertEqual(event["before"]["delivery_values"],{"pump_type":"large","pump_length":42})
        self.assertEqual(event["after"]["delivery_values"],{"pump_type":"small","pump_length":None})
        self.assertIn("notes",event["after"]["changed_delivery_fields"])
        self.assertNotIn("Synthetic corrected note",str(event))
        self.assertNotIn("Synthetic gate note",str(event))
        self.assertEqual(self.post(data).json()["id"], result["id"])

    def test_unified_order_edit_validates_all_changes_and_preserves_audit(self):
        order=self.create()
        item=self.url+order["id"]+"/"
        edit={"action":"edit","version":order["version"],"scheduled_local":"2027-01-05T10:15",
              "delivery_change":{"address_mode":"manual","contact_mode":"keep","address":"Synthetic new site",
                "dispatch_fields":{"fraction":"8/16","pump_type":"large","pump_length":43}}}
        user=get_user_model().objects.create_user(username="synthetic-delivery-editor")
        add_member(self.owner,self.org,user,permissions=["orders.view","orders.write","orders.delivery.write"],
            all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(self.staff)
        self.assertEqual(self.post(edit,item).status_code,403)
        self.client.force_login(user)
        self.assertEqual(self.post({**edit,"status":"planned","reason":"Synthetic plan request"},item).status_code,403)
        self.assertEqual(self.client.get(item).json(),order)
        rejected=self.post({**edit,"delivery_change":{**edit["delivery_change"],"address":""}},item)
        self.assertEqual(rejected.status_code,400,rejected.content)
        self.assertEqual(self.client.get(item).json(),order)
        response=self.post(edit,item)
        self.assertEqual(response.status_code,200,response.content)
        result=response.json()
        self.assertEqual(result["scheduled_local"],"2027-01-05T10:15")
        self.assertEqual(result["delivery"]["pump_length"],43)
        self.assertIsNone(result["confirmed_at"])
        self.assertEqual(result["calculation_id"],order["calculation_id"])
        self.assertEqual(result["delivery"]["address"],"Synthetic new site")
        self.assertEqual([entry["action"] for entry in result["history"][:2]],["order.changed","order.delivery_changed"])
        self.assertTrue(all(entry["reason"]=="Úprava objednávky" for entry in result["history"][:2]))
        schedule_event,delivery_event=result["history"][:2]
        self.assertEqual(schedule_event["before"]["scheduled_at"],order["scheduled_at"])
        self.assertEqual(schedule_event["after"]["scheduled_at"],result["scheduled_at"])
        self.assertEqual(delivery_event["before"]["delivery_values"],{"fraction":None,"pump_type":"none","pump_length":None})
        self.assertEqual(delivery_event["after"]["delivery_values"],{"fraction":"8/16","pump_type":"large","pump_length":43})
        self.assertNotIn("Synthetic new site",str(result["history"]))
        self.assertEqual(self.post(edit,item).status_code,400)
        self.assertEqual(self.post({"action":"edit","version":result["version"],"status":"cancelled"},item).status_code,400)
        self.assertEqual(self.client.get(item).json(),result)

    def test_external_pump_confirmation_is_scoped_and_invalidated_by_changes(self):
        order=self.create()
        other=self.create(self.b)
        url=self.url+order["id"]+"/"
        self.assertEqual(order["pump_confirmation"],"not_required")
        self.assertEqual(self.post({"action":"confirm_pump","confirmed":True,"version":order["version"]},url).status_code,400)

        def edit_pump(current, **fields):
            response=self.post({"action":"edit","version":current["version"],"delivery_change":{
                "address_mode":"keep","contact_mode":"keep","dispatch_fields":{
                    "fraction":"8/16","pump_type":"large","pump_length":42,**fields
                },
            }},url)
            self.assertEqual(response.status_code,200,response.content)
            return response.json()

        pending=edit_pump(order,pump_notes="Synthetic supplier note")
        self.assertEqual(pending["pump_confirmation"],"pending")
        self.assertNotIn("Synthetic supplier note",str(pending["history"]))
        confirm={"action":"confirm_pump","confirmed":True,"version":pending["version"]}
        self.client.force_login(self.staff)
        self.assertEqual(self.post(confirm,url).status_code,403)
        dispatcher=get_user_model().objects.create_user(username="synthetic-pump-dispatcher")
        add_member(self.owner,self.org,dispatcher,permissions=["orders.view","orders.confirm"],
            all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(dispatcher)
        self.assertEqual(self.post(confirm,self.url+other["id"]+"/").status_code,404)
        response=self.post(confirm,url)
        self.assertEqual(response.status_code,200,response.content)
        confirmed=response.json()
        self.assertEqual(confirmed["pump_confirmation"],"confirmed")
        self.assertIsNone(confirmed["confirmed_at"])
        self.assertEqual(confirmed["history"][0]["actor"],dispatcher.username)
        self.assertEqual(Order.objects.get(pk=order["id"]).pump_confirmed_by,dispatcher)
        self.assertEqual(self.post(confirm,url).status_code,400)

        self.client.force_login(self.owner)
        with_note=edit_pump(confirmed,pump_notes="Updated synthetic supplier note")
        self.assertEqual(with_note["pump_confirmation"],"confirmed")
        self.assertEqual(with_note["delivery"]["pump_notes"],"Updated synthetic supplier note")
        self.assertNotIn("Updated synthetic supplier note",str(with_note["history"]))
        moved=self.post({"action":"edit","version":with_note["version"],"scheduled_local":"2027-01-06T09:30"},url)
        self.assertEqual(moved.status_code,200,moved.content)
        moved=moved.json()
        self.assertEqual(moved["pump_confirmation"],"pending")
        self.assertEqual(moved["delivery"]["pump_notes"],with_note["delivery"]["pump_notes"])
        self.assertEqual(moved["history"][0]["before"]["pump_confirmation"],"confirmed")
        self.assertEqual(moved["history"][0]["after"]["pump_confirmation"],"pending")
        self.assertIsNone(Order.objects.get(pk=order["id"]).pump_confirmed_at)
        renewed=self.post({**confirm,"version":moved["version"]},url).json()
        self.assertEqual(renewed["pump_confirmation"],"confirmed")
        resized=edit_pump(renewed,pump_length=43)
        self.assertEqual(resized["pump_confirmation"],"pending")
        self.assertEqual(resized["delivery"]["pump_notes"],with_note["delivery"]["pump_notes"])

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

    def week(self,plant=None,week="2027-01-04"):
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/week/"
        return self.client.get(url,{"plant":str((plant or self.a).pk),"week":week})

    def test_calendar_volumes_scope_and_status(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        a=self.create()
        b=self.create(when="2027-01-05T08:31")
        c=self.create(when="2027-01-05T08:32")
        self.create(self.b)
        self.client.force_login(self.owner)
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Plan"},self.url+a["id"]+"/").status_code,200)
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Cancel"},self.url+c["id"]+"/").status_code,200)
        self.client.force_login(self.staff)
        response=self.week()
        self.assertEqual(response.status_code,200,response.content)
        data=response.json()
        self.assertEqual(len(data["days"]),7)
        self.assertEqual(data["count"],3)
        day=data["days"][1]
        self.assertEqual(day["date"],"2027-01-05")
        self.assertEqual(day["planned_m3"],"2.500")
        self.assertEqual(day["draft_m3"],"2.500")
        self.assertEqual(day["unclassified"],0)
        self.assertEqual({o["id"] for o in day["orders"]},{a["id"],b["id"],c["id"]})
        self.assertEqual(self.week(self.b).status_code,403)
        self.assertEqual(self.week(self.c).status_code,403)
        self.assertEqual(self.week(week="2027-01-05").status_code,400)
        set_module(self.owner,self.org,"dispatch",False,"Disable dispatch")
        self.assertEqual(self.week().status_code,403)
        self.assertEqual(self.client.get(self.url).status_code,200)

    def test_same_minute_is_occupied_until_cancelled(self):
        first=self.create(when="2027-01-05T20:00")
        data={**self.payload(),"scheduled_local":"2027-01-05T20:00"}
        response=self.post(data)
        self.assertEqual(response.status_code,400,response.content)
        self.assertIn("obsazený",response.json()["error"])
        response=self.post({**data,"scheduled_local":"2027-01-05T20:01"})
        self.assertEqual(response.status_code,201,response.content)
        second=response.json()
        self.create(self.b,when="2027-01-05T20:00")
        move={"action":"edit","version":1,"scheduled_local":"2027-01-05T20:00"}
        response=self.post(move,self.url+second["id"]+"/")
        self.assertEqual(response.status_code,400,response.content)
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Synthetic cancel"},self.url+first["id"]+"/").status_code,200)
        response=self.post(move,self.url+second["id"]+"/")
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["scheduled_local"],"2027-01-05T20:00")

    def test_calendar_local_week_boundaries_dst(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        for when in ["2027-03-21T23:59","2027-03-22T00:00","2027-03-28T23:59","2027-03-29T00:00"]:
            r=self.post({**self.payload(),"scheduled_local":when})
            self.assertEqual(r.status_code,201,r.content)
        response=self.week(week="2027-03-22")
        self.assertEqual(response.status_code,200,response.content)
        result=response.json()
        self.assertEqual(result["count"],2)
        self.assertEqual(result["days"][0]["orders"][0]["scheduled_local"],"2027-03-22T00:00")
        self.assertEqual(result["days"][6]["orders"][0]["scheduled_local"],"2027-03-28T23:59")

    def test_calendar_excludes_nonconcrete_and_marks_legacy_snapshot(self):
        from catalog.models import Calculation
        from catalog.calculation import fingerprint
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        pump=create_product(self.owner,self.org,{"sku":"DEMO-PUMP","name":"Demo pumping","category":"pump","unit":"m3"})
        revise_price(self.owner,self.org,pump.pk,None,{"version":0,"unit_price":"100","reason":"Test"})
        values={**self.calc_data,"lines":[*self.calc_data["lines"],{"product_id":str(pump.pk),"quantity":"2.5"}]}
        preview=process(self.owner,self.org,values)
        saved=process(self.owner,self.org,{**values,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
        r=self.post({**self.payload(),"calculation_id":saved["id"]})
        self.assertEqual(r.status_code,201,r.content)
        snapshot=preview["snapshot"]
        for line in snapshot["lines"]:
            line.pop("category",None)
        legacy=Calculation.objects.create(organization=self.org,customer=self.customer,author=self.owner,
            request_id=uuid4(),fingerprint=fingerprint(snapshot),snapshot=snapshot)
        r=self.post({**self.payload(),"calculation_id":str(legacy.pk),"scheduled_local":"2027-01-05T08:31"})
        self.assertEqual(r.status_code,201,r.content)
        day=self.week().json()["days"][1]
        self.assertEqual(day["draft_m3"],"2.500")
        self.assertEqual(day["unclassified"],1)


    def test_planner_items_create_edit_close_reopen_and_audit(self):
        from .models import PlannerItem
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        order=self.create()
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/{self.a.pk}/planner-items/"
        data={"day":"2027-01-05","kind":"task","priority":"urgent","text":"Synthetic task",
            "request_id":str(uuid4())}
        response=self.post(data,url)
        self.assertEqual(response.status_code,201,response.content)
        row=response.json()
        self.assertEqual(row["version"],1)
        self.assertFalse(row["closed"])
        item_url=url+row["id"]+"/"
        self.assertEqual(self.post(data,url).status_code,200)
        self.assertEqual(self.post({**data,"text":"Different"},url).status_code,400)
        note={**data,"kind":"note","priority":"reminder","text":"Synthetic reminder","request_id":str(uuid4())}
        self.assertEqual(self.post(note,url).status_code,201)
        self.assertEqual(self.post({**note,"day":"2027-01-11","request_id":str(uuid4())},url).status_code,201)
        week=self.client.get(url,{"week":"2027-01-04"}).json()
        self.assertEqual([x["priority"] for x in week["items"]],["urgent","reminder"])
        self.assertEqual(self.client.get(url,{"week":"2027-01-04","page":2}).json()["items"],[])
        edit={"action":"edit","version":1,"day":"2027-01-06","priority":"normal","text":"Changed synthetic task","reason":"Synthetic correction"}
        response=self.post(edit,item_url)
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["text"],edit["text"])
        self.assertEqual(self.post(edit,item_url).status_code,400)
        self.assertEqual(self.post({"action":"close","version":2,"reason":"Done"},item_url).status_code,200)
        self.assertEqual(self.post({**edit,"version":3,"text":"Closed item"},item_url).status_code,400)
        response=self.post({"action":"reopen","version":3,"reason":"Follow-up"},item_url)
        self.assertEqual(response.status_code,200,response.content)
        self.assertFalse(response.json()["closed"])
        self.assertEqual(response.json()["version"],4)
        self.assertEqual(self.post(data,url).json()["version"],4)
        history=self.client.get(item_url).json()["history"]
        self.assertEqual([x["action"] for x in history],["planner_item.reopened","planner_item.closed","planner_item.changed","planner_item.created"])
        self.assertTrue(history[2]["after"]["text_changed"])
        for event in history:
            self.assertNotIn("text",event["after"])
            self.assertNotIn("text",event["before"])
        self.assertEqual(PlannerItem.objects.count(),3)
        self.assertEqual(self.client.delete(item_url).status_code,405)
        self.assertEqual(self.client.get(self.url+order["id"]+"/").json(),order)

    def test_planner_items_permissions_scope_validation_and_read_only(self):
        from .models import PlannerItem
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/{self.a.pk}/planner-items/"
        other=url.replace(str(self.a.pk),str(self.b.pk))
        data={"day":"2027-01-05","kind":"note","priority":"normal","text":"Synthetic note","request_id":str(uuid4())}
        self.client.force_login(self.owner)
        for changes in ({"day":"2027-02-30"},{"day":"2200-01-01"},{"priority":"invalid"},{"kind":"invalid"},{"text":" "},{"text":"x"*1001}):
            self.assertEqual(self.post({**data,**changes},url).status_code,400,changes)
        self.assertEqual(self.client.get(url,{"week":"2027-01-05"}).status_code,400)
        self.assertEqual(self.client.get(url,{"week":"2027-01-04","page":0}).status_code,400)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(data,url,c).status_code,403)
        self.assertEqual(PlannerItem.objects.count(),0)
        User=get_user_model()
        reader=User.objects.create_user(username="synthetic-planner-note-reader")
        writer=User.objects.create_user(username="synthetic-planner-note-writer")
        grants=["orders.view","orders.planner_notes.view"]
        add_member(self.owner,self.org,reader,permissions=grants,all_plants=False,plant_ids=[str(self.a.pk)])
        add_member(self.owner,self.org,writer,permissions=grants+["orders.planner_notes.write"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(writer)
        response=self.post(data,url)
        self.assertEqual(response.status_code,201,response.content)
        item_url=url+response.json()["id"]+"/"
        before=AuditEvent.objects.count()
        self.client.force_login(reader)
        self.assertEqual(self.client.get(url,{"week":"2027-01-04"}).status_code,200)
        self.assertEqual(self.client.get(item_url).status_code,200)
        self.assertEqual(self.post(data,url).status_code,403)
        self.assertEqual(self.post({"version":1,"action":"close","reason":"Forbidden"},item_url).status_code,403)
        self.assertEqual(self.client.get(other,{"week":"2027-01-04"}).status_code,403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url,{"week":"2027-01-04"}).status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(item_url).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(item_url.replace(str(self.a.pk),str(self.b.pk))).status_code,404)
        self.assertEqual(AuditEvent.objects.count(),before)
        set_module(self.owner,self.org,"dispatch",False,"Disable dispatch")
        self.assertEqual(self.client.get(url,{"week":"2027-01-04"}).status_code,403)
        self.assertEqual(PlannerItem.objects.count(),1)


    def test_shared_planner_board_versions_scope_and_print(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        base=f"/api/v1/organizations/{self.org.pk}/dispatch/"
        board=base+str(self.a.pk)+"/planner-board/"
        week="2027-01-04"
        with_note={"day":week,"slot":"important","text":"<script>synthetic board</script>","done":False,"version":0}
        self.client.force_login(self.owner)
        response=self.post(with_note,board)
        self.assertEqual(response.status_code,200,response.content)
        saved=response.json()
        self.assertEqual(saved["version"],1)
        self.assertEqual(self.post(with_note,board).json(),saved)
        self.assertEqual(self.post({**with_note,"text":"Stale overwrite"},board).status_code,400)
        for changes in ({"slot":"check-15"},{"slot":"check-1","done":True,"text":""},
                        {"day":"2027-01-05"},{"slot":"important","done":True},{"version":False}):
            self.assertEqual(self.post({**with_note,**changes},board).status_code,400)
        check={"day":week,"slot":"check-1","text":"Synthetic weekly checklist","done":True,"version":0}
        self.assertEqual(self.post(check,board).status_code,200)
        day={"day":"2027-01-09","slot":"daily","text":"Synthetic Saturday","done":False,"version":0}
        self.assertEqual(self.post(day,board).status_code,200)
        data=self.client.get(board,{"week":week}).json()
        self.assertEqual({row["slot"] for row in data["cells"]},{"check-1","daily","important"})
        self.assertEqual(self.client.get(board.replace(str(self.a.pk),str(self.b.pk)),{"week":week}).json()["cells"],[])
        audits=AuditEvent.objects.filter(action="planner_board.saved",organization=self.org)
        self.assertEqual(audits.count(),3)
        self.assertNotIn("synthetic board",str(list(audits.values("before","after"))))
        params={"plant":str(self.a.pk),"date":week,"view":"week"}
        self.assertNotContains(self.client.get(base+"print/",params),"synthetic board")
        printed=self.client.get(base+"print/",{**params,"planner":"1"})
        self.assertContains(printed,"&lt;script&gt;synthetic board&lt;/script&gt;")
        self.assertContains(printed,"Synthetic weekly checklist")
        self.assertNotContains(printed,"<script>")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(board,{"week":week}).status_code,403)
        self.assertEqual(self.post(check,board).status_code,403)
        self.assertEqual(self.client.get(base+"print/",{**params,"planner":"1"}).status_code,403)

    def test_overdue_rollover_rejects_stale_preview_and_preserves_task_details(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        base=f"/api/v1/organizations/{self.org.pk}/dispatch/{self.a.pk}/"
        items=base+"planner-items/"
        board=base+"planner-board/"
        day="2027-01-04"
        data={"day":day,"kind":"task","time":"09:20","priority":"normal","request_id":str(uuid4()),
            "text":"Synthetic task","category":"Synthetic category","description":"Synthetic details","color":"green"}
        self.assertEqual(self.post({**data,"color":"red"},items).status_code,400)
        response=self.post(data,items)
        self.assertEqual(response.status_code,201,response.content)
        task=response.json()
        self.assertEqual(self.post(data,items).status_code,200)
        self.assertEqual(self.post({**data,"color":"orange"},items).status_code,400)
        item=items+task["id"]+"/"
        with patch("orders.planner_board.timezone.localdate",return_value=date(2027,1,6)):
            preview=self.client.get(board,{"week":day}).json()["overdue"]
            self.assertEqual(preview["count"],1)
            edit={"action":"edit","day":day,"text":data["text"],"priority":"normal",
                "category":"Updated synthetic category","reason":"Review","version":1}
            self.assertEqual(self.post(edit,item).status_code,200)
            move={"action":"rollover","reason":"Reviewed overdue items","fingerprint":preview["fingerprint"]}
            self.assertEqual(self.post(move,board).status_code,400)
            move["fingerprint"]=self.client.get(board,{"week":day}).json()["overdue"]["fingerprint"]
            self.assertEqual(self.post(move,board).json(),{"today":"2027-01-06","moved":1})
            self.assertEqual(self.post(move,board).status_code,400)
        result=self.client.get(item).json()
        self.assertEqual((result["day"],result["time"],result["color"],result["description"],result["category"]),
            ("2027-01-06","09:20","green","Synthetic details","Updated synthetic category"))
        self.assertNotIn("Synthetic details",str(result["history"]))

    def test_delivery_correction_preserves_snapshot_and_redacts_audit(self):
        order=self.create()
        url=self.url+order["id"]+"/delivery/"
        choices=self.client.get(url).json()
        self.assertTrue(choices["eligible"])
        self.assertEqual(choices["choices"]["sites"][0]["id"],str(self.site.pk))
        self.assertEqual(choices["choices"]["contacts"][0]["id"],str(self.contact.pk))
        old=order["delivery"]
        data={"version":1,"address_mode":"manual","contact_mode":"keep","address":"New synthetic address",
            "reason":"Synthetic delivery correction","confirm_delivery_change":True}
        response=self.post(data,url)
        self.assertEqual(response.status_code,200,response.content)
        changed=response.json()
        self.assertEqual(changed["delivery"],{**old,"site_id":None,"site_name":"","address":"New synthetic address"})
        self.assertEqual(changed["version"],2)
        for key in ("calculation","total","status","scheduled_local","fulfillment","confirmed_at"):
            self.assertEqual(changed[key],order[key])
        self.assertEqual(self.post(data,url).status_code,400)
        self.assertEqual(self.post({**data,"version":2},url).status_code,400)
        self.assertEqual(self.post({**data,"version":2,"address_mode":"keep","contact_mode":"manual",
            "contact_name":"Synthetic contact","email":"invalid"},url).status_code,400)
        contact={"version":2,"address_mode":"keep","contact_mode":"manual","contact_name":"One-off synthetic",
            "phone":"000000003","email":"demo@example.invalid","reason":"Synthetic contact correction","confirm_delivery_change":True}
        response=self.post(contact,url)
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["delivery"]["address"],"New synthetic address")
        self.assertEqual(response.json()["delivery"]["contact_id"],None)
        self.assertEqual(response.json()["delivery"]["phone"],"000000003")
        self.assertEqual(self.customer.contacts.count(),1)
        self.assertEqual(self.customer.sites.count(),1)
        options=self.client.get(url).json()
        restored={"version":3,"address_mode":"site","site_id":str(self.site.pk),"contact_mode":"contact",
            "contact_id":str(self.contact.pk),"source_fingerprint":options["source_fingerprint"],
            "reason":"Synthetic restore","confirm_delivery_change":True}
        self.assertEqual(self.post({**restored,"site_id":str(self.foreign_site.pk)},url).status_code,400)
        self.assertEqual(self.post({**restored,"source_fingerprint":"stale"},url).status_code,400)
        # Directory update after options must not silently change a selected snapshot.
        add_child(self.owner,self.org,self.customer.pk,"sites",{"name":"New synthetic site","address":"Synthetic new site"})
        self.assertEqual(self.post(restored,url).status_code,400)
        restored["source_fingerprint"]=self.client.get(url).json()["source_fingerprint"]
        response=self.post(restored,url)
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["delivery"],old)
        self.assertEqual(response.json()["version"],4)
        events=AuditEvent.objects.filter(action="order.delivery_changed",object_id=order["id"])
        self.assertEqual(events.count(),3)
        for event in events:
            for field in ("delivery","address","contact_name","phone","email"):
                self.assertNotIn(field,event.before)
                self.assertNotIn(field,event.after)
        self.assertEqual(response.json()["history"][0]["action"],"order.delivery_changed")

    def test_delivery_correction_scope_and_state_guards(self):
        order=self.create()
        other=self.create(self.b)
        url=self.url+order["id"]+"/delivery/"
        data={"version":1,"address_mode":"manual","contact_mode":"keep","address":"Synthetic corrected address",
            "reason":"Synthetic change","confirm_delivery_change":True}
        user=get_user_model().objects.create_user(username="synthetic-delivery-editor")
        add_member(self.owner,self.org,user,permissions=["orders.view","orders.write","orders.delivery.write"],
            all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.post(data,url).status_code,403)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(user)
        before=AuditEvent.objects.count()
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(AuditEvent.objects.count(),before)
        self.assertEqual(self.client.get(self.url+other["id"]+"/delivery/").status_code,404)
        for delta in ({"version":True},{"confirm_delivery_change":False},{"address":""},{"contact_mode":"invalid"},{"reason":""}):
            self.assertEqual(self.post({**data,**delta},url).status_code,400,delta)
        c=Client(enforce_csrf_checks=True)
        c.force_login(user)
        self.assertEqual(self.post(data,url,c).status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Plan"},self.url+order["id"]+"/").status_code,200)
        self.client.force_login(user)
        self.assertEqual(self.post({**data,"version":2},url).status_code,403)
        self.client.force_login(self.owner)
        self.assertEqual(self.post({"version":2,"status":"cancelled","reason":"Cancel"},self.url+order["id"]+"/").status_code,200)
        self.assertFalse(self.client.get(url).json()["eligible"])
        self.assertEqual(self.post({**data,"version":3},url).status_code,400)
        self.assertEqual(AuditEvent.objects.filter(action="order.delivery_changed").count(),0)
        set_module(self.owner,self.org,"orders",False,"Synthetic disable")
        self.assertEqual(self.client.get(url).status_code,403)


    def test_calendar_day_month_boundaries_and_legacy_week_compatibility(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        created=[]
        for when in ("2027-02-28T23:59","2027-03-01T00:00","2027-03-28T00:00","2027-03-28T23:59","2027-03-31T23:59","2027-04-01T00:00"):
            response=self.post({**self.payload(),"scheduled_local":when})
            self.assertEqual(response.status_code,201,response.content)
            created.append(response.json())
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Plan"},self.url+created[2]["id"]+"/").status_code,200)
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Cancel"},self.url+created[3]["id"]+"/").status_code,200)
        self.assertEqual(self.post({**self.payload(self.b),"scheduled_local":"2027-03-28T12:00"}).status_code,201)
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/calendar/"
        def read(view,day):
            response=self.client.get(url,{"view":view,"date":day,"plant":str(self.a.pk)})
            self.assertEqual(response.status_code,200,response.content)
            return response.json()
        counts=lambda:(Order.objects.count(),AuditEvent.objects.count())
        before=counts()
        month=read("month","2027-03-01")
        self.assertEqual(month["until_exclusive"],"2027-04-01")
        self.assertEqual(len(month["days"]),31)
        self.assertEqual(month["count"],4)
        self.assertNotIn("orders",month["days"][27])
        self.assertEqual(month["days"][27]["order_counts"],{"draft":0,"planned":1,"cancelled":1})
        self.assertEqual(month["days"][27]["planned_m3"],"2.500")
        self.assertEqual(month["days"][27]["draft_m3"],"0.000")
        day=read("day","2027-03-28")
        self.assertEqual(day["until_exclusive"],"2027-03-29")
        self.assertEqual(len(day["days"]),1)
        self.assertEqual([o["id"] for o in day["days"][0]["orders"]],[created[2]["id"],created[3]["id"]])
        self.assertEqual(day["days"][0]["order_counts"],month["days"][27]["order_counts"])
        self.assertEqual(len(read("month","2028-02-01")["days"]),29)
        week=read("week","2027-03-22")
        old=self.week(week="2027-03-22").json()
        self.assertEqual(week["count"],old["count"])
        self.assertEqual([{k:v for k,v in d.items() if k!="order_counts"} for d in week["days"]],old["days"])
        self.assertEqual(counts(),before)

    def test_calendar_period_validation_permissions_and_month_privacy(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        order=self.create()
        updated=self.post({
            "version":order["version"],"address_mode":"keep","contact_mode":"keep",
            "confirm_delivery_change":True,"reason":"Set calendar fraction",
            "dispatch_fields":{"fraction":"8/16","winter_mix":True},
        },self.url+order["id"]+"/delivery/")
        self.assertEqual(updated.status_code,200,updated.content)
        winter_history=updated.json()["history"][0]
        self.assertIs(winter_history["before"]["delivery_values"]["winter_mix"],False)
        self.assertIs(winter_history["after"]["delivery_values"]["winter_mix"],True)
        self.create(self.b)
        revise_price(self.owner,self.org,self.product.pk,None,{"version":1,"unit_price":"4000","reason":"New list price"})
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/calendar/"
        params={"plant":str(self.a.pk),"view":"month","date":"2027-01-01"}
        self.client.force_login(self.reader)
        before=AuditEvent.objects.count()
        response=self.client.get(url,params)
        self.assertEqual(response.status_code,200,response.content)
        data=response.json()
        self.assertEqual(data["count"],1)
        self.assertNotIn(order["id"],response.content.decode())
        self.assertNotIn(order["customer_name"],response.content.decode())
        self.assertNotContains(response,self.contact.phone)
        self.assertNotContains(response,order["total"])
        for view,anchor,index in (("day","2027-01-05",0),("week","2027-01-04",1)):
            detailed=self.client.get(url,{**params,"view":view,"date":anchor})
            self.assertEqual(detailed.status_code,200,detailed.content)
            entry=detailed.json()["days"][index]["orders"][0]
            self.assertEqual(entry["phone"],self.contact.phone)
            self.assertEqual(entry["fraction"],"8/16")
            self.assertIs(entry["winter_mix"],True)
            self.assertEqual(entry["total"],"7500.00")
            self.assertNotIn("email",entry)
        for delta in ({"view":"invalid"},{"date":"2027-01-02"},{"date":"2027-02-30"},{"date":"2200-01-01"},{"view":"week","date":"2027-01-05"}):
            self.assertEqual(self.client.get(url,{**params,**delta}).status_code,400,delta)
        self.assertEqual(self.client.get(url,{**params,"plant":str(self.b.pk)}).status_code,403)
        self.assertEqual(self.client.get(url,{**params,"plant":str(self.c.pk)}).status_code,403)
        self.assertEqual(self.post(params,url).status_code,405)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url,params).status_code,404)
        self.assertEqual(AuditEvent.objects.count(),before)
        set_module(self.owner,self.org,"dispatch",False,"Disable dispatch")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url,params).status_code,403)


    def test_calendar_payment_star_requires_evidence_and_commercial_access(self):
        from io import StringIO

        from crm.commercial import revise
        from crm.payment_status import COLUMNS, load_snapshot

        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.create()
        revise(self.owner,self.org,self.customer.pk,{"version":0,"discount_kind":"none","discount_value":"0","rating":5,
            "tier":"standard","priority":False,"reason":"Synthetic rating"})
        self.client.force_login(self.owner)
        self.assertNotIn("payment_status",self.week().json()["days"][1]["orders"][0])
        csv=StringIO(",".join(COLUMNS)+"\n"+f"{self.customer.code},INV-TEST,2026-01-20,2026-01-21\n")
        load_snapshot(self.owner,self.org,csv,date(2026,1,31),apply=True)
        status=self.week().json()["days"][1]["orders"][0]
        self.assertEqual(status["payment_status"],"late")
        self.assertEqual(status["payment_as_of"],"2026-01-31")
        self.assertNotIn("customer_rating",status)
        self.assertNotIn("INV-TEST",str(status))
        self.client.force_login(self.reader)
        self.assertNotIn("payment_status",self.week().json()["days"][1]["orders"][0])

    def test_print_plan_modes_filter_escaping_and_no_mutation(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.client.force_login(self.owner)
        planned=self.create()
        cancelled=self.create(when="2027-01-05T08:31")
        self.assertEqual(self.post({"version":1,"status":"planned","reason":"Plan"},self.url+planned["id"]+"/").status_code,200)
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Cancel"},self.url+cancelled["id"]+"/").status_code,200)
        # Synthetic special characters in a saved calculation must render as text.
        from crm.models import Customer
        Customer.objects.filter(pk=self.customer.pk).update(name="<script>alert(1)</script>")
        self.create(when="2027-01-05T08:32")
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/print/"
        before=(Order.objects.count(),AuditEvent.objects.count())
        params={"plant":str(self.a.pk),"view":"day","date":"2027-01-05","status":"active"}
        response=self.client.get(url,params)
        self.assertEqual(response.status_code,200,response.content)
        self.assertIn("text/html",response["Content-Type"])
        self.assertIn("no-store",response["Cache-Control"])
        self.assertIn("default-src 'none'",response["Content-Security-Policy"])
        self.assertContains(response,"&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(response,"<script>")
        self.assertContains(response,"08:30",count=1)
        self.assertContains(response,"08:32",count=1)
        self.assertNotContains(response,"08:31")
        self.assertNotContains(response,self.site.address)
        self.assertNotContains(response,self.contact.phone)
        self.assertNotContains(response,planned["total"])
        self.assertNotContains(response,planned["id"])
        self.assertContains(response,"Objednávky dle filtru: 2")
        week=self.client.get(url,{**params,"view":"week","date":"2027-01-04","status":"all"})
        for time in ("08:30","08:31","08:32"):
            self.assertContains(week,time,count=1)
        month=self.client.get(url,{**params,"view":"month","date":"2027-01-01"})
        self.assertContains(month,"Měsíční plán")
        self.assertNotContains(month,planned["customer_name"])
        self.assertNotContains(month,"08:30")
        self.assertEqual((Order.objects.count(),AuditEvent.objects.count()),before)

    def test_print_plan_scope_and_validation(self):
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.create()
        self.create(self.b)
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/print/"
        params={"plant":str(self.a.pk),"view":"day","date":"2027-01-05","status":"active"}
        self.client.force_login(self.reader)
        before=AuditEvent.objects.count()
        self.assertContains(self.client.get(url,params),"08:30",count=1)
        self.assertEqual(self.client.get(url,{**params,"status":"invalid"}).status_code,400)
        self.assertEqual(self.client.get(url,{**params,"date":"2027-02-30"}).status_code,400)
        self.assertEqual(self.client.get(url,{**params,"plant":str(self.b.pk)}).status_code,403)
        self.assertEqual(self.post(params,url).status_code,405)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url,params).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(url,params).status_code,401)
        self.assertEqual(AuditEvent.objects.count(),before)
        set_module(self.owner,self.org,"dispatch",False,"Disable dispatch")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url,params).status_code,403)


    def test_planner_preferences_private_versioned_and_no_order_mutation(self):
        from .models import PlannerPreference
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        self.create()
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/preferences/"
        self.client.force_login(self.reader)
        default={"mode":"week","status":"active","plant_id":None,"version":0}
        self.assertEqual(self.client.get(url).json(),default)
        self.assertEqual(PlannerPreference.objects.count(),0)
        before=(Order.objects.count(),AuditEvent.objects.count())
        data={"mode":"month","status":"planned","plant_id":str(self.a.pk),"version":0}
        response=self.post(data,url)
        self.assertEqual(response.status_code,200,response.content)
        saved={**data,"version":1}
        self.assertEqual(response.json(),saved)
        self.assertEqual(self.client.get(url).json(),saved)
        self.assertEqual(self.post(data,url).status_code,400)
        self.assertEqual(self.post(saved,url).json(),saved)
        self.assertEqual(self.post({**saved,"status":"all"},url).json(),{**saved,"status":"all","version":2})
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).json(),default)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).json(),default)
        self.assertEqual((Order.objects.count(),AuditEvent.objects.count()),before)
        self.assertEqual(PlannerPreference.objects.count(),1)

    def test_planner_preferences_reject_scope_and_stale_plant(self):
        from core.services import set_plant_scope
        from core.models import Membership
        from .models import PlannerPreference
        set_module(self.owner,self.org,"dispatch",True,"Enable dispatch")
        url=f"/api/v1/organizations/{self.org.pk}/dispatch/preferences/"
        self.client.force_login(self.reader)
        data={"mode":"day","status":"active","plant_id":str(self.a.pk),"version":0}
        for change in ({"mode":"invalid"},{"status":"invalid"},{"version":True},{"quantity":"12"},{"user_id":str(self.owner.pk)}):
            self.assertEqual(self.post({**data,**change},url).status_code,400,change)
        self.assertEqual(self.post({**data,"plant_id":str(self.b.pk)},url).status_code,403)
        self.assertEqual(self.post({**data,"plant_id":str(self.c.pk)},url).status_code,403)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.reader)
        self.assertEqual(self.post(data,url,c).status_code,403)
        self.assertEqual(PlannerPreference.objects.count(),0)
        self.assertEqual(self.post(data,url).status_code,200)
        member=Membership.objects.get(organization=self.org,user=self.reader)
        set_plant_scope(self.owner,self.org,member.pk,False,[str(self.b.pk)],"Synthetic scope change")
        result=self.client.get(url).json()
        self.assertIsNone(result["plant_id"])
        self.assertEqual(result["mode"],"day")
        self.assertEqual(self.post({**data,"version":1},url).status_code,403)
        self.assertEqual(self.post({**result,"plant_id":str(self.b.pk)},url).status_code,200)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,401)
        self.client.force_login(self.reader)
        set_module(self.owner,self.org,"dispatch",False,"Disable dispatch")
        self.assertEqual(self.client.get(url).status_code,403)


    def test_repeat_suggestions_use_current_catalog_and_no_old_terms(self):
        from catalog.models import Calculation, Product
        from crm.models import Customer
        order=self.create()
        url=self.url+order["id"]+"/repeat-suggestions/"
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        self.assertEqual(self.client.get(url).json(),{"source_order_id":order["id"],
            "customer":{"id":str(self.customer.pk),"name":self.customer.name,"code":self.customer.code},
            "products":[{"id":str(self.product.pk),"name":self.product.name,"sku":self.product.sku,"unit":self.product.unit}]})
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        Product.objects.filter(pk=self.product.pk).update(name="Updated synthetic product")
        Customer.objects.filter(pk=self.customer.pk).update(name="Updated synthetic customer")
        revise_price(self.owner,self.org,self.product.pk,None,{"version":1,"unit_price":"4000","reason":"New price"})
        result=self.client.get(url).json()
        self.assertEqual(result["products"][0]["name"],"Updated synthetic product")
        self.assertEqual(result["customer"]["name"],"Updated synthetic customer")
        preview=process(self.owner,self.org,{"customer_id":result["customer"]["id"],
            "lines":[{"product_id":result["products"][0]["id"],"quantity":"3"}],"mode":"default"})
        self.assertEqual(preview["snapshot"]["total"],"12000.00")
        self.assertEqual(Order.objects.get(pk=order["id"]).calculation.snapshot["total"],"7500.00")
        Product.objects.filter(pk=self.product.pk).update(active=False)
        self.assertEqual(self.client.get(url).status_code,400)
        Product.objects.filter(pk=self.product.pk).update(active=True)
        Customer.objects.filter(pk=self.customer.pk).update(active=False)
        self.assertEqual(self.client.get(url).status_code,400)

    def test_repeat_suggestions_scope_permissions_and_read_only(self):
        from catalog.models import Calculation
        order=self.create()
        other=self.create(self.b)
        url=self.url+order["id"]+"/repeat-suggestions/"
        from django.core.exceptions import ValidationError
        user=get_user_model().objects.create_user(username="synthetic-repeat-editor")
        grants=["orders.view","orders.write","crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"]
        # CRM and pricing grants are organization-wide, not plant-scoped.
        # Reject the invalid combination explicitly; use a legitimate all-plant editor.
        with self.assertRaises(ValidationError):
            add_member(self.owner,self.org,user,permissions=grants,all_plants=False,plant_ids=[str(self.a.pk)])
        add_member(self.owner,self.org,user,permissions=grants,all_plants=True)
        other_url=self.url+other["id"]+"/repeat-suggestions/"
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.get(other_url).status_code,403)
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.get(other_url).status_code,200)
        self.assertEqual(self.client.get(self.url+str(uuid4())+"/repeat-suggestions/").status_code,404)
        self.assertEqual(self.post({},url).status_code,405)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,401)
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        set_module(self.owner,self.org,"pricing",False,"Synthetic disable")
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code,403)


    def test_legacy_mapping_review_current_price_and_possible_duplicates(self):
        from catalog.models import Calculation
        cancelled=self.create()
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Synthetic cancel"},self.url+cancelled["id"]+"/").status_code,200)
        first=self.create()
        self.create(self.b)
        self.assertEqual(self.post({**self.payload(),"scheduled_local":"2027-01-05T08:31"}).status_code,201)
        revise_price(self.owner,self.org,self.product.pk,None,{"version":1,"unit_price":"4000","reason":"Current synthetic price"})
        url=self.url+"legacy-review/"
        data={"plant_id":str(self.a.pk),"customer_id":str(self.customer.pk),"product_id":str(self.product.pk),
            "quantity":"2.500","scheduled_local":"2027-01-05T08:30","confirm_review_only":True}
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        response=self.post(data,url)
        self.assertEqual(response.status_code,200,response.content)
        result=response.json()
        self.assertEqual(result["current_net_total"],"10000.00")
        self.assertFalse(result["persisted"])
        self.assertFalse(result["import_eligible"])
        self.assertEqual({x["order_id"] for x in result["candidates"]},{first["id"],cancelled["id"]})
        self.assertTrue(all(x["same_product_quantity"] for x in result["candidates"]))
        self.assertEqual({x["status"] for x in result["candidates"]},{"draft","cancelled"})
        self.assertFalse(any(x["same_product_quantity"] for x in self.post({**data,"quantity":"3"},url).json()["candidates"]))
        self.assertEqual(self.post({**data,"scheduled_local":"2027-01-05T09:30"},url).json()["candidates"],[])
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)

    def test_legacy_mapping_review_validates_scope_and_rejects_writes(self):
        from django.core.exceptions import ValidationError
        from catalog.models import Calculation,Product
        from crm.models import Customer
        self.client.force_login(self.owner)
        service=create_product(self.owner,self.org,{"sku":"DEMO-SVC","name":"Synthetic service","category":"service","unit":"ks"})
        foreign=create_customer(self.other_owner,self.other,{"kind":"company","name":"Foreign synthetic"})
        url=self.url+"legacy-review/"
        data={"plant_id":str(self.a.pk),"customer_id":str(self.customer.pk),"product_id":str(self.product.pk),
            "quantity":"2.5","scheduled_local":"2027-01-05T08:30","confirm_review_only":True}
        user=get_user_model().objects.create_user(username="synthetic-legacy-mapper")
        grants=["orders.view","orders.write","crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"]
        # CRM/catalog/pricing access is organization-wide. Plant-only grants
        # cannot be combined with these capabilities.
        with self.assertRaises(ValidationError):
            add_member(self.owner,self.org,user,permissions=grants,all_plants=False,plant_ids=[str(self.a.pk)])
        add_member(self.owner,self.org,user,permissions=grants,all_plants=True)
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        self.client.force_login(user)
        self.assertEqual(self.post(data,url).status_code,200)
        for delta in ({"quantity":"0"},{"quantity":"1.0001"},{"quantity":2},{"scheduled_local":"2027-03-28T02:30"},
            {"product_id":str(service.pk)},{"confirm_review_only":False},{"legacy_status":"confirmed"},{"customer_id":str(uuid4())}):
            response=self.post({**data,**delta},url)
            self.assertIn(response.status_code,(400,404),response.content)
        self.assertEqual(self.post({**data,"customer_id":str(foreign.pk)},url).status_code,404)
        self.assertEqual(self.post({**data,"plant_id":str(self.b.pk)},url).status_code,200)
        self.assertEqual(self.post({**data,"plant_id":str(self.c.pk)},url).status_code,403)
        self.assertEqual(self.post({**data,"plant_id":str(uuid4())},url).status_code,403)
        self.assertEqual(self.client.get(url).status_code,405)
        c=Client(enforce_csrf_checks=True)
        c.force_login(user)
        self.assertEqual(self.post(data,url,c).status_code,403)
        self.client.force_login(self.reader)
        self.assertEqual(self.post(data,url).status_code,403)
        self.client.force_login(self.staff)
        self.assertEqual(self.post(data,url).status_code,403)
        self.assertEqual(self.post({**data,"plant_id":str(self.b.pk)},url).status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.post(data,url).status_code,404)
        self.client.logout()
        self.assertEqual(self.post(data,url).status_code,401)
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        self.client.force_login(self.owner)
        Product.objects.filter(pk=self.product.pk).update(active=False)
        self.assertEqual(self.post(data,url).status_code,400)
        Product.objects.filter(pk=self.product.pk).update(active=True)
        Customer.objects.filter(pk=self.customer.pk).update(active=False)
        self.assertEqual(self.post(data,url).status_code,400)
        Customer.objects.filter(pk=self.customer.pk).update(active=True)
        set_module(self.owner,self.org,"pricing",False,"Synthetic disable")
        self.client.force_login(user)
        self.assertEqual(self.post(data,url).status_code,403)


    def legacy_draft_payload(self):
        from .legacy_sources import register
        source,_=register(self.owner,self.org,{"label":"Synthetic planner "+str(uuid4()),"existing_namespace":None,
            "request_id":str(uuid4()),"reason":"Synthetic identity review","confirm_identity":True})
        return {"action":"preview","namespace":source["namespace"],"source_key":"a"*64,"plant_id":str(self.a.pk),
            "customer_id":str(self.customer.pk),"product_id":str(self.product.pk),"quantity":"2.5",
            "scheduled_local":"2027-01-05T08:30","address":"Synthetic reviewed delivery","reason":"Synthetic source review",
            "confirm_concrete_only":True}

    def test_legacy_draft_atomic_transfer_replay_and_identity(self):
        from .models import LegacyDraftOrigin
        from catalog.models import Calculation
        from transport.models import Trip
        from production.models import ProductionJob
        from inventory.models import Movement
        from django.db import DatabaseError,transaction
        self.client.force_login(self.owner)
        url=self.url+"legacy-draft/"
        data=self.legacy_draft_payload()
        counts=lambda:(Order.objects.count(),Calculation.objects.count(),LegacyDraftOrigin.objects.count(),AuditEvent.objects.count())
        before=counts()
        preview=self.post(data,url)
        self.assertEqual(preview.status_code,200,preview.content)
        self.assertFalse(preview.json()["persisted"])
        self.assertEqual(preview.json()["current_net_total"],"7500.00")
        self.assertEqual(counts(),before)
        save={**data,"action":"save","fingerprint":preview.json()["fingerprint"],"request_id":str(uuid4())}
        self.assertEqual(self.post({**save,"address":"Changed synthetic address"},url).status_code,400)
        self.assertEqual(counts(),before)
        response=self.post(save,url)
        self.assertEqual(response.status_code,201,response.content)
        result=response.json()
        order=Order.objects.get(pk=result["order_id"])
        self.assertEqual(order.status,"draft")
        self.assertIsNone(order.confirmed_at)
        self.assertEqual(order.delivery["address"],data["address"])
        self.assertEqual(order.calculation.snapshot["total"],"7500.00")
        self.assertEqual((Trip.objects.count(),ProductionJob.objects.count(),Movement.objects.count()),(0,0,0))
        after=counts()
        self.assertEqual(self.post(save,url).json(),result)
        self.assertEqual(self.post({**save,"request_id":str(uuid4())},url).status_code,400)
        self.assertEqual(self.post({**save,"quantity":"3"},url).status_code,400)
        self.assertEqual(self.post({**data,"plant_id":str(self.b.pk)},url).status_code,400)
        self.assertEqual(self.post({**data,"source_key":"b"*64},url).status_code,400)
        self.assertEqual(counts(),after)
        self.assertEqual(AuditEvent.objects.filter(action="order.legacy_draft_created").count(),1)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LegacyDraftOrigin.objects.all().delete()
        self.assertEqual(LegacyDraftOrigin.objects.count(),1)

    def test_legacy_draft_revalidates_price_scope_and_duplicate_before_save(self):
        from .models import LegacyDraftOrigin
        from catalog.models import Calculation
        self.client.force_login(self.owner)
        url=self.url+"legacy-draft/"
        data=self.legacy_draft_payload()
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        for delta in ({"source_key":"raw-id"},{"namespace":"bad"},{"confirm_concrete_only":False},{"legacy_status":"confirmed"},{"address":""}):
            self.assertEqual(self.post({**data,**delta},url).status_code,400,delta)
        self.assertEqual(self.post({**data,"plant_id":str(self.c.pk)},url).status_code,403)
        preview=self.post(data,url).json()
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        save={**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())}
        revise_price(self.owner,self.org,self.product.pk,None,{"version":1,"unit_price":"4000","reason":"Synthetic change"})
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        self.assertEqual(self.post(save,url).status_code,400)
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        preview=self.post(data,url).json()
        self.create()
        before=(Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count())
        self.assertEqual(self.post({**save,"fingerprint":preview["fingerprint"]},url).status_code,400)
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),AuditEvent.objects.count()),before)
        user=get_user_model().objects.create_user(username="synthetic-no-import-grant")
        add_member(self.owner,self.org,user,permissions=["orders.view","orders.write","crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"],all_plants=True)
        self.client.force_login(user)
        self.assertEqual(self.post(data,url).status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.post(data,url).status_code,404)
        self.client.force_login(self.owner)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(data,url,c).status_code,403)
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(LegacyDraftOrigin.objects.count(),0)

    def test_legacy_sources_registration_replay_duplicates_and_immutability(self):
        from .models import LegacySource
        from django.db import DatabaseError,transaction
        self.client.force_login(self.owner)
        url=self.url+"legacy-sources/"
        data={"label":"Synthetic Planner","existing_namespace":None,"request_id":str(uuid4()),
            "reason":"Synthetic registration review","confirm_identity":True}
        before=AuditEvent.objects.count()
        response=self.post(data,url)
        self.assertEqual(response.status_code,201,response.content)
        result=response.json()
        self.assertEqual(self.post(data,url).status_code,200)
        self.assertEqual(self.post(data,url).json(),result)
        self.assertEqual(AuditEvent.objects.count(),before+1)
        self.assertEqual(self.post({**data,"label":"Changed label"},url).status_code,400)
        for label in ("synthetic planner","  SYNTHETIC   PLANNER  ","Ｓｙｎｔｈｅｔｉｃ Planner"):
            self.assertEqual(self.post({**data,"request_id":str(uuid4()),"label":label},url).status_code,400)
        for delta in ({"confirm_identity":False},{"extra":"no"},{"label":" "},{"request_id":"invalid"},
                      {"existing_namespace":str(uuid4()),"label":"Another source","request_id":str(uuid4())}):
            self.assertEqual(self.post({**data,**delta},url).status_code,400,delta)
        self.assertEqual(LegacySource.objects.count(),1)
        before=AuditEvent.objects.count()
        listing=self.client.get(url)
        self.assertEqual(listing.status_code,200)
        self.assertEqual(listing.json()["sources"],[result])
        self.assertEqual(listing.json()["unregistered_namespaces"],[])
        self.assertIn("no-store",listing["Cache-Control"])
        self.assertEqual(self.client.get(url+"?page=0").status_code,400)
        self.assertEqual(AuditEvent.objects.count(),before)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LegacySource.objects.all().update(namespace=uuid4())
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LegacySource.objects.all().delete()

    def test_legacy_sources_permissions_tenant_scope_and_atomic_audit(self):
        from .models import LegacySource
        from django.core.exceptions import ValidationError
        from unittest.mock import patch
        self.client.force_login(self.owner)
        url=self.url+"legacy-sources/"
        data={"label":"Synthetic scoped source","existing_namespace":None,"request_id":str(uuid4()),
            "reason":"Synthetic review","confirm_identity":True}
        permissions=["orders.view","orders.write","orders.legacy_import","crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"]
        user=get_user_model().objects.create_user(username="synthetic-source-importer")
        add_member(self.owner,self.org,user,permissions=permissions,all_plants=True)
        restricted=get_user_model().objects.create_user(username="synthetic-source-restricted")
        with self.assertRaisesMessage(ValidationError,"Správa organizace"):
            add_member(self.owner,self.org,restricted,permissions=["orders.legacy_sources.manage"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.post(data,url).status_code,403)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.post(data,url).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,401)
        self.client.force_login(self.owner)
        csrf=Client(enforce_csrf_checks=True);csrf.force_login(self.owner)
        self.assertEqual(self.post(data,url,csrf).status_code,403)
        before=AuditEvent.objects.count()
        with patch("orders.legacy_sources._audit",side_effect=RuntimeError("Synthetic audit failure")):
            with self.assertRaises(RuntimeError):
                self.post(data,url)
        self.assertEqual(LegacySource.objects.count(),0)
        self.assertEqual(AuditEvent.objects.count(),before)
        manager=get_user_model().objects.create_user(username="synthetic-source-manager")
        add_member(self.owner,self.org,manager,permissions=permissions+["orders.legacy_sources.manage"],all_plants=True)
        self.client.force_login(manager)
        self.assertEqual(self.post(data,url).status_code,201)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(data,url).status_code,400)
        set_module(self.owner,self.org,"orders",False,"Synthetic disabled")
        self.assertEqual(self.client.get(url).status_code,403)

    def test_legacy_sources_adopt_existing_namespace_without_rewriting_origins(self):
        from .models import LegacyDraftOrigin,LegacySource
        order=self.create()
        namespace=uuid4()
        origin=LegacyDraftOrigin.objects.create(organization=self.org,order_id=order["id"],namespace=namespace,
            source_key="b"*64,request_id=uuid4(),review_fingerprint="c"*64,author=self.owner)
        before=dict(LegacyDraftOrigin.objects.values().get(pk=origin.pk))
        url=self.url+"legacy-sources/"
        self.assertEqual(self.client.get(url).json()["unregistered_namespaces"],[str(namespace)])
        detail_url=self.url+order["id"]+"/"
        self.assertFalse(self.client.get(detail_url).json()["legacy_origin"]["source_registered"])
        data={"label":"Synthetic original planner","existing_namespace":str(namespace),"request_id":str(uuid4()),
            "reason":"Reviewed earlier namespace","confirm_identity":True}
        registered=self.post(data,url)
        self.assertEqual(registered.status_code,201,registered.content)
        self.assertEqual(registered.json()["namespace"],str(namespace))
        self.assertEqual(LegacyDraftOrigin.objects.values().get(pk=origin.pk),before)
        self.assertEqual(self.client.get(url).json()["unregistered_namespaces"],[])
        result=self.client.get(detail_url).json()["legacy_origin"]
        self.assertEqual(result["source_label"],data["label"])
        self.assertTrue(result["source_registered"])
        self.assertNotIn("review_fingerprint",result)
        self.assertNotIn("request_id",result)
        self.assertEqual(self.post({**data,"label":"Another alias","request_id":str(uuid4())},url).status_code,400)
        self.assertEqual(LegacySource.objects.count(),1)

    def test_legacy_source_required_and_provenance_survives_cancellation(self):
        from .models import LegacyDraftOrigin
        from .legacy_sources import register
        self.client.force_login(self.owner)
        url=self.url+"legacy-draft/"
        data=self.legacy_draft_payload()
        foreign,_=register(self.other_owner,self.other,{"label":"Synthetic foreign planner","existing_namespace":None,
            "request_id":str(uuid4()),"reason":"Synthetic review","confirm_identity":True})
        for namespace in (str(uuid4()),foreign["namespace"]):
            self.assertEqual(self.post({**data,"namespace":namespace},url).status_code,400)
        preview=self.post(data,url).json()
        save={**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())}
        created=self.post(save,url)
        self.assertEqual(created.status_code,201,created.content)
        detail_url=self.url+created.json()["order_id"]+"/"
        before=self.client.get(detail_url).json()["legacy_origin"]
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(detail_url).json()["legacy_origin"],before)
        self.assertEqual(self.post({"version":1,"status":"cancelled","reason":"Denied"},detail_url).status_code,403)
        self.client.force_login(self.staff)
        cancelled=self.post({"version":1,"status":"cancelled","reason":"Synthetic cancelled import"},detail_url)
        self.assertEqual(cancelled.status_code,200,cancelled.content)
        self.assertEqual(cancelled.json()["legacy_origin"],before)
        self.client.force_login(self.owner)
        counts=(Order.objects.count(),LegacyDraftOrigin.objects.count(),AuditEvent.objects.count())
        replay=self.post(save,url)
        self.assertEqual(replay.status_code,200)
        self.assertEqual(replay.json()["status"],"cancelled")
        self.assertEqual(self.post(data,url).status_code,400)
        self.assertEqual(self.post({**save,"request_id":str(uuid4())},url).status_code,400)
        self.assertEqual((Order.objects.count(),LegacyDraftOrigin.objects.count(),AuditEvent.objects.count()),counts)
        other=self.create(self.b)
        self.assertIsNone(self.client.get(self.url+other["id"]+"/").json()["legacy_origin"])
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.url+other["id"]+"/").status_code,404)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(detail_url).status_code,404)
