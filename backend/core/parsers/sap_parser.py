"""
SAP fuel & procurement CSV parser.

Handles semicolon or comma-delimited flat-file exports from SAP MB51 / custom
ABAP reports. Key real-world messiness handled:
  - German column headers (Buchungsdatum, Materialkurztext, Menge)
  - DD.MM.YYYY dates and German decimal format (12.500,000 → 12500.0)
  - Movement types 101 / 201 / 261 / 301 mapped to scope and status
  - Mixed units: L, LTR, GAL, M3, GJ, TO, T, KG
  - Credit entries (SHKZG=H) flagged for rejection
"""
import csv
import io
import re
from datetime import date

from core.models import AuditEntry, NormalizedRecord, RawDataSource


GERMAN_TO_INTERNAL_HEADER = {
    "buchungsdatum": "posting_date",
    "budat":         "posting_date",
    "mblnr":         "doc_number",
    "mjahr":         "doc_year",
    "bwart":         "movement_type",
    "matnr":         "material_number",
    "materialkurztext": "material_text",
    "werks":         "plant_code",
    "menge":         "quantity",
    "meins":         "unit",
    "dmbtr":         "amount",
    "waers":         "currency",
    "ebeln":         "po_number",
    "sgtxt":         "item_text",
    "shkzg":         "debit_credit",
}

PLANT_LOOKUP = {
    "DE01": {"name": "Hamburg Manufacturing",  "country": "DE", "city": "Hamburg",  "type": "Manufacturing"},
    "DE02": {"name": "Munich Logistics Hub",   "country": "DE", "city": "Munich",   "type": "Warehouse"},
    "PL01": {"name": "Wroclaw Assembly",       "country": "PL", "city": "Wroclaw",  "type": "Manufacturing"},
    "US01": {"name": "Houston Distribution",   "country": "US", "city": "Houston",  "type": "Distribution Center"},
}

UNIT_CONVERSIONS = {
    ("L",   "liquid"): ("L",  1.0),
    ("LTR", "liquid"): ("L",  1.0),
    ("GAL", "liquid"): ("L",  3.78541),
    ("M3",  "gas"):    ("m³", 1.0),
    ("GJ",  "gas"):    ("m³", 26.14),
    ("TO",  "solid"):  ("kg", 1000.0),
    ("T",   "solid"):  ("kg", 1000.0),
    ("KG",  "solid"):  ("kg", 1.0),
}


def _detect_delimiter(text: str) -> str:
    """Return ';' if the first line contains more semicolons than commas, else ','."""
    first_line = text.split("\n")[0]
    return ";" if first_line.count(";") > first_line.count(",") else ","


def _parse_german_decimal(value_str: str) -> float | None:
    """
    Convert a German-locale decimal string to a Python float.

    German format uses a period as the thousands separator and a comma as the
    decimal separator (e.g. '12.500,000' → 12500.0). Returns None for empty
    or unparseable input.
    """
    if not value_str or not value_str.strip():
        return None
    cleaned = value_str.strip()
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_date(date_str: str) -> date | None:
    """
    Parse a date string in DD.MM.YYYY, MM/DD/YYYY, or YYYY-MM-DD format.

    Returns None for empty or unrecognised input.
    """
    if not date_str or not date_str.strip():
        return None
    s = date_str.strip()

    match = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s)
    if match:
        return date(int(match.group(3)), int(match.group(2)), int(match.group(1)))

    match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if match:
        return date(int(match.group(3)), int(match.group(1)), int(match.group(2)))

    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    return None


def _classify_fuel(material_text: str) -> tuple[str, str]:
    """
    Derive an activity_type label and a fuel_category key from the SAP material text.

    fuel_category is used to select the correct unit conversion. Returns a generic
    'liquid' category for unrecognised materials so that a unit warning is raised
    rather than a hard error.
    """
    text_lower = material_text.lower()
    if "diesel" in text_lower:
        return "Diesel Consumption", "liquid"
    if "erdgas" in text_lower or "natural gas" in text_lower or "gas" in text_lower:
        return "Natural Gas Consumption", "gas"
    if "kohle" in text_lower or "coal" in text_lower:
        return "Coal Consumption", "solid"
    if "heizöl" in text_lower or "heizoel" in text_lower or "heating oil" in text_lower:
        return "Heating Oil Consumption", "liquid"
    return "Fuel Consumption (Unclassified)", "liquid"


