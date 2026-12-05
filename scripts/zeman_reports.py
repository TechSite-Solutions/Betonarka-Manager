"""Convert the supported monthly ZEMAN PDF report sets to private JSON.

Run locally with pdfplumber. The output contains aggregate values only.
"""
import argparse
import calendar
from collections import defaultdict
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata

import pdfplumber

VOLUME_AND_MATERIAL_EDGES = (220, 256, 286, 317, 348, 379, 410, 440, 471, 502, 533, 563)
TONNE_COLUMNS = {"CEM", "4/8", "8/16", "0/4", "Pop", "Voda"}
NUMBER = r"-?\d+(?:,\d+)?"
MONTH_RANGE = re.compile(r"(?m)^Období: (\d{2}\.\d{2}\.\d{4}) - (\d{2}\.\d{2}\.\d{4})$")
REPORT_TYPES = {
    "statistika vyroby betonovych smesi": "companies",
    "zprava o spotrebe materialu": "consumption",
    "zprava o vyrobe a spotrebe materialu": "production",
}


def decimal(value):
    return Decimal(value.replace(" ", "").replace(",", "."))


def normalized(value):
    return "".join(char for char in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(char))


def report_period(first_page):
    match = MONTH_RANGE.search(first_page)
    if not match:
        raise ValueError("Missing report period.")
    start, end = [date(*map(int, s.split(".")[::-1])) for s in match.groups()]
    if start.day != 1 or end != start.replace(day=calendar.monthrange(start.year, start.month)[1]):
        raise ValueError("The report must cover exactly one calendar month.")
    return start.isoformat()[:7]


def read_consumption(pages):
    rows = []
    for line in (line for page in pages for line in page.splitlines()):
        match = re.fullmatch(rf"(.+?) kg ({NUMBER}) ({NUMBER})(?: .*)?", line)
        if match:
            name, actual, recipe = match.groups()
            rows.append({"name": name, "actual_kg": str(decimal(actual)), "norm_kg": str(decimal(recipe))})
    if not rows or len({row["name"] for row in rows}) != len(rows):
        raise ValueError("Material consumption rows are missing or duplicated.")
    return rows


def production_columns(text):
    heading = next((line for line in text.splitlines() if line.startswith("Třída a receptura Množství ")), "")
    codes = heading.removeprefix("Třída a receptura Množství ").replace("Chr761Xel", "Chr761 Xel").split()
    if len(codes) != len(VOLUME_AND_MATERIAL_EDGES) - 1 or codes[0] != "CEM":
        raise ValueError("Unrecognized production columns.")
    return [code.removesuffix("*") for code in codes]


def numeric_cells(line):
    cells = {}
    words = pdfplumber.utils.extract_words(line["chars"], x_tolerance=1, return_chars=True)
    label_boundary = None
    for index, word in enumerate(words):
        match = re.search(r"-?\d+,\d+$", word["text"])
        if not match:
            continue
        slot = next((index for index, edge in enumerate(VOLUME_AND_MATERIAL_EDGES) if abs(word["x1"] - edge) <= 3), None)
        if slot is None:
            if word["x1"] > 205:
                raise ValueError("Unrecognized numeric cell position.")
            continue
        if slot in cells:
            raise ValueError("Multiple numeric values in a production cell.")
        value = match[0]
        boundary = word["chars"][-len(value)]["x0"]
        if index and re.fullmatch(r"\d{3},\d+", value):
            prefix = words[index - 1]
            if 0 <= boundary - prefix["x1"] <= 4 and re.fullmatch(r"-?\d{1,3}", prefix["text"]):
                value = prefix["text"] + value
                boundary = prefix["x0"]
        if slot == 0:
            label_boundary = boundary
        cells[slot] = decimal(value)
    label = line["text"]
    if label_boundary is not None:
        label = pdfplumber.utils.extract_text(
            [char for char in line["chars"] if char["x0"] < label_boundary],
            x_tolerance=1,
        ).strip()
    return label, cells


def recipe_label(label):
    label = re.sub(r"(?<=\S)\s*(?=\()", " ", label)
    label = re.sub(r"\s*,\s*", ", ", label)
    return re.sub(r"\s+", " ", label).strip()


