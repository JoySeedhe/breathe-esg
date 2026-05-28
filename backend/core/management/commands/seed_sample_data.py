"""
Management command: seed_sample_data

Seeds the demo client with realistic sample data for all three source types.
Idempotent — skips if NormalizedRecords already exist for the demo client.
"""
import json

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from core.models import Client, NormalizedRecord, RawDataSource
from core.parsers.sap_parser import parse_sap_csv
from core.parsers.travel_parser import parse_travel_json
from core.parsers.utility_parser import parse_utility_csv


SAP_CSV = """\
MBLNR;MJAHR;Buchungsdatum;BWART;MATNR;Materialkurztext;WERKS;MENGE;MEINS;DMBTR;WAERS;EBELN;SGTXT;SHKZG
4900012345;2024;15.01.2024;101;000000000050001234;Diesel B7;DE01;12500,000;L;18750,00;EUR;4500001234;Tanklieferung Jan;S
4900012346;2024;15.01.2024;101;000000000050001235;Erdgas (Natural Gas);DE01;45000,000;M3;13500,00;EUR;4500001235;Gaslieferung Q1;S
4900012347;2024;22.01.2024;261;000000000050001234;Diesel B7;DE01;3200,000;L;;EUR;;Verbrauch Fuhrpark KW03;S
4900012348;2024;03.02.2024;101;000000000050001236;Heizöl (Heating Oil);DE02;8500,000;L;12750,00;EUR;4500001240;Heizöllieferung;S
4900012349;2024;10.02.2024;201;000000000050001234;Diesel B7;PL01;5000,000;L;;PLN;;Wydanie paliwa - flota;S
4900012350;2024;15.02.2024;101;000000000050001237;Steinkohle (Hard Coal);DE01;25,000;TO;7500,00;EUR;4500001242;Kohlelieferung Feb;S
4900012351;2024;01.03.2024;261;000000000050001235;Erdgas (Natural Gas);DE01;12000,000;M3;;EUR;;Heizung Werk DE01 Feb;S
4900012352;2024;15.03.2024;101;000000000050001234;Diesel B7;US01;8500,000;GAL;29750,00;USD;4500001250;Fuel delivery March;S
4900012353;2024;20.03.2024;261;000000000050001234;Diesel B7;US01;2200,000;GAL;;USD;;Fleet consumption WK12;S
4900012354;2024;28.03.2024;301;000000000050001234;Diesel B7;DE01;1500,000;L;;EUR;;Transfer DE01->DE02;H
"""

UTILITY_CSV = """\
Account Number,Meter Number,Service Address,Billing Period Start,Billing Period End,Usage (kWh),Demand (kW),Total Charges ($),Rate Code,Read Type
ACC-7721,MTR-001,"450 Industrial Blvd, Houston TX 77001",01/15/2024,02/14/2024,42500,185,5312.50,GSS-1,Actual
ACC-7721,MTR-001,"450 Industrial Blvd, Houston TX 77001",02/15/2024,03/14/2024,38900,172,4862.50,GSS-1,Actual
ACC-7721,MTR-001,"450 Industrial Blvd, Houston TX 77001",03/15/2024,04/14/2024,41200,180,5150.00,GSS-1,Actual
ACC-7721,MTR-002,"450 Industrial Blvd, Houston TX 77001",01/15/2024,02/14/2024,8200,45,1025.00,GSS-1,Actual
ACC-7721,MTR-002,"450 Industrial Blvd, Houston TX 77001",02/15/2024,03/14/2024,7800,42,975.00,GSS-1,Estimated
ACC-7721,MTR-002,"450 Industrial Blvd, Houston TX 77001",03/15/2024,04/14/2024,8500,48,1062.50,GSS-1,Actual
ACC-3390,MTR-010,"12 Logistics Park, Wroclaw 50-001",,03/01/2024,15500,,2325.00,C11,Actual
ACC-3390,MTR-010,"12 Logistics Park, Wroclaw 50-001",03/01/2024,04/01/2024,14200,,2130.00,C11,Actual
ACC-9915,MTR-020,"88 Hafenstrasse, Hamburg 20457",01/01/2024,01/31/2024,95000,420,14250.00,IND-HV,Actual
ACC-9915,MTR-020,"88 Hafenstrasse, Hamburg 20457",02/01/2024,02/29/2024,91000,410,13650.00,IND-HV,Actual
ACC-9915,MTR-020,"88 Hafenstrasse, Hamburg 20457",03/01/2024,03/31/2024,97500,435,14625.00,IND-HV,Actual
ACC-9915,MTR-021,"88 Hafenstrasse, Hamburg 20457",01/01/2024,01/31/2024,12000,55,1800.00,IND-LV,Actual
"""