def parse_sap_csv(
    file_content: str,
    raw_source: RawDataSource,
    client,
) -> tuple[list[NormalizedRecord], list[dict]]:
    """
    Parse a SAP fuel/procurement CSV and persist one NormalizedRecord per valid row.

    For each row:
    - Unparseable dates or quantities → error, no record created.
    - Unknown units or plant codes → WARNING status, record created.
    - Credit entries (SHKZG=H) and stock transfers (BWART=301) → WARNING and
      flagged for analyst rejection.

    Updates raw_source.status, row_count, and error_count before returning.
    Returns (records_created, errors).
    """
    records_created: list[NormalizedRecord] = []
    errors: list[dict] = []

    delimiter = _detect_delimiter(file_content)
    reader = csv.DictReader(io.StringIO(file_content), delimiter=delimiter)

    normalised_headers = {
        raw_field: GERMAN_TO_INTERNAL_HEADER.get(raw_field.strip().lower(), raw_field.strip().lower())
        for raw_field in (reader.fieldnames or [])
    }

    for row_number, raw_row in enumerate(reader, start=2):
        row = {
            normalised_headers.get(key, key): (value.strip() if value else "")
            for key, value in raw_row.items()
        }
        warnings: list[str] = []

        try:
            posting_date = _parse_date(row.get("posting_date", ""))
            if not posting_date:
                errors.append({"row": row_number, "error": f"Cannot parse date: '{row.get('posting_date', '')}'"})
                continue

            quantity = _parse_german_decimal(row.get("quantity", ""))
            if quantity is None or quantity <= 0:
                errors.append({"row": row_number, "error": f"Invalid quantity: '{row.get('quantity', '')}'"})
                continue

            movement_type = row.get("movement_type", "")
            debit_credit = row.get("debit_credit", "S")
            material_text = row.get("material_text", "")

            activity_type, fuel_category = _classify_fuel(material_text)

            if movement_type in ("261", "201"):
                scope = 1
                scope_justification = f"Direct combustion of {activity_type.lower()} at facility"
            elif movement_type == "101":
                scope = 3
                scope_justification = f"Upstream procurement of {activity_type.lower()}"
            elif movement_type == "301":
                scope = 1
                scope_justification = "Stock transfer — excluded from emission accounting"
                warnings.append("Stock transfer (BWART 301) — recommend rejection")
            else:
                scope = 1
                scope_justification = f"Fuel movement type {movement_type}"
                warnings.append(f"Unusual movement type: {movement_type}")

            if debit_credit == "H":
                warnings.append("Credit entry (SHKZG=H) — reversal, recommend rejection")

            source_unit = row.get("unit", "").strip().upper()
            conversion_key = (source_unit, fuel_category)
            if conversion_key in UNIT_CONVERSIONS:
                target_unit, conversion_factor = UNIT_CONVERSIONS[conversion_key]
                normalized_value = round(quantity * conversion_factor, 2)
                if conversion_factor != 1.0:
                    warnings.append(f"Unit converted: {source_unit} → {target_unit} (×{conversion_factor})")
            else:
                target_unit = source_unit
                normalized_value = quantity
                warnings.append(f"Unknown unit '{source_unit}' for {fuel_category} — stored as-is")

            plant_code = row.get("plant_code", "")
            plant_info = PLANT_LOOKUP.get(plant_code)
            if not plant_info:
                warnings.append(f"Unknown plant code: '{plant_code}'")

            facility_name = plant_info["name"] if plant_info else f"Unknown ({plant_code})"

            cost = _parse_german_decimal(row.get("amount", ""))
            currency = row.get("currency", "")

            validation_status = "ERROR" if any("error" in w.lower() for w in warnings) else (
                "WARNING" if warnings else "PENDING"
            )

            record = NormalizedRecord.objects.create(
                client=client,
                raw_source=raw_source,
                source_type="SAP",
                scope=scope,
                activity_type=activity_type,
                activity_date=posting_date,
                facility_name=facility_name,
                original_value=quantity,
                original_unit=row.get("unit", "").strip(),
                normalized_value=normalized_value,
                normalized_unit=target_unit,
                metadata={
                    "doc_number":        row.get("doc_number", ""),
                    "movement_type":     movement_type,
                    "plant_code":        plant_code,
                    "plant_name":        facility_name,
                    "country":           plant_info["country"] if plant_info else "",
                    "material_text":     material_text,
                    "item_text":         row.get("item_text", ""),
                    "cost_amount":       cost,
                    "cost_currency":     currency,
                    "debit_credit":      debit_credit,
                    "scope_justification": scope_justification,
                },
                validation_status=validation_status,
                validation_messages=warnings,
            )

            AuditEntry.objects.create(
                normalized_record=record,
                action="CREATED",
                previous_status="",
                new_status=validation_status,
            )
            records_created.append(record)

        except Exception as exc:
            errors.append({"row": row_number, "error": str(exc)})

    raw_source.row_count = len(records_created)
    raw_source.error_count = len(errors)
    raw_source.parse_errors = errors[:50]
    raw_source.status = "DONE" if records_created else "ERROR"
    raw_source.save()

    return records_created, errors
