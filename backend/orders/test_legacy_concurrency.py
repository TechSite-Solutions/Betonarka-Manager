"""Real PostgreSQL connections exercise the organization-lock/idempotency boundary."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from django.core.exceptions import ValidationError
from django.db import close_old_connections,connections,connection
from django.test import TransactionTestCase
from core.models import AuditEvent
from catalog.models import Calculation
from . import tests as order_test_fixtures
from .models import LegacySource,LegacyDraftOrigin,Order
from .legacy_sources import register
from .legacy_draft import transfer
from .services import create_dispatch_order
from catalog.calculation import process


class LegacyConcurrencyTests(TransactionTestCase):
    def setUp(self):
        order_test_fixtures.OrderTests.setUpTestData.__func__(type(self))

    def race(self,operation,payloads):
        barrier=Barrier(2)
        def worker(data):
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                barrier.wait(timeout=10)
                try:
                    result,created=operation(self.owner,self.org,data)
                    return result,created
                except ValidationError:
                    return None,False
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures=[executor.submit(worker,data) for data in payloads]
            return [future.result(timeout=30) for future in futures]

    def test_concurrent_source_registration_replay_and_duplicate_label(self):
        data={"label":"Synthetic concurrent planner","existing_namespace":None,"request_id":str(uuid4()),
            "reason":"Synthetic concurrent registration","confirm_identity":True}
        results=self.race(register,[data,data])
        self.assertEqual(sorted(created for _,created in results),[False,True])
        self.assertEqual(results[0][0],results[1][0])
        self.assertEqual(LegacySource.objects.count(),1)
        self.assertEqual(AuditEvent.objects.filter(action="order.legacy_source_registered").count(),1)
        other={**data,"label":"Synthetic different planner","request_id":str(uuid4())}
        results=self.race(register,[other,{**other,"request_id":str(uuid4())}])
        self.assertEqual(sum(result is not None for result,_ in results),1)
        self.assertEqual(LegacySource.objects.count(),2)

    def test_distinct_order_requests_cannot_claim_same_minute(self):
        preview=process(self.owner,self.org,self.calc_data)
        data={"plant_id":str(self.a.pk),"scheduled_local":"2027-01-05T20:00","address":"Synthetic site"}
        payload={"customer_id":str(self.customer.pk),"product_id":str(self.product.pk),"quantity":"2.5",
            "phone":"000000001","fingerprint":preview["fingerprint"]}
        requests=[{**data,"dispatch":{**payload,"request_id":str(uuid4())}} for _ in range(2)]
        results=self.race(create_dispatch_order,requests)
        self.assertEqual(sorted(created for _,created in results),[False,True])
        self.assertEqual((Order.objects.count(),Calculation.objects.count()),(1,1))

    def test_concurrent_import_creates_one_draft_and_origin(self):
        data=order_test_fixtures.OrderTests.legacy_draft_payload(self)
        preview,_=transfer(self.owner,self.org,data)
        save={**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())}
        results=self.race(transfer,[save,save])
        self.assertEqual(results[0][0],results[1][0])
        self.assertEqual(sorted(created for _,created in results),[False,True])
        self.assertEqual((Order.objects.count(),Calculation.objects.count(),LegacyDraftOrigin.objects.count()),(1,1,1))
        self.assertEqual(AuditEvent.objects.filter(action="order.legacy_draft_created").count(),1)
