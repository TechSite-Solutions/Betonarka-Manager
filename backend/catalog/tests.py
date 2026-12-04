from django.contrib.auth import get_user_model
from django.db import DatabaseError, transaction
from django.test import TestCase, Client
from core.services import create_organization, add_member, set_module
from core.models import AuditEvent
from crm.services import create_customer
from .models import Product, PriceRevision

class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.owner=User.objects.create_user(username="catalog-owner")
        cls.foreign=User.objects.create_user(username="catalog-foreign")
        cls.reader=User.objects.create_user(username="catalog-reader")
        cls.pricer=User.objects.create_user(username="catalog-pricer")
        cls.org=create_organization(cls.owner,"Synthetic A")
        cls.other=create_organization(cls.foreign,"Synthetic B")
        for org,owner in [(cls.org,cls.owner),(cls.other,cls.foreign)]:
            for module in ["crm","catalog","pricing"]:
                set_module(owner,org,module,True,"Test enable")
        add_member(cls.owner,cls.org,cls.reader,permissions=["catalog.view","audit.view"])
        add_member(cls.owner,cls.org,cls.pricer,permissions=["catalog.view","pricing.view","pricing.write"])
        cls.customer=create_customer(cls.owner,cls.org,{"kind":"company","name":"Synthetic customer"})
        cls.other_customer=create_customer(cls.foreign,cls.other,{"kind":"company","name":"Foreign synthetic customer"})
        cls.base=f"/api/v1/organizations/{cls.org.pk}/products/"
        cls.other_base=f"/api/v1/organizations/{cls.other.pk}/products/"
        cls.values={"sku":"DEMO-C25","name":"C25/30 DEMO","category":"concrete","unit":"m3"}

    def post(self,url,data,client=None):
        return (client or self.client).post(url,data,content_type="application/json")

    def create(self):
        self.client.force_login(self.owner)
        response=self.post(self.base,self.values)
        self.assertEqual(response.status_code,201,response.content)
        return response.json()

    def revise(self,url,version,price):
        return self.post(url,{"version":version,"unit_price":price,"reason":"Synthetic price test"})

    def test_product_create_search_version_archive_and_stable_unit(self):
        p=self.create()
        url=self.base+p["id"]+"/"
        self.assertEqual(self.post(self.base,{**self.values,"sku":"demo-c25"}).status_code,400)
        self.assertEqual(self.client.get(self.base,{"q":"C25"}).json()["products"][0]["id"],p["id"])
        update={**p,"name":"Renamed demo","active":False,"reason":"Archive test"}
        self.assertEqual(self.post(url,{**update,"unit":"t"}).status_code,400)
        self.assertEqual(self.post(url,update).status_code,200)
        self.assertEqual(self.post(url,update).status_code,400)
        self.assertEqual(self.client.get(self.base).json()["products"],[])
        self.assertEqual(len(self.client.get(self.base,{"archived":"1"}).json()["products"]),1)
        self.assertTrue(AuditEvent.objects.filter(organization=self.org,action="product.changed").exists())

    def test_product_filters_apply_before_pagination(self):
        target=self.create()
        Product.objects.bulk_create([
            Product(organization=self.org,sku=f"DEMO-M{i}",name=f"AA material {i}",category="material",unit="t")
            for i in range(51)
        ]+[
            Product(organization=self.org,sku="DEMO-C-KS",name="AA test concrete",category="concrete",unit="ks"),
            Product(organization=self.other,sku="DEMO-C-F",name="AA foreign concrete",category="concrete",unit="m3"),
        ])
        self.assertTrue(self.client.get(self.base).json()["has_next"])
        filtered=self.client.get(self.base,{"category":"concrete","unit":"m3"})
        self.assertEqual(filtered.status_code,200)
        self.assertEqual(filtered.json()["products"],[target])
        self.assertFalse(filtered.json()["has_next"])
        self.assertEqual(self.client.get(self.base,{"category":"invalid"}).status_code,400)
        self.assertEqual(self.client.get(self.base,{"unit":"invalid"}).status_code,400)

    def test_base_override_withdraw_and_zero_price(self):
        p=self.create()
        base=self.base+p["id"]+"/prices/"
        individual=base+str(self.customer.pk)+"/"
        self.assertEqual(self.client.get(base).json()["source"],"unpriced")
        self.assertEqual(self.revise(base,0,"3000.00").status_code,201)
        self.assertEqual(self.client.get(individual).json()["source"],"base")
        self.assertEqual(self.revise(individual,0,"2850.50").status_code,201)
        self.assertEqual(self.revise(base,1,"3200.00").status_code,201)
        result=self.client.get(individual).json()
        self.assertEqual(result["source"],"individual")
        self.assertEqual(result["effective"]["unit_price"],"2850.50")
        self.assertEqual(self.revise(individual,1,"0").status_code,201)
        self.assertEqual(self.client.get(individual).json()["effective"]["unit_price"],"0.00")
        self.assertEqual(self.revise(individual,2,None).status_code,201)
        result=self.client.get(individual).json()
        self.assertEqual(result["source"],"base")
        self.assertEqual(result["effective"]["unit_price"],"3200.00")
        self.assertEqual(result["history"][2]["unit_price"],"2850.50")
        self.assertEqual(self.revise(base,1,"4000").status_code,400)

    def test_validation_permissions_tenant_and_audit(self):
        p=self.create()
        base=self.base+p["id"]+"/prices/"
        for value in ["-1","NaN","1.001",12.5,"10000000000.00"]:
            self.assertEqual(self.revise(base,0,value).status_code,400)
        self.assertEqual(self.revise(base+str(self.other_customer.pk)+"/",0,"1").status_code,404)
        self.assertEqual(self.revise(base,0,"1234.56").status_code,201)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(base).status_code,403)
        self.assertEqual(self.revise(base,1,"1").status_code,403)
        self.assertNotContains(self.client.get(self.base),"1234.56")
        self.assertNotContains(self.client.get(f"/api/v1/organizations/{self.org.pk}/audit/"),"1234.56")
        self.client.force_login(self.pricer)
        self.assertEqual(self.client.get(base).status_code,200)
        self.assertEqual(self.client.get(base+str(self.customer.pk)+"/").status_code,403)
        self.client.force_login(self.foreign)
        self.assertEqual(self.client.get(base).status_code,404)
        self.assertEqual(self.client.get(self.other_base+p["id"]+"/prices/").status_code,404)

    def test_module_disable_csrf_and_append_only(self):
        p=self.create()
        base=self.base+p["id"]+"/prices/"
        self.assertEqual(self.revise(base,0,"100").status_code,201)
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(self.post(base,{"version":1,"unit_price":"200","reason":"test"},c).status_code,403)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                PriceRevision.objects.filter(product_id=p["id"]).update(unit_price=200)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                PriceRevision.objects.filter(product_id=p["id"]).delete()
        set_module(self.owner,self.org,"pricing",False,"Disable prices")
        self.assertEqual(self.client.get(base).status_code,403)
        self.assertTrue(PriceRevision.objects.filter(product_id=p["id"]).exists())
        set_module(self.owner,self.org,"catalog",False,"Disable catalog")
        self.assertEqual(self.client.get(self.base).status_code,403)
        self.assertTrue(Product.objects.filter(pk=p["id"]).exists())
