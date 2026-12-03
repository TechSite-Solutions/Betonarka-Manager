"""Isolated synthetic Chromium acceptance. Explicit test label only; no production DB."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import urlopen
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import LiveServerTestCase, override_settings
from playwright.sync_api import sync_playwright, expect
from catalog.models import Calculation
from catalog.services import create_product, revise_price
from core.models import AuditEvent
from core.services import create_organization, create_plant, set_module
from crm.services import create_customer
from inventory.models import Movement
from production.models import ProductionJob, MaterialReservation
from transport.models import Trip
from .models import LegacySource, LegacyDraftOrigin, Order


# LiveServerTestCase wraps WSGI in static/media handlers even though Vite serves
# the UI. Explicit string URL prefixes prevent urlparse(None) from returning
# bytes paths, which cannot be compared to the decoded WSGI request path.
@override_settings(
    SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False,
    STATIC_URL="/__browser_test_static__/", MEDIA_URL="/__browser_test_media__/",
)
class LegacyBrowserAcceptance(LiveServerTestCase):
    host = "127.0.0.1"
    ui = "http://127.0.0.1:5173"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        frontend = Path(__file__).resolve().parents[2] / "frontend"
        log = tempfile.TemporaryFile(mode="w+b")
        cls.addClassCleanup(log.close)
        proc = subprocess.Popen(
            ["node", "node_modules/vite/bin/vite.js", "--config",
             "tests/browser/vite.config.mjs"],
            cwd=frontend, env={**os.environ, "BROWSER_TEST_BACKEND": cls.live_server_url},
            stdout=log, stderr=subprocess.STDOUT,
        )
        def stop():
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=10)
        cls.addClassCleanup(stop)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and proc.poll() is None:
            try:
                with urlopen(cls.ui + "/api/v1/health/", timeout=2) as response:
                    if response.status == 200:
                        return
            except OSError:
                time.sleep(0.3)
        log.seek(0)
        raise RuntimeError("Browser test server did not start: " + log.read().decode(errors="replace")[-4000:])

    def setUp(self):
        self.password = str(uuid4()) + "Aa!"
        self.owner = get_user_model().objects.create_user(username="synthetic-browser-owner", password=self.password)
        self.org = create_organization(self.owner, "Synthetic browser organization")
        self.plant = create_plant(self.owner, self.org, "Synthetic browser plant")
        for module in ("crm", "catalog", "pricing", "orders"):
            set_module(self.owner, self.org, module, True, "Synthetic browser fixture")
        self.customer = create_customer(self.owner, self.org, {"kind":"company", "name":"Synthetic browser customer"})
        self.product = create_product(self.owner, self.org, {"sku":"BROWSER-C25", "name":"Synthetic browser concrete", "category":"concrete", "unit":"m3"})
        revise_price(self.owner, self.org, self.product.pk, None, {"version":0, "unit_price":"3000", "reason":"Synthetic browser price"})
        self.base = self.ui + f"/api/v1/organizations/{self.org.pk}/orders/"

    def db_read(self, operation):
        # Playwright's sync API owns an asyncio loop on the browser thread.
        # Use a normal synchronous DB connection in a separate worker; never
        # disable Django's async-safety checks. Return materialized data only.
        def worker():
            try:
                return operation()
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(worker).result(timeout=30)

    def counts(self):
        return self.db_read(lambda: tuple(model.objects.count() for model in
            (LegacySource, Order, Calculation, LegacyDraftOrigin, Trip, ProductionJob, MaterialReservation, Movement)))

    def audit_count(self, action):
        return self.db_read(lambda: AuditEvent.objects.filter(action=action).count())

    def origin_state(self, order_id):
        def read():
            origin = LegacyDraftOrigin.objects.select_related("order").get(order_id=order_id)
            return origin.order.status, str(origin.namespace), origin.source_key
        return self.db_read(read)

    def test_registered_source_and_draft_interrupted_response_cancel(self):
        raw_id = "synthetic-private-row-id-B01"
        sentinel = "synthetic-unrelated-sentinel-B01"
        row = {"id":raw_id, "customer":"Synthetic legacy customer", "concrete":"C25/30",
               "date":"2028-02-29", "time":"08:30", "quantity":2.5,
               "status":"new", "pumpType":"none", "fraction":""}
        backup = {"version":3, "orders":[row,{**row,"id":sentinel,"customer":sentinel,"time":"10:30","status":"done"}],
                  "tasks":[],"goals":[],"notes":[],"dailyNotes":{},"weeklyNotes":{},"weeklyChecklist":{}}
        digest = hashlib.sha256(raw_id.encode()).hexdigest()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo", exact=True).fill(self.password)
                page.get_by_role("button", name="Přihlásit se", exact=True).click()
                orders = page.locator("section.crm").filter(has=page.get_by_role("heading",name="Objednávky",exact=True))
                open_backup = orders.get_by_role("button",name="Zkontrolovat zálohu starého plánovače")
                expect(open_backup).to_be_visible()
                outgoing = []
                page.on("request", lambda req: outgoing.append((req.url, req.post_data or "")))
                open_backup.click()
                orders.locator('input[type="file"]').set_input_files({
                    "name":"synthetic-v3.json", "mimeType":"application/json",
                    "buffer":json.dumps(backup).encode(),
                })
                first = orders.get_by_role("row").filter(has_text="Synthetic legacy customer")
                expect(first).to_be_visible()
                self.assertFalse(any(raw_id in url+body or sentinel in url+body for url,body in outgoing))
                self.assertEqual(self.counts(), (0,0,0,0,0,0,0,0))
                print("B01: local preview and initial DB counts checked", flush=True)
                first.get_by_role("button",name="Prověřit přiřazení").click()
                mapping = orders.get_by_role("heading",name="Ruční přiřazení řádku 1",exact=True).locator("xpath=..")
                expect(mapping).to_be_visible()
                plant_select = mapping.locator(":scope > form").get_by_role("combobox")
                expect(plant_select).to_have_count(1)
                expect(plant_select).to_be_visible()
                plant_select.select_option(value=str(self.plant.pk))
                expect(plant_select).to_have_value(str(self.plant.pk))
                mapping.get_by_label("Vyhledat zákazníka").fill("Synthetic browser customer")
                mapping.get_by_role("button",name="Hledat zákazníka").click()
                mapping.get_by_role("button",name="Synthetic browser customer",exact=False).click()
                mapping.get_by_label("Vyhledat beton").fill("BROWSER-C25")
                mapping.get_by_role("button",name="Hledat beton").click()
                mapping.get_by_role("button",name="BROWSER-C25 · Synthetic browser concrete").click()
                mapping.get_by_role("checkbox",name="Potvrzuji pouze kontrolu",exact=False).check()
                mapping.get_by_role("button",name="Prověřit cenu a možné duplicity").click()
                transfer = orders.get_by_role("heading",name="Převod jediného řádku do rozpracované objednávky").locator("xpath=..")
                picker = transfer.get_by_role("heading",name="Zdroj původního plánovače").locator("xpath=..")
                print("Mapping review: transfer section visible", flush=True)
                picker.get_by_role("button",name="Registrovat jiný původní plánovač").click()
                picker.get_by_label("Název zdroje (bez osobních údajů)").fill("Synthetic browser source")
                picker.get_by_label("Důvod registrace").fill("Synthetic identity review")
                register = picker.get_by_role("button",name="Potvrdit registraci zdroje")
                expect(register).to_be_disabled()
                picker.get_by_role("checkbox").check()
                with page.expect_response(lambda r:r.url==self.base+"legacy-sources/" and r.request.method=="POST") as registration:
                    register.click()
                self.assertEqual(registration.value.status,201)
                source = registration.value.json()
                source_select = picker.get_by_role("combobox")
                expect(source_select).to_have_count(1)
                expect(source_select).to_have_value(source["namespace"])
                self.assertEqual(self.counts(), (1,0,0,0,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_source_registered"),1)
                print("B02: source registered and DB/audit counts checked", flush=True)

                transfer.get_by_label("Ověřená adresa dodání").fill("Synthetic reviewed address")
                transfer.get_by_label("Důvod převodu",exact=False).fill("Synthetic transfer review")
                transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False).check()
                before = self.counts()
                with page.expect_response(lambda r:r.url==self.base+"legacy-draft/" and r.request.method=="POST") as prepared:
                    transfer.get_by_role("button",name="Připravit náhled převodu").click()
                self.assertEqual(prepared.value.status,200)
                preview = prepared.value.json()
                self.assertFalse(preview["persisted"])
                self.assertEqual(preview["current_net_total"],"7500.00")
                self.assertEqual(prepared.value.request.post_data_json,{
                    "action":"preview","namespace":source["namespace"],"source_key":digest,
                    "plant_id":str(self.plant.pk),"customer_id":str(self.customer.pk),
                    "product_id":str(self.product.pk),"quantity":"2.5","scheduled_local":"2028-02-29T08:30",
                    "address":"Synthetic reviewed address","reason":"Synthetic transfer review",
                    "confirm_concrete_only":True,
                })
                self.assertEqual(preview["customer_name"],self.customer.name)
                self.assertEqual(preview["product_name"],self.product.name)
                self.assertEqual(preview["scheduled_local"],"2028-02-29T08:30")
                self.assertEqual(preview["delivery"],{
                    "site_id":None,"site_name":"","address":"Synthetic reviewed address",
                    "contact_id":None,"contact_name":self.customer.name,"phone":self.customer.phone,
                    "email":self.customer.email,
                })
                self.assertEqual(self.counts(),before)
                print("B07: reviewed preview, hash and no-write counts checked", flush=True)
                save = transfer.get_by_role("button",name="Potvrdit vytvoření rozpracované objednávky")
                expect(save).to_be_visible()

                # Forward the request to the real server, assert committed response,
                # then lose ONLY the browser delivery. Retry the untouched form.
                intercepted = []
                pending = []
                def lose_response(route):
                    if route.request.method!="POST" or route.request.post_data_json.get("action")!="save":
                        route.continue_()
                        return
                    pending.append(route)
                page.route(self.base+"legacy-draft/",lose_response)
                save.scroll_into_view_if_needed()
                bounds=save.bounding_box()
                self.assertIsNotNone(bounds)
                page.mouse.dblclick(bounds["x"]+bounds["width"]/2,bounds["y"]+bounds["height"]/2,delay=30)
                expect(save).to_be_disabled()
                expect(transfer.get_by_label("Ověřená adresa dodání")).to_be_disabled()
                expect(source_select).to_be_disabled()
                self.assertEqual(len(pending),1)
                self.assertEqual(self.counts(),(1,0,0,0,0,0,0,0))
                # Deliver the held request to Django, then discard only the committed response.
                route=pending[0]
                response=route.fetch()
                intercepted.append((response.status,response.json(),route.request.post_data_json))
                route.abort("connectionreset")
                expect(transfer.get_by_role("alert")).to_be_visible()
                self.assertEqual(len(pending),1)
                print("B10: physical double-click sends one request; controls disabled while busy",flush=True)
                expect(save).to_be_enabled()
                self.assertEqual(len(intercepted),1)
                status, result, payload = intercepted[0]
                self.assertEqual(status,201)
                self.assertEqual(result["status"],"draft")
                self.assertEqual(self.counts(),(1,1,1,1,0,0,0,0))
                page.unroute(self.base+"legacy-draft/",lose_response)
                with page.expect_response(lambda r:r.url==self.base+"legacy-draft/" and r.request.method=="POST") as retry:
                    save.click()
                self.assertEqual(retry.value.status,200)
                self.assertEqual(retry.value.request.post_data_json,payload)
                self.assertEqual(retry.value.json(),result)
                expect(transfer.get_by_role("status")).to_contain_text(result["order_id"])
                self.assertEqual(self.counts(),(1,1,1,1,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_draft_created"),1)
                self.assertFalse(any(raw_id in url+body or sentinel in url+body for url,body in outgoing))

                def saved_state():
                    order=Order.objects.select_related("calculation").get(pk=result["order_id"])
                    origin=LegacyDraftOrigin.objects.get(order=order)
                    audits=list(AuditEvent.objects.filter(action__in=[
                        "order.legacy_source_registered","order.legacy_draft_created"
                    ]).values("action","before","after","reason"))
                    return {
                        "status":order.status,"confirmed":order.confirmed_at,
                        "calculation_customer":str(order.calculation.customer_id),
                        "calculation_total":order.calculation.snapshot["total"],
                        "address":order.delivery["address"],
                        "namespace":str(origin.namespace),"key":origin.source_key,
                        "author":str(origin.author_id),"audit":audits,
                    }
                state=self.db_read(saved_state)
                self.assertEqual(state["status"],"draft")
                self.assertIsNone(state["confirmed"])
                self.assertEqual(state["calculation_customer"],str(self.customer.pk))
                self.assertEqual(state["calculation_total"],"7500.00")
                self.assertEqual(state["address"],"Synthetic reviewed address")
                self.assertEqual(state["namespace"],source["namespace"])
                self.assertEqual(state["key"],digest)
                self.assertEqual(state["author"],str(self.owner.pk))
                self.assertEqual(len(state["audit"]),2)
                audit_text=json.dumps(state["audit"],default=str)
                self.assertNotIn(raw_id,audit_text)
                self.assertNotIn(sentinel,audit_text)
                self.assertNotIn("Synthetic reviewed address",audit_text)
                print("B07/B09/B14: exact preview payload, saved calculation, draft and redacted audit checked",flush=True)
                print("B09/B10: draft committed, lost response and replay checked", flush=True)
                page.reload()
                order_button = orders.locator("aside.crm-directory button.crm-person").filter(has_text=self.customer.name)
                order_button.click()
                detail = orders.locator("article.crm-card")
                expect(detail.get_by_role("heading",name="Původ převedené objednávky")).to_be_visible()
                expect(detail.get_by_text("Zdroj: Synthetic browser source",exact=True)).to_be_visible()
                detail.get_by_role("button",name="Upravit termín / stav").click()
                status_select = detail.locator(":scope > form").get_by_role("combobox")
                expect(status_select).to_have_count(1)
                status_select.select_option(value="cancelled")
                expect(status_select).to_have_value("cancelled")
                detail.get_by_label("Důvod změny").fill("Synthetic cancellation")
                with page.expect_response(lambda r:r.url==self.base+result["order_id"]+"/" and r.request.method=="POST") as cancelled:
                    detail.get_by_role("button",name="Uložit",exact=True).click()
                self.assertEqual(cancelled.value.status,200)
                self.assertEqual(cancelled.value.json()["status"],"cancelled")
                expect(detail.get_by_role("heading",name="Původ převedené objednávky")).to_be_visible()
                expect(detail.get_by_text("Zdroj: Synthetic browser source",exact=True)).to_be_visible()
                self.assertEqual(self.origin_state(result["order_id"]),
                                 ("cancelled", source["namespace"], digest))
                # Same real authenticated browser session/CSRF; no synthetic login bypass.
                csrf = next(c["value"] for c in page.context.cookies() if c["name"]=="csrftoken")
                headers={"X-CSRFToken":csrf,"Origin":self.ui}
                exact = page.request.post(self.base+"legacy-draft/",data=payload,headers=headers)
                self.assertEqual(exact.status,200)
                self.assertEqual(exact.json()["status"],"cancelled")
                duplicate = page.request.post(self.base+"legacy-draft/",data={**payload,"request_id":str(uuid4())},headers=headers)
                self.assertEqual(duplicate.status,400)
                new_preview = {k:v for k,v in payload.items() if k not in ("fingerprint","request_id")}
                new_preview["action"]="preview"
                self.assertEqual(page.request.post(self.base+"legacy-draft/",data=new_preview,headers=headers).status,400)
                self.assertEqual(self.counts(),(1,1,1,1,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_draft_created"),1)
                # Another backup of the same stable identity, with a different
                # term so the ordinary same-time candidate check does not mask it.
                page.reload()
                open_backup.click()
                different_backup={**backup,"orders":[{**row,"time":"09:30"}]}
                orders.locator('input[type="file"]').set_input_files({
                    "name":"synthetic-after-cancellation.json","mimeType":"application/json",
                    "buffer":json.dumps(different_backup).encode(),
                })
                first.get_by_role("button",name="Prověřit přiřazení").click()
                mapping.locator(":scope > form").get_by_role("combobox").select_option(value=str(self.plant.pk))
                mapping.get_by_label("Vyhledat zákazníka").fill("Synthetic browser customer")
                mapping.get_by_role("button",name="Hledat zákazníka").click()
                mapping.get_by_role("button",name="Synthetic browser customer",exact=False).click()
                mapping.get_by_label("Vyhledat beton").fill("BROWSER-C25")
                mapping.get_by_role("button",name="Hledat beton").click()
                mapping.get_by_role("button",name="BROWSER-C25 · Synthetic browser concrete").click()
                mapping.get_by_role("checkbox",name="Potvrzuji pouze kontrolu",exact=False).check()
                mapping.get_by_role("button",name="Prověřit cenu a možné duplicity").click()
                source_select.select_option(value=source["namespace"])
                transfer.get_by_label("Ověřená adresa dodání").fill("Synthetic reviewed address")
                transfer.get_by_label("Důvod převodu",exact=False).fill("Synthetic second backup review")
                transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False).check()
                with page.expect_response(lambda r:r.url==self.base+"legacy-draft/" and r.request.method=="POST") as blocked:
                    transfer.get_by_role("button",name="Připravit náhled převodu").click()
                self.assertEqual(blocked.value.status,400)
                expect(transfer.locator(":scope > [role=alert]")).to_contain_text("již byl převeden")
                expect(save).to_have_count(0)
                self.assertEqual(self.counts(),(1,1,1,1,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_draft_created"),1)
                print("B12/B14: cancellation, distinct-backup UI rejection and final DB counts checked",flush=True)
            finally:
                browser.close()

    def test_source_registration_interrupted_response_and_selection_reset(self):
        # A distinct registered identity is available for testing source switching.
        from .legacy_sources import register as register_source
        alternate, _ = register_source(self.owner, self.org, {
            "label":"Synthetic alternate source", "reason":"Synthetic fixture",
            "existing_namespace":None, "request_id":str(uuid4()), "confirm_identity":True,
        })
        row = {"id":"synthetic-source-replay-row", "customer":"Synthetic legacy customer",
               "concrete":"C25/30", "date":"2028-02-29", "time":"08:30",
               "quantity":2.5, "status":"new", "pumpType":"none", "fraction":""}
        backup = {"version":3, "orders":[row], "tasks":[], "goals":[], "notes":[],
                  "dailyNotes":{}, "weeklyNotes":{}, "weeklyChecklist":{}}
        source_url = self.base + "legacy-sources/"
        draft_url = self.base + "legacy-draft/"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo",exact=True).fill(self.password)
                page.get_by_role("button",name="Přihlásit se",exact=True).click()
                orders = page.locator("section.crm").filter(has=page.get_by_role("heading",name="Objednávky",exact=True))
                orders.get_by_role("button",name="Zkontrolovat zálohu starého plánovače").click()
                orders.locator('input[type="file"]').set_input_files({
                    "name":"synthetic-replay.json", "mimeType":"application/json",
                    "buffer":json.dumps(backup).encode(),
                })
                orders.get_by_role("row").filter(has_text="Synthetic legacy customer").get_by_role("button",name="Prověřit přiřazení").click()
                mapping = orders.get_by_role("heading",name="Ruční přiřazení řádku 1",exact=True).locator("xpath=..")
                mapping.locator(":scope > form").get_by_role("combobox").select_option(value=str(self.plant.pk))
                mapping.get_by_label("Vyhledat zákazníka").fill("Synthetic browser customer")
                mapping.get_by_role("button",name="Hledat zákazníka").click()
                mapping.get_by_role("button",name="Synthetic browser customer",exact=False).click()
                mapping.get_by_label("Vyhledat beton").fill("BROWSER-C25")
                mapping.get_by_role("button",name="Hledat beton").click()
                mapping.get_by_role("button",name="BROWSER-C25 · Synthetic browser concrete").click()
                mapping.get_by_role("checkbox",name="Potvrzuji pouze kontrolu",exact=False).check()
                mapping.get_by_role("button",name="Prověřit cenu a možné duplicity").click()
                transfer = orders.get_by_role("heading",name="Převod jediného řádku do rozpracované objednávky").locator("xpath=..")
                picker = transfer.get_by_role("heading",name="Zdroj původního plánovače").locator("xpath=..")
                picker.get_by_role("button",name="Registrovat jiný původní plánovač").click()
                picker.get_by_label("Název zdroje (bez osobních údajů)").fill("Synthetic replay source")
                picker.get_by_label("Důvod registrace").fill("Synthetic replay review")
                submit = picker.get_by_role("button",name="Potvrdit registraci zdroje")
                expect(submit).to_be_disabled()
                picker.get_by_role("checkbox").check()
                intercepted = []
                def lose_registration(route):
                    if route.request.method != "POST":
                        route.continue_()
                        return
                    response = route.fetch()
                    intercepted.append((response.status,response.json(),route.request.post_data_json))
                    route.abort("connectionreset")
                page.route(source_url,lose_registration)
                submit.click()
                expect(picker.get_by_role("alert")).to_be_visible()
                expect(submit).to_be_enabled()
                self.assertEqual(len(intercepted),1)
                status,source,payload = intercepted[0]
                self.assertEqual(status,201)
                self.assertEqual(self.counts(),(2,0,0,0,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_source_registered"),2)
                page.unroute(source_url,lose_registration)
                with page.expect_response(lambda r:r.url==source_url and r.request.method=="POST") as retry:
                    submit.click()
                self.assertEqual(retry.value.status,200)
                self.assertEqual(retry.value.request.post_data_json,payload)
                self.assertEqual(retry.value.json(),source)
                select = picker.get_by_role("combobox")
                expect(select).to_have_value(source["namespace"])
                # Same request ID with altered payload is not an exact replay.
                csrf = next(c["value"] for c in page.context.cookies() if c["name"]=="csrftoken")
                headers={"X-CSRFToken":csrf,"Origin":self.ui}
                response = page.request.post(source_url,data={**payload,"reason":"Changed synthetic reason"},headers=headers)
                self.assertEqual(response.status,400)
                # A new request with a normalized duplicate name must fail via the UI.
                picker.get_by_role("button",name="Registrovat jiný původní plánovač").click()
                picker.get_by_label("Název zdroje (bez osobních údajů)").fill("  SYNTHETIC   REPLAY SOURCE  ")
                picker.get_by_label("Důvod registrace").fill("Synthetic duplicate review")
                picker.get_by_role("checkbox").check()
                with page.expect_response(lambda r:r.url==source_url and r.request.method=="POST") as duplicate:
                    submit.click()
                self.assertEqual(duplicate.value.status,400)
                expect(picker.get_by_role("alert")).to_contain_text("již registrován")
                self.assertEqual(self.counts(),(2,0,0,0,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_source_registered"),2)
                print("B03: registration lost response, exact replay and normalized duplicate checked",flush=True)
                picker.get_by_role("button",name="Zpět k výběru").click()
                select.select_option(value=source["namespace"])
                transfer.get_by_label("Ověřená adresa dodání").fill("Synthetic reviewed address")
                transfer.get_by_label("Důvod převodu",exact=False).fill("Synthetic source switch")
                attestation = transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False)
                prepare = transfer.get_by_role("button",name="Připravit náhled převodu")
                save = transfer.get_by_role("button",name="Potvrdit vytvoření rozpracované objednávky")
                attestation.check()
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as preview:
                    prepare.click()
                self.assertEqual(preview.value.status,200)
                self.assertEqual(preview.value.request.post_data_json["namespace"],source["namespace"])
                expect(save).to_be_visible()
                select.select_option(value=alternate["namespace"])
                expect(attestation).not_to_be_checked()
                expect(prepare).to_be_disabled()
                expect(save).to_have_count(0)
                attestation.check()
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as new_preview:
                    prepare.click()
                self.assertEqual(new_preview.value.status,200)
                self.assertEqual(new_preview.value.request.post_data_json["namespace"],alternate["namespace"])
                expect(save).to_be_visible()
                picker.get_by_role("button",name="Obnovit zdroje").click()
                expect(select).to_have_value("")
                expect(attestation).not_to_be_checked()
                expect(prepare).to_be_disabled()
                expect(save).to_have_count(0)
                self.assertEqual(self.counts(),(2,0,0,0,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_source_registered"),2)
                print("B05 subset: source switch and refresh invalidate the reviewed transfer",flush=True)
            finally:
                browser.close()

    def test_importer_permissions_and_stale_price(self):
        from .legacy_sources import register as register_source
        from core.services import add_member
        source, _ = register_source(self.owner,self.org,{
            "label":"Synthetic permission source", "reason":"Synthetic fixture",
            "existing_namespace":None,"request_id":str(uuid4()),"confirm_identity":True,
        })
        user_model = get_user_model()
        importer = user_model.objects.create_user(username="synthetic-importer",password=self.password)
        permissions = ["orders.view","orders.write","orders.legacy_import","crm.view",
                       "crm.terms.view","catalog.view","pricing.view","pricing.calculate"]
        add_member(self.owner,self.org,importer,permissions=permissions,all_plants=True)
        outsider = user_model.objects.create_user(username="synthetic-outsider",password=self.password)
        foreign_org = create_organization(outsider,"Synthetic foreign organization")
        foreign_plant = create_plant(outsider,foreign_org,"Synthetic foreign plant")
        other_plant=create_plant(self.owner,self.org,"Synthetic restricted plant")
        scoped_reader=user_model.objects.create_user(username="synthetic-scoped-reader",password=self.password)
        add_member(self.owner,self.org,scoped_reader,permissions=["orders.view"],
            all_plants=False,plant_ids=[str(other_plant.pk)])
        service=create_product(self.owner,self.org,{"sku":"BROWSER-PUMP","name":"Synthetic pump service",
            "category":"pump","unit":"hod"})
        restricted = user_model.objects.create_user(username="synthetic-no-import",password=self.password)
        add_member(self.owner,self.org,restricted,permissions=[p for p in permissions if p!="orders.legacy_import"],all_plants=True)
        row = {"id":"synthetic-price-row", "customer":"Synthetic legacy customer",
               "concrete":"C25/30","date":"2028-02-29","time":"08:30",
               "quantity":2.5,"status":"new","pumpType":"none","fraction":""}
        backup = {"version":3,"orders":[row,{**row,"id":"synthetic-pump","customer":"Synthetic pump row","time":"10:30","pumpType":"small"},
                  {**row,"id":"synthetic-invalid","customer":"Synthetic invalid row","time":"11:30","quantity":0},
                  {**row,"id":"synthetic-history","customer":"Synthetic historical row","time":"12:30","status":"done"},
                  {**row,"id":"synthetic-notes","customer":"Synthetic notes row","time":"13:30","notes":"Synthetic old notes"},
                  {**row,"id":"synthetic-fraction","customer":"Synthetic fraction row","time":"14:30","fraction":"0/4"}],
                  "tasks":[],"goals":[],"notes":[],"dailyNotes":{},"weeklyNotes":{},"weeklyChecklist":{}}
        source_url = self.base+"legacy-sources/"
        draft_url = self.base+"legacy-draft/"
        registration={"label":"Synthetic forbidden source","reason":"Synthetic denial",
                      "existing_namespace":None,"request_id":str(uuid4()),"confirm_identity":True}
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                def login(user):
                    p = browser.new_page()
                    p.set_default_timeout(15000)
                    p.goto(self.ui)
                    p.get_by_label("Uživatelské jméno").fill(user.username)
                    p.get_by_label("Heslo",exact=True).fill(self.password)
                    with p.expect_response(lambda r:r.url.endswith("/session/login/") and r.request.method=="POST") as response:
                        p.get_by_role("button",name="Přihlásit se",exact=True).click()
                    self.assertEqual(response.value.status,200)
                    return p
                def headers(p):
                    csrf=next(c["value"] for c in p.context.cookies() if c["name"]=="csrftoken")
                    return {"X-CSRFToken":csrf,"Origin":self.ui}
                page = login(importer)
                orders = page.locator("section.crm").filter(has=page.get_by_role("heading",name="Objednávky",exact=True))
                orders.get_by_role("button",name="Zkontrolovat zálohu starého plánovače").click()
                orders.locator('input[type="file"]').set_input_files({
                    "name":"synthetic-permissions.json","mimeType":"application/json","buffer":json.dumps(backup).encode(),
                })
                invalid=orders.get_by_role("row").filter(has_text="Synthetic invalid row")
                expect(invalid).to_be_visible()
                expect(invalid.get_by_role("button",name="Prověřit přiřazení")).to_have_count(0)
                def review(customer,idx):
                    orders.get_by_role("row").filter(has_text=customer).get_by_role("button",name="Prověřit přiřazení").click()
                    mapping=orders.get_by_role("heading",name=f"Ruční přiřazení řádku {idx}",exact=True).locator("xpath=..")
                    expect(mapping.get_by_role("button",name="Prověřit cenu a možné duplicity")).to_be_disabled()
                    mapping.locator(":scope > form").get_by_role("combobox").select_option(value=str(self.plant.pk))
                    expect(mapping.get_by_role("button",name="Prověřit cenu a možné duplicity")).to_be_disabled()
                    mapping.get_by_label("Vyhledat zákazníka").fill("Synthetic browser customer")
                    mapping.get_by_role("button",name="Hledat zákazníka").click()
                    mapping.get_by_role("button",name="Synthetic browser customer",exact=False).click()
                    mapping.get_by_label("Vyhledat beton").fill("BROWSER-C25")
                    mapping.get_by_role("button",name="Hledat beton").click()
                    mapping.get_by_role("button",name="BROWSER-C25 · Synthetic browser concrete").click()
                    mapping.get_by_role("checkbox",name="Potvrzuji pouze kontrolu",exact=False).check()
                    mapping.get_by_role("button",name="Prověřit cenu a možné duplicity").click()
                    expect(mapping.get_by_role("heading",name="Výsledek kontroly")).to_be_visible()
                    return mapping
                transfer_heading=orders.get_by_role("heading",name="Převod jediného řádku do rozpracované objednávky")
                pump_mapping=review("Synthetic pump row",2)
                expect(transfer_heading).to_have_count(0)
                pump_mapping.get_by_role("button",name="Zavřít přiřazení").click()
                for customer,index in [("Synthetic historical row",4),("Synthetic notes row",5),("Synthetic fraction row",6)]:
                    warning_mapping=review(customer,index)
                    expect(transfer_heading).to_have_count(0)
                    warning_mapping.get_by_role("button",name="Zavřít přiřazení").click()
                review("Synthetic legacy customer",1)
                transfer=transfer_heading.locator("xpath=..")
                picker=transfer.get_by_role("heading",name="Zdroj původního plánovače").locator("xpath=..")
                select=picker.get_by_role("combobox")
                expect(select).to_be_enabled()
                expect(picker.get_by_role("button",name="Registrovat jiný původní plánovač")).to_have_count(0)
                expect(picker.get_by_role("button",name="Prověřit a registrovat tento zdroj")).to_have_count(0)
                self.assertEqual(page.request.post(source_url,data=registration,headers=headers(page)).status,403)
                select.select_option(value=source["namespace"])
                transfer.get_by_label("Ověřená adresa dodání").fill("Synthetic reviewed address")
                transfer.get_by_label("Důvod převodu",exact=False).fill("Synthetic stale price review")
                transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False).check()
                prepare=transfer.get_by_role("button",name="Připravit náhled převodu")
                save=transfer.get_by_role("button",name="Potvrdit vytvoření rozpracované objednávky")
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as preview:
                    prepare.click()
                self.assertEqual(preview.value.status,200)
                self.assertEqual(preview.value.json()["current_net_total"],"7500.00")
                payload=preview.value.request.post_data_json
                expect(save).to_be_visible()
                self.assertEqual(page.request.post(draft_url,data={**payload,"plant_id":str(foreign_plant.pk)},headers=headers(page)).status,403)
                for delta in [{"product_id":str(service.pk)},{"quantity":"0"},{"customer_id":str(uuid4())},{"legacy_status":"done"}]:
                    response=page.request.post(draft_url,data={**payload,**delta},headers=headers(page))
                    self.assertIn(response.status,(400,404))
                self.assertEqual(self.counts(),(1,0,0,0,0,0,0,0))
                print("B13: incomplete mapping, historical warnings and invalid direct payload blocked",flush=True)
                outside=login(outsider)
                self.assertEqual(outside.request.get(source_url).status,404)
                self.assertEqual(outside.request.post(draft_url,data=payload,headers=headers(outside)).status,404)
                outside.close()
                denied=login(restricted)
                self.assertEqual(denied.request.post(draft_url,data=payload,headers=headers(denied)).status,403)
                self.assertEqual(denied.request.get(source_url).status,403)
                denied.close()
                self.assertEqual(self.counts(),(1,0,0,0,0,0,0,0))
                print("B06 subset/B13 subset: role, foreign plant and tenant denial; pump and invalid row blocked",flush=True)
                # Change the real catalog price while the browser still holds the old fingerprint.
                self.db_read(lambda: revise_price(self.owner,self.org,self.product.pk,None,
                    {"version":1,"unit_price":"4000","reason":"Synthetic concurrent price revision"}))
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as rejected:
                    save.click()
                self.assertEqual(rejected.value.status,400)
                expect(transfer.locator(":scope > [role=alert]")).to_contain_text("Vytvořte nový náhled")
                self.assertEqual(self.counts(),(1,0,0,0,0,0,0,0))
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as updated:
                    prepare.click()
                self.assertEqual(updated.value.status,200)
                self.assertEqual(updated.value.json()["current_net_total"],"10000.00")
                self.assertNotEqual(updated.value.json()["fingerprint"],preview.value.json()["fingerprint"])
                expect(save).to_be_visible()
                self.assertEqual(self.counts(),(1,0,0,0,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_draft_created"),0)
                print("B08 subset: stale price rejected atomically; fresh reviewed price returned",flush=True)
                from crm.services import update_customer
                from catalog.calculation import process
                from .services import create_order
                # A main contact revision must invalidate the existing review.
                self.db_read(lambda:update_customer(self.owner,self.org,self.customer.pk,{
                    "version":self.customer.version,"kind":self.customer.kind,"name":self.customer.name,
                    "active":True,"email":"synthetic-updated@example.invalid",
                    "reason":"Synthetic concurrent contact revision",
                }))
                before=self.counts()
                audit_before=self.audit_count("order.legacy_draft_created")
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as stale_contact:
                    save.click()
                self.assertEqual(stale_contact.value.status,400)
                expect(transfer.locator(":scope > [role=alert]")).to_contain_text("Vytvořte nový náhled")
                self.assertEqual(self.counts(),before)
                self.assertEqual(self.audit_count("order.legacy_draft_created"),audit_before)
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as contact_preview:
                    prepare.click()
                self.assertEqual(contact_preview.value.status,200)
                self.assertEqual(contact_preview.value.json()["delivery"]["email"],"synthetic-updated@example.invalid")
                self.assertNotEqual(contact_preview.value.json()["fingerprint"],updated.value.json()["fingerprint"])
                expect(save).to_be_visible()
                # A competing order inserted after review must block save, even
                # with an otherwise current fingerprint.
                def competing_order():
                    data={"customer_id":str(self.customer.pk),"lines":[
                        {"product_id":str(self.product.pk),"quantity":"2.5"}],"mode":"default"}
                    review=process(self.owner,self.org,data)
                    calculation=process(self.owner,self.org,{**data,"action":"save",
                        "fingerprint":review["fingerprint"],"request_id":str(uuid4())})
                    order=create_order(self.owner,self.org,{"calculation_id":calculation["id"],
                        "plant_id":str(self.plant.pk),"scheduled_local":"2028-02-29T08:30",
                        "address":"Synthetic competing address"})
                    return str(order.pk)
                competing_id=self.db_read(competing_order)
                self.assertEqual(self.counts(),(1,1,1,0,0,0,0,0))
                before_audits=self.db_read(lambda:AuditEvent.objects.count())
                with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as conflict:
                    save.click()
                self.assertEqual(conflict.value.status,400)
                expect(transfer.locator(":scope > [role=alert]")).to_contain_text("Ve stejném termínu")
                self.assertEqual(self.counts(),(1,1,1,0,0,0,0,0))
                self.assertEqual(self.db_read(lambda:AuditEvent.objects.count()),before_audits)
                self.assertEqual(self.audit_count("order.legacy_draft_created"),0)
                detail_url=self.base+competing_id+"/"
                self.assertEqual(page.request.get(detail_url).status,200)
                outside=login(outsider)
                self.assertEqual(outside.request.get(detail_url).status,404)
                outside.close()
                limited=login(scoped_reader)
                self.assertEqual(limited.request.get(detail_url).status,404)
                limited.close()
                self.assertEqual(self.db_read(lambda:AuditEvent.objects.count()),before_audits)
                print("B06: cross-tenant and plant-scoped order detail denied",flush=True)
                print("B08: changed contact and concurrent same-time order rejected without partial writes",flush=True)
            finally:
                browser.close()

    def test_existing_source_adoption_pagination_and_reload_recovery(self):
        from .legacy_sources import register as register_source
        from .services import create_order
        from catalog.calculation import process
        # Simulate one immutable origin from before the source registry existed.
        calculation = {"customer_id":str(self.customer.pk),"lines":[
            {"product_id":str(self.product.pk),"quantity":"2.5"}],"mode":"default"}
        reviewed = process(self.owner,self.org,calculation)
        saved = process(self.owner,self.org,{**calculation,"action":"save",
            "fingerprint":reviewed["fingerprint"],"request_id":str(uuid4())})
        old_order = create_order(self.owner,self.org,{"calculation_id":saved["id"],
            "plant_id":str(self.plant.pk),"scheduled_local":"2028-02-29T07:00",
            "address":"Synthetic earlier address"})
        old_namespace = str(uuid4())
        old_origin = LegacyDraftOrigin.objects.create(organization=self.org,order=old_order,
            namespace=old_namespace,source_key="b"*64,request_id=uuid4(),
            review_fingerprint="c"*64,author=self.owner)
        origin_before = LegacyDraftOrigin.objects.values().get(pk=old_origin.pk)
        order_before = Order.objects.values().get(pk=old_order.pk)
        for n in range(50):
            register_source(self.owner,self.org,{"label":f"Synthetic seeded source {n:02}",
                "reason":"Synthetic pagination fixture","existing_namespace":None,
                "request_id":str(uuid4()),"confirm_identity":True})
        row = {"id":"synthetic-reload-row","customer":"Synthetic legacy customer",
               "concrete":"C25/30","date":"2028-02-29","time":"08:30",
               "quantity":2.5,"status":"new","pumpType":"none","fraction":""}
        source_url=self.base+"legacy-sources/"
        draft_url=self.base+"legacy-draft/"
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo",exact=True).fill(self.password)
                page.get_by_role("button",name="Přihlásit se",exact=True).click()
                orders=page.locator("section.crm").filter(has=page.get_by_role("heading",name="Objednávky",exact=True))
                heading=orders.get_by_role("heading",name="Převod jediného řádku do rozpracované objednávky")
                def open_backup(r,filename):
                    backup={"version":3,"orders":[r],"tasks":[],"goals":[],"notes":[],
                            "dailyNotes":{},"weeklyNotes":{},"weeklyChecklist":{}}
                    orders.get_by_role("button",name="Zkontrolovat zálohu starého plánovače").click()
                    orders.locator('input[type="file"]').set_input_files({
                        "name":filename,"mimeType":"application/json","buffer":json.dumps(backup).encode()})
                    orders.get_by_role("row").filter(has_text="Synthetic legacy customer").get_by_role("button",name="Prověřit přiřazení").click()
                    mapping=orders.get_by_role("heading",name="Ruční přiřazení řádku 1",exact=True).locator("xpath=..")
                    mapping.locator(":scope > form").get_by_role("combobox").select_option(value=str(self.plant.pk))
                    mapping.get_by_label("Vyhledat zákazníka").fill("Synthetic browser customer")
                    mapping.get_by_role("button",name="Hledat zákazníka").click()
                    mapping.get_by_role("button",name="Synthetic browser customer",exact=False).click()
                    mapping.get_by_label("Vyhledat beton").fill("BROWSER-C25")
                    mapping.get_by_role("button",name="Hledat beton").click()
                    mapping.get_by_role("button",name="BROWSER-C25 · Synthetic browser concrete").click()
                    mapping.get_by_role("checkbox",name="Potvrzuji pouze kontrolu",exact=False).check()
                    mapping.get_by_role("button",name="Prověřit cenu a možné duplicity").click()
                    expect(mapping.get_by_role("heading",name="Výsledek kontroly")).to_be_visible()
                    return mapping
                open_backup(row,"synthetic-first.json")
                transfer=heading.locator("xpath=..")
                picker=transfer.get_by_role("heading",name="Zdroj původního plánovače").locator("xpath=..")
                expect(picker.get_by_text(old_namespace,exact=False)).to_be_visible()
                picker.get_by_role("button",name="Prověřit a registrovat tento zdroj").click()
                expect(picker.get_by_text("Zachová se dřívější identifikátor: "+old_namespace,exact=True)).to_be_visible()
                picker.get_by_label("Název zdroje (bez osobních údajů)").fill("AAA synthetic adopted source")
                picker.get_by_label("Důvod registrace").fill("Synthetic adoption review")
                picker.get_by_role("checkbox").check()
                with page.expect_response(lambda r:r.url==source_url and r.request.method=="POST") as adopted:
                    picker.get_by_role("button",name="Potvrdit registraci zdroje").click()
                self.assertEqual(adopted.value.status,201)
                self.assertEqual(adopted.value.request.post_data_json["existing_namespace"],old_namespace)
                self.assertEqual(adopted.value.json()["namespace"],old_namespace)
                select=picker.get_by_role("combobox")
                expect(select).to_have_value(old_namespace)
                self.assertEqual(self.counts(),(51,1,1,1,0,0,0,0))
                self.assertEqual(self.db_read(lambda:LegacyDraftOrigin.objects.values().get(pk=old_origin.pk)),origin_before)
                self.assertEqual(self.db_read(lambda:Order.objects.values().get(pk=old_order.pk)),order_before)
                self.assertEqual(self.audit_count("order.legacy_source_registered"),51)
                self.assertTrue(self.db_read(lambda:AuditEvent.objects.filter(
                    action="order.legacy_source_registered",after__adopted_existing=True).exists()))
                detail=page.request.get(self.base+str(old_order.pk)+"/").json()
                self.assertEqual(detail["legacy_origin"]["source_label"],"AAA synthetic adopted source")
                self.assertEqual(detail["legacy_origin"]["namespace"],old_namespace)
                print("B04: adopted old namespace; immutable origin and order unchanged",flush=True)
                def prepare_transfer(namespace):
                    select.select_option(value=namespace)
                    transfer.get_by_label("Ověřená adresa dodání").fill("Synthetic reviewed address")
                    transfer.get_by_label("Důvod převodu",exact=False).fill("Synthetic reload review")
                    transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False).check()
                    with page.expect_response(lambda r:r.url==draft_url and r.request.method=="POST") as response:
                        transfer.get_by_role("button",name="Připravit náhled převodu").click()
                    return response.value
                prepared=prepare_transfer(old_namespace)
                self.assertEqual(prepared.status,200)
                save=transfer.get_by_role("button",name="Potvrdit vytvoření rozpracované objednávky")
                expect(save).to_be_visible()
                picker.get_by_role("button",name="Další zdroje").click()
                expect(select).to_have_value("")
                expect(select.locator("option")).to_have_count(2)
                expect(save).to_have_count(0)
                expect(transfer.get_by_role("checkbox",name="Ověřil/a jsem stabilní zdroj",exact=False)).not_to_be_checked()
                picker.get_by_role("button",name="Předchozí zdroje").click()
                expect(select).to_have_value("")
                expect(select.locator("option")).to_have_count(51)
                self.assertEqual(prepare_transfer(old_namespace).status,200)
                expect(save).to_be_visible()
                print("B05: registry pagination clears selection and stale preview",flush=True)
                interrupted=[]
                def lose_response(route):
                    if route.request.method!="POST" or route.request.post_data_json.get("action")!="save":
                        route.continue_()
                        return
                    response=route.fetch()
                    interrupted.append((response.status,response.json(),route.request.post_data_json))
                    route.abort("connectionreset")
                page.route(draft_url,lose_response)
                save.click()
                expect(transfer.locator(":scope > [role=alert]")).to_be_visible()
                self.assertEqual(len(interrupted),1)
                status,result,payload=interrupted[0]
                self.assertEqual(status,201)
                self.assertEqual(self.counts(),(51,2,2,2,0,0,0,0))
                page.unroute(draft_url,lose_response)
                # The transient request key is deliberately lost. Recover using order detail.
                page.reload()
                open_backup(row,"synthetic-after-reload.json")
                expect(heading).to_have_count(0)  # same-time order conflict
                recovered=page.request.get(self.base+result["order_id"]+"/")
                self.assertEqual(recovered.status,200)
                self.assertEqual(recovered.json()["legacy_origin"]["namespace"],old_namespace)
                self.assertEqual(recovered.json()["legacy_origin"]["source_key"],hashlib.sha256(row["id"].encode()).hexdigest())
                # A changed term in another backup no longer matches the same-time candidate,
                # but the stable source/row identity must still prevent a second transfer.
                page.reload()
                open_backup({**row,"time":"09:30"},"synthetic-changed-term.json")
                duplicate=prepare_transfer(old_namespace)
                self.assertEqual(duplicate.status,400)
                expect(transfer.locator(":scope > [role=alert]")).to_contain_text("již byl převeden")
                expect(save).to_have_count(0)
                self.assertEqual(self.counts(),(51,2,2,2,0,0,0,0))
                self.assertEqual(self.audit_count("order.legacy_draft_created"),1)
                print("B11: reload loses request key; original and changed-term backups cannot create duplicates",flush=True)
            finally:
                browser.close()

    def test_o02a_daily_resource_schedule_in_browser(self):
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from catalog.calculation import process
        from orders.services import create_order, change_order, schedule
        from transport.services import create_resource, create_trip

        set_module(self.owner,self.org,"transport",True,"Synthetic schedule fixture")
        today=timezone.now().astimezone(ZoneInfo(self.plant.timezone)).date()
        earlier=(today-timedelta(days=2)).isoformat()
        day=(today+timedelta(days=2)).isoformat()
        next_day=(today+timedelta(days=3)).isoformat()
        empty_day=(today+timedelta(days=4)).isoformat()
        data={"customer_id":str(self.customer.pk),"lines":[
            {"product_id":str(self.product.pk),"quantity":"2.5"}],"mode":"default"}
        reviewed=process(self.owner,self.org,data)
        calc=process(self.owner,self.org,{**data,"action":"save",
            "fingerprint":reviewed["fingerprint"],"request_id":str(uuid4())})
        order=create_order(self.owner,self.org,{"calculation_id":calc["id"],
            "plant_id":str(self.plant.pk),"scheduled_local":day+"T08:30",
            "address":"Synthetic schedule private address"})
        order=change_order(self.owner,self.org,order.pk,{"version":order.version,
            "status":"planned","reason":"Synthetic plan"})
        resources={}
        for code,kind in [("S-M","mixer"),("S-D","driver"),("S-P","pump")]:
            resources[kind]=create_resource(self.owner,self.org,str(self.plant.pk),{
                "code":code,"kind":kind,"name":"Synthetic schedule "+kind,
                "capacity_m3":"8","boom_m":"36"})
        payload={"order_id":str(order.pk),"order_version":order.version,
            "mixer_id":str(resources["mixer"].pk),"driver_id":str(resources["driver"].pk),
            "pump_id":str(resources["pump"].pk),"quantity_m3":"1"}
        old=create_trip(self.owner,self.org,str(self.plant.pk),{**payload,
            "starts_local":earlier+"T08:00","ends_local":earlier+"T10:00"})
        planned=create_trip(self.owner,self.org,str(self.plant.pk),{**payload,
            "starts_local":day+"T23:00","ends_local":next_day+"T01:00"})
        # Recorded, unresolved departure fixture; no real delivery or booking.
        Trip.objects.filter(pk=old.pk).update(
            departed_at=schedule(earlier+"T08:30",self.plant),loaded_m3="1.000")
        before=(Trip.objects.count(),AuditEvent.objects.count())
        url=self.ui+f"/api/v1/organizations/{self.org.pk}/transport/{self.plant.pk}/resource-schedule/"
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo",exact=True).fill(self.password)
                page.get_by_role("button",name="Přihlásit se",exact=True).click()
                panel=page.get_by_role("heading",name="Denní rozpis techniky a řidičů",exact=True).locator("xpath=..")
                expect(panel).to_be_visible()
                date_input=panel.get_by_label("Den rozpisu")
                def select_day(value):
                    with page.expect_response(lambda r:r.url==url+"?day="+value and r.request.method=="GET") as response:
                        date_input.fill(value)
                    self.assertEqual(response.value.status,200)
                    return response.value.json()
                result=select_day(day)
                self.assertEqual(result["trip_count"],2)
                self.assertNotIn("Synthetic schedule private address",json.dumps(result))
                self.assertNotIn(self.customer.name,json.dumps(result))
                for kind in ("mixer","driver","pump"):
                    row=panel.get_by_role("row").filter(has_text="Synthetic schedule "+kind)
                    expect(row).to_have_count(1)
                    plan=row.get_by_role("cell").nth(0)
                    actual=row.get_by_role("cell").nth(1)
                    expect(plan).to_contain_text(str(planned.pk))
                    expect(plan).not_to_contain_text(str(old.pk))
                    expect(actual).to_contain_text(str(old.pk))
                    expect(actual).to_contain_text("Bez zaznamenaného návratu, po plánovaném konci")
                    expect(actual).not_to_contain_text(str(planned.pk))
                self.assertEqual(select_day(next_day)["trip_count"],2)
                expect(panel.get_by_role("row").filter(has_text="Synthetic schedule mixer").get_by_role("cell").nth(0)).to_contain_text(str(planned.pk))
                self.assertEqual(select_day(empty_day)["trip_count"],1)
                row=panel.get_by_role("row").filter(has_text="Synthetic schedule mixer")
                expect(row.get_by_role("cell").nth(0)).to_contain_text("Bez evidované rezervace v tomto dni")
                expect(row.get_by_role("cell").nth(1)).to_contain_text(str(old.pk))
                with page.expect_response(lambda r:r.url==url+"?day="+empty_day and r.request.method=="GET") as refreshed:
                    panel.get_by_role("button",name="Obnovit denní rozpis").click()
                self.assertEqual(refreshed.value.status,200)
                expect(row.get_by_role("cell").nth(1)).to_contain_text(str(old.pk))
                self.assertEqual(self.db_read(lambda:(Trip.objects.count(),AuditEvent.objects.count())),before)
                print("O-02A: Czech daily schedule separates plans and observations; cross-midnight, open trip, date selection, refresh and read-only state checked",flush=True)
            finally:
                browser.close()

    def test_o02b1_grade_review_in_browser(self):
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from catalog.calculation import process
        from orders.services import create_order, change_order
        from transport.services import create_resource, create_trip

        set_module(self.owner,self.org,"transport",True,"Synthetic grade review fixture")
        day=(timezone.now().astimezone(ZoneInfo(self.plant.timezone)).date()+timedelta(days=2)).isoformat()
        other=create_product(self.owner,self.org,{"sku":"BROWSER-C30","name":"Synthetic second concrete","category":"concrete","unit":"m3"})
        service=create_product(self.owner,self.org,{"sku":"BROWSER-PUMP","name":"Synthetic pump service","category":"pump","unit":"hod"})
        for p in (other,service):
            revise_price(self.owner,self.org,p.pk,None,{"version":0,"unit_price":"1000","reason":"Synthetic grade price"})
        customer2=create_customer(self.owner,self.org,{"kind":"company","name":"Synthetic second order customer"})
        def planned(customer,lines,term):
            data={"customer_id":str(customer.pk),"lines":lines,"mode":"default"}
            reviewed=process(self.owner,self.org,data)
            saved=process(self.owner,self.org,{**data,"action":"save",
                "fingerprint":reviewed["fingerprint"],"request_id":str(uuid4())})
            order=create_order(self.owner,self.org,{"calculation_id":saved["id"],
                "plant_id":str(self.plant.pk),"scheduled_local":term,
                "address":"Synthetic private grade address"})
            return change_order(self.owner,self.org,order.pk,{"version":order.version,
                "status":"planned","reason":"Synthetic plan"})
        order=planned(self.customer,[{"product_id":str(self.product.pk),"quantity":"6"},
            {"product_id":str(other.pk),"quantity":"10"},{"product_id":str(service.pk),"quantity":"2"}],day+"T08:30")
        second=planned(customer2,[{"product_id":str(other.pk),"quantity":"3.5"}],day+"T11:00")
        mixer=create_resource(self.owner,self.org,str(self.plant.pk),{
            "code":"G-M","kind":"mixer","name":"Synthetic grade mixer","capacity_m3":"8"})
        driver=create_resource(self.owner,self.org,str(self.plant.pk),{
            "code":"G-D","kind":"driver","name":"Synthetic grade driver"})
        legacy=create_trip(self.owner,self.org,str(self.plant.pk),{
            "order_id":str(order.pk),"order_version":order.version,"product_id":str(other.pk),
            "mixer_id":str(mixer.pk),"driver_id":str(driver.pk),"pump_id":"",
            "quantity_m3":"8","starts_local":day+"T08:30","ends_local":day+"T10:00"})
        Trip.objects.filter(pk=legacy.pk).update(planned_product=None)
        type(other).objects.filter(pk=other.pk).update(name="Renamed synthetic grade")
        before=(Trip.objects.count(),Order.objects.count(),Calculation.objects.count(),
                AuditEvent.objects.count(),ProductionJob.objects.count(),MaterialReservation.objects.count(),Movement.objects.count())
        url=self.ui+f"/api/v1/organizations/{self.org.pk}/transport/{self.plant.pk}/grade-review/"
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo",exact=True).fill(self.password)
                page.get_by_role("button",name="Přihlásit se",exact=True).click()
                transport=page.get_by_role("heading",name="Doprava a čerpadla",exact=True).locator("xpath=..")
                orders=transport.get_by_role("heading",name="Naplánované objednávky",exact=True).locator("xpath=..")
                panel=transport.get_by_role("heading",name="Objednané druhy betonu",exact=True).locator("xpath=..")
                def select_order(obj,customer):
                    with page.expect_response(lambda r:r.url==url+"?order="+str(obj.pk) and r.request.method=="GET") as response:
                        orders.get_by_role("button",name=customer.name,exact=False).click()
                    self.assertEqual(response.value.status,200)
                    return response.value.json()
                result=select_order(order,self.customer)
                self.assertEqual(result["unattributed"]["booked_m3"],"8.000")
                self.assertEqual(result["unattributed"]["trip_count"],1)
                self.assertTrue(result["grade_allocation_supported"])
                self.assertNotIn("Synthetic private grade address",json.dumps(result))
                self.assertNotIn("unit_price",json.dumps(result))
                for sku,quantity in [("BROWSER-C25","6 m³"),("BROWSER-C30","10 m³")]:
                    row=panel.get_by_role("row").filter(has_text=sku)
                    expect(row).to_have_count(1)
                    expect(row.get_by_role("cell").nth(0)).to_have_text(quantity)
                    for n in (1,2,3):
                        expect(row.get_by_role("cell").nth(n)).to_have_text("Neznámé")
                expect(panel).to_contain_text("Synthetic second concrete")
                expect(panel).not_to_contain_text("Renamed synthetic grade")
                expect(panel).not_to_contain_text("BROWSER-PUMP")
                expect(panel).to_contain_text("Jízdy bez přiřazeného druhu: 1")
                expect(panel).to_contain_text("Rozděleno celkem: 8 m³")
                selected=select_order(second,customer2)
                self.assertEqual(selected["unattributed"]["trip_count"],0)
                expect(panel.get_by_role("row").filter(has_text="BROWSER-C25")).to_have_count(0)
                row=panel.get_by_role("row").filter(has_text="BROWSER-C30")
                expect(row.get_by_role("cell").nth(0)).to_have_text("3,5 m³")
                expect(row.get_by_role("cell").nth(1)).to_have_text("0 m³")
                expect(panel).to_contain_text("Jízdy bez přiřazeného druhu: 0")
                select_order(order,self.customer)
                expect(panel).to_contain_text("Jízdy bez přiřazeného druhu: 1")
                expect(panel.get_by_role("row").filter(has_text="BROWSER-C25")).to_have_count(1)
                self.assertEqual(self.db_read(lambda:(Trip.objects.count(),Order.objects.count(),
                    Calculation.objects.count(),AuditEvent.objects.count(),ProductionJob.objects.count(),
                    MaterialReservation.objects.count(),Movement.objects.count())),before)
                print("O-02B.1: Czech grade review, immutable names, unknown values, service exclusion, order switch and read-only state checked",flush=True)
            finally:
                browser.close()

    def test_o02b3_explicit_grade_booking_in_browser(self):
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from catalog.calculation import process
        from orders.services import create_order, change_order
        from transport.services import create_resource
        set_module(self.owner,self.org,"transport",True,"Synthetic grade booking fixture")
        day=(timezone.now().astimezone(ZoneInfo(self.plant.timezone)).date()+timedelta(days=2)).isoformat()
        other=create_product(self.owner,self.org,{"sku":"BROWSER-C30","name":"Synthetic second concrete","category":"concrete","unit":"m3"})
        revise_price(self.owner,self.org,other.pk,None,{"version":0,"unit_price":"1000","reason":"Synthetic grade price"})
        data={"customer_id":str(self.customer.pk),"lines":[
            {"product_id":str(self.product.pk),"quantity":"6"},{"product_id":str(other.pk),"quantity":"10"}],"mode":"default"}
        preview=process(self.owner,self.org,data)
        saved=process(self.owner,self.org,{**data,"action":"save","fingerprint":preview["fingerprint"],"request_id":str(uuid4())})
        order=create_order(self.owner,self.org,{"calculation_id":saved["id"],"plant_id":str(self.plant.pk),
            "scheduled_local":day+"T08:00","address":"Synthetic booking address"})
        order=change_order(self.owner,self.org,order.pk,{"version":order.version,"status":"planned","reason":"Synthetic plan"})
        mixer=create_resource(self.owner,self.org,str(self.plant.pk),{"code":"B-M","kind":"mixer","name":"Synthetic booking mixer","capacity_m3":"8"})
        driver=create_resource(self.owner,self.org,str(self.plant.pk),{"code":"B-D","kind":"driver","name":"Synthetic booking driver"})
        url=self.ui+f"/api/v1/organizations/{self.org.pk}/transport/{self.plant.pk}/trips/"
        before=self.counts()
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            try:
                page=browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo",exact=True).fill(self.password)
                page.get_by_role("button",name="Přihlásit se",exact=True).click()
                transport=page.get_by_role("heading",name="Doprava a čerpadla",exact=True).locator("xpath=..")
                orders=transport.get_by_role("heading",name="Naplánované objednávky",exact=True).locator("xpath=..")
                orders.get_by_role("button",name=self.customer.name,exact=False).click()
                form=orders.locator(":scope > form").filter(has=page.get_by_role("button",name="Rezervovat jízdu"))
                grade=form.get_by_role("combobox").nth(0)
                submit=form.get_by_role("button",name="Rezervovat jízdu")
                expect(grade).to_be_enabled()
                expect(grade).to_have_value("")
                expect(submit).to_be_disabled()
                grade.select_option(value=str(self.product.pk))
                form.get_by_role("combobox").nth(1).select_option(value=str(mixer.pk))
                form.get_by_role("combobox").nth(2).select_option(value=str(driver.pk))
                panel=transport.get_by_role("heading",name="Objednané druhy betonu",exact=True).locator("xpath=..")
                suggest=form.get_by_role("button",name="Doplnit množství podle kapacity")
                amount=form.get_by_label("Množství betonu (m³)")
                def book(product,qty,start,end,status):
                    grade.select_option(value=str(product.pk))
                    if status==201:
                        expect(suggest).to_be_enabled()
                        previous=self.counts()
                        suggest.click()
                        expect(amount).to_have_value(qty)
                        self.assertEqual(self.counts(),previous)
                    else:
                        amount.fill(qty)
                    form.get_by_label("Začátek rezervace").fill(day+"T"+start)
                    form.get_by_label("Konec rezervace").fill(day+"T"+end)
                    with page.expect_response(lambda r:r.url==url and r.request.method=="POST") as response:
                        submit.click()
                    self.assertEqual(response.value.status,status,response.value.text())
                    self.assertEqual(response.value.request.post_data_json["product_id"],str(product.pk))
                    return response.value.json()
                book(self.product,"7","08:00","10:00",400)
                expect(transport.get_by_role("alert").filter(has_text="objednaný objem tohoto druhu")).to_be_visible()
                self.assertEqual(self.counts(),before)
                first=book(self.product,"6","08:00","10:00",201)
                self.assertEqual(first["planned_grade"]["product_id"],str(self.product.pk))
                row=panel.get_by_role("row").filter(has_text="BROWSER-C25")
                expect(row.get_by_role("cell").nth(3)).to_have_text("0 m³")
                book(other,"8","10:00","12:00",201)
                row=panel.get_by_role("row").filter(has_text="BROWSER-C30")
                expect(row.get_by_role("cell").nth(3)).to_have_text("2 m³")
                expect(orders.get_by_role("button",name="Zaznamenat potvrzení zákazníkem")).to_be_disabled()
                book(other,"2","12:00","14:00",201)
                expect(row.get_by_role("cell").nth(3)).to_have_text("0 m³")
                expect(orders.get_by_role("button",name="Zaznamenat potvrzení zákazníkem")).to_be_enabled()
                self.assertEqual(self.counts(),(*before[:4],before[4]+3,*before[5:]))
                self.assertEqual(self.audit_count("transport.trip_created"),3)
                print("O-02B.3: explicit grade selection, per-grade rejection, 6+8+2 reservations, remaining volume and confirmation eligibility checked",flush=True)
            finally:
                browser.close()

