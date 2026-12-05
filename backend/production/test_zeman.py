from copy import deepcopy

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from catalog.services import create_product, revise_price
from core.services import add_member, create_organization, create_plant, set_module
from inventory.models import Movement
from .models import ProductionBatch, RecipeRevision, ZemanMonth
from .zeman import load_months


class ZemanHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user = get_user_model()
        cls.owner = user.objects.create_user(username="synthetic-zeman-owner")
        cls.reader = user.objects.create_user(username="synthetic-zeman-reader")
        cls.other_owner = user.objects.create_user(username="synthetic-zeman-other")
        cls.org = create_organization(cls.owner, "Synthetic company")
        cls.plant = create_plant(cls.owner, cls.org, "Synthetic A")
        cls.restricted = create_plant(cls.owner, cls.org, "Synthetic B")
        cls.other = create_organization(cls.other_owner, "Synthetic other")
        cls.other_plant = create_plant(cls.other_owner, cls.other, "Synthetic C")
        for org, owner in ((cls.org, cls.owner), (cls.other, cls.other_owner)):
            for module in ("crm", "catalog", "pricing", "orders", "inventory", "production"):
                set_module(owner, org, module, True, "Synthetic test")
        add_member(cls.owner, cls.org, cls.reader, permissions=["production.view"], all_plants=False, plant_ids=[str(cls.plant.pk)])

    def test_import_and_scoped_overview(self):
        data = {"version": 1, "months": [self.month("2025-01", "a", "1", "300"), self.month("2026-01", "b", "3", "1200")]}
        data["months"][0]["recipes"].append({"label": "Unmeasured recipe", "m3": "2", "materials_kg": {}})
        data["months"][0]["recipes"].append({"label": "Synthetic concrete", "m3": "5", "materials_kg": {}})
        data["months"][0]["m3"] = "8"
        self.assertEqual(self.load(data, apply=False), (2, 0))
        self.assertEqual(ZemanMonth.objects.count(), 0)
        self.assertEqual(self.load(data), (2, 0))
        self.assertEqual(self.load(data), (0, 2))

        url = self.url(self.org, self.plant)
        self.assertNotEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.reader)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(response.json()["years"], [2026, 2025])
        self.assertEqual(response.json()["recipes"], [{
            "label": "Synthetic concrete",
            "m3": "4",
            "month_count": 2,
            "ingredients": [{"name": "Synthetic cement", "kg_per_m3": "375.000"}],
        }])
        self.assertEqual(response.json()["months"][0]["materials"]["Synthetic cement"], {"actual_kg": "300", "norm_kg": "288"})
        self.assertNotIn("fingerprint", response.json()["months"][0])
        self.assertEqual(self.client.get(url, {"year": "2025"}).json()["recipes"][0]["ingredients"][0]["kg_per_m3"], "300.000")
        self.assertEqual(self.client.get(url, {"year": "2024"}).json()["months"], [])
        self.assertEqual(self.client.get(url, {"year": "other"}).status_code, 400)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertEqual(self.client.get(self.url(self.org, self.restricted)).status_code, 403)
        self.assertNotEqual(self.client.get(self.url(self.other, self.other_plant)).status_code, 200)
        self.assertFalse(RecipeRevision.objects.exists())
        self.assertFalse(ProductionBatch.objects.exists())
        self.assertFalse(Movement.objects.exists())

    def test_reference_estimates_use_only_scoped_public_base_price(self):
        material = "Písek 0/4"
        row = self.month("2025-01", "a", "3", "100")
        row["materials"] = [{"name": material, "actual_kg": "100", "norm_kg": "90"}]
        row["recipes"][0]["materials_kg"] = {material: "100"}
        self.load({"version": 1, "months": [row]})
        sku = "DF-PISEK-PRANY-0-4"
        source = "https://www.defbeton.cz/pisek"
        product = create_product(self.owner, self.org, {
            "sku": sku, "name": "Synthetic sand", "category": "material", "unit": "t",
        })
        other_product = create_product(self.other_owner, self.other, {
            "sku": sku, "name": "Foreign synthetic sand", "category": "material", "unit": "t",
        })
        reason = "Veřejný ceník Defbeton, ověřeno 03.12.2026: " + source
        revise_price(self.owner, self.org, product.pk, None, {"version": 0, "unit_price": "123", "reason": reason})
        revise_price(self.other_owner, self.other, other_product.pk, None, {"version": 0, "unit_price": "999", "reason": reason})
        url = self.url(self.org, self.plant)
        self.client.force_login(self.owner)
        body = self.client.get(url).json()
        self.assertEqual(body["reference_prices"], {
            material: {"czk_per_t": "123.00", "source_url": source, "verified_on": "2026-12-03"},
        })
        self.assertEqual(body["months"][0]["reference_czk"][material], {
            "actual": "12.30", "norm": "11.07", "difference": "1.23",
        })
        self.assertEqual(body["recipes"][0]["ingredients"][0]["reference_czk_per_m3"], "4.10")

        self.client.force_login(self.reader)
        body = self.client.get(url).json()
        self.assertEqual(body["reference_prices"], {})
        self.assertEqual(body["months"][0]["reference_czk"], {})
        self.assertNotIn("reference_czk_per_m3", body["recipes"][0]["ingredients"][0])

        revise_price(self.owner, self.org, product.pk, None, {
            "version": 1, "unit_price": "321", "reason": "Synthetic internal price",
        })
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).json()["reference_prices"], {})

    def test_duplicates_conflict_and_invalid_scope_are_atomic(self):
        original = self.month("2025-01", "a", "1", "300")
        self.load({"version": 1, "months": [original]})
        replacement = deepcopy(original)
        replacement["fingerprint"] = "b" * 64
        newer = self.month("2025-02", "c", "2", "600")
        with self.assertRaises(ValidationError):
            self.load({"version": 1, "months": [newer, replacement]})
        with self.assertRaises(ValidationError):
            self.load({"version": 1, "months": [newer, newer]})
        with self.assertRaises(ValidationError):
            load_months(self.other.pk, self.plant.pk, {"version": 1, "months": [newer]}, apply=True)
        invalid = deepcopy(newer)
        invalid["recipes"][0]["m3"] = "100"
        with self.assertRaises(ValidationError):
            self.load({"version": 1, "months": [invalid]})
        self.assertEqual(ZemanMonth.objects.get().fingerprint, "a" * 64)

    def load(self, data, *, apply=True):
        return load_months(self.org.pk, self.plant.pk, data, apply=apply)

    @staticmethod
    def url(org, plant):
        return f"/api/v1/organizations/{org.pk}/production/{plant.pk}/zeman-history/"

    @staticmethod
    def month(period, token, volume, kg):
        return {
            "month": period, "fingerprint": token * 64, "m3": volume,
            "materials": [{"name": "Synthetic cement", "actual_kg": kg, "norm_kg": "288"}],
            "recipes": [{"label": "Synthetic concrete", "m3": volume, "materials_kg": {"Synthetic cement": kg}}],
        }
