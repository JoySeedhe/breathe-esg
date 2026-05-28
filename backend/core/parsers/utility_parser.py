"""
Utility electricity CSV parser.

Handles comma-delimited portal exports with columns: Account Number, Meter Number,
Service Address, Billing Period Start/End, Usage (kWh), Demand (kW),
Total Charges ($), Rate Code, Read Type.

Key real-world messiness handled:
  - Billing periods that do not align with calendar months
  - Missing Billing Period Start (falls back to End date with a warning)
  - Estimated meter readings flagged for analyst review
  - Multiple meters per facility in a single file
  - MM/DD/YYYY, YYYY-MM-DD, and DD.MM.YYYY date formats
"""
import csv
import io
import re
from datetime import date

from core.models import AuditEntry, NormalizedRecord, RawDataSource


def _parse_date(date_str: str) -> date | None:
    """
    Parse a date string in MM/DD/YYYY, YYYY-MM-DD, or DD.MM.YYYY format.

    Returns None for empty or unrecognised input.
    """
    if not date_str or not date_str.strip():
        return None
    s = date_str.strip()

    match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if match:
        return date(int(match.group(3)), int(match.group(1)), int(match.group(2)))

    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    match = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s)
    if match:
        return date(int(match.group(3)), int(match.group(2)), int(match.group(1)))

    return None


def parse_utility_csv(
    file_content: str,
    raw_source: RawDataSource,
    client,
) -> tuple[list[NormalizedRecord], list[dict]]:
    """
    Parse a utility electricity CSV and persist one NormalizedRecord per valid row.

    All records are assigned Scope 2 (purchased electricity, GHG Protocol).
    Billing periods are stored raw — proration to calendar months is a reporting
    concern handled downstream, not a storage concern.

    Updates raw_source.status, row_count, and error_count before returning.
    Returns (records_created, errors).
    """
    records_created: list[NormalizedRecord] = []
    errors: list[dict] = []

    reader = csv.DictReader(io.StringIO(file_content))

    if not reader.fieldnames:
        raw_source.status = "ERROR"
        raw_source.parse_errors = [{"row": 0, "error": "No headers found in CSV"}]
        raw_source.save()
        return [], [{"row": 0, "error": "No headers found"}]

    for row_number, raw_row in enumerate(reader, start=2):
        row = {key.strip().lower(): (value.strip() if value else "") for key, value in raw_row.items()}
        warnings: list[str] = []

        try:
            end_date = _parse_date(row.get("billing period end", ""))
            if not end_date:
                errors.append({"row": row_number, "error": "Missing or unparseable billing period end date"})
                continue

            start_date = _parse_date(row.get("billing period start", ""))
            if not start_date:
                warnings.append("Missing billing period start — using end date")
                start_date = end_date

            usage_raw = row.get("usage (kwh)", "")
            if not usage_raw:
                errors.append({"row": row_number, "error": "Missing usage value"})
                continue

            try:
                usage_kwh = float(usage_raw.replace(",", ""))
            except ValueError:
                errors.append({"row": row_number, "error": f"Cannot parse usage: '{usage_raw}'"})
                continue

            if usage_kwh < 0:
                warnings.append("Negative usage detected — possible solar net metering or data error")
                validation_status = "ERROR"
            else:
                validation_status = "PENDING"

            read_type = row.get("read type", "")
            if read_type.lower() == "estimated":
                warnings.append("Estimated meter reading — verify accuracy")

            meter_number = row.get("meter number", "")
            if not meter_number:
                warnings.append("Missing meter number")

            charges_raw = row.get("total charges ($)", "")
            try:
                cost = float(charges_raw.replace("$", "").replace(",", "")) if charges_raw else None
            except ValueError:
                cost = None

            service_address = row.get("service address", "")
            account_number = row.get("account number", "")

            if validation_status != "ERROR" and warnings:
                validation_status = "WARNING"

            record = NormalizedRecord.objects.create(
                client=client,
                raw_source=raw_source,
                source_type="UTILITY",
                scope=2,
                activity_type="Electricity",
                activity_date=start_date,
                facility_name=service_address or account_number,
                original_value=usage_kwh,
                original_unit="kWh",
                normalized_value=usage_kwh,
                normalized_unit="kWh",
                metadata={
                    "account_number":       account_number,
                    "meter_number":         meter_number,
                    "service_address":      service_address,
                    "billing_period_start": start_date.isoformat(),
                    "billing_period_end":   end_date.isoformat(),
                    "read_type":            read_type,
                    "rate_code":            row.get("rate code", ""),
                    "cost_amount":          cost,
                    "cost_currency":        "USD" if cost else None,
                    "scope_justification":  f"Purchased electricity at {service_address}",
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
