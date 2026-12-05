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

    def open_workspace(self, page, label):
        navigation = page.get_by_role("navigation", name="Hlavní navigace")
        navigation.get_by_role("link", name=label, exact=True).click()

    def test_week_board_uses_day_columns_and_live_notes(self):
        from catalog.calculation import process
        from orders.planner_notes import create as create_note
        from orders.services import create_order

        set_module(self.owner, self.org, "dispatch", True, "Synthetic calendar fixture")
        set_module(self.owner, self.org, "production", True, "Synthetic workspace fixture")
        monday = "2027-01-04"
        saturday = "2027-01-09"
        values = {
            "customer_id": str(self.customer.pk),
            "lines": [{"product_id": str(self.product.pk), "quantity": "8.5"}],
            "mode": "default",
        }
        preview = process(self.owner, self.org, values)
        calculation = process(self.owner, self.org, {**values, "action": "save",
            "fingerprint": preview["fingerprint"], "request_id": str(uuid4())})
        create_order(self.owner, self.org, {"calculation_id": calculation["id"],
            "plant_id": str(self.plant.pk), "scheduled_local": monday + "T08:30", "address": "Synthetic Monday site"})
        second_calculation = process(self.owner, self.org, {**values, "action": "save",
            "fingerprint": preview["fingerprint"], "request_id": str(uuid4())})
        create_order(self.owner, self.org, {"calculation_id": second_calculation["id"],
            "plant_id": str(self.plant.pk), "scheduled_local": monday + "T08:45", "address": "Synthetic second site"})
        weekend_calc = process(self.owner, self.org, {**values, "action": "save",
            "fingerprint": preview["fingerprint"], "request_id": str(uuid4())})
        create_order(self.owner, self.org, {"calculation_id": weekend_calc["id"],
            "plant_id": str(self.plant.pk), "scheduled_local": saturday + "T15:15", "address": "Synthetic Saturday site"})
        new_customer = create_customer(self.owner, self.org, {"kind": "company", "name": "Synthetic late delivery"})
        spare_values = {**values, "customer_id": str(new_customer.pk)}
        spare_preview = process(self.owner, self.org, spare_values)
        process(self.owner, self.org, {**spare_values, "action": "save",
            "fingerprint": spare_preview["fingerprint"], "request_id": str(uuid4())})
        create_note(self.owner, self.org, self.plant.pk, {"day": monday, "kind": "note", "priority": "urgent",
            "text": "Synthetic important note", "request_id": str(uuid4())})
        create_note(self.owner, self.org, self.plant.pk, {"day": saturday, "kind": "note", "priority": "normal",
            "text": "Synthetic Saturday note", "request_id": str(uuid4())})

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1500, "height": 900})
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo", exact=True).fill(self.password)
                page.get_by_role("button", name="Přihlásit se", exact=True).click()
                expect(page.get_by_role("heading", name="Plán betonárky", exact=True)).to_be_visible(timeout=20000)
                expect(page.get_by_role("heading", name="Objednávky", exact=True)).to_be_hidden()
                sidebar = page.locator(".erp-sidebar")
                shell_style = "(rail) => [rail.offsetWidth, getComputedStyle(rail).backgroundColor, rail.querySelector('.erp-brand').textContent]"
                planner_shell = sidebar.evaluate(shell_style)
                self.assertEqual(planner_shell, [188, "rgb(248, 250, 248)", "✦Betonárka"])
                page.get_by_text("Nastavení plánu", exact=True).click()
                page.get_by_label("Datum", exact=True).fill(monday)
                page.get_by_text("Nastavení plánu", exact=True).click()
                week = page.get_by_role("region", name="Týdenní plán", exact=True)
                first = week.locator(f'[data-day="{monday}"][data-slot="08:00"]')
                weekend = week.locator(f'[data-day="{saturday}"][data-slot="15:00"]')
                expect(week.locator('[data-slot="08:30"]')).to_have_count(0)
                expect(first.locator(".dispatch-order-heading time")).to_have_text(["08:30","08:45"])
                expect(first.locator(".dispatch-slot-header time")).to_have_count(0)
                self.assertTrue(first.locator(".dispatch-slot-entries").evaluate("""container => {
                    const last = container.lastElementChild.getBoundingClientRect();
                    const bounds = container.getBoundingClientRect();
                    return getComputedStyle(container).overflowY === "visible" && last.bottom <= bounds.bottom;
                }"""))
                expect(weekend.get_by_role("button", name=self.customer.name, exact=False)).to_be_visible()
                expect(week.locator(".dispatch-column")).to_have_count(7)
                expect(weekend.locator("..").locator(".dispatch-time-slot")).to_have_count(13)
                expect(week.locator('[data-slot="18:00"]')).to_have_count(7)
                expect(week.locator('[data-slot="18:30"]')).to_have_count(0)
                occupied, *empty = week.locator('[data-slot="08:00"]').evaluate_all(
                    "cells => cells.slice(0, 5).map(cell => cell.getBoundingClientRect().height)")
                self.assertGreater(occupied, empty[0])
                self.assertEqual(len(set(empty)), 1, empty)
                expect(week.locator('[data-slot="09:00"]').first.locator(".dispatch-slot-header time")).to_have_text("09:00")
                expect(week.get_by_role("heading", name="Velmi důležité", exact=True)).to_be_visible()
                expect(week.get_by_text("Synthetic important note", exact=True)).to_be_visible()
                expect(week.get_by_text("Synthetic Saturday note", exact=True)).to_be_visible()

                board_url=self.base.replace("orders/","dispatch/"+str(self.plant.pk)+"/planner-board/")
                def autosave(field, value):
                    with page.expect_response(lambda response: response.url==board_url
                            and response.request.method=="POST") as saved:
                        field.fill(value)
                    self.assertEqual(saved.value.status,200,saved.value.text())
                    self.assertEqual(saved.value.json()["text"],value)

                weekly_task=week.get_by_role("textbox",name="Úkol týdne 1",exact=True)
                autosave(weekly_task,"Synthetic checklist item")
                weekly_done=week.get_by_role("checkbox",name="Úkol týdne splněn 1",exact=True)
                with page.expect_response(lambda response: response.url==board_url
                        and response.request.method=="POST") as saved:
                    weekly_done.check()
                self.assertTrue(saved.value.json()["done"])
                daily_note=week.get_by_role("textbox",name="Poznámky na den "+saturday,exact=True)
                autosave(daily_note,"Synthetic editable day note")
                important=week.get_by_role("textbox",name="Velmi důležité pro tento týden",exact=True)
                autosave(important,"Synthetic editable weekly note")

                first.get_by_role("button", name="Nový úkol "+monday+" 08:00", exact=True).click()
                editor = page.get_by_role("dialog",name="Nový úkol")
                expect(editor.get_by_label("Čas úkolu")).to_have_value("08:00")
                editor.get_by_role("textbox",name="Název úkolu",exact=True).fill("Synthetic quick task")
                editor.get_by_role("textbox",name="Podrobnosti",exact=True).fill("Synthetic task details")
                editor.get_by_role("combobox",name="Barevné označení",exact=True).select_option("green")
                editor.get_by_role("button", name="Uložit", exact=True).click()
                expect(first.locator(".dispatch-task-card")).to_have_class("dispatch-task-card task-green")
                checkbox = first.get_by_role("checkbox", name="Splněno: Synthetic quick task", exact=True)
                expect(checkbox).not_to_be_checked()
                checkbox.click()
                expect(checkbox).to_be_checked()
                self.assertEqual(page.get_by_role("dialog").count(),0)
                first.get_by_role("button",name="Synthetic quick task",exact=True).click()
                expect(page.get_by_role("dialog",name="Úkol",exact=True)).to_contain_text("Synthetic task details")
                page.keyboard.press("Escape")

                outside = week.locator(f'[data-date="{saturday}"] .dispatch-outside')
                outside.get_by_role("button",name="Přidat úkol bez času "+saturday).click()
                editor = page.get_by_role("dialog",name="Nový úkol")
                expect(editor.get_by_label("Čas úkolu")).to_have_value("")
                editor.get_by_role("textbox",name="Název úkolu",exact=True).fill("Synthetic anytime task")
                editor.get_by_role("button",name="Uložit",exact=True).click()
                anytime=outside.get_by_role("button",name="Synthetic anytime task",exact=True)
                expect(anytime).to_be_visible()
                anytime.click()
                page.get_by_role("dialog",name="Úkol",exact=True).get_by_role("button",name="Na další den",exact=True).click()
                expect(week.locator('[data-date="2027-01-10"] .dispatch-outside')
                    .get_by_role("button",name="Synthetic anytime task",exact=True)).to_be_visible()

                outside.get_by_role("button",name="Nová objednávka mimo rozvrh "+saturday).click()
                empty_order=page.get_by_role("dialog",name="Nová objednávka betonu",exact=True)
                expect(empty_order.get_by_label("Datum dodávky")).to_have_value(saturday)
                expect(empty_order.get_by_label("Čas dodávky")).to_have_value("")
                page.keyboard.press("Escape")
                expect(weekly_task).to_have_value("Synthetic checklist item")
                expect(weekly_done).to_be_checked()
                expect(daily_note).to_have_value("Synthetic editable day note")
                expect(important).to_have_value("Synthetic editable weekly note")

                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth")
                assert week.evaluate("(element) => element.scrollWidth > element.clientWidth")
                page.set_viewport_size({"width": 1500, "height": 900})
                order_card = first.get_by_role("button", name=self.customer.name, exact=False).filter(has_text="08:30")
                order_card.click()
                shown = page.get_by_role("dialog",name="Objednávka betonu · zobrazení")
                expect(shown.get_by_label("Adresa stavby")).to_have_value("Synthetic Monday site")
                expect(shown.get_by_label("Adresa stavby")).to_be_disabled()
                page.keyboard.press("Escape")
                expect(shown).to_have_count(0)
                expect(order_card).to_be_focused()
                expect(page).to_have_url(self.ui + "/")
                expect(checkbox).to_be_checked()

                week.get_by_role("button", name="Nová objednávka " + saturday + " 17:00", exact=True).click()
                new_order = page.get_by_role("dialog",name="Nová objednávka betonu",exact=True)
                expect(new_order.get_by_label("Datum dodávky")).to_have_value(saturday)
                expect(new_order.get_by_label("Čas dodávky")).to_have_value("17:00")
                expect(new_order.get_by_role("combobox", name="Betonárna", exact=True)).to_have_value(str(self.plant.pk))
                new_order.get_by_role("button",name="Použít uloženou kalkulaci").click()
                form = new_order.get_by_role("heading",name="Nová objednávka z kalkulace")
                expect(form).to_be_visible()
                new_order.get_by_role("button", name=new_customer.name, exact=False).click()
                expect(new_order.get_by_label("Datum a čas v místním čase betonárny")).to_have_value(saturday + "T17:00")
                new_order.get_by_role("button",name="Zadat novou dodávku").click()
                new_order.get_by_label("Čas dodávky").fill("17:25")
                new_order.get_by_label("Zákazník",exact=True).fill(new_customer.name)
                new_order.get_by_role("button",name=new_customer.name,exact=False).click()
                new_order.get_by_label("Třída betonu / Beton",exact=True).fill(self.product.name)
                new_order.get_by_role("button",name=self.product.name,exact=False).click()
                quantity = new_order.get_by_label("Množství (m³)",exact=True)
                fraction = new_order.get_by_role("combobox", name="Frakce", exact=True)
                pump = new_order.get_by_role("combobox", name="Čerpadlo", exact=True)
                address = new_order.get_by_label("Adresa stavby",exact=True)
                top = "(field) => field.closest('label').getBoundingClientRect().top"
                self.assertLess(quantity.evaluate(top), fraction.evaluate(top))
                self.assertEqual(fraction.evaluate(top), pump.evaluate(top))
                self.assertLess(pump.evaluate(top), address.evaluate(top))
                quantity.fill("8.5")
                address.fill("Synthetic late site")
                new_order.get_by_label("Telefon",exact=True).fill("000000007")
                new_order.get_by_role("combobox",name="Čerpadlo",exact=True).select_option("large")
                new_order.get_by_label("Délka ramene (m)",exact=True).fill("42")
                new_order.get_by_label("Poznámka k čerpadlu",exact=True).fill("Synthetic external supplier")
                new_order.get_by_role("combobox",name="Frakce",exact=True).select_option("8/16")
                new_order.get_by_label("Poznámka (obsluha / řidič)",exact=True).fill("Synthetic gate")
                new_order.get_by_role("button",name="Zkontrolovat cenu").click()
                expect(new_order.get_by_role("status")).to_contain_text("Celkem bez DPH")
                with page.expect_response(lambda response: response.url == self.base
                        and response.request.method == "POST") as creation:
                    new_order.get_by_role("button",name="Vytvořit objednávku",exact=True).click()
                self.assertEqual(creation.value.status, 201, creation.value.text())
                original_slot=week.locator(f'[data-day="{saturday}"][data-slot="17:00"]')
                expect(original_slot.locator(".dispatch-order-heading time")).to_have_text("17:25")
                expect(original_slot.locator(".dispatch-slot-header time")).to_have_count(0)
                expect(shown.get_by_label("Čerpadlo",exact=True)).to_have_value("Velké čerpadlo · 42 m")
                expect(shown.get_by_role("textbox",name="Poznámka (obsluha / řidič)",exact=True)).to_have_value("Synthetic gate")
                shown.get_by_role("button",name="Upravit",exact=True).click()
                editor=page.get_by_role("dialog",name="Upravit objednávku betonu",exact=True)
                expect(editor.get_by_label("Čas dodávky")).to_have_value("17:25")
                expect(editor.get_by_label("Adresa stavby")).to_have_value("Synthetic late site")
                expect(editor.get_by_role("checkbox",name="Zimní režim",exact=True)).not_to_be_checked()
                expect(editor.get_by_label("Důvod změny stavu")).to_have_count(0)
                editor.get_by_text("Rychlý přesun",exact=True).click()
                editor.get_by_role("button",name="+1 hod.",exact=True).click()
                expect(editor.get_by_label("Čas dodávky")).to_have_value("18:25")
                editor.get_by_label("Čas dodávky").fill("18:00")
                editor.get_by_role("spinbutton",name="Délka ramene (m)",exact=True).fill("43")
                with page.expect_response(lambda response: response.url.startswith(self.base)
                        and response.request.method=="POST") as edited:
                    editor.get_by_role("button",name="Uložit změny",exact=True).click()
                self.assertEqual(edited.value.status,200,edited.value.text())
                self.assertEqual(edited.value.request.post_data_json["action"],"edit")
                self.assertEqual(edited.value.request.post_data_json["delivery_change"]["dispatch_fields"]["pump_length"],43)
                expect(shown.get_by_label("Datum a čas dodávky")).to_have_value(saturday+" · 18:00")
                expect(shown.get_by_label("Čerpadlo",exact=True)).to_have_value("Velké čerpadlo · 43 m")
                shown.get_by_text("Plnění, cena a historie",exact=True).click()
                history=shown.get_by_role("region",name="Historie změn",exact=True)
                expect(history.get_by_role("listitem")).to_have_count(3)
                for entry in ("Změna údajů dodání: délka ramene čerpadla","Změněn termín dodávky","Objednávka vytvořena"):
                    expect(history.get_by_role("listitem").filter(has_text=entry)).to_contain_text(self.owner.username)
                expect(history.locator("time[datetime]")).to_have_count(3)
                expect(history.locator("dd").filter(has_text="42 m")).to_have_text("42 m → 43 m")
                reschedule=history.locator("dd").filter(has_text="17:25")
                expect(reschedule).to_contain_text("17:25 →")
                expect(reschedule).to_contain_text("18:00")
                expect(history.locator("pre")).to_have_count(0)
                for hidden in ("Úprava objednávky","pump_length","plant_id"):
                    expect(history).not_to_contain_text(hidden)
                shown.get_by_role("button",name="Zavřít",exact=True).click()
                late = week.locator(f'[data-day="{saturday}"][data-slot="18:00"]')
                expect(original_slot.locator(".dispatch-order")).to_have_count(0)
                expect(late.locator("time")).to_have_text(["18:00"])
                expect(late.get_by_role("button", name=new_customer.name, exact=False)).to_be_visible()
                late.get_by_role("button",name="Přesunout",exact=True).click()
                quick=page.get_by_role("dialog",name="Rychlý přesun objednávky",exact=True)
                expect(quick.get_by_role("button",name="+1 hod.",exact=True)).to_be_visible()
                expect(quick.get_by_label("Čas dodávky")).to_have_value("18:00")
                expect(quick.get_by_label("Stav objednávky")).to_have_count(0)
                quick.get_by_role("button",name="Zpět",exact=True).click()
                pump=shown.get_by_role("region",name="Potvrzení čerpadla")
                expect(pump.get_by_role("status")).to_have_text("Čeká na potvrzení dodavatele")
                expect(shown.get_by_role("textbox",name="Poznámka k čerpadlu",exact=True)).to_have_value("Synthetic external supplier")
                shown.get_by_role("button",name="Rychlý přesun",exact=True).click()
                expect(quick.get_by_label("Čas dodávky")).to_have_value("18:00")
                expect(week.locator(f'[data-day="{saturday}"][data-slot="19:45"]')).to_have_count(0)
                quick.get_by_label("Čas dodávky").fill("19:45")
                quick.get_by_role("button",name="Potvrdit přesun").click()
                expect(shown.get_by_label("Datum a čas dodávky")).to_have_value(saturday+" · 19:45")
                late=week.locator(f'[data-day="{saturday}"][data-slot="19:45"]')
                expect(late.locator("time")).to_have_text(["19:45"])
                expect(late.locator(".dispatch-slot-header")).to_have_count(0)
                expect(late.get_by_role("button",name="Nová objednávka "+saturday+" 19:45",exact=True)).to_have_count(0)
                expect(late.get_by_role("button",name="Nový úkol "+saturday+" 19:45",exact=True)).to_be_visible()
                with page.expect_response(lambda response: response.url.startswith(self.base)
                        and response.request.method=="POST") as pump_confirmed:
                    pump.get_by_role("button",name="Zapsat potvrzení od dodavatele").click()
                self.assertEqual(pump_confirmed.value.status,200,pump_confirmed.value.text())
                expect(pump.get_by_role("status")).to_have_text("Potvrzeno dodavatelem")
                shown.get_by_role("button",name="Zavřít",exact=True).click()

                card=late.get_by_role("button",name=new_customer.name,exact=False)
                target=week.locator(f'[data-day="{saturday}"][data-slot="17:00"]')
                review=page.get_by_role("dialog",name="Potvrdit přesun objednávky",exact=True)
                card.drag_to(target)
                expect(review).to_contain_text(new_customer.name)
                expect(review).to_contain_text(self.product.name)
                expect(review).to_contain_text("8,5 m³")
                expect(review).to_contain_text("Velké čerpadlo · 43 m")
                expect(review).to_contain_text("19:45")
                expect(review).to_contain_text("17:00")
                expect(review).to_contain_text("Po uložení bude nutné čerpadlo znovu potvrdit")
                review.get_by_role("button",name="Zrušit přesun").click()
                expect(card).to_be_visible()
                expect(target.get_by_role("button",name=new_customer.name,exact=False)).to_have_count(0)
                card.drag_to(target)
                with page.expect_response(lambda response: response.url.startswith(self.base)
                        and response.request.method=="POST") as moved:
                    review.get_by_role("button",name="Potvrdit přesun",exact=True).click()
                self.assertEqual(moved.value.status,200,moved.value.text())
                self.assertEqual(moved.value.json()["pump_confirmation"],"pending")
                expect(pump.get_by_role("status")).to_have_text("Čeká na potvrzení dodavatele")
                expect(shown.get_by_role("textbox",name="Poznámka k čerpadlu",exact=True)).to_have_value("Synthetic external supplier")
                shown.get_by_role("button",name="Zavřít",exact=True).click()
                expect(target.get_by_role("button",name=new_customer.name,exact=False)).to_be_visible()
                expect(late).to_have_count(0)
                self.open_workspace(page, "Objednávky")
                page.get_by_label("Hledat objednávky").fill("Synthetic late site")
                expect(page.locator(".orders-list-card")).to_have_count(1)
                expect(page.locator(".orders-list-card")).to_contain_text(new_customer.name)
                page.get_by_role("link",name="Poznámky",exact=True).click()
                expect(page.get_by_role("heading",name="Poznámky",exact=True)).to_be_visible()
                page.get_by_label("Hledat poznámky").fill("important")
                note = page.locator(".dispatch-note-tile")
                expect(note).to_have_count(1)
                note.click()
                expect(page.get_by_role("dialog",name="Poznámka",exact=True)).to_contain_text("Synthetic important note")
                page.keyboard.press("Escape")
                self.open_workspace(page, "Výroba")
                expect(page.get_by_role("heading", name="Výroba a receptury", exact=True)).to_be_visible()
                expect(sidebar.get_by_role("button", name="Odhlásit se", exact=True)).to_be_visible()
                expect(sidebar.get_by_role("link", name="Výroba", exact=True)).to_have_attribute("aria-current", "page")
                self.assertEqual(sidebar.evaluate(shell_style), planner_shell)
                page.set_viewport_size({"width":390, "height":844})
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth"))
                mobile_shell = sidebar.evaluate(shell_style)
                self.open_workspace(page, "Plán betonárky")
                expect(week).to_be_visible()
                expect(weekly_task).to_have_value("Synthetic checklist item")
                expect(weekly_done).to_be_checked()
                expect(daily_note).to_have_value("Synthetic editable day note")
                expect(important).to_have_value("Synthetic editable weekly note")
                self.assertEqual(sidebar.evaluate(shell_style), mobile_shell)

                theme = page.get_by_role("button", name="Tmavý režim", exact=True)
                expect(theme).to_have_attribute("aria-pressed", "false")
                theme.click()
                expect(theme).to_have_attribute("aria-pressed", "true")
                expect(sidebar).to_have_css("background-color", "rgb(28, 40, 34)")
                expect(week).to_have_css("background-color", "rgb(24, 35, 30)")
                expect(first.locator(".dispatch-order").first).to_have_css("background-color", "rgb(67, 50, 25)")
                order_card.click()
                expect(shown).to_have_css("background-color", "rgb(24, 35, 30)")
                expect(shown.get_by_label("Adresa stavby")).to_have_css("color-scheme", "dark")
                page.keyboard.press("Escape")
                theme.click()
                expect(sidebar).to_have_css("background-color", "rgb(248, 250, 248)")
            finally:
                browser.close()

    def test_workspace_guides_new_owner_through_setup(self):
        empty = create_organization(self.owner, "Synthetic empty workspace")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(self.ui)
                expect(page.get_by_role("heading", name="Přihlášení", exact=True)).to_be_visible()
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth"))
                theme = page.get_by_role("button", name="Tmavý režim", exact=True)
                theme.click()
                expect(page.locator("html")).to_have_attribute("data-theme", "dark")
                expect(page.get_by_label("Uživatelské jméno")).to_have_css("color-scheme", "dark")
                page.reload()
                expect(theme).to_have_attribute("aria-pressed", "true")
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo", exact=True).fill(self.password)
                page.get_by_role("button", name="Přihlásit se", exact=True).click()
                page.locator(".erp-org select").select_option(str(empty.pk))
                expect(page.get_by_role("heading", name="Založte první betonárnu")).to_be_visible()
                expect(theme).to_have_attribute("aria-pressed", "true")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth"))

                page.get_by_role("link", name="Přidat betonárnu", exact=True).click()
                plant_name = page.get_by_label("Název nové betonárny")
                expect(plant_name).to_be_visible()
                expect(page.get_by_role("heading", name="Přehled", exact=True)).to_be_hidden()
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth === document.documentElement.clientWidth"))
                plant_name.fill("Synthetic first plant")
                page.get_by_role("button", name="Přidat betonárnu", exact=True).click()
                expect(page.locator("#erp-betonarny").get_by_text("Synthetic first plant", exact=True)).to_be_visible()

                self.open_workspace(page, "Přehled")
                expect(page.get_by_role("heading", name="Zapněte provozní moduly")).to_be_visible()
                page.get_by_role("link", name="Otevřít správu modulů", exact=True).click()
                expect(page.get_by_role("heading", name="Správa modulů", exact=True)).to_be_visible()
                expect(page.get_by_label("Důvod změny", exact=True)).to_be_visible()
            finally:
                browser.close()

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
                self.open_workspace(page, "Objednávky")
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
                detail = page.get_by_role("dialog").locator("article.crm-card")
                expect(detail.get_by_role("heading",name="Původ převedené objednávky")).to_be_visible()
                expect(detail.get_by_text("Zdroj: Synthetic browser source",exact=True)).to_be_visible()
                detail.get_by_role("button",name="Upravit",exact=True).click()
                editor=page.get_by_role("dialog",name="Upravit objednávku betonu",exact=True)
                status_select = editor.get_by_role("combobox",name="Stav objednávky",exact=True)
                status_select.select_option(value="cancelled")
                expect(status_select).to_have_value("cancelled")
                editor.get_by_label("Důvod změny stavu").fill("Synthetic cancellation")
                with page.expect_response(lambda r:r.url==self.base+result["order_id"]+"/" and r.request.method=="POST") as cancelled:
                    editor.get_by_role("button",name="Zrušit objednávku",exact=True).click()
                self.assertEqual(cancelled.value.status,200)
                self.assertEqual(cancelled.value.json()["status"],"cancelled")
                detail.get_by_text("Plnění, cena a historie",exact=True).click()
                history=detail.get_by_role("region",name="Historie změn",exact=True)
                expect(history.locator("dd").filter(has_text="Rozpracováno")).to_have_text("Rozpracováno → Zrušeno")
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
                self.open_workspace(page, "Objednávky")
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
                self.open_workspace(page, "Objednávky")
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
                self.open_workspace(page, "Objednávky")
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
                self.open_workspace(page, "Doprava")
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
                self.open_workspace(page, "Doprava")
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
                self.open_workspace(page, "Doprava")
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

    def test_dispatch_shift_closes_deliveries_with_and_without_supplier_pump(self):
        from datetime import datetime
        from unittest.mock import patch
        from zoneinfo import ZoneInfo
        from core.services import add_member
        from inventory.services import create_storage, post_movement
        from production.models import ProductionBatch
        from production.services import revise as revise_recipe
        from transport.services import create_resource

        for module in ("dispatch", "transport", "inventory", "production"):
            set_module(self.owner, self.org, module, True, "Synthetic dispatch shift")
        dispatcher = get_user_model().objects.create_user(
            username="synthetic-shift-dispatcher", password=self.password)
        membership = add_member(self.owner, self.org, dispatcher, permissions=[
            "orders.view", "orders.write", "orders.plan", "orders.confirm",
            "transport.view", "transport.plan", "transport.execute",
            "production.view", "production.plan", "production.record",
            "inventory.view", "inventory.move",
        ], all_plants=False, plant_ids=[str(self.plant.pk)])
        cement = create_product(self.owner, self.org, {
            "sku": "SHIFT-CEMENT", "name": "Synthetic shift cement", "category": "material", "unit": "kg",
        })
        storage = create_storage(self.owner, self.org, self.plant.pk, {
            "product_id": str(cement.pk), "code": "SHIFT-SILO", "name": "Synthetic silo", "kind": "silo",
        })
        post_movement(self.owner, self.org, self.plant.pk, storage.pk, {
            "kind": "count", "sequence": 0, "quantity": "7000",
            "request_id": str(uuid4()), "reason": "Synthetic opening stock",
        })
        revise_recipe(self.owner, self.org, self.plant.pk, {
            "product_id": str(self.product.pk), "version": 0, "active": True,
            "ingredients": [{"product_id": str(cement.pk), "per_m3": "300"}],
            "reason": "Synthetic shift recipe",
        })
        mixer = create_resource(self.owner, self.org, str(self.plant.pk),
            {"code":"SHIFT-M", "kind":"mixer", "name":"Synthetic shift mixer", "capacity_m3":"8"})
        driver = create_resource(self.owner, self.org, str(self.plant.pk),
            {"code":"SHIFT-D", "kind":"driver", "name":"Synthetic shift driver"})
        day = "2027-01-05"
        scenarios = [
            ("Synthetic delivery without pump", "none", "08:30", "09:00"),
            ("Synthetic supplier pump delivery", "small", "12:30", "13:00"),
        ]
        for label, *_ in scenarios:
            create_customer(self.owner, self.org, {"kind": "company", "name": label})

        def sign_in(page, username):
            page.goto(self.ui + "/#prehled")
            page.get_by_label("Uživatelské jméno").fill(username)
            page.get_by_label("Heslo", exact=True).fill(self.password)
            page.get_by_role("button", name="Přihlásit se", exact=True).click()

        def move_to_shift_week(page):
            page.get_by_text("Nastavení plánu", exact=True).click()
            page.get_by_label("Datum", exact=True).fill(day)
            page.get_by_text("Nastavení plánu", exact=True).click()

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width":1500, "height":900})
                page.set_default_timeout(10000)
                with page.expect_response(lambda r:r.url.endswith("/activity/")) as initial_activity:
                    sign_in(page, dispatcher.username)
                self.assertEqual(initial_activity.value.status, 200)
                self.open_workspace(page, "Doprava")

                manager = browser.new_page(viewport={"width":1500, "height":900})
                with manager.expect_response(lambda r:r.url.endswith("/activity/")) as initial_manager_activity:
                    sign_in(manager, self.owner.username)
                self.assertEqual(initial_manager_activity.value.status, 200)
                self.open_workspace(manager, "Plán betonárky")
                move_to_shift_week(manager)
                cases = []
                for label, pump_type, initial, moved in scenarios:
                    manager.get_by_role("button", name=f"Nová objednávka {day} {initial[:2]}:00", exact=True).click()
                    form = manager.get_by_role("dialog", name="Nová objednávka betonu", exact=True)
                    form.get_by_label("Čas dodávky").fill(initial)
                    form.get_by_label("Zákazník", exact=True).fill(label)
                    form.get_by_role("button", name=label, exact=False).click()
                    form.get_by_label("Třída betonu / Beton", exact=True).fill(self.product.name)
                    form.get_by_role("button", name=self.product.name, exact=False).click()
                    form.get_by_label("Množství (m³)").fill("8")
                    form.get_by_label("Adresa stavby").fill("Synthetic shift site")
                    form.get_by_label("Telefon", exact=True).fill("000000001")
                    form.get_by_role("combobox", name="Čerpadlo", exact=True).select_option(pump_type)
                    form.get_by_role("button", name="Zkontrolovat cenu").click()
                    expect(form.get_by_role("status")).to_contain_text("Celkem bez DPH")
                    with manager.expect_response(lambda r:r.url==self.base and r.request.method=="POST") as creation:
                        form.get_by_role("button", name="Vytvořit objednávku", exact=True).click()
                    self.assertEqual(creation.value.status, 201, creation.value.text())
                    cases.append((creation.value.json()["id"], label, pump_type != "none", moved))
                    manager.get_by_role("dialog", name="Objednávka betonu · zobrazení", exact=True).get_by_role(
                        "button", name="Zavřít", exact=True).click()
                self.open_workspace(manager, "Přehled")

                directory = page.get_by_role("heading", name="Naplánované objednávky", exact=True).locator("xpath=..")
                expect(directory).to_be_visible()
                expect(directory.get_by_role("button", name=cases[0][1])).to_have_count(0)
                page.get_by_role("link", name="Plán betonárky (2)", exact=True).click(timeout=15000)
                expect(page.get_by_role("link", name="Plán betonárky", exact=True)).to_be_visible()
                move_to_shift_week(page)
                week = page.get_by_role("region", name="Týdenní plán", exact=True)
                order_window = page.get_by_role("dialog", name="Objednávka betonu · zobrazení", exact=True)
                pump_panel = order_window.get_by_role("region", name="Potvrzení čerpadla", exact=True)
                open_order = order_window.get_by_role("button", name="Zavřít", exact=True)
                customer_confirmation = directory.get_by_role("button", name="Zaznamenat potvrzení zákazníkem")
                trip_path = f"/transport/{self.plant.pk}/trips/"

                for order_id, label, pump, moved in cases:
                    card = week.get_by_role("button", name=label)
                    card.click()
                    if pump:
                        pump_panel.get_by_role("button", name="Zapsat potvrzení od dodavatele").click()
                        expect(pump_panel.get_by_role("status")).to_have_text("Potvrzeno dodavatelem")
                    else:
                        expect(pump_panel).to_have_count(0)
                    order_window.get_by_role("button", name="Rychlý přesun", exact=True).click()
                    quick = page.get_by_role("dialog", name="Rychlý přesun objednávky")
                    quick.get_by_label("Čas dodávky").fill(moved)
                    if pump:
                        expect(quick.get_by_role("status")).to_contain_text("znovu potvrdit")
                    quick.get_by_role("button", name="Potvrdit přesun").click()
                    expect(order_window.get_by_label("Datum a čas dodávky")).to_have_value(day+" · "+moved)
                    if pump:
                        expect(pump_panel.get_by_role("status")).to_have_text("Čeká na potvrzení dodavatele")
                    order_window.get_by_role("button", name="Upravit", exact=True).click()
                    editor = page.get_by_role("dialog", name="Upravit objednávku betonu")
                    editor.get_by_label("Stav objednávky").select_option("planned")
                    editor.get_by_label("Důvod změny stavu").fill("Synthetic shift plan")
                    editor.get_by_role("button", name="Uložit změny").click()
                    expect(order_window.locator(".crm-header p")).to_contain_text("Interně naplánováno")
                    open_order.click()

                    self.open_workspace(page, "Doprava")
                    directory.get_by_role("button", name=label).click()
                    booking = directory.locator(":scope > form").filter(
                        has=page.get_by_role("button", name="Rezervovat jízdu"))
                    expect(booking).to_be_visible()
                    booking.get_by_role("combobox").nth(1).select_option(str(mixer.pk))
                    booking.get_by_role("combobox").nth(2).select_option(str(driver.pk))
                    expect(booking.get_by_role("combobox").nth(3)).to_have_value("")
                    booking.get_by_label("Množství betonu (m³)").fill("8")
                    expect(booking.get_by_label("Začátek rezervace")).to_have_value(day+"T"+moved)
                    end = str(int(moved[:2])+2).zfill(2)+":00"
                    booking.get_by_label("Konec rezervace").fill(day+"T"+end)
                    with page.expect_response(lambda r:r.url.endswith(trip_path) and r.request.method=="POST") as saved:
                        booking.get_by_role("button", name="Rezervovat jízdu").click()
                    self.assertEqual(saved.value.status, 201, saved.value.text())
                    self.assertIsNone(saved.value.json()["pump_id"])
                    if pump:
                        expect(directory.get_by_text("Čerpadlo čeká na potvrzení.", exact=False)).to_be_visible()
                        expect(customer_confirmation).to_be_disabled()
                        self.open_workspace(page, "Plán betonárky")
                        card.click()
                        pump_panel.get_by_role("button", name="Zapsat potvrzení od dodavatele").click()
                        expect(pump_panel.get_by_role("status")).to_have_text("Potvrzeno dodavatelem")
                        open_order.click()
                        self.open_workspace(page, "Doprava")
                    expect(customer_confirmation).to_be_enabled()
                    customer_confirmation.click()
                    directory.get_by_label("Důvod / záznam dohody").fill("Synthetic customer agreement")
                    directory.get_by_role("button", name="Uložit potvrzení").click()
                    expect(directory.get_by_text("Potvrzení zákazníkem zaznamenáno", exact=True)).to_be_visible()

                    self.open_workspace(page, "Výroba")
                    jobs = page.get_by_role("heading", name="Výrobní úkoly a rezervace", exact=True).locator("xpath=ancestor::section[1]")
                    jobs.get_by_role("button", name=label, exact=False).click()
                    jobs.get_by_role("button", name="Rezervovat materiál", exact=True).click()
                    jobs.get_by_label("Důvod rezervace").fill("Synthetic shift reservation")
                    jobs.get_by_role("button", name="Potvrdit rezervaci").click()
                    expect(jobs.get_by_role("status")).to_have_text("Výrobní úkol a rezervace byly vytvořeny.")
                    active_job = jobs.locator("summary").filter(has_text="Rezervováno")
                    active_job.click()
                    jobs.get_by_role("button", name="Výrobní dávky", exact=True).click()
                    jobs.get_by_role("button", name="Zapsat výrobní dávku", exact=False).click()
                    batch = jobs.locator("form").filter(has=page.get_by_label("Jedinečné číslo dávky"))
                    batch_ref = "SHIFT-PUMP" if pump else "SHIFT-STANDARD"
                    batch.get_by_label("Jedinečné číslo dávky").fill(batch_ref)
                    batch.get_by_label("Skutečně vyrobeno").fill("8")
                    batch.get_by_label("Skutečně spotřebováno (kg)").fill("2390" if pump else "2450")
                    batch.get_by_label("Doklad / poznámka").fill("Synthetic measured batch")
                    with page.expect_response(lambda r:r.url.endswith("/batches/") and r.request.method=="POST") as result:
                        batch.get_by_role("button", name="Zapsat dávku a výdej").click()
                    self.assertEqual(result.value.status, 201, result.value.text())
                    expect(jobs.locator("summary").filter(has_text=batch_ref)).to_be_visible()
                    self.open_workspace(page, "Doprava")

                    deliveries = page.get_by_role("heading", name="Jízdy vybrané objednávky", exact=True).locator("xpath=..")
                    for action, clock in (
                        ("Vypravit", moved),
                        ("Zapsat dodání", moved[:2]+":20"),
                        ("Zapsat návrat", moved[:2]+":40"),
                    ):
                        deliveries.get_by_role("button", name=action, exact=True).click()
                        form = deliveries.locator("form").filter(has=page.get_by_label("Důvod / poznámka k záznamu"))
                        form.get_by_label("Důvod / poznámka k záznamu").fill("Synthetic dispatch measurement")
                        now = datetime.fromisoformat(day+"T"+clock).replace(tzinfo=ZoneInfo(self.plant.timezone))
                        with patch("transport.execution.execution_now", return_value=now), page.expect_response(
                                lambda r:r.url.endswith("/execute/") and r.request.method=="POST") as result:
                            form.get_by_role("button", name="Zaznamenat", exact=True).click()
                        self.assertEqual(result.value.status, 200, result.value.text())
                    expect(deliveries.get_by_text("Ukončeno", exact=False)).to_be_visible()

                    self.open_workspace(page, "Plán betonárky")
                    expect(card).to_contain_text("Jízdy ukončeny")
                    record = self.db_read(lambda: Trip.objects.filter(order_id=order_id)
                        .values("delivered_m3", "returned_at").get())
                    self.assertEqual(str(record["delivered_m3"]), "8.000")
                    self.assertIsNotNone(record["returned_at"])
                self.assertEqual(self.audit_count("order.pump_confirmed"), 2)
                self.assertEqual(self.audit_count("transport.trip_return"), 2)
                produced = self.db_read(lambda: list(ProductionBatch.objects.filter(job__order__organization=self.org)
                    .values_list("job__order_id", "quantity_m3")))
                self.assertEqual({str(order_id): str(volume) for order_id, volume in produced},
                                 {order_id: "8.000" for order_id, *_ in cases})
                issues = self.db_read(lambda: list(Movement.objects.filter(storage=storage, kind="issue")
                    .order_by("sequence").values_list("delta", "balance", "author_id")))
                self.assertEqual([(str(delta), str(balance), author) for delta, balance, author in issues],
                                 [("-2450.000", "4550.000", dispatcher.pk), ("-2390.000", "2160.000", dispatcher.pk)])

                # Real sessions on the same origin. The owner sees the dispatcher's writes.
                expect(manager.get_by_role("link", name="Výroba (4)", exact=True)).to_be_visible(timeout=15000)
                expect(manager.get_by_role("link", name="Sklad (2)", exact=True)).to_be_visible(timeout=15000)
                manager.get_by_role("link", name="Výroba (4)", exact=True).click()
                expect(manager.get_by_role("link", name="Výroba", exact=True)).to_be_visible()
                manager.get_by_role("link", name="Sklad (2)", exact=True).click()
                expect(manager.get_by_role("link", name="Sklad", exact=True)).to_be_visible()
                stock = manager.get_by_role("heading", name=f"Sklad betonárny — {self.plant.name}", exact=True)
                materials = stock.locator("xpath=ancestor::section[1]").locator(".crm-directory")
                expect(materials.get_by_role("button", name=cement.name, exact=False)).to_contain_text("2 160 kg")
                self.assertEqual(page.get_by_role("link", name="Správa systému", exact=True).count(), 0)
                api = self.ui + f"/api/v1/organizations/{self.org.pk}/"
                profile = api + f"members/{membership.pk}/profile/"
                self.assertEqual(page.request.get(profile).status, 403)
                csrf = next(cookie["value"] for cookie in page.context.cookies() if cookie["name"] == "csrftoken")
                rejected = page.request.post(api + "plants/", data={"name": "Synthetic denied plant"},
                                             headers={"X-CSRFToken": csrf, "Origin": self.ui})
                self.assertEqual(rejected.status, 403)
                self.assertFalse(self.db_read(lambda: self.org.plants.filter(name="Synthetic denied plant").exists()))

                manager.goto(self.ui + f"/#sprava/clen-{membership.pk}")
                expect(manager.get_by_role("heading", name=dispatcher.username, exact=True)).to_be_visible()
                expect(manager.locator(".erp-member-profile")).to_contain_text(self.plant.name)
                expect(manager.get_by_text("Zápis výrobní dávky", exact=False).first).to_be_visible()
                manager.locator("summary").filter(has_text="Historie požadavků").click()
                expect(manager.get_by_text("Přístup zamítnut", exact=False).filter(has_text="Betonárny")).to_be_visible()
                print("Synthetic shift: two browser sessions, order intake, supplier reconfirmation, stock issues, delivery and actor audit verified", flush=True)
            finally:
                browser.close()

    def test_o02c_edit_reservation_review_conflict_and_stale_reload(self):
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        from django.utils import timezone
        from catalog.calculation import process
        from orders.services import create_order, change_order
        from transport.services import create_resource, create_trip

        set_module(self.owner, self.org, "transport", True, "Synthetic reservation edit fixture")
        day = (timezone.now().astimezone(ZoneInfo(self.plant.timezone)).date() + timedelta(days=2)).isoformat()
        values = {
            "customer_id": str(self.customer.pk),
            "lines": [{"product_id": str(self.product.pk), "quantity": "16"}],
            "mode": "default",
        }
        preview = process(self.owner, self.org, values)
        calculation = process(self.owner, self.org, {**values, "action": "save",
            "fingerprint": preview["fingerprint"], "request_id": str(uuid4())})
        order = create_order(self.owner, self.org, {"calculation_id": calculation["id"],
            "plant_id": str(self.plant.pk), "scheduled_local": day + "T08:00", "address": "Synthetic address"})
        order = change_order(self.owner, self.org, order.pk,
            {"version": order.version, "status": "planned", "reason": "Synthetic plan"})
        mixer = create_resource(self.owner, self.org, str(self.plant.pk),
            {"code": "EDIT-M", "kind": "mixer", "name": "Synthetic mixer", "capacity_m3": "8"})
        driver = create_resource(self.owner, self.org, str(self.plant.pk),
            {"code": "EDIT-D", "kind": "driver", "name": "Synthetic driver"})
        booking = {
            "order_id": str(order.pk), "order_version": order.version,
            "mixer_id": str(mixer.pk), "driver_id": str(driver.pk), "pump_id": "",
            "product_id": str(self.product.pk), "quantity_m3": "8",
        }
        first = create_trip(self.owner, self.org, str(self.plant.pk), {**booking,
            "starts_local": day + "T08:00", "ends_local": day + "T10:00"})
        create_trip(self.owner, self.org, str(self.plant.pk), {**booking,
            "starts_local": day + "T10:00", "ends_local": day + "T12:00"})
        url = self.ui + f"/api/v1/organizations/{self.org.pk}/transport/{self.plant.pk}/trips/{first.pk}/edit/"
        before = self.counts()

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                page.set_default_timeout(15000)
                page.goto(self.ui)
                page.get_by_label("Uživatelské jméno").fill(self.owner.username)
                page.get_by_label("Heslo", exact=True).fill(self.password)
                page.get_by_role("button", name="Přihlásit se", exact=True).click()
                self.open_workspace(page, "Doprava")
                transport = page.get_by_role("heading", name="Doprava a čerpadla", exact=True).locator("xpath=..")
                orders = transport.get_by_role("heading", name="Naplánované objednávky", exact=True).locator("xpath=..")
                orders.get_by_role("button", name=self.customer.name, exact=False).click()
                trips = transport.get_by_role("heading", name="Jízdy vybrané objednávky").locator("xpath=..")
                editor = trips.locator("form").filter(
                    has=page.get_by_role("heading", name="Upravit rezervaci jízdy", exact=True))
                start = editor.get_by_label("Začátek rezervace")
                end = editor.get_by_label("Konec rezervace")
                review = editor.get_by_role("checkbox", name="Zkontroloval jsem změny rezervace.")
                save = editor.get_by_role("button", name="Uložit změny rezervace")

                def open_editor(time):
                    row = trips.locator(".crm-line").filter(has_text=day + " " + time)
                    row.get_by_role("button", name="Upravit rezervaci jízdy").click()
                    expect(start).to_have_value(day + "T" + time)

                def submit(expected):
                    review.check()
                    with page.expect_response(lambda response: response.url == url and response.request.method == "POST") as result:
                        save.click()
                    response = result.value
                    self.assertEqual(response.status, expected, response.text())
                    return response.json()

                open_editor("08:00")
                expect(save).to_be_disabled()
                start.fill(day + "T08:20")
                editor.get_by_role("button", name="Zrušit úpravy").click()
                self.assertEqual(self.audit_count("transport.trip_changed"), 0)
                open_editor("08:00")
                start.fill(day + "T08:15")
                end.fill(day + "T10:15")
                editor.get_by_label("Důvod změny").fill("Synthetic browser dispatch change")
                submit(400)
                expect(transport.get_by_role("alert").filter(has_text="již má rezervaci")).to_be_visible()
                self.assertEqual(self.audit_count("transport.trip_changed"), 0)
                end.fill(day + "T10:00")
                expect(save).to_be_disabled()
                edited = submit(200)
                self.assertEqual(edited["id"], str(first.pk))
                self.assertEqual(edited["version"], 2)
                expect(editor).to_have_count(0)
                open_editor("08:15")

                # A second request updates the saved reservation while the form is open.
                # The older form must require a refresh before it can save.
                csrftoken = next(cookie["value"] for cookie in page.context.cookies() if cookie["name"] == "csrftoken")
                competing = {key: value for key, value in booking.items() if key != "order_id"}
                response = page.request.post(url, data={**competing, "version": edited["version"],
                    "starts_local": day + "T08:25", "ends_local": day + "T10:00",
                    "reason": "Synthetic concurrent dispatch change"}, headers={"X-CSRFToken": csrftoken})
                self.assertEqual(response.status, 200, response.text())
                start.fill(day + "T08:35")
                editor.get_by_label("Důvod změny").fill("Synthetic stale browser edit")
                submit(400)
                expect(transport.get_by_role("alert").filter(has_text="Jízda byla změněna")).to_be_visible()
                expect(start).to_have_value(day + "T08:35")
                editor.get_by_role("button", name="Znovu načíst jízdy").click()
                expect(editor).to_have_count(0)
                open_editor("08:25")
                expect(save).to_be_disabled()
                self.assertEqual(self.counts(), before)
                self.assertEqual(self.audit_count("transport.trip_changed"), 2)
                print("O-02C: explicit review, discard, conflict rejection, in-place update and stale reload checked", flush=True)
            finally:
                browser.close()