def read_production(document, material_rows, company_total):
    codes = production_columns(document.pages[0].extract_text())
    active = [(slot, code) for slot, code in enumerate(codes, start=1) if code != "-"]
    if len(active) != len(material_rows):
        raise ValueError("Different material counts in the monthly reports.")
    columns = {
        slot: (row["name"], 1000 if code in TONNE_COLUMNS else 1)
        for (slot, code), row in zip(active, material_rows, strict=True)
    }
    recipes = []
    totals = None
    current = None
    for page in document.pages:
        if production_columns(page.extract_text()) != codes:
            raise ValueError("Production columns changed within the report.")
        body = False
        for line in page.extract_text_lines():
            text = line["text"]
            if text.startswith("Číslo R"):
                body = True
                continue
            if not body:
                continue
            label, cells = numeric_cells(line)
            if label == "Celkem" and 0 in cells:
                if totals is not None:
                    raise ValueError("Duplicate production totals.")
                totals = cells
            elif 0 in cells:
                current = {"label": recipe_label(label), "m3": cells[0], "cells": cells}
                recipes.append(current)
            elif cells:
                raise ValueError("Production recipe row has no volume.")
            elif current is not None and totals is None and not text.startswith("Celkem"):
                current["label"] = recipe_label(current["label"] + " · " + text)
    if totals is None or abs(totals[0] - company_total) > Decimal("0.01") or not recipes:
        raise ValueError("Production volume does not reconcile with the company report.")
    if abs(sum(row["m3"] for row in recipes) - company_total) > (len(recipes) + 1) * Decimal("0.005"):
        raise ValueError(f"Sum of recipe volumes does not match the report total (difference {sum(row['m3'] for row in recipes) - company_total} m3).")
    allowed_slots = {0, *columns}
    if set(totals) - allowed_slots or any(set(row["cells"]) - allowed_slots for row in recipes):
        raise ValueError("Material values outside the supported columns.")
    for (slot, (_, scale)), material in zip(columns.items(), material_rows, strict=True):
        precision = Decimal("0.05")
        actual = Decimal(material["actual_kg"])
        detail_precision = Decimal("0.5").scaleb(actual.as_tuple().exponent)
        total = totals.get(slot, Decimal(0))
        if (slot not in totals and actual != 0) or abs(total * scale - actual) > precision * scale + detail_precision:
            raise ValueError("Monthly material total does not match the separate consumption report.")
        rounded = [row["cells"][slot] for row in recipes if slot in row["cells"]]
        if abs(sum(rounded) - total) > (len(rounded) + 1) * precision:
            raise ValueError("Sum of recipe consumption does not reconcile within printed rounding.")
    return [
        {
            "label": row["label"],
            "m3": str(row["m3"]),
            "materials_kg": {
                name: str(row["cells"][slot] * scale)
                for slot, (name, scale) in columns.items()
                if slot in row["cells"]
            },
        }
        for row in recipes
    ]


def convert(paths):
    periods = defaultdict(dict)
    seen = set()
    for path in paths:
        with pdfplumber.open(path) as document:
            first = document.pages[0].extract_text() or ""
            title = normalized(first.split("\n", 1)[0])
            kind = next((kind for prefix, kind in REPORT_TYPES.items() if title.startswith(prefix)), None)
            if kind is None:
                raise ValueError("Unsupported PDF report title.")
            month = report_period(first)
        digest = sha256(path.read_bytes()).hexdigest()
        if digest in seen or kind in periods[month]:
            raise ValueError(f"{month}: duplicate {kind} report.")
        seen.add(digest)
        periods[month][kind] = (path, digest)
    result = []
    for month, reports in sorted(periods.items()):
        try:
            if set(reports) != set(REPORT_TYPES.values()):
                raise ValueError("All three reports are required.")
            with pdfplumber.open(reports["companies"][0]) as document:
                totals = re.findall(r"(?m)^Celkem +(-?\d+(?: \d{3})*,\d+)$", document.pages[-1].extract_text())
                if len(totals) != 1:
                    raise ValueError("Missing unique company report total.")
                volume = decimal(totals[0])
            with pdfplumber.open(reports["consumption"][0]) as document:
                materials = read_consumption([page.extract_text() for page in document.pages])
            with pdfplumber.open(reports["production"][0]) as document:
                recipes = read_production(document, materials, volume)
            fingerprint = sha256("".join(sorted(digest for _, digest in reports.values())).encode("ascii")).hexdigest()
            result.append({"month": month, "fingerprint": fingerprint, "m3": str(volume), "materials": materials, "recipes": recipes})
        except ValueError as exc:
            raise ValueError(f"{month}: {exc}") from exc
    if not result:
        raise ValueError("No complete report sets found.")
    return {"version": 1, "months": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path, help="Local output filename, for example data/zeman-months.json")
    args = parser.parse_args()
    paths = sorted(path for path in args.folder.rglob("*") if path.suffix.lower() == ".pdf")
    try:
        dataset = convert(paths)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(dataset, output, ensure_ascii=False, indent=2)
            output.write("\n")
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
    print(f"Verified {len(dataset['months'])} months and {sum(len(m['recipes']) for m in dataset['months'])} recipe rows.")


if __name__ == "__main__":
    main()
