"""
Corporate travel JSON parser (Concur / Navan export shape).

Handles three segment types: FLIGHT, HOTEL, CAR.
Key real-world messiness handled:
  - Flight distances are NOT in the export — derived via Haversine from IATA codes
    with a 9% DEFRA routing uplift for non-direct routing / holding / taxi
  - Short-haul (<1500 km) vs long-haul (≥1500 km) classification
  - Business-class cabin flagged for analyst awareness (higher emission factor)
  - Hotel nights derived from checkIn/checkOut date difference
  - Car rental-days derived from pickupTime/dropoffTime
  - Cancelled bookings parsed but flagged for rejection
  - Rail segments ignored (not in scope for this prototype)
"""
import json
import math
import re
from datetime import date

from core.models import AuditEntry, NormalizedRecord, RawDataSource


IATA_AIRPORT_COORDINATES: dict[str, tuple[float, float]] = {
    "JFK": (40.6413, -73.7781), "LHR": (51.4700, -0.4543),
    "FRA": (50.0379,  8.5622),  "HAM": (53.6304,  9.9882),
    "MUC": (48.3537, 11.7750),  "WAW": (52.1657, 20.9671),
    "SFO": (37.6213, -122.3790),"IAH": (29.9902, -95.3368),
    "LAX": (33.9425, -118.4081),"ORD": (41.9742, -87.9073),
    "CDG": (49.0097,  2.5479),  "AMS": (52.3105,  4.7683),
    "SIN": ( 1.3644, 103.9915), "HND": (35.5494, 139.7798),
    "DXB": (25.2532, 55.3657),  "ATL": (33.6407, -84.4277),
    "BOS": (42.3656, -71.0096), "SEA": (47.4502, -122.3088),
    "DEN": (39.8561, -104.6737),"WRO": (51.1027, 16.8858),
}

