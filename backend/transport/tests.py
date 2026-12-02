from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import TestCase,Client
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
        for plant in [cls.a,cls.a,cls.b]:
            calc=process(cls.owner,cls.org,{**values,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
            order=create_order(cls.owner,cls.org,{"calculation_id":calc["id"],"plant_id":str(plant.pk),
                "scheduled_local":"2027-01-05T08:00","address":"Synthetic address"})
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
