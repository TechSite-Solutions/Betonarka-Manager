"""Planned grade identity and effective allocation; not physical grade evidence."""
from decimal import Decimal
from django.core.exceptions import ValidationError
from catalog.calculation import uuid_value
from catalog.models import Product
from .progress import progress


def lines(order):
    result = {}
    incomplete = False
    for line in order.calculation.snapshot["lines"]:
        category = line.get("category")
        if (not category and line["unit"] == "m3") or (category == "concrete" and line["unit"] != "m3"):
            incomplete = True
        if category == "concrete" and line["unit"] == "m3":
            result[line["product_id"]] = line
    return result, incomplete


def grouped(order, trips):
    items, incomplete = lines(order)
    assigned = {key: [] for key in items}
    unknown = []
    for trip in trips:
        if trip.cancelled:
            continue
        key = str(trip.planned_product_id)
        if key in assigned:
            assigned[key].append(trip)
        else:
            unknown.append(trip)
    return items, incomplete, assigned, unknown


def select_grade(order, org, value, quantity, trips=None):
    if trips is None:
        trips = order.trips.filter(cancelled=False)
    items, incomplete, assigned, unknown = grouped(order, trips)
    if incomplete or not items:
        raise ValidationError("Kalkulace nemá úplné zařazení betonových položek.")
    if value is None or value == "":
        if len(items) != 1:
            raise ValidationError("Vyberte druh betonu pro jízdu.")
        key = next(iter(items))
    else:
        key = str(uuid_value(value))
    if key not in items or not Product.objects.filter(pk=key, organization=org, active=True, category="concrete", unit="m3").exists():
        raise ValidationError("Druh betonu není dostupnou položkou objednávky.")
    if len(items) > 1 and unknown:
        raise ValidationError("Objednávka má jízdy bez přiřazeného druhu betonu. Nejdříve je vyřešte.")
    booked = Decimal(progress(order, assigned[key])["booked_m3"])
    if booked + quantity > Decimal(items[key]["quantity"]):
        raise ValidationError("Množství překračuje objednaný objem tohoto druhu betonu.")
    return key


def validate_confirmation(order):
    items, incomplete, assigned, unknown = grouped(order, order.trips.filter(cancelled=False))
    if incomplete or not items:
        raise ValidationError("Kalkulace nemá úplné zařazení betonových položek.")
    # Single-grade historical trips retain aggregate compatibility.
    if len(items) == 1:
        return
    if unknown:
        raise ValidationError("Objednávka má jízdy bez přiřazeného druhu betonu.")
    for key, line in items.items():
        if Decimal(progress(order, assigned[key])["booked_m3"]) != Decimal(line["quantity"]):
            raise ValidationError("Nejprve rozdělte celý objem každého druhu betonu.")


def label(trip):
    if not trip.planned_product_id:
        return None
    items, _ = lines(trip.order)
    item = items.get(str(trip.planned_product_id))
    return {"product_id": str(trip.planned_product_id), "sku": item["sku"], "name": item["name"]} if item else None