TRAVEL_JSON = json.dumps({
    "bookings": [
        {
            "id": "BK-2024-0001", "tripName": "Client Meeting Frankfurt",
            "traveler": {"name": "Maria Schmidt", "employeeId": "EMP-1042"},
            "status": "Confirmed",
            "segments": [
                {"type": "FLIGHT", "flightNumber": "LH401", "carrier": "Lufthansa",
                 "departureAirport": "JFK", "arrivalAirport": "FRA",
                 "departureTime": "2024-02-10T18:30:00-05:00", "arrivalTime": "2024-02-11T08:15:00+01:00",
                 "cabin": "Business", "totalFare": 4250.00, "currency": "USD"},
                {"type": "HOTEL", "hotelName": "Steigenberger Frankfurter Hof",
                 "city": "Frankfurt", "country": "DE",
                 "checkIn": "2024-02-11", "checkOut": "2024-02-14",
                 "nightlyRate": 289.00, "totalRate": 867.00, "currency": "EUR"},
                {"type": "FLIGHT", "flightNumber": "LH400", "carrier": "Lufthansa",
                 "departureAirport": "FRA", "arrivalAirport": "JFK",
                 "departureTime": "2024-02-14T10:30:00+01:00", "arrivalTime": "2024-02-14T13:45:00-05:00",
                 "cabin": "Business", "totalFare": 4250.00, "currency": "USD"},
            ],
        },
        {
            "id": "BK-2024-0002", "tripName": "Warsaw Factory Visit",
            "traveler": {"name": "Jan Kowalski", "employeeId": "EMP-2087"},
            "status": "Confirmed",
            "segments": [
                {"type": "FLIGHT", "flightNumber": "LO389", "carrier": "LOT Polish Airlines",
                 "departureAirport": "HAM", "arrivalAirport": "WAW",
                 "departureTime": "2024-03-05T07:00:00+01:00", "arrivalTime": "2024-03-05T09:15:00+01:00",
                 "cabin": "Economy", "totalFare": 312.00, "currency": "EUR"},
                {"type": "CAR", "vendor": "Europcar", "carType": "Compact",
                 "pickupLocation": "Warsaw Chopin Airport", "dropoffLocation": "Warsaw Chopin Airport",
                 "pickupTime": "2024-03-05T10:00:00+01:00", "dropoffTime": "2024-03-07T18:00:00+01:00",
                 "totalRate": 186.00, "currency": "EUR"},
                {"type": "HOTEL", "hotelName": "Marriott Warsaw",
                 "city": "Warsaw", "country": "PL",
                 "checkIn": "2024-03-05", "checkOut": "2024-03-07",
                 "nightlyRate": 145.00, "totalRate": 290.00, "currency": "EUR"},
                {"type": "FLIGHT", "flightNumber": "LO388", "carrier": "LOT Polish Airlines",
                 "departureAirport": "WAW", "arrivalAirport": "HAM",
                 "departureTime": "2024-03-07T20:00:00+01:00", "arrivalTime": "2024-03-07T22:00:00+01:00",
                 "cabin": "Economy", "totalFare": 289.00, "currency": "EUR"},
            ],
        },
        {
            "id": "BK-2024-0003", "tripName": "Houston Site Inspection",
            "traveler": {"name": "James Chen", "employeeId": "EMP-3201"},
            "status": "Cancelled",
            "segments": [
                {"type": "FLIGHT", "flightNumber": "UA1524", "carrier": "United Airlines",
                 "departureAirport": "SFO", "arrivalAirport": "IAH",
                 "departureTime": "2024-03-12T06:00:00-07:00", "arrivalTime": "2024-03-12T11:30:00-05:00",
                 "cabin": "Economy", "totalFare": 385.00, "currency": "USD"},
            ],
        },
        {
            "id": "BK-2024-0004", "tripName": "Annual Conference NYC",
            "traveler": {"name": "Priya Patel", "employeeId": "EMP-1088"},
            "status": "Confirmed",
            "segments": [
                {"type": "FLIGHT", "flightNumber": "BA178", "carrier": "British Airways",
                 "departureAirport": "LHR", "arrivalAirport": "JFK",
                 "departureTime": "2024-01-20T09:00:00+00:00", "arrivalTime": "2024-01-20T12:00:00-05:00",
                 "cabin": "Economy", "totalFare": 680.00, "currency": "GBP"},
                {"type": "HOTEL", "hotelName": "Hilton Midtown",
                 "city": "New York", "country": "US",
                 "checkIn": "2024-01-20", "checkOut": "2024-01-24",
                 "nightlyRate": 320.00, "totalRate": 1280.00, "currency": "USD"},
                {"type": "FLIGHT", "flightNumber": "BA179", "carrier": "British Airways",
                 "departureAirport": "JFK", "arrivalAirport": "LHR",
                 "departureTime": "2024-01-24T19:00:00-05:00", "arrivalTime": "2024-01-25T07:00:00+00:00",
                 "cabin": "Economy", "totalFare": 720.00, "currency": "GBP"},
            ],
        },
        {
            "id": "BK-2024-0005", "tripName": "Munich Warehouse Audit",
            "traveler": {"name": "Maria Schmidt", "employeeId": "EMP-1042"},
            "status": "Confirmed",
            "segments": [
                {"type": "FLIGHT", "flightNumber": "LH1823", "carrier": "Lufthansa",
                 "departureAirport": "HAM", "arrivalAirport": "MUC",
                 "departureTime": "2024-03-18T07:00:00+01:00", "arrivalTime": "2024-03-18T08:10:00+01:00",
                 "cabin": "Economy", "totalFare": 189.00, "currency": "EUR"},
                {"type": "HOTEL", "hotelName": "NH München Messe",
                 "city": "Munich", "country": "DE",
                 "checkIn": "2024-03-18", "checkOut": "2024-03-19",
                 "nightlyRate": 159.00, "totalRate": 159.00, "currency": "EUR"},
                {"type": "FLIGHT", "flightNumber": "LH1828", "carrier": "Lufthansa",
                 "departureAirport": "MUC", "arrivalAirport": "HAM",
                 "departureTime": "2024-03-19T19:30:00+01:00", "arrivalTime": "2024-03-19T20:50:00+01:00",
                 "cabin": "Economy", "totalFare": 199.00, "currency": "EUR"},
            ],
        },
    ]
})


