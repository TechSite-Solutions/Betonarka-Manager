from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase,Client,TransactionTestCase
from core.services import create_organization,create_plant,add_member,set_module
from core.models import AuditEvent
from crm.services import create_customer
from catalog.services import create_product,revise_price
from catalog.calculation import process
from orders.services import create_order,change_order
from .services import create_resource
from .models import Trip

class TransportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="transport-owner")
        cls.staff=User.objects.create_user(username="transport-staff")
        cls.reader=User.objects.create_user(username="transport-reader")
        cls.outside=User.objects.create_user(username="transport-other")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.outside,"Synthetic B")
        cls.a=create_plant(cls.owner,cls.org,"Plant A")
        cls.b=create_plant(cls.owner,cls.org,"Plant B")
        for module in ["crm","catalog","pricing","orders","transport"]:
            set_module(cls.owner,cls.org,module,True,"Test enable")
        add_member(cls.owner,cls.org,cls.staff,permissions=["orders.view","orders.plan","transport.view","transport.plan"],all_plants=False,plant_ids=[str(cls.a.pk)])
        add_member(cls.owner,cls.org,cls.reader,permissions=["orders.view","transport.view"],all_plants=False,plant_ids=[str(cls.a.pk)])
        customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer"})
        product=create_product(cls.owner,cls.org,{"sku":"DEMO-C25","name":"Demo concrete","category":"concrete","unit":"m3"})
        revise_price(cls.owner,cls.org,product.pk,None,{"version":0,"unit_price":"3000","reason":"Test price"})
        values={"customer_id":str(customer.pk),"lines":[{"product_id":str(product.pk),"quantity":"16"}],"mode":"default"}
        preview=process(cls.owner,cls.org,values)
        cls.orders=[]
        for plant,minute in ((cls.a,0),(cls.a,1),(cls.b,0)):
            calc=process(cls.owner,cls.org,{**values,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
            order=create_order(cls.owner,cls.org,{"calculation_id":calc["id"],"plant_id":str(plant.pk),
                "scheduled_local":f"2027-01-05T08:{minute:02d}","address":"Synthetic address"})
            cls.orders.append(change_order(cls.owner,cls.org,order.pk,{"version":1,"status":"planned","reason":"Test plan"}))
        cls.resources={}
        for code,kind in [("M1","mixer"),("M2","mixer"),("D1","driver"),("D2","driver"),("P1","pump"),("P2","pump")]:
            cls.resources[code]=create_resource(cls.owner,cls.org,str(cls.a.pk),
                {"code":code,"kind":kind,"name":"Synthetic "+code,"capacity_m3":"8","boom_m":"36"})
        cls.other_mixer=create_resource(cls.owner,cls.org,str(cls.b.pk),
            {"code":"M3","kind":"mixer","name":"Synthetic M3","capacity_m3":"8"})
        cls.base=f"/api/v1/organizations/{cls.org.pk}/transport/{cls.a.pk}/"
        cls.other_base=f"/api/v1/organizations/{cls.org.pk}/transport/{cls.b.pk}/"
        cls.order_base=f"/api/v1/organizations/{cls.org.pk}/orders/"

    def post(self,path,data,client=None):
        return (client or self.client).post(path,data,content_type="application/json")

    def payload(self,order=0,mixer="M1",driver="D1",pump="P1",start="2027-01-05T08:00",end="2027-01-05T10:00",qty="8"):
        o=self.orders[order]
        return {"order_id":str(o.pk),"order_version":o.version,"mixer_id":str(self.resources[mixer].pk),
            "driver_id":str(self.resources[driver].pk),"pump_id":str(self.resources[pump].pk) if pump else "",
            "starts_local":start,"ends_local":end,"quantity_m3":qty}

    def book(self,payload=None):
        r=self.post(self.base+"trips/",payload or self.payload())
        self.assertEqual(r.status_code,201,r.content)
        return r.json()

    def edit_payload(self, trip, **changes):
        return {
            "version": trip["version"],
            "order_version": trip["order_version"],
            "mixer_id": trip["mixer_id"],
            "driver_id": trip["driver_id"],
            "pump_id": trip["pump_id"],
            "starts_local": trip["starts_local"],
            "ends_local": trip["ends_local"],
            "quantity_m3": trip["quantity_m3"],
            "product_id": trip["planned_grade"]["product_id"],
            "reason": "Synthetic dispatch adjustment",
            **changes,
        }

    def test_edit_excludes_own_interval_and_volume_and_audits_once(self):
        self.client.force_login(self.staff)
        first = self.book()
        self.book(self.payload(start="2027-01-05T10:00", end="2027-01-05T12:00"))
        path = self.base + "trips/" + first["id"] + "/edit/"
        self.assertEqual(self.post(path, self.edit_payload(first)).status_code, 400)
        data = self.edit_payload(first, starts_local="2027-01-05T08:30",
            driver_id=str(self.resources["D2"].pk), pump_id="")
        response = self.post(path, data)
        self.assertEqual(response.status_code, 200, response.content)
        edited = response.json()
        self.assertEqual(edited["id"], first["id"])
        self.assertEqual(edited["order_id"], first["order_id"])
        self.assertEqual(edited["order_version"], first["order_version"])
        self.assertEqual(edited["version"], first["version"] + 1)
        self.assertEqual(edited["starts_local"], data["starts_local"])
        self.assertEqual(edited["driver_id"], data["driver_id"])
        self.assertIsNone(edited["pump_id"])
        self.assertEqual(edited["quantity_m3"], first["quantity_m3"])
        self.assertEqual(self.post(path, data).status_code, 400)
        self.assertEqual(Trip.objects.count(), 2)
        event = AuditEvent.objects.get(action="transport.trip_changed", object_id=first["id"])
        self.assertEqual(event.actor, self.staff)
        self.assertEqual(event.reason, data["reason"])
        self.assertEqual(event.before["driver_id"], first["driver_id"])
        self.assertEqual(event.after["driver_id"], edited["driver_id"])
        self.assertEqual(event.after["version"], edited["version"])
        self.assertNotIn("customer_name", event.after)

    def test_edit_rejects_conflict_invalid_scope_and_cancelled_trip(self):
        self.client.force_login(self.staff)
        first = self.book()
        self.book(self.payload(order=1, mixer="M2", driver="D2", pump="P2"))
        path = self.base + "trips/" + first["id"] + "/edit/"
        data = self.edit_payload(first, starts_local="2027-01-05T08:30")
        for field, value in {
            "mixer_id": self.resources["M2"].pk, "driver_id": self.resources["D2"].pk,
            "pump_id": self.resources["P2"].pk,
        }.items():
            with self.subTest(field=field):
                response = self.post(path, {**data, field: str(value)})
                self.assertEqual(response.status_code, 400, response.content)
                self.assertIn("již má rezervaci", response.json()["error"])
        for invalid in (
            {"reason": ""}, {"order_version": 1}, {"quantity_m3": "8.001"},
            {"product_id": str(uuid4())}, {"order_id": str(self.orders[1].pk)},
            {"product_id": ""}, {"ends_local": "2027-01-05T07:00"},
        ):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.post(path, {**data, **invalid}).status_code, 400)
        self.assertEqual(self.post(path, {**data, "mixer_id": str(self.other_mixer.pk)}).status_code, 404)
        wrong_plant = self.other_base + "trips/" + first["id"] + "/edit/"
        self.assertEqual(self.post(wrong_plant, data).status_code, 403)
        self.client.force_login(self.reader)
        self.assertEqual(self.post(path, data).status_code, 403)
        self.client.force_login(self.outside)
        self.assertEqual(self.post(path, data).status_code, 404)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(self.post(path, data, client).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(wrong_plant, data).status_code, 404)
        cancelled = self.post(self.base + "trips/" + first["id"] + "/cancel/",
            {"version": first["version"], "reason": "Synthetic cancellation"})
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(self.post(path, {**data, "version": cancelled.json()["version"]}).status_code, 400)
        self.assertFalse(AuditEvent.objects.filter(action="transport.trip_changed").exists())

    def test_edit_confirmed_trip_preserves_grade_and_volume_and_stops_at_departure(self):
        self.client.force_login(self.owner)
        first = self.book()
        self.book(self.payload(start="2027-01-05T10:00", end="2027-01-05T12:00"))
        confirmation = self.confirm()
        self.assertEqual(confirmation.status_code, 200, confirmation.content)
        order_version = confirmation.json()["version"]
        path = self.base + "trips/" + first["id"] + "/edit/"
        transition = self.edit_payload(first, starts_local="2027-01-05T08:15")
        self.assertEqual(self.post(path, transition).status_code, 400)
        transition["order_version"] = order_version
        for change in ({"quantity_m3": "7"}, {"product_id": str(uuid4())}):
            response = self.post(path, {**transition, **change})
            self.assertEqual(response.status_code, 400, response.content)
            self.assertIn("odvolejte potvrzení", response.json()["error"])
        response = self.post(path, transition)
        self.assertEqual(response.status_code, 200, response.content)
        edited = response.json()
        self.assertTrue(edited["order_confirmed"])
        self.assertEqual(edited["planned_grade"], first["planned_grade"])
        self.assertEqual(edited["quantity_m3"], first["quantity_m3"])
        dispatched = self.execute(edited, "depart", "2027-01-05T08:30", loaded_m3="8")
        self.assertEqual(dispatched.status_code, 200, dispatched.content)
        response = self.post(path, self.edit_payload(dispatched.json(), starts_local="2027-01-05T08:45"))
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(AuditEvent.objects.filter(action="transport.trip_changed").count(), 1)

    def test_conflicts_and_adjacent_intervals(self):
        self.client.force_login(self.staff)
        self.book()
        for overrides in [{"mixer":"M1","driver":"D2","pump":"P2"},{"mixer":"M2","driver":"D1","pump":"P2"},{"mixer":"M2","driver":"D2","pump":"P1"}]:
            r=self.post(self.base+"trips/",self.payload(order=1,**overrides))
            self.assertEqual(r.status_code,400,r.content)
        self.book(self.payload(order=1,mixer="M2",driver="D2",pump="P2"))
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(Trip.objects.count(),3)
        self.assertEqual(self.post(self.base+"trips/",self.payload(start="2027-01-05T12:00",end="2027-01-05T14:00",qty="1")).status_code,400)
        rows=self.client.get(self.base+"trips/",{"order":str(self.orders[0].pk)}).json()
        self.assertEqual(float(rows["totals"]["remaining_m3"]),0)
        self.assertEqual(float(rows["totals"]["booked_m3"]),16)

    def test_cancel_release_and_protect_order(self):
        self.client.force_login(self.owner)
        t=self.book()
        o=self.orders[0]
        path=self.order_base+str(o.pk)+"/"
        move={"version":o.version,"scheduled_local":"2027-01-06T09:00","reason":"Move"}
        self.assertEqual(self.post(path,move).status_code,400)
        self.assertEqual(self.post(path,{"version":o.version,"status":"cancelled","reason":"Cancel"}).status_code,400)
        r=self.post(self.base+"trips/"+t["id"]+"/cancel/",{"version":t["version"],"reason":"Release"})
        self.assertEqual(r.status_code,200,r.content)
        self.assertTrue(r.json()["cancelled"])
        self.assertEqual(self.post(path,move).status_code,200)
        self.book(self.payload(order=1))
        self.assertTrue(AuditEvent.objects.filter(action="transport.trip_cancelled",object_id=t["id"]).exists())

    def test_scope_validation_and_permissions(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.other_base+"resources/").status_code,403)
        self.assertEqual(self.client.get(self.other_base+"trips/",{"day":"2027-01-05"}).status_code,403)
        self.assertEqual(self.post(self.base+"resources/",{"kind":"driver","code":"D3","name":"Synthetic"}).status_code,403)
        for override in [{"quantity_m3":"8.001"},{"quantity_m3":"0"},{"quantity_m3":8},{"ends_local":"2027-01-05T07:00"},{"order_version":999},{"mixer_id":str(self.other_mixer.pk)},{"driver_id":str(self.resources["P1"].pk)},{"order_id":str(self.orders[2].pk)}]:
            self.assertIn(self.post(self.base+"trips/",{**self.payload(),**override}).status_code,[400,404])
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.base+"resources/").status_code,200)
        self.assertEqual(self.post(self.base+"trips/",self.payload()).status_code,403)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(self.base+"resources/").status_code,404)

    def test_resource_archive_and_module_gate(self):
        self.client.force_login(self.owner)
        r=self.resources["M1"]
        path=self.base+"resources/"+str(r.pk)+"/"
        data={"version":1,"name":r.name,"active":False,"reason":"Archive"}
        t=self.book()
        self.assertEqual(self.post(path,data).status_code,400)
        self.assertEqual(self.post(self.base+"trips/"+t["id"]+"/cancel/",{"version":1,"reason":"Release"}).status_code,200)
        self.assertEqual(self.post(path,data).status_code,200)
        self.assertEqual(self.post(self.base+"trips/",self.payload()).status_code,404)
        self.assertEqual(self.post(self.base+"resources/",{"kind":"driver","code":"D1","name":"Duplicate"}).status_code,400)
        set_module(self.owner,self.org,"transport",False,"Disable")
        self.assertEqual(self.client.get(self.base+"resources/").status_code,403)
        self.assertEqual(Trip.objects.count(),1)

    def test_week_interval_and_csrf(self):
        self.client.force_login(self.owner)
        self.book(self.payload(start="2027-01-04T23:00",end="2027-01-05T01:00"))
        self.book(self.payload(order=1,start="2027-01-12T00:00",end="2027-01-12T02:00"))
        result=self.client.get(self.base+"trips/",{"day":"2027-01-05"}).json()
        self.assertEqual(len(result["trips"]),1)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(self.base+"trips/",self.payload(),c).status_code,403)

    def confirm(self,order=0,version=None,confirmed=True):
        o=self.orders[order]
        return self.post(self.order_base+str(o.pk)+"/confirmation/",
            {"version":version if version is not None else o.version,"confirmed":confirmed,"reason":"Synthetic customer agreement"})

    def execute(self,trip,action,when,**values):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from unittest.mock import patch
        now=datetime.fromisoformat(when).replace(tzinfo=ZoneInfo("Europe/Prague"))
        with patch("transport.execution.execution_now",return_value=now):
            return self.post(self.base+"trips/"+trip["id"]+"/execute/",{
                "version":trip["version"],"action":action,"reason":"Synthetic operation",**values})

    def test_confirmation_and_partial_delivery_until_return(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.confirm().status_code,400)
        first=self.book()
        second=self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(self.execute(first,"depart","2027-01-05T08:30",loaded_m3="8").status_code,400)
        confirmation=self.confirm()
        self.assertEqual(confirmation.status_code,200,confirmation.content)
        order=confirmation.json()
        self.assertIsNotNone(order["confirmed_at"])
        self.assertEqual(order["fulfillment"]["status"],"confirmed")
        self.assertEqual(self.execute(first,"depart","2027-01-05T07:59",loaded_m3="8").status_code,400)
        self.assertEqual(self.execute(first,"depart","2027-01-05T08:30",loaded_m3="8.001").status_code,400)
        r=self.execute(first,"depart","2027-01-05T08:30",loaded_m3="7.5")
        self.assertEqual(r.status_code,200,r.content)
        first=r.json()
        self.assertEqual(first["stage"],"dispatched")
        self.assertEqual(self.post(self.base+"trips/"+first["id"]+"/cancel/",{"version":first["version"],"reason":"Invalid"}).status_code,400)
        self.assertEqual(self.confirm(version=order["version"],confirmed=False).status_code,400)
        self.assertEqual(self.execute(second,"depart","2027-01-05T10:01",loaded_m3="8").status_code,400)
        self.assertEqual(self.execute(first,"deliver","2027-01-05T10:05",delivered_m3="7.501").status_code,400)
        r=self.execute(first,"deliver","2027-01-05T10:05",delivered_m3="6")
        self.assertEqual(r.status_code,200,r.content)
        first=r.json()
        self.assertEqual(self.execute(second,"depart","2027-01-05T10:06",loaded_m3="8").status_code,400)
        url=self.order_base+order["id"]+"/"
        p=self.client.get(url).json()["fulfillment"]
        self.assertEqual(p["status"],"partial")
        self.assertEqual(p["delivered_m3"],"6.000")
        self.assertEqual(p["remaining_m3"],"2.000")
        self.assertEqual(p["undelivered_m3"],"10.000")
        self.assertTrue(p["underallocated"])
        self.assertEqual(self.execute(first,"return","2027-01-05T10:10").status_code,200)
        r=self.execute(second,"depart","2027-01-05T10:15",loaded_m3="8")
        self.assertEqual(r.status_code,200,r.content)
        second=r.json()
        r=self.execute(second,"deliver","2027-01-05T11:15",delivered_m3="8")
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(self.execute(r.json(),"return","2027-01-05T11:45").status_code,200)
        third=self.book({**self.payload(start="2027-01-05T12:00",end="2027-01-05T14:00",qty="2"),"order_version":order["version"]})
        r=self.execute(third,"depart","2027-01-05T12:10",loaded_m3="2")
        self.assertEqual(r.status_code,200,r.content)
        r=self.execute(r.json(),"deliver","2027-01-05T13:00",delivered_m3="2")
        self.assertEqual(r.status_code,200,r.content)
        p=self.client.get(url).json()["fulfillment"]
        self.assertEqual(p["status"],"delivered")
        self.assertEqual(p["delivered_m3"],"16.000")
        self.assertEqual(p["open_trips"],1)
        self.assertEqual(self.execute(r.json(),"return","2027-01-05T13:30").status_code,200)
        p=self.client.get(url).json()["fulfillment"]
        self.assertEqual(p["status"],"complete")
        self.assertEqual(p["undelivered_m3"],"0.000")
        self.assertEqual(p["open_trips"],0)
        self.assertEqual(p["loaded_m3"],"17.500")
        self.assertTrue(AuditEvent.objects.filter(action="order.confirmed").exists())
        self.assertEqual(AuditEvent.objects.filter(action="transport.trip_deliver").count(),3)
        set_module(self.owner,self.org,"dispatch",True,"Enable")
        data=self.client.get(f"/api/v1/organizations/{self.org.pk}/dispatch/week/",{"plant":str(self.a.pk),"week":"2027-01-04"}).json()
        row=next(o for d in data["days"] for o in d["orders"] if o["id"]==order["id"])
        self.assertEqual(row["fulfillment"]["status"],"complete")

    def test_external_pump_confirmation_required_before_customer_confirmation_and_departure(self):
        self.client.force_login(self.owner)
        url=self.order_base+str(self.orders[0].pk)+"/"
        updated=self.post(url,{"action":"edit","version":self.orders[0].version,"delivery_change":{
            "address_mode":"keep","contact_mode":"keep","dispatch_fields":{"pump_type":"small"}
        }})
        self.assertEqual(updated.status_code,200,updated.content)
        version=updated.json()["version"]
        first=self.book({**self.payload(pump=None),"order_version":version})
        self.book({**self.payload(pump=None,start="2027-01-05T10:00",end="2027-01-05T12:00"),"order_version":version})
        blocked=self.confirm(version=version)
        self.assertEqual(blocked.status_code,400,blocked.content)
        self.assertIn("potvrzení čerpadla",blocked.json()["error"])
        pump=self.post(url,{"action":"confirm_pump","version":version,"confirmed":True})
        self.assertEqual(pump.status_code,200,pump.content)
        customer=self.confirm(version=pump.json()["version"])
        self.assertEqual(customer.status_code,200,customer.content)
        revoked=self.post(url,{"action":"confirm_pump","version":customer.json()["version"],"confirmed":False})
        self.assertEqual(revoked.status_code,200,revoked.content)
        blocked=self.execute(first,"depart","2027-01-05T08:30",loaded_m3="8")
        self.assertEqual(blocked.status_code,400,blocked.content)
        self.assertIn("potvrzení čerpadla",blocked.json()["error"])
        renewed=self.post(url,{"action":"confirm_pump","version":revoked.json()["version"],"confirmed":True})
        self.assertEqual(renewed.status_code,200,renewed.content)
        self.assertEqual(self.execute(first,"depart","2027-01-05T08:30",loaded_m3="8").status_code,200)

    def test_confirmation_permissions_and_withdraw_before_departure(self):
        self.client.force_login(self.owner)
        trip=self.book()
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.client.force_login(self.staff)
        self.assertEqual(self.confirm().status_code,403)
        self.assertEqual(self.execute(trip,"depart","2027-01-05T08:30",loaded_m3="8").status_code,403)
        self.client.force_login(self.owner)
        r=self.confirm()
        self.assertEqual(r.status_code,200,r.content)
        order=r.json()
        self.assertEqual(self.post(self.order_base+order["id"]+"/",{"version":order["version"],"reason":"Move","scheduled_local":"2027-01-06T08:00"}).status_code,400)
        self.assertEqual(self.post(self.base+"trips/"+trip["id"]+"/cancel/",{"version":1,"reason":"Release"}).status_code,200)
        self.assertTrue(self.client.get(self.order_base+order["id"]+"/").json()["fulfillment"]["underallocated"])
        r=self.confirm(version=order["version"],confirmed=False)
        self.assertEqual(r.status_code,200,r.content)
        self.assertIsNone(r.json()["confirmed_at"])
        self.assertTrue(AuditEvent.objects.filter(action="order.confirmation_withdrawn").exists())

    def test_zero_delivery_and_stale_execution(self):
        self.client.force_login(self.owner)
        first=self.book()
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(self.confirm().status_code,200)
        r=self.execute(first,"depart","2027-01-05T08:30",loaded_m3="8")
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(self.execute(first,"depart","2027-01-05T08:31",loaded_m3="8").status_code,400)
        r=self.execute(r.json(),"deliver","2027-01-05T09:00",delivered_m3="0")
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(r.json()["delivered_m3"],"0.000")
        self.assertEqual(self.execute(r.json(),"return","2027-01-05T09:30").status_code,200)
        p=self.client.get(self.base+"trips/",{"order":str(self.orders[0].pk)}).json()["totals"]
        self.assertEqual(p["delivered_m3"],"0.000")
        self.assertEqual(p["remaining_m3"],"8.000")
        self.assertEqual(p["undelivered_m3"],"16.000")

    def test_scoped_execution_and_csrf(self):
        self.client.force_login(self.owner)
        trip=self.book()
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(self.confirm().status_code,200)
        worker=get_user_model().objects.create_user(username="synthetic-execution-worker")
        add_member(self.owner,self.org,worker,permissions=["orders.view","transport.view","transport.execute"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(worker)
        self.assertEqual(self.post(self.other_base+"trips/"+trip["id"]+"/execute/",{"version":1,"action":"depart","loaded_m3":"8","reason":"Test"}).status_code,403)
        c=Client(enforce_csrf_checks=True)
        c.force_login(worker)
        self.assertEqual(self.post(self.base+"trips/"+trip["id"]+"/execute/",{"version":1,"action":"depart","loaded_m3":"8","reason":"Test"},c).status_code,403)
        r=self.execute(trip,"depart","2027-01-05T08:30",loaded_m3="8")
        self.assertEqual(r.status_code,200,r.content)
        self.assertEqual(r.json()["stage"],"dispatched")
        self.assertTrue(AuditEvent.objects.filter(action="transport.trip_depart",actor=worker).exists())

    def test_mapy_preview_and_no_persistence(self):
        from unittest.mock import patch
        from django.test import override_settings
        from core.models import AuthThrottle
        self.client.force_login(self.staff)
        url=self.base+"route-preview/"
        order=str(self.orders[0].pk)
        base={"order_id":order,"consent":True}
        with override_settings(MAPY_API_KEY="synthetic-test-key"):
            self.assertTrue(self.post(url,{**base,"action":"status"}).json()["configured"])
            with patch("transport.mapy.fetch",return_value={"items":[{"name":"Synthetic address","location":"Synthetic locality","position":{"lon":14.4,"lat":50.1}}]}) as fetch:
                response=self.post(url,{**base,"action":"search","origin_address":"Synthetic plant"})
                self.assertEqual(response.status_code,200,response.content)
                self.assertEqual(len(response.json()["origins"]),1)
                self.assertEqual(fetch.call_count,2)
                self.assertEqual(fetch.call_args.args[1]["query"],"Synthetic address")
            values={**base,"action":"estimate","origin":{"lon":14.4,"lat":50.1},"target":{"lon":14.5,"lat":50.2},
                "starts_local":"2027-01-05T07:00","loading":15,"unloading":30,"cleaning":10,"buffer":15,"traffic":True}
            before=AuditEvent.objects.count()
            with patch("transport.mapy.fetch",side_effect=[
                {"length":24000,"duration":2100,"routePoints":[{"restricted":False}]},
                {"length":26000,"duration":2400,"routePoints":[{"restricted":True}]},
            ]) as fetch:
                response=self.post(url,values)
                self.assertEqual(response.status_code,200,response.content)
                result=response.json()
                self.assertEqual(result["arrival"],"2027-01-05T07:50:00")
                self.assertEqual(result["available"],"2027-01-05T09:25:00")
                self.assertEqual(result["total_seconds"],8700)
                self.assertTrue(result["restricted"])
                self.assertEqual(fetch.call_args_list[0].args[1]["departure"],"2027-01-05T07:15:00")
                self.assertEqual(fetch.call_args_list[1].args[1]["departure"],"2027-01-05T08:20:00")
                self.assertEqual(fetch.call_args_list[1].args[1]["start"],"14.5,50.2")
                self.assertIn("no-store",response["Cache-Control"])
            self.assertEqual(AuditEvent.objects.count(),before)
            self.assertFalse(Trip.objects.exists())
            self.assertTrue(AuthThrottle.objects.exists())

    def test_route_authorization_and_provider_failure(self):
        from unittest.mock import patch
        from django.test import override_settings
        from transport.mapy import ProviderUnavailable
        url=self.base+"route-preview/"
        payload={"action":"search","order_id":str(self.orders[0].pk),"origin_address":"Synthetic plant","consent":True}
        self.client.force_login(self.reader)
        self.assertEqual(self.post(url,payload).status_code,403)
        self.client.force_login(self.staff)
        with override_settings(MAPY_API_KEY=""):
            self.assertFalse(self.post(url,{**payload,"action":"status"}).json()["configured"])
            self.assertEqual(self.post(url,payload).status_code,503)
        with override_settings(MAPY_API_KEY="synthetic-test-key"):
            with patch("transport.mapy.fetch",side_effect=ProviderUnavailable()) as fetch:
                self.assertEqual(self.post(url,{**payload,"consent":False}).status_code,400)
                self.assertEqual(self.post(self.other_base+"route-preview/",payload).status_code,403)
                self.assertEqual(self.post(url,{**payload,"order_id":str(self.orders[2].pk)}).status_code,404)
                self.assertEqual(fetch.call_count,0)
                self.assertEqual(self.post(url,payload).status_code,502)
            c=Client(enforce_csrf_checks=True)
            c.force_login(self.staff)
            self.assertEqual(self.post(url,payload,c).status_code,403)

    def returned_trip(self):
        self.client.force_login(self.owner)
        trip=self.book()
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(self.confirm().status_code,200)
        for action,when,values in (
            ("depart","2027-01-05T08:30",{"loaded_m3":"7"}),
            ("deliver","2027-01-05T09:00",{"delivered_m3":"5"}),
            ("return","2027-01-05T09:30",{})):
            response=self.execute(trip,action,when,**values)
            self.assertEqual(response.status_code,200,response.content)
            trip=response.json()
        return trip

    def test_return_observation_preserves_delivery_and_inventory(self):
        from .models import TripReturnObservation
        from django.db import DatabaseError,transaction
        from inventory.models import Movement,ValuationEvent
        from production.models import ProductionBatch
        trip=self.returned_trip()
        self.assertEqual(trip["delivery_discrepancy_m3"],"2.000")
        self.assertIsNone(trip["return_observation"])
        order_url=self.order_base+str(self.orders[0].pk)+"/"
        progress=self.client.get(order_url).json()["fulfillment"]
        counts=(Movement.objects.count(),ValuationEvent.objects.count(),ProductionBatch.objects.count())
        path=self.base+"trips/"+trip["id"]+"/return-observation/"
        data={"version":trip["version"],"quantity_m3":"1.800","reference":"DEMO-RETURN-1","reason":"Measured synthetic return","request_id":str(uuid4()),"confirm_measured":True}
        response=self.post(path,data)
        self.assertEqual(response.status_code,200,response.content)
        row=response.json()
        self.assertEqual(row["return_observation"]["quantity_m3"],"1.800")
        self.assertEqual(row["return_observation"]["unexplained_m3"],"0.200")
        self.assertEqual(row["return_observation"]["reconciliation_status"],"pending")
        self.assertEqual(row["delivered_m3"],"5.000")
        self.assertEqual(row["stage"],"returned")
        self.assertEqual(row["version"],trip["version"]+1)
        self.assertEqual(self.post(path,data).json()["return_observation"]["id"],row["return_observation"]["id"])
        self.assertEqual(self.post(path,{**data,"quantity_m3":"1.700"}).status_code,400)
        self.assertEqual(TripReturnObservation.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="transport.trip_return_observed").count(),1)
        self.assertEqual(self.client.get(order_url).json()["fulfillment"],progress)
        self.assertEqual((Movement.objects.count(),ValuationEvent.objects.count(),ProductionBatch.objects.count()),counts)
        for mutate in (lambda:TripReturnObservation.objects.all().update(reason="Rewrite"),lambda:TripReturnObservation.objects.all().delete()):
            with self.assertRaises(DatabaseError):
                with transaction.atomic():
                    mutate()

    def test_return_observation_validation_scope_and_measured_zero(self):
        from .models import TripReturnObservation
        trip=self.returned_trip()
        path=self.base+"trips/"+trip["id"]+"/return-observation/"
        data={"version":trip["version"],"quantity_m3":"0","reference":"DEMO-RETURN-2","reason":"Measured zero return","request_id":str(uuid4()),"confirm_measured":True}
        for change in ({"quantity_m3":"2.001"},{"quantity_m3":"-1"},{"quantity_m3":"0.0001"},{"quantity_m3":0},{"reference":"ß"*80},{"reference":""},{"reason":""},{"version":1},{"confirm_measured":False}):
            self.assertEqual(self.post(path,{**data,**change}).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.post(path,data).status_code,403)
        self.client.force_login(self.outside)
        self.assertEqual(self.post(path,data).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.post(path.replace(self.base,self.other_base),data).status_code,404)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(path,data,c).status_code,403)
        reserved=Trip.objects.filter(order=self.orders[0],departed_at__isnull=True).get()
        self.assertEqual(self.post(self.base+"trips/"+str(reserved.pk)+"/return-observation/",{**data,"version":reserved.version}).status_code,400)
        self.assertEqual(TripReturnObservation.objects.count(),0)
        recorder=get_user_model().objects.create_user(username="synthetic-return-recorder")
        add_member(self.owner,self.org,recorder,permissions=["orders.view","transport.view","transport.return.record"],all_plants=False,plant_ids=[str(self.a.pk)])
        self.client.force_login(recorder)
        response=self.post(path,data)
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["return_observation"]["quantity_m3"],"0.000")
        self.assertEqual(response.json()["return_observation"]["unexplained_m3"],"2.000")


    def test_return_review_queue_is_scoped_read_only_and_distinguishes_missing_zero(self):
        from .models import TripReturnObservation
        from inventory.models import Movement,ValuationEvent
        trip=self.returned_trip()
        queue=self.base+"return-review/"
        counts=lambda:(TripReturnObservation.objects.count(),Movement.objects.count(),ValuationEvent.objects.count(),AuditEvent.objects.count())
        self.client.force_login(self.reader)
        before=counts()
        response=self.client.get(queue)
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual([x["id"] for x in response.json()["trips"]],[trip["id"]])
        self.assertIsNone(response.json()["trips"][0]["return_observation"])
        self.assertEqual(self.client.get(queue,{"kind":"measured"}).json()["trips"],[])
        self.assertEqual(self.client.get(queue,{"kind":"missing"}).json()["trips"][0]["id"],trip["id"])
        self.assertEqual(self.client.get(queue,{"page":2}).json()["trips"],[])
        self.assertEqual(self.client.get(queue,{"kind":"invalid"}).status_code,400)
        self.assertEqual(self.client.get(queue,{"page":0}).status_code,400)
        self.assertEqual(self.client.get(self.other_base+"return-review/").status_code,403)
        self.assertEqual(self.post(queue,{}).status_code,405)
        self.assertEqual(counts(),before)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(queue).status_code,404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.other_base+"return-review/").json()["trips"],[])
        data={"version":trip["version"],"quantity_m3":"0","reference":"DEMO-QUEUE","reason":"Measured zero","request_id":str(uuid4()),"confirm_measured":True}
        response=self.post(self.base+"trips/"+trip["id"]+"/return-observation/",data)
        self.assertEqual(response.status_code,200,response.content)
        before=counts()
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(queue,{"kind":"missing"}).json()["trips"],[])
        result=self.client.get(queue,{"kind":"measured"}).json()["trips"]
        self.assertEqual(result[0]["return_observation"]["quantity_m3"],"0.000")
        self.assertEqual(result[0]["return_observation"]["unexplained_m3"],"2.000")
        self.assertEqual(result[0]["return_observation"]["reconciliation_status"],"pending")
        self.assertEqual(counts(),before)

    def test_return_observation_duplicate_source_and_queue_excludes_full_delivery(self):
        from .models import TripReturnObservation
        trip=self.returned_trip()
        second=Trip.objects.filter(order=self.orders[0],departed_at__isnull=True).get()
        for action,when,values in (
            ("depart","2027-01-05T10:15",{"loaded_m3":"8"}),
            ("deliver","2027-01-05T11:00",{"delivered_m3":"7"}),
            ("return","2027-01-05T11:30",{})):
            response=self.execute({"id":str(second.pk),"version":second.version},action,when,**values)
            self.assertEqual(response.status_code,200,response.content)
            second.refresh_from_db()
        path=self.base+"trips/"+trip["id"]+"/return-observation/"
        data={"version":trip["version"],"quantity_m3":"1","reference":"DEMO-DUP","reason":"Synthetic measurement","request_id":str(uuid4()),"confirm_measured":True}
        self.assertEqual(self.post(path,data).status_code,200)
        other=self.base+"trips/"+str(second.pk)+"/return-observation/"
        self.assertEqual(self.post(other,{**data,"version":second.version,"request_id":str(uuid4()),"reference":"demo-dup"}).status_code,400)
        self.assertEqual(self.post(other,{**data,"version":second.version,"reference":"DEMO-OTHER"}).status_code,400)
        self.assertEqual(TripReturnObservation.objects.count(),1)
        # Four cubic metres remain unallocated (16 ordered minus 12 delivered = 4).
        order=self.client.get(self.order_base+str(self.orders[0].pk)+"/").json()
        third=self.book({**self.payload(start="2027-01-05T12:00",end="2027-01-05T14:00",qty="4"),"order_version":order["version"]})
        for action,when,values in (
            ("depart","2027-01-05T12:15",{"loaded_m3":"4"}),
            ("deliver","2027-01-05T13:00",{"delivered_m3":"4"}),
            ("return","2027-01-05T13:30",{})):
            response=self.execute(third,action,when,**values)
            self.assertEqual(response.status_code,200,response.content)
            third=response.json()
        result=self.client.get(self.base+"return-review/").json()["trips"]
        self.assertEqual([x["id"] for x in result],[str(second.pk),trip["id"]])
        self.assertNotIn(third["id"],[x["id"] for x in result])
        set_module(self.owner,self.org,"transport",False,"Synthetic disable")
        self.assertEqual(self.client.get(self.base+"return-review/").status_code,403)


    def test_delivery_correction_requires_transport_release_and_no_confirmation(self):
        self.client.force_login(self.owner)
        trip=self.book()
        order=self.orders[0]
        url=self.order_base+str(order.pk)+"/delivery/"
        data={"version":order.version,"address_mode":"manual","contact_mode":"keep","address":"Corrected synthetic address",
            "reason":"Synthetic delivery correction","confirm_delivery_change":True}
        self.assertFalse(self.client.get(url).json()["eligible"])
        self.assertEqual(self.post(url,data).status_code,400)
        self.assertEqual(self.post(self.base+"trips/"+trip["id"]+"/cancel/",{"version":trip["version"],"reason":"Release"}).status_code,200)
        self.assertTrue(self.client.get(url).json()["eligible"])
        self.assertEqual(self.post(url,data).status_code,200)
        order.refresh_from_db()
        self.book(self.payload())
        self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        response=self.post(self.order_base+str(order.pk)+"/confirmation/",{"version":order.version,"confirmed":True,"reason":"Synthetic approval"})
        self.assertEqual(response.status_code,200,response.content)
        order.refresh_from_db()
        self.assertFalse(self.client.get(url).json()["eligible"])
        self.assertEqual(self.post(url,{**data,"version":order.version,"address":"Another synthetic address"}).status_code,400)
        self.assertEqual(AuditEvent.objects.filter(action="order.delivery_changed").count(),1)

    def test_daily_resource_schedule_plan_actual_and_open_trip(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        self.client.force_login(self.owner)
        ongoing=self.book(self.payload(start="2027-01-04T22:00",end="2027-01-04T23:00",qty="4"))
        planned=self.book(self.payload(order=1,start="2027-01-05T23:00",end="2027-01-06T01:00",qty="4"))
        cancelled=self.book(self.payload(order=1,mixer="M2",driver="D2",pump="P2",qty="4"))
        self.assertEqual(self.post(self.base+"trips/"+cancelled["id"]+"/cancel/",{"version":cancelled["version"],"reason":"Synthetic release"}).status_code,200)
        # Synthetic observed departure; no recorded return. The scheduled interval
        # ended yesterday, so a planned-only query would hide this open trip.
        Trip.objects.filter(pk=ongoing["id"]).update(departed_at=datetime(2027,1,4,21,30,tzinfo=timezone.utc),loaded_m3="4.000")
        before=(Trip.objects.count(),AuditEvent.objects.count())
        with patch("transport.timeline.schedule_now",return_value=datetime(2027,1,5,12,0,tzinfo=timezone.utc)):
            response=self.client.get(self.base+"resource-schedule/",{"day":"2027-01-05"})
            self.assertEqual(response.status_code,200,response.content)
            data=response.json()
            self.assertEqual(data["trip_count"],2)
            self.assertEqual(data["from"],"2027-01-05T00:00:00+01:00")
            by_code={r["code"]:r for r in data["resources"]}
            for code in ("M1","D1","P1"):
                rows={t["id"]:t for t in by_code[code]["trips"]}
                self.assertEqual(set(rows),{ongoing["id"],planned["id"]})
                self.assertFalse(rows[ongoing["id"]]["planned_overlap"])
                self.assertTrue(rows[ongoing["id"]]["observed_overlap"])
                self.assertTrue(rows[ongoing["id"]]["open_now"])
                self.assertTrue(rows[ongoing["id"]]["planned_end_passed"])
                self.assertTrue(rows[planned["id"]]["planned_overlap"])
                self.assertFalse(rows[planned["id"]]["observed_overlap"])
            self.assertEqual(by_code["M2"]["trips"],[])
            self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-07"}).json()["trip_count"],1)
            self.assertIn("no-store",response["Cache-Control"])
        self.assertEqual((Trip.objects.count(),AuditEvent.objects.count()),before)

    def test_daily_resource_schedule_scope_boundaries_and_limits(self):
        from unittest.mock import patch
        self.client.force_login(self.owner)
        midnight=self.book(self.payload(start="2027-01-04T22:00",end="2027-01-05T00:00"))
        self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-05"}).json()["trip_count"],0)
        self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-04"}).json()["trip_count"],1)
        dst=self.client.get(self.base+"resource-schedule/",{"day":"2027-03-28"}).json()
        self.assertEqual(dst["from"],"2027-03-28T00:00:00+01:00")
        self.assertEqual(dst["until_exclusive"],"2027-03-29T00:00:00+02:00")
        for day in ("2027-02-30","2027-1-05","2200-01-01",""):
            self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":day}).status_code,400)
        with patch("transport.timeline.MAX_TRIPS",0):
            self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-04"}).status_code,400)
        with patch("transport.timeline.MAX_RESOURCES",1):
            self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-04"}).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-05"}).status_code,200)
        self.assertEqual(self.client.get(self.other_base+"resource-schedule/",{"day":"2027-01-05"}).status_code,403)
        self.assertEqual(self.post(self.base+"resource-schedule/",{"day":"2027-01-05"}).status_code,405)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-05"}).status_code,404)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"transport",False,"Synthetic module disabled")
        self.assertEqual(self.client.get(self.base+"resource-schedule/",{"day":"2027-01-05"}).status_code,403)

    def test_grade_review_preserves_snapshot_and_unattributed_volumes(self):
        self.client.force_login(self.owner)
        customer=self.orders[0].calculation.customer
        other=create_product(self.owner,self.org,{"sku":"DEMO-C30","name":"Synthetic C30","category":"concrete","unit":"m3"})
        service=create_product(self.owner,self.org,{"sku":"DEMO-PUMP","name":"Synthetic pump","category":"pump","unit":"hod"})
        for p in (other,service):
            revise_price(self.owner,self.org,p.pk,None,{"version":0,"unit_price":"1000","reason":"Synthetic price"})
        first_id=self.orders[0].calculation.snapshot["lines"][0]["product_id"]
        data={"customer_id":str(customer.pk),"lines":[{"product_id":first_id,"quantity":"6"},
            {"product_id":str(other.pk),"quantity":"10"},{"product_id":str(service.pk),"quantity":"2"}],"mode":"default"}
        preview=process(self.owner,self.org,data)
        calc=process(self.owner,self.org,{**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
        order=create_order(self.owner,self.org,{"calculation_id":calc["id"],"plant_id":str(self.a.pk),
            "scheduled_local":"2027-01-05T08:02","address":"Synthetic private grade address"})
        order=change_order(self.owner,self.org,order.pk,{"version":1,"status":"planned","reason":"Synthetic plan"})
        trip=self.book({**self.payload(qty="8"),"order_id":str(order.pk),"order_version":order.version,"product_id":str(other.pk)})
        Trip.objects.filter(pk=trip["id"]).update(planned_product=None)
        # Change catalog display metadata after the immutable calculation was saved.
        type(other).objects.filter(pk=other.pk).update(name="Renamed synthetic C30")
        before=(Trip.objects.count(),AuditEvent.objects.count())
        response=self.client.get(self.base+"grade-review/",{"order":str(order.pk)})
        self.assertEqual(response.status_code,200,response.content)
        result=response.json()
        self.assertTrue(result["classification_complete"])
        self.assertTrue(result["grade_allocation_supported"])
        grades={g["sku"]:g for g in result["grades"]}
        self.assertEqual(set(grades),{"DEMO-C25","DEMO-C30"})
        self.assertEqual(grades["DEMO-C25"]["ordered_m3"],"6.000")
        self.assertEqual(grades["DEMO-C30"]["ordered_m3"],"10.000")
        self.assertEqual(grades["DEMO-C30"]["name"],"Synthetic C30")
        for g in grades.values():
            self.assertIsNone(g["allocated_m3"])
            self.assertIsNone(g["delivered_m3"])
            self.assertIsNone(g["remaining_m3"])
        self.assertEqual(result["unattributed"]["booked_m3"],"8.000")
        self.assertEqual(result["unattributed"]["trip_count"],1)
        self.assertNotContains(response,"Synthetic private grade address")
        self.assertNotContains(response,"unit_price")
        self.assertIn("no-store",response["Cache-Control"])
        self.assertEqual((Trip.objects.count(),AuditEvent.objects.count()),before)
        self.assertEqual(self.post(self.base+"trips/"+trip["id"]+"/cancel/",{"version":trip["version"],"reason":"Synthetic release"}).status_code,200)
        result=self.client.get(self.base+"grade-review/",{"order":str(order.pk)}).json()
        self.assertEqual(result["unattributed"]["booked_m3"],"0.000")
        self.assertEqual(result["unattributed"]["trip_count"],0)

    def test_grade_review_scope_and_bounded_result(self):
        from unittest.mock import patch
        self.client.force_login(self.staff)
        self.book()
        order=str(self.orders[0].pk)
        url=self.base+"grade-review/"
        self.assertEqual(self.client.get(url,{"order":order}).status_code,200)
        self.assertEqual(self.client.get(url,{"order":str(self.orders[2].pk)}).status_code,404)
        self.assertEqual(self.client.get(self.other_base+"grade-review/",{"order":order}).status_code,403)
        self.assertEqual(self.client.get(url,{"order":"bad"}).status_code,400)
        self.assertEqual(self.post(url,{"order":order}).status_code,405)
        with patch("transport.grade_review.MAX_TRIPS",0):
            self.assertEqual(self.client.get(url,{"order":order}).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url,{"order":order}).status_code,200)
        self.client.force_login(self.outside)
        self.assertEqual(self.client.get(url,{"order":order}).status_code,404)
        self.client.force_login(self.owner)
        set_module(self.owner,self.org,"transport",False,"Synthetic disable")
        self.assertEqual(self.client.get(url,{"order":order}).status_code,403)

    def test_explicit_grade_booking_caps_and_confirmation(self):
        self.client.force_login(self.owner)
        customer=self.orders[0].calculation.customer
        first=self.orders[0].calculation.snapshot["lines"][0]["product_id"]
        other=create_product(self.owner,self.org,{"sku":"CAP-C30","name":"Synthetic grade C30","category":"concrete","unit":"m3"})
        revise_price(self.owner,self.org,other.pk,None,{"version":0,"unit_price":"1000","reason":"Synthetic price"})
        data={"customer_id":str(customer.pk),"lines":[{"product_id":first,"quantity":"6"},{"product_id":str(other.pk),"quantity":"10"}],"mode":"default"}
        preview=process(self.owner,self.org,data)
        calc=process(self.owner,self.org,{**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
        order=create_order(self.owner,self.org,{"calculation_id":calc["id"],"plant_id":str(self.a.pk),
            "scheduled_local":"2027-01-05T08:02","address":"Synthetic address"})
        order=change_order(self.owner,self.org,order.pk,{"version":1,"status":"planned","reason":"Synthetic plan"})
        base={**self.payload(qty="6"),"order_id":str(order.pk),"order_version":order.version}
        for delta in ({},{"product_id":str(uuid4())},{"product_id":first,"quantity_m3":"7"},{"product_id":first,"order_version":999}):
            self.assertEqual(self.post(self.base+"trips/",{**base,**delta}).status_code,400)
        from catalog.models import Product
        foreign=Product.objects.create(organization=self.other,sku="FOREIGN-C",name="Synthetic foreign grade",category="concrete",unit="m3")
        service=create_product(self.owner,self.org,{"sku":"CAP-PUMP","name":"Synthetic service","category":"pump","unit":"hod"})
        for product in (foreign,service):
            self.assertEqual(self.post(self.base+"trips/",{**base,"product_id":str(product.pk)}).status_code,400)
        self.client.force_login(self.reader)
        self.assertEqual(self.post(self.base+"trips/",{**base,"product_id":first}).status_code,403)
        self.client.force_login(self.owner)
        self.assertEqual(Trip.objects.filter(order=order).count(),0)
        t=self.book({**base,"product_id":first})
        self.assertEqual(t["planned_grade"]["product_id"],first)
        later={**base,"starts_local":"2027-01-05T10:00","ends_local":"2027-01-05T12:00","quantity_m3":"8"}
        self.assertEqual(self.post(self.base+"trips/",{**later,"product_id":first}).status_code,400)
        # Simulate a pre-migration reservation: no automatic historical attribution.
        Trip.objects.filter(pk=t["id"]).update(planned_product=None)
        self.assertEqual(self.post(self.base+"trips/",{**later,"product_id":str(other.pk)}).status_code,400)
        self.assertEqual(self.post(self.base+"trips/"+t["id"]+"/cancel/",{"version":t["version"],"reason":"Synthetic release"}).status_code,200)
        first_trip=self.book({**base,"product_id":first})
        self.book({**later,"product_id":str(other.pk)})
        confirm=self.order_base+str(order.pk)+"/confirmation/"
        self.assertEqual(self.post(confirm,{"version":order.version,"confirmed":True,"reason":"Synthetic confirmation"}).status_code,400)
        self.book({**later,"product_id":str(other.pk),"quantity_m3":"2","starts_local":"2027-01-05T12:00","ends_local":"2027-01-05T14:00"})
        review=self.client.get(self.base+"grade-review/",{"order":str(order.pk)}).json()
        self.assertEqual([g["remaining_m3"] for g in review["grades"]],["0.000","0.000"])
        self.assertEqual(review["unattributed"]["trip_count"],0)
        self.assertEqual(self.post(confirm,{"version":order.version,"confirmed":True,"reason":"Synthetic confirmation"}).status_code,200)
        self.assertTrue(AuditEvent.objects.filter(action="transport.trip_created",object_id=first_trip["id"],after__planned_product_id=first).exists())
        from production.models import ProductionJob,MaterialReservation
        from inventory.models import Movement
        counts=lambda:(ProductionJob.objects.count(),MaterialReservation.objects.count(),Movement.objects.count())
        operational=counts()
        departure=self.execute(first_trip,"depart","2027-01-05T08:30",loaded_m3="5")
        self.assertEqual(departure.status_code,200,departure.content)
        delivered=self.execute(departure.json(),"deliver","2027-01-05T09:00",delivered_m3="4")
        self.assertEqual(delivered.status_code,200,delivered.content)
        returned=self.execute(delivered.json(),"return","2027-01-05T09:30")
        self.assertEqual(returned.status_code,200,returned.content)
        review=self.client.get(self.base+"grade-review/",{"order":str(order.pk)}).json()
        by_id={g["product_id"]:g for g in review["grades"]}
        self.assertEqual(by_id[first]["remaining_m3"],"2.000")
        self.assertEqual(by_id[first]["delivered_m3"],"4.000")
        self.assertEqual(by_id[str(other.pk)]["remaining_m3"],"0.000")
        order.refresh_from_db()
        repair={**base,"order_version":order.version,"quantity_m3":"2","starts_local":"2027-01-05T14:00","ends_local":"2027-01-05T16:00"}
        self.assertEqual(self.post(self.base+"trips/",{**repair,"product_id":str(other.pk)}).status_code,400)
        self.book({**repair,"product_id":first})
        self.assertEqual(counts(),operational)

    def test_single_grade_old_payload_assigns_new_trip_only(self):
        self.client.force_login(self.owner)
        t=self.book()
        key=self.orders[0].calculation.snapshot["lines"][0]["product_id"]
        self.assertEqual(t["planned_grade"]["product_id"],key)
        Trip.objects.filter(pk=t["id"]).update(planned_product=None)
        later=self.book(self.payload(start="2027-01-05T10:00",end="2027-01-05T12:00"))
        self.assertEqual(later["planned_grade"]["product_id"],key)
        review=self.client.get(self.base+"grade-review/",{"order":str(self.orders[0].pk)}).json()
        self.assertEqual(review["unattributed"]["booked_m3"],"8.000")
        self.assertEqual(review["grades"][0]["allocated_m3"],"8.000")
        self.assertIsNone(review["grades"][0]["remaining_m3"])
        self.assertIsNone(Trip.objects.get(pk=t["id"]).planned_product_id)

class GradeAllocationTransactionTests(TransactionTestCase):
    def setUp(self):
        # Reuse the same isolated synthetic setup, but outside TestCase's
        # wrapping transaction so independent PostgreSQL connections see it.
        TransportTests.setUpTestData.__func__(type(self))
        first=self.orders[0].calculation.snapshot["lines"][0]["product_id"]
        other=create_product(self.owner,self.org,{"sku":"RACE-C30","name":"Synthetic race concrete","category":"concrete","unit":"m3"})
        revise_price(self.owner,self.org,other.pk,None,{"version":0,"unit_price":"1000","reason":"Synthetic race price"})
        data={"customer_id":str(self.orders[0].calculation.customer_id),"lines":[
            {"product_id":first,"quantity":"6"},{"product_id":str(other.pk),"quantity":"10"}],"mode":"default"}
        preview=process(self.owner,self.org,data)
        calc=process(self.owner,self.org,{**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
        order=create_order(self.owner,self.org,{"calculation_id":calc["id"],"plant_id":str(self.a.pk),
            "scheduled_local":"2027-01-05T08:02","address":"Synthetic race address"})
        self.order=change_order(self.owner,self.org,order.pk,{"version":1,"status":"planned","reason":"Synthetic race plan"})
        self.first=first

    def payload(self,mixer,driver):
        return {"order_id":str(self.order.pk),"order_version":self.order.version,
            "product_id":self.first,"mixer_id":str(self.resources[mixer].pk),
            "driver_id":str(self.resources[driver].pk),"pump_id":"",
            "starts_local":"2027-01-05T08:00","ends_local":"2027-01-05T10:00","quantity_m3":"4"}

    def test_concurrent_distinct_resources_cannot_overbook_grade(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections, close_old_connections
        from django.core.exceptions import ValidationError
        from .services import create_trip
        gate=Barrier(2)
        def reserve(actor_id,payload):
            close_old_connections()
            try:
                actor=get_user_model().objects.get(pk=actor_id)
                gate.wait(timeout=15)
                try:
                    trip=create_trip(actor,self.org,str(self.a.pk),payload)
                    return ("created",str(trip.pk))
                except ValidationError as exc:
                    return ("rejected",str(exc))
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            one=pool.submit(reserve,self.owner.pk,self.payload("M1","D1"))
            two=pool.submit(reserve,self.staff.pk,self.payload("M2","D2"))
            results=[one.result(timeout=30),two.result(timeout=30)]
        self.assertEqual(sorted(r[0] for r in results),["created","rejected"])
        self.assertIn("objednaný objem tohoto druhu",next(r[1] for r in results if r[0]=="rejected"))
        self.assertEqual(Trip.objects.filter(order=self.order).count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="transport.trip_created").count(),1)
        self.assertEqual(str(Trip.objects.get(order=self.order).planned_product_id),self.first)

    def test_concurrent_edits_cannot_both_allocate_the_same_grade(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.core.exceptions import ValidationError
        from django.db import connections, close_old_connections
        from .services import create_trip, edit_trip

        other = next(line["product_id"] for line in self.order.calculation.snapshot["lines"]
            if line["product_id"] != self.first)
        # The two original reservations fit the second grade, but moving both
        # to the first grade would exceed its six cubic meters.
        payloads = [self.payload("M1", "D1"), self.payload("M2", "D2")]
        trips = [create_trip(self.owner, self.org, str(self.a.pk),
            {**payload, "product_id": other}) for payload in payloads]
        gate = Barrier(2)

        def change(actor_id, trip, payload):
            close_old_connections()
            try:
                actor = get_user_model().objects.get(pk=actor_id)
                gate.wait(timeout=15)
                fields = {key: value for key, value in payload.items() if key != "order_id"}
                try:
                    edit_trip(actor, self.org, self.a.pk, trip.pk,
                        {**fields, "version": trip.version, "reason": "Synthetic concurrent change"})
                except ValidationError as exc:
                    return str(exc)
                return "changed"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(change, self.owner.pk, trips[0], payloads[0])
            two = pool.submit(change, self.staff.pk, trips[1], payloads[1])
            results = [one.result(timeout=30), two.result(timeout=30)]
        self.assertEqual(results.count("changed"), 1, results)
        self.assertIn("objednaný objem tohoto druhu", next(result for result in results if result != "changed"))
        self.assertEqual(Trip.objects.filter(order=self.order, planned_product_id=self.first, version=2).count(), 1)
        self.assertEqual(Trip.objects.filter(order=self.order, planned_product_id=other, version=1).count(), 1)
        self.assertEqual(AuditEvent.objects.filter(action="transport.trip_changed").count(), 1)

    def test_upgrade_preserves_existing_unassigned_trip(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        from orders.services import schedule
        # Only the disposable PostgreSQL test DB is migrated backwards.
        old=("transport","0003_return_observation")
        new=("transport","0004_trip_planned_product")
        executor=MigrationExecutor(connection)
        try:
            executor.migrate([old])
            historical=executor.loader.project_state([old]).apps.get_model("transport","Trip")
            trip=historical.objects.create(order_id=self.order.pk,mixer_id=self.resources["M1"].pk,
                driver_id=self.resources["D1"].pk,starts_at=schedule("2027-01-05T08:00",self.a),
                ends_at=schedule("2027-01-05T10:00",self.a),quantity_m3="4.000",created_by_id=self.owner.pk)
            original=historical.objects.values().get(pk=trip.pk)
        finally:
            MigrationExecutor(connection).migrate([new])
        restored=Trip.objects.values().get(pk=trip.pk)
        self.assertIsNone(restored.pop("planned_product_id"))
        self.assertEqual(restored,original)

