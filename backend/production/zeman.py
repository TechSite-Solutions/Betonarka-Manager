"""Plant-scoped analytics derived from reconciled, read-only ZEMAN exports."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from catalog.models import Product
from catalog.services import price_access, resolve_unit_price
from core.models import Plant
from .models import ZemanMonth

ZERO = Decimal(0)
MONTH = re.compile(r"(?:19|20|21)\d{2}-(?:0[1-9]|1[0-2])")
FINGERPRINT = re.compile(r"[0-9a-f]{64}")
DEFBETON_MATERIALS = {
    "Písek 0/4": ("DF-PISEK-PRANY-0-4", "https://www.defbeton.cz/pisek"),
    "Kamenivo 4/8": ("DF-KACIREK-4-8-PRANY", "https://www.defbeton.cz/kamenivo"),
    "Kamenivo 8/16": ("DF-KACIREK-8-16-PRANY", "https://www.defbeton.cz/kamenivo"),
}


def amount(value):
    if not isinstance(value, str) or not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,3})?", value):
        raise ValueError("Invalid decimal quantity.")
    return Decimal(value)


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 250 or any(ord(char) < 32 for char in value):
        raise ValueError("Invalid report label.")
    return value


def validate_dataset(dataset):
    try:
        if dataset["version"] != 1 or not 1 <= len(dataset["months"]) <= 1200:
            raise ValueError("Unsupported or empty report dataset.")
        months = {}
        for record in dataset["months"]:
            period = record["month"]
            fingerprint = record["fingerprint"]
            if not MONTH.fullmatch(period) or period in months or not FINGERPRINT.fullmatch(fingerprint):
                raise ValueError("Invalid month, repeated month or invalid source fingerprint.")
            materials = {}
            rows = record["materials"]
            if not 1 <= len(rows) <= 100:
                raise ValueError("Invalid material row count.")
            for row in rows:
                name = label(row["name"])
                if name in materials:
                    raise ValueError("Duplicate material in monthly summary.")
                materials[name] = {"actual_kg": str(amount(row["actual_kg"])), "norm_kg": str(amount(row["norm_kg"]))}
            recipes = []
            if not 1 <= len(record["recipes"]) <= 2000:
                raise ValueError("Invalid recipe row count.")
            for row in record["recipes"]:
                usage = {label(name): str(amount(value)) for name, value in row["materials_kg"].items()}
                if set(usage) - materials.keys():
                    raise ValueError("Recipe references an unknown material.")
                recipes.append({"label": label(row["label"]), "m3": str(amount(row["m3"])), "materials_kg": usage})
            volume = amount(record["m3"])
            if volume < ZERO or abs(sum(Decimal(row["m3"]) for row in recipes) - volume) > (len(recipes) + 1) * Decimal("0.005"):
                raise ValueError("Recipe volumes do not match the monthly summary.")
            months[period] = {
                "month": date.fromisoformat(period + "-01"),
                "fingerprint": fingerprint,
                "quantity_m3": volume,
                "materials": materials,
                "recipes": recipes,
            }
        return list(months.values())
    except (AttributeError, InvalidOperation, KeyError, TypeError, ValueError) as exc:
        raise ValidationError(str(exc)) from exc


@transaction.atomic
def load_months(organization_id, plant_id, dataset, *, apply):
    records = validate_dataset(dataset)
    try:
        plant = Plant.objects.select_for_update().get(organization_id=organization_id, pk=plant_id)
    except Plant.DoesNotExist as exc:
        raise ValidationError("Plant does not belong to the selected organization.") from exc

    existing = {row.month: row for row in ZemanMonth.objects.filter(plant=plant, month__in=[r["month"] for r in records])}
    new = []
    for record in records:
        saved = existing.get(record["month"])
        if saved is None:
            new.append(ZemanMonth(plant=plant, **record))
        elif any(getattr(saved, key) != value for key, value in record.items()):
            raise ValidationError(f"{record['month']:%Y-%m}: conflicting report already stored.")
    if apply:
        ZemanMonth.objects.bulk_create(new)
    return len(new), len(existing)


def reference_prices(actor, organization):
    try:
        price_access(actor, organization)
    except PermissionDenied:
        return {}

    products = {
        row.sku: row for row in Product.objects.filter(
            organization=organization, active=True, category="material", unit="t",
            sku__in=[sku for sku, _ in DEFBETON_MATERIALS.values()],
        )
    }
    prices = {}
    for material, (sku, url) in DEFBETON_MATERIALS.items():
        product = products.get(sku)
        if product is None:
            continue
        revision, _ = resolve_unit_price(product)
        if revision is None:
            continue
        match = re.fullmatch(r"Veřejný ceník Defbeton, ověřeno (\d{2}\.\d{2}\.\d{4}): " + re.escape(url), revision.reason)
        if match is None:
            continue
        try:
            verified_on = datetime.strptime(match[1], "%d.%m.%Y").date()
        except ValueError:
            continue
        prices[material] = {
            "czk_per_t": str(revision.unit_price), "source_url": url, "verified_on": verified_on.isoformat(),
        }
    return prices


def reference_amount(kg, price):
    return Decimal(kg) * Decimal(price["czk_per_t"]) / 1000


def czk(value):
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def overview(actor, plant, year=None):
    rows = ZemanMonth.objects.filter(plant=plant).order_by("month")
    years = sorted({month.year for month in rows.values_list("month", flat=True)}, reverse=True)
    if year is not None:
        if not re.fullmatch(r"(?:19|20|21)\d{2}", year):
            raise ValidationError("Neplatný rok přehledu.")
        rows = rows.filter(month__year=int(year))
    prices = reference_prices(actor, plant.organization)
    months = []
    recipes = {}
    for row in rows:
        estimates = {}
        for name in prices.keys() & row.materials.keys():
            actual = reference_amount(row.materials[name]["actual_kg"], prices[name])
            norm = reference_amount(row.materials[name]["norm_kg"], prices[name])
            estimates[name] = {"actual": czk(actual), "norm": czk(norm), "difference": czk(actual - norm)}
        months.append({
            "month": row.month.isoformat()[:7], "m3": str(row.quantity_m3),
            "materials": row.materials, "reference_czk": estimates,
        })
        for item in row.recipes:
            if not item["materials_kg"]:
                continue
            totals = recipes.setdefault(item["label"], {"m3": ZERO, "months": set(), "materials": defaultdict(Decimal)})
            totals["m3"] += Decimal(item["m3"])
            totals["months"].add(row.month)
            for name, kg in item["materials_kg"].items():
                totals["materials"][name] += Decimal(kg)
    return {
        "years": years,
        "months": months,
        "reference_prices": prices,
        "recipes": [
            {
                "label": name,
                "m3": str(totals["m3"]),
                "month_count": len(totals["months"]),
                "ingredients": [
                    {
                        "name": name,
                        "kg_per_m3": str((kg / totals["m3"]).quantize(Decimal("0.001"))),
                        **({"reference_czk_per_m3": czk(reference_amount(kg / totals["m3"], prices[name]))}
                           if name in prices else {}),
                    }
                    for name, kg in sorted(totals["materials"].items())
                ],
            }
            for name, totals in sorted(recipes.items())
            if totals["m3"] > ZERO
        ],
    }