DEFRA_ROUTING_UPLIFT = 1.09
SHORT_HAUL_THRESHOLD_KM = 1500


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance in kilometres between two GPS coordinates.

    Uses the Haversine formula with Earth radius = 6371 km.
    """
    earth_radius_km = 6371
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(delta_lon / 2) ** 2
    )
    return earth_radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _extract_date(value) -> date | None:
    """
    Extract a date from an ISO 8601 datetime string or a plain YYYY-MM-DD string.

    Returns None for None or unrecognised input.
    """
    if not value:
        return None
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(value).strip())
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def _parse_flight_segment(
    segment: dict,
    booking: dict,
    client,
    raw_source: RawDataSource,
    booking_warnings: list[str],
) -> NormalizedRecord:
    """
    Create a NormalizedRecord for a FLIGHT segment.

    Distance is computed via Haversine from IATA codes and multiplied by the
    DEFRA 9% routing uplift. If either airport is missing from the lookup table,
    distance is set to 0 and the record gets ERROR status.
    """
    warnings = list(booking_warnings)

    departure_airport = segment.get("departureAirport", "")
    arrival_airport = segment.get("arrivalAirport", "")

    departure_coords = IATA_AIRPORT_COORDINATES.get(departure_airport)
    arrival_coords = IATA_AIRPORT_COORDINATES.get(arrival_airport)

    flight_distance_km: int | None = None
    if departure_coords and arrival_coords:
        raw_km = _haversine_km(
            departure_coords[0], departure_coords[1],
            arrival_coords[0], arrival_coords[1],
        )
        flight_distance_km = round(raw_km * DEFRA_ROUTING_UPLIFT)
    else:
        unknown_codes = [c for c in [departure_airport, arrival_airport] if c not in IATA_AIRPORT_COORDINATES]
        warnings.append(f"Unknown airport(s): {', '.join(unknown_codes)} — distance unavailable")

    cabin_class = segment.get("cabin", "Economy")
    if cabin_class.lower() == "business":
        warnings.append("Business class — higher emission factor applies")

    activity_type = (
        "Short-Haul Flight"
        if flight_distance_km and flight_distance_km < SHORT_HAUL_THRESHOLD_KM
        else "Long-Haul Flight"
    )

    activity_date = _extract_date(segment.get("departureTime"))
    if not activity_date:
        warnings.append("Missing departure date — defaulting to 2024-01-01")
        activity_date = date(2024, 1, 1)

    validation_status = (
        "ERROR" if flight_distance_km is None else ("WARNING" if warnings else "PENDING")
    )

    return NormalizedRecord.objects.create(
        client=client,
        raw_source=raw_source,
        source_type="TRAVEL",
        scope=3,
        activity_type=activity_type,
        activity_date=activity_date,
        facility_name=f"{departure_airport} → {arrival_airport}",
        original_value=flight_distance_km or 0,
        original_unit="passenger-km",
        normalized_value=flight_distance_km or 0,
        normalized_unit="passenger-km",
        metadata={
            "segment_type":      "FLIGHT",
            "departure_airport": departure_airport,
            "arrival_airport":   arrival_airport,
            "distance_km":       flight_distance_km,
            "cabin":             cabin_class,
            "carrier":           segment.get("carrier", ""),
            "flight_number":     segment.get("flightNumber", ""),
            "fare":              segment.get("totalFare"),
            "currency":          segment.get("currency", ""),
            "booking_id":        booking.get("id", ""),
            "traveler":          booking.get("traveler", {}).get("name", ""),
            "scope_justification": f"Business travel — air ({departure_airport}→{arrival_airport})",
        },
        validation_status=validation_status,
        validation_messages=warnings,
    )


def _parse_hotel_segment(
    segment: dict,
    booking: dict,
    client,
    raw_source: RawDataSource,
    booking_warnings: list[str],
) -> NormalizedRecord:
    """
    Create a NormalizedRecord for a HOTEL segment.

    Night count is derived from the checkOut − checkIn date difference.
    A minimum of 1 night is always recorded.
    """
    warnings = list(booking_warnings)

    check_in_date = _extract_date(segment.get("checkIn"))
    check_out_date = _extract_date(segment.get("checkOut"))

    night_count = 1
    activity_date = check_in_date or date(2024, 1, 1)

    if check_in_date and check_out_date:
        night_count = max((check_out_date - check_in_date).days, 1)
    else:
        warnings.append("Missing check-in/check-out — defaulting to 1 night")

    city = segment.get("city", "")
    country = segment.get("country", "")
    hotel_name = segment.get("hotelName", "")

    validation_status = "WARNING" if warnings else "PENDING"

    return NormalizedRecord.objects.create(
        client=client,
        raw_source=raw_source,
        source_type="TRAVEL",
        scope=3,
        activity_type="Hotel Stay",
        activity_date=activity_date,
        facility_name=f"{hotel_name} – {city}, {country}".strip(" –"),
        original_value=night_count,
        original_unit="nights",
        normalized_value=night_count,
        normalized_unit="nights",
        metadata={
            "segment_type": "HOTEL",
            "hotel_name":   hotel_name,
            "city":         city,
            "country":      country,
            "check_in":     check_in_date.isoformat() if check_in_date else None,
            "check_out":    check_out_date.isoformat() if check_out_date else None,
            "nightly_rate": segment.get("nightlyRate"),
            "total_rate":   segment.get("totalRate"),
            "currency":     segment.get("currency", ""),
            "booking_id":   booking.get("id", ""),
            "traveler":     booking.get("traveler", {}).get("name", ""),
            "scope_justification": f"Business travel — hotel in {city}, {country}",
        },
        validation_status=validation_status,
        validation_messages=warnings,
    )


def _parse_car_segment(
    segment: dict,
    booking: dict,
    client,
    raw_source: RawDataSource,
    booking_warnings: list[str],
) -> NormalizedRecord:
    """
    Create a NormalizedRecord for a CAR rental segment.

    Rental days are derived from dropoffTime − pickupTime. Distance is NOT
    estimated — fabricating average km/day would introduce unverifiable data.
    The record always carries a WARNING because no distance is available.
    """
    warnings = list(booking_warnings)
    warnings.append("No distance data — stored as rental-days only")

    pickup_date = _extract_date(segment.get("pickupTime"))
    dropoff_date = _extract_date(segment.get("dropoffTime"))

    rental_days = 1
    activity_date = pickup_date or date(2024, 1, 1)
    if pickup_date and dropoff_date:
        rental_days = max((dropoff_date - pickup_date).days, 1)

    vendor = segment.get("vendor", "")
    pickup_location = segment.get("pickupLocation", "")

    return NormalizedRecord.objects.create(
        client=client,
        raw_source=raw_source,
        source_type="TRAVEL",
        scope=3,
        activity_type="Car Rental",
        activity_date=activity_date,
        facility_name=f"Car Rental – {vendor} ({pickup_location})".strip(),
        original_value=rental_days,
        original_unit="rental-days",
        normalized_value=rental_days,
        normalized_unit="rental-days",
        metadata={
            "segment_type":     "CAR",
            "vendor":           vendor,
            "car_type":         segment.get("carType", ""),
            "pickup_location":  pickup_location,
            "dropoff_location": segment.get("dropoffLocation", ""),
            "total_rate":       segment.get("totalRate"),
            "currency":         segment.get("currency", ""),
            "booking_id":       booking.get("id", ""),
            "traveler":         booking.get("traveler", {}).get("name", ""),
            "scope_justification": "Business travel — car rental",
        },
        validation_status="WARNING",
        validation_messages=warnings,
    )


SEGMENT_HANDLERS = {
    "FLIGHT": _parse_flight_segment,
    "HOTEL":  _parse_hotel_segment,
    "CAR":    _parse_car_segment,
}


def parse_travel_json(
    file_content: str,
    raw_source: RawDataSource,
    client,
) -> tuple[list[NormalizedRecord], list[dict]]:
    """
    Parse a travel bookings JSON and persist one NormalizedRecord per segment.

    Cancelled bookings are parsed and flagged with a warning so the audit trail
    shows they were received and consciously excluded, rather than silently dropped.
    Unknown segment types (e.g. RAIL) are logged as errors.

    Updates raw_source.status, row_count, and error_count before returning.
    Returns (records_created, errors).
    """
    records_created: list[NormalizedRecord] = []
    errors: list[dict] = []

    try:
        payload = json.loads(file_content)
    except json.JSONDecodeError as exc:
        error_entry = {"row": 0, "error": f"Invalid JSON: {exc}"}
        raw_source.status = "ERROR"
        raw_source.parse_errors = [error_entry]
        raw_source.save()
        return [], [error_entry]

    bookings = payload.get("bookings", payload if isinstance(payload, list) else [])
    segment_number = 0

    for booking in bookings:
        is_cancelled = "cancel" in (booking.get("status", "")).lower()
        booking_warnings: list[str] = []
        if is_cancelled:
            booking_warnings.append("Cancelled booking — recommend rejection")

        for segment in booking.get("segments", []):
            segment_number += 1
            segment_type = segment.get("type", "").upper()
            handler = SEGMENT_HANDLERS.get(segment_type)

            if not handler:
                errors.append({"row": segment_number, "error": f"Unknown segment type: {segment_type}"})
                continue

            try:
                record = handler(segment, booking, client, raw_source, booking_warnings)
                AuditEntry.objects.create(
                    normalized_record=record,
                    action="CREATED",
                    previous_status="",
                    new_status=record.validation_status,
                )
                records_created.append(record)
            except Exception as exc:
                errors.append({"row": segment_number, "error": f"{segment_type} parse error: {exc}"})

    raw_source.row_count = len(records_created)
    raw_source.error_count = len(errors)
    raw_source.parse_errors = errors[:50]
    raw_source.status = "DONE" if records_created else "ERROR"
    raw_source.save()

    return records_created, errors