class Command(BaseCommand):
    help = "Seed sample data for all three sources into the demo client."

    def handle(self, *args, **options):
        """
        Create RawDataSource records and parse sample data for the demo client.

        Skips silently if records already exist to keep the command idempotent.
        Run seed_client first to ensure the demo client exists.
        """
        try:
            client = Client.objects.get(slug="demo")
        except Client.DoesNotExist:
            self.stdout.write(self.style.ERROR(
                'Client "demo" not found. Run `python manage.py seed_client` first.'
            ))
            return

        if NormalizedRecord.objects.filter(client=client).exists():
            self.stdout.write("Sample data already exists for demo client. Skipping.")
            return

        self.stdout.write("Seeding sample data...")

        sap_source = RawDataSource.objects.create(
            client=client,
            original_filename="sap_fuel_export.csv",
            source_type="SAP",
            status="PROCESSING",
        )
        sap_source.file.save("sap_fuel_export.csv", ContentFile(SAP_CSV.encode()))
        sap_records, sap_errors = parse_sap_csv(SAP_CSV, sap_source, client)
        self.stdout.write(f"  SAP: {len(sap_records)} records, {len(sap_errors)} errors")

        utility_source = RawDataSource.objects.create(
            client=client,
            original_filename="utility_electricity.csv",
            source_type="UTILITY",
            status="PROCESSING",
        )
        utility_source.file.save("utility_electricity.csv", ContentFile(UTILITY_CSV.encode()))
        utility_records, utility_errors = parse_utility_csv(UTILITY_CSV, utility_source, client)
        self.stdout.write(f"  UTILITY: {len(utility_records)} records, {len(utility_errors)} errors")

        travel_source = RawDataSource.objects.create(
            client=client,
            original_filename="travel_bookings.json",
            source_type="TRAVEL",
            status="PROCESSING",
        )
        travel_source.file.save("travel_bookings.json", ContentFile(TRAVEL_JSON.encode()))
        travel_records, travel_errors = parse_travel_json(TRAVEL_JSON, travel_source, client)
        self.stdout.write(f"  TRAVEL: {len(travel_records)} records, {len(travel_errors)} errors")

        total = NormalizedRecord.objects.filter(client=client).count()
        self.stdout.write(self.style.SUCCESS(f"\nDone. {total} total records for demo client."))
