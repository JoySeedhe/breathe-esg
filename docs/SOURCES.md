------------------------------------------------------------
START OF SOURCES.md
------------------------------------------------------------

# SOURCES.md — Data Source Research & Sample Data Design

## 1. SAP Fuel & Procurement Data

### Real-World Format Researched

SAP flat-file CSV export joining material document header (MKPF) and line items (MSEG) tables, optionally enriched with purchasing document items (EKPO) for procurement cost data. This is the standard extract that enterprise clients dump from SAP ECC or S/4HANA via transaction MB51 (Material Document List) or a custom ABAP report scheduled as a periodic job.

Key fields from the SAP tables:
- **MKPF**: MBLNR (material document number), MJAHR (document year), BLDAT (document date), BUDAT (posting date)
- **MSEG**: BWART (movement type), MATNR (material number), WERKS (plant code), MENGE (quantity), MEINS (base unit of measure), DMBTR (amount in local currency), WAERS (currency), SHKZG (debit/credit indicator), SGTXT (item text)
- **EKPO** (optional join): EBELN (purchase order number), TXZ01 (PO item text)

The export typically arrives as a semicolon-delimited CSV when the SAP system is configured for a German locale, or comma-delimited for English-locale systems. Column headers may be German labels (Buchungsdatum, Materialkurztext, Menge) or SAP technical field names (BUDAT, MAKTX, MENGE), depending on who ran the export and how the ALV grid was configured.

### Realistic Messiness Learned

- **Date formats**: German-configured SAP uses DD.MM.YYYY (e.g., `15.01.2024`). English-configured uses MM/DD/YYYY. Some custom exports use YYYYMMDD with no separators. A single file is consistent, but different clients send different formats.
- **Decimal separators**: German locale uses comma as decimal separator and period as thousands separator. `12.500,000` means 12,500.000. This is the single most common parsing failure for non-European systems.
- **German column headers**: "Buchungsdatum" (posting date), "Materialkurztext" (material short text), "Menge" (quantity). Not all columns are translated — MBLNR, BWART, WERKS stay technical.
- **Movement types**: The semantics are encoded in BWART. 101 = goods receipt (fuel delivered to site), 261 = consumption for production, 201 = goods issue (fuel dispatched to fleet), 301 = stock transfer between plants. Only 261/201 represent actual combustion (Scope 1); 101 is procurement (Scope 3); 301 is internal logistics (excluded).
- **Plant codes**: Opaque 4-character codes (e.g., "DE01", "PL01"). Without a plant master lookup table (from SAP table T001W), these are meaningless. Clients maintain this mapping but rarely include it in the fuel export.
- **Units are NOT normalized**: Diesel in liters (L), coal in metric tons (TO), natural gas in cubic meters (M3) or gigajoules (GJ), US plants in gallons (GAL). The base unit of measure (MEINS) reflects how the material master was originally configured, not any standard.
- **Credit entries**: SHKZG = "H" indicates a credit/reversal. These should be excluded from emission accounting but are easily mistaken for regular entries if not checked.
- **Currency**: Local to the company code (Buchungskreis). A German plant posts in EUR, a Polish plant in PLN, a US plant in USD. No conversion is done in the export.

### Exact Sample Data Fabricated

**File: `sap_fuel_export.csv`** — 10 data rows, semicolon-delimited

```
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
```

Column details:
- `MBLNR` (string): Material document number, 10-digit
- `MJAHR` (string): Document year
- `Buchungsdatum` (string): Posting date in DD.MM.YYYY — **German header name**
- `BWART` (string): Movement type — 101, 201, 261, 301
- `MATNR` (string): Material number, zero-padded to 18 chars (SAP standard)
- `Materialkurztext` (string): Material short text — **German header name**, free-form, used for fuel classification
- `WERKS` (string): Plant code — DE01, DE02, PL01, US01
- `MENGE` (string): Quantity in German decimal format (`12500,000` = 12500.0)
- `MEINS` (string): Unit of measure — L, M3, TO, GAL
- `DMBTR` (string): Amount in local currency, German decimal format. **Blank for consumption postings** (261/201)
- `WAERS` (string): Currency code — EUR, PLN, USD
- `EBELN` (string): Purchase order number. **Blank for consumption postings**
- `SGTXT` (string): Item text — mix of German ("Verbrauch Fuhrpark KW03") and Polish ("Wydanie paliwa - flota") and English ("Fuel delivery March")
- `SHKZG` (string): Debit/credit indicator — S (debit, normal) or H (credit, reversal)

**How messiness appears:**
- Row 10 (`4900012354`): Movement type 301 (transfer) with SHKZG=H (credit) — must be excluded from emissions
- Row 5 (`4900012349`): Polish plant PL01 with Polish-language item text and PLN currency
- Rows 8-9 (`US01`): US plant uses GAL (gallons) instead of L (liters) — requires unit conversion
- Row 6 (`4900012350`): Coal in TO (metric tons) — different unit family than liquid fuels
- Rows 3, 5, 7, 9: DMBTR and EBELN are blank — consumption postings carry no cost or PO reference
- All quantities use German decimal format (comma as decimal separator)

**Plant lookup table (`plant_master.csv`):**
```
WERKS;Plant Name;Country;City;Facility Type
DE01;Hamburg Manufacturing;DE;Hamburg;Manufacturing
DE02;Munich Logistics Hub;DE;Munich;Warehouse
PL01;Wroclaw Assembly;PL;Wroclaw;Manufacturing
US01;Houston Distribution;US;Houston;Distribution Center
```

### Justification for Sample Data Shape

The sample exercises every parsing branch: German dates and decimals, all four movement types (101/201/261/301), four different plants across three countries, four different units (L/M3/TO/GAL), three currencies, a credit entry, blank amount fields, and mixed-language item text. Each messiness item exists because I observed it in real SAP export documentation and practitioner forums. The 10-row size is small enough to verify parser output by hand while covering all edge cases.

### What Would Break in Production

- **Unknown plant codes**: A real client may have 50+ plants. Any code not in the lookup table produces a record with no facility name, country, or facility type — we flag as a warning, but production needs a mandatory plant master upload before SAP ingestion.
- **Unicode errors**: Umlauts in "Heizöl" and "München" break if the file is saved as Latin-1 but read as UTF-8. Production needs charset detection (chardet library).
- **Unrecognized units**: SAP has hundreds of units of measure (KWH, GJ, BBL, CF, etc.). Our mapping table handles 6; any other triggers an error flag.
- **50+ column exports**: Real exports include batch numbers, storage locations, cost centers, profit centers, controlling area. A production parser needs configurable column mapping per client, not a fixed header map.
- **Movement type 301 pairing**: Stock transfers produce paired debit/credit entries across two plants. Real logic must match and cancel them; we simply exclude credit entries, which could miss a standalone debit-side 301.
- **Material master dependency**: We classify fuel type from material short text ("Diesel B7" → diesel). If the client's material text says "Betriebsstoff Kat. II" (operating fuel category II), our pattern matching fails. Production needs MARA table join or client-provided classification mapping.
- **IDoc/RFC real-time integration**: Enterprise clients expect automated data pull, not file upload. This requires SAP middleware (PI/PO or CPI).

---

## 2. Utility Electricity Data

### Real-World Format Researched

CSV export from a utility customer portal, following conventions similar to the Green Button standard (NAESB ESPI — North American Energy Standards Board, Energy Service Provider Interface). Utilities like Duke Energy, PG&E, National Grid, and E.ON offer "Download My Data" features that export 13-24 months of billing history as a flat CSV.

Key columns in a typical portal export:
- Account Number (utility account identifier)
- Meter Number (physical meter ID; a facility may have multiple)
- Service Address (free-text, often with quotes for comma-containing addresses)
- Billing Period Start / End (date range for the bill)
- Usage (kWh) (consumption for the period)
- Demand (kW) (peak demand, relevant for demand charges but not emissions)
- Total Charges ($) (bill amount)
- Rate Code (tariff schedule identifier)
- Read Type (Actual vs Estimated)

### Realistic Messiness Learned

- **Billing periods don't align with calendar months**: A cycle might run Jan 15 – Feb 14 (30 days), or Nov 23 – Dec 22 (29 days). This is the #1 pain point for ESG reporting that needs calendar-month or calendar-quarter totals.
- **Multiple meters per facility**: Large industrial sites have main meters plus submeters for HVAC, production floor, lighting. Each appears as a separate row per billing period.
- **Estimated readings**: When a meter reader can't access the meter (locked gate, weather), the utility estimates. The next actual read produces a "true-up" that can result in negative adjustments. Estimated reads should be flagged for analyst review.
- **Missing fields**: Some exports leave Billing Period Start blank (only End is guaranteed). Demand (kW) is absent for non-demand-metered accounts. European utilities structure tariffs differently — Demand column may be entirely empty.
- **Usage units**: Almost always kWh for electricity, but large industrial accounts (>1MW) sometimes report in MWh.
- **Date format**: US utilities use MM/DD/YYYY. European utilities may use DD.MM.YYYY or YYYY-MM-DD.

### Exact Sample Data Fabricated

**File: `utility_electricity.csv`** — 12 data rows, comma-delimited

```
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
```

Column details:
- `Account Number` (string): Utility account identifier (ACC-7721, ACC-3390, ACC-9915)
- `Meter Number` (string): Physical meter ID (MTR-001, MTR-002, MTR-010, MTR-020, MTR-021)
- `Service Address` (string): Quoted free-text with commas inside ("450 Industrial Blvd, Houston TX 77001")
- `Billing Period Start` (string): Date in MM/DD/YYYY format. **Can be blank** (row 7)
- `Billing Period End` (string): Date in MM/DD/YYYY format. Always present.
- `Usage (kWh)` (numeric): Consumption for the billing period
- `Demand (kW)` (numeric): Peak demand. **Blank for European accounts** (rows 7-8)
- `Total Charges ($)` (numeric): Bill amount
- `Rate Code` (string): Tariff identifier — GSS-1 (US general service), C11 (Polish commercial), IND-HV/IND-LV (German industrial high/low voltage)
- `Read Type` (string): "Actual" or "Estimated"

**How messiness appears:**
- Row 7 (ACC-3390, first entry): **Missing Billing Period Start** — only end date provided. Parser must handle gracefully.
- Row 5 (ACC-7721, MTR-002): **Estimated read type** — should trigger a warning for analyst review.
- Rows 1-6: Billing periods run 15th-to-14th, **misaligned with calendar months**.
- Rows 9-11 (ACC-9915): Billing periods happen to be calendar-month-aligned — realistic for some EU utilities.
- Two meters at same Houston address (MTR-001 and MTR-002); two meters at same Hamburg address (MTR-020 and MTR-021).
- Rows 7-8: Demand column **blank** for Polish facility.
- Addresses span US, Poland, and Germany — matching the SAP plant locations for cross-source validation.

### Justification for Sample Data Shape

The sample exercises: misaligned billing periods, missing start dates, estimated readings, multiple meters per facility, blank demand columns, and three distinct facilities across three countries. The 12 rows cover enough billing periods to show temporal patterns while remaining hand-verifiable. The addresses intentionally match SAP plant locations (Houston, Wroclaw, Hamburg) so an evaluator can see cross-source facility correlation.

### What Would Break in Production

- **PDF bill parsing**: Many utilities (especially European) only provide PDF invoices, not CSV exports. Production needs OCR/PDF extraction using tools like AWS Textract or custom PDF parsers.
- **Green Button Connect API**: Real-time integration for automated data pull requires per-utility OAuth registration — each utility is a separate API provider.
- **Multiple fuel types in one export**: A combined gas+electric utility export has gas in therms and electricity in kWh in the same file. Our parser assumes electricity-only.
- **Utility mergers/acquisitions**: Account numbers change mid-year when utilities merge (e.g., Duke Energy acquiring Piedmont Natural Gas). Historical data appears under old account numbers.
- **Billing periods spanning years**: A cycle running Dec 15, 2023 – Jan 14, 2024 straddles reporting years. Our parser stores as-is, but production reporting must allocate correctly.
- **MWh for large accounts**: Some industrial exports use MWh instead of kWh. Our parser doesn't currently auto-detect the unit column header to determine if conversion is needed.
- **Negative usage**: Facilities with solar panels may show negative net usage (generation > consumption). Our parser would flag this as an error.

---

## 3. Corporate Travel Data (Concur/Navan)

### Real-World Format Researched

JSON export mimicking the shape of the Concur Itinerary v4 API response and the Navan /v1/bookings endpoint. Real corporate travel management platforms export bookings as nested JSON with a top-level array of bookings, each containing traveler information, booking status, and an array of segments (flights, hotels, car rentals, rail).

Key structure from Concur v4 API:
- `bookings[].id` — booking reference
- `bookings[].traveler.name`, `.employeeId` — traveler identity
- `bookings[].status` — "Confirmed", "Completed", "Cancelled"
- `bookings[].segments[].type` — "FLIGHT", "HOTEL", "CAR", "RAIL"
- Flight segments: `departureAirport`, `arrivalAirport` (IATA codes), `departureTime`, `arrivalTime` (ISO 8601 with timezone), `cabin` (Economy/Business/First), `carrier`, `flightNumber`, `totalFare`, `currency`
- Hotel segments: `hotelName`, `city`, `country`, `checkIn`, `checkOut` (date only), `nightlyRate`, `totalRate`, `currency`
- Car segments: `vendor`, `carType`, `pickupLocation`, `dropoffLocation`, `pickupTime`, `dropoffTime`, `totalRate`, `currency`

Critically, **no distance fields exist** for flights. Distance must be derived from airport codes.

### Realistic Messiness Learned

- **Flight distances are NOT in the export**: You must calculate great-circle distance from IATA airport codes using the Haversine formula, then apply a 9% uplift factor (DEFRA GHG Conversion Factors methodology) to account for non-direct routing, holding patterns, taxiing, and stacking.
- **Cabin class matters**: Business class passengers occupy ~2x the floor space per seat compared to economy, so their per-passenger emission allocation is roughly double. First class is ~3x.
- **Hotel emissions**: Measured in per-room-night factors that vary by country and hotel class (10-30 kgCO2e/night per DEFRA). The export gives check-in/check-out dates from which you derive nights — night count is not given directly.
- **Cancelled bookings appear in exports**: The booking status may be "Cancelled" but the segments are still present in the JSON. Must filter by status — only "Confirmed" or "Completed" count.
- **Car rentals lack distance**: Pickup/dropoff locations are provided, but distance driven is never in the export. Only rental days can be derived.
- **Currency varies per booking**: An employee in London books a USD-denominated US hotel and a GBP-denominated flight. Financial data is secondary to activity data for emission purposes.

### Exact Sample Data Fabricated

**File: `travel_bookings.json`** — 5 bookings with 14 total segments

```json
{
  "bookings": [
    {
      "id": "BK-2024-0001",
      "tripName": "Client Meeting Frankfurt",
      "traveler": {"name": "Maria Schmidt", "employeeId": "EMP-1042"},
      "status": "Confirmed",
      "segments": [
        {"type": "FLIGHT", "flightNumber": "LH401", "carrier": "Lufthansa",
         "departureAirport": "JFK", "arrivalAirport": "FRA",
         "departureTime": "2024-02-10T18:30:00-05:00",
         "arrivalTime": "2024-02-11T08:15:00+01:00",
         "cabin": "Business", "totalFare": 4250.00, "currency": "USD"},
        {"type": "HOTEL", "hotelName": "Steigenberger Frankfurter Hof",
         "city": "Frankfurt", "country": "DE",
         "checkIn": "2024-02-11", "checkOut": "2024-02-14",
         "nightlyRate": 289.00, "totalRate": 867.00, "currency": "EUR"},
        {"type": "FLIGHT", "flightNumber": "LH400", "carrier": "Lufthansa",
         "departureAirport": "FRA", "arrivalAirport": "JFK",
         "departureTime": "2024-02-14T10:30:00+01:00",
         "arrivalTime": "2024-02-14T13:45:00-05:00",
         "cabin": "Business", "totalFare": 4250.00, "currency": "USD"}
      ]
    },
    {
      "id": "BK-2024-0002",
      "tripName": "Warsaw Factory Visit",
      "traveler": {"name": "Jan Kowalski", "employeeId": "EMP-2087"},
      "status": "Confirmed",
      "segments": [
        {"type": "FLIGHT", "flightNumber": "LO389", "carrier": "LOT Polish Airlines",
         "departureAirport": "HAM", "arrivalAirport": "WAW",
         "departureTime": "2024-03-05T07:00:00+01:00",
         "arrivalTime": "2024-03-05T09:15:00+01:00",
         "cabin": "Economy", "totalFare": 312.00, "currency": "EUR"},
        {"type": "CAR", "vendor": "Europcar", "carType": "Compact",
         "pickupLocation": "Warsaw Chopin Airport",
         "dropoffLocation": "Warsaw Chopin Airport",
         "pickupTime": "2024-03-05T10:00:00+01:00",
         "dropoffTime": "2024-03-07T18:00:00+01:00",
         "totalRate": 186.00, "currency": "EUR"},
        {"type": "HOTEL", "hotelName": "Marriott Warsaw",
         "city": "Warsaw", "country": "PL",
         "checkIn": "2024-03-05", "checkOut": "2024-03-07",
         "nightlyRate": 145.00, "totalRate": 290.00, "currency": "EUR"},
        {"type": "FLIGHT", "flightNumber": "LO388", "carrier": "LOT Polish Airlines",
         "departureAirport": "WAW", "arrivalAirport": "HAM",
         "departureTime": "2024-03-07T20:00:00+01:00",
         "arrivalTime": "2024-03-07T22:00:00+01:00",
         "cabin": "Economy", "totalFare": 289.00, "currency": "EUR"}
      ]
    },
    {
      "id": "BK-2024-0003",
      "tripName": "Houston Site Inspection",
      "traveler": {"name": "James Chen", "employeeId": "EMP-3201"},
      "status": "Cancelled",
      "segments": [
        {"type": "FLIGHT", "flightNumber": "UA1524", "carrier": "United Airlines",
         "departureAirport": "SFO", "arrivalAirport": "IAH",
         "departureTime": "2024-03-12T06:00:00-07:00",
         "arrivalTime": "2024-03-12T11:30:00-05:00",
         "cabin": "Economy", "totalFare": 385.00, "currency": "USD"}
      ]
    },
    {
      "id": "BK-2024-0004",
      "tripName": "Annual Conference NYC",
      "traveler": {"name": "Priya Patel", "employeeId": "EMP-1088"},
      "status": "Confirmed",
      "segments": [
        {"type": "FLIGHT", "flightNumber": "BA178", "carrier": "British Airways",
         "departureAirport": "LHR", "arrivalAirport": "JFK",
         "departureTime": "2024-01-20T09:00:00+00:00",
         "arrivalTime": "2024-01-20T12:00:00-05:00",
         "cabin": "Economy", "totalFare": 680.00, "currency": "GBP"},
        {"type": "HOTEL", "hotelName": "Hilton Midtown",
         "city": "New York", "country": "US",
         "checkIn": "2024-01-20", "checkOut": "2024-01-24",
         "nightlyRate": 320.00, "totalRate": 1280.00, "currency": "USD"},
        {"type": "FLIGHT", "flightNumber": "BA179", "carrier": "British Airways",
         "departureAirport": "JFK", "arrivalAirport": "LHR",
         "departureTime": "2024-01-24T19:00:00-05:00",
         "arrivalTime": "2024-01-25T07:00:00+00:00",
         "cabin": "Economy", "totalFare": 720.00, "currency": "GBP"}
      ]
    },
    {
      "id": "BK-2024-0005",
      "tripName": "Munich Warehouse Audit",
      "traveler": {"name": "Maria Schmidt", "employeeId": "EMP-1042"},
      "status": "Confirmed",
      "segments": [
        {"type": "FLIGHT", "flightNumber": "LH1823", "carrier": "Lufthansa",
         "departureAirport": "HAM", "arrivalAirport": "MUC",
         "departureTime": "2024-03-18T07:00:00+01:00",
         "arrivalTime": "2024-03-18T08:10:00+01:00",
         "cabin": "Economy", "totalFare": 189.00, "currency": "EUR"},
        {"type": "HOTEL", "hotelName": "NH München Messe",
         "city": "Munich", "country": "DE",
         "checkIn": "2024-03-18", "checkOut": "2024-03-19",
         "nightlyRate": 159.00, "totalRate": 159.00, "currency": "EUR"},
        {"type": "FLIGHT", "flightNumber": "LH1828", "carrier": "Lufthansa",
         "departureAirport": "MUC", "arrivalAirport": "HAM",
         "departureTime": "2024-03-19T19:30:00+01:00",
         "arrivalTime": "2024-03-19T20:50:00+01:00",
         "cabin": "Economy", "totalFare": 199.00, "currency": "EUR"}
      ]
    }
  ]
}
```

Segment/field details:
- Flight segments: IATA 3-letter codes (JFK, FRA, HAM, WAW, SFO, IAH, LHR, MUC), ISO 8601 timestamps with timezone offsets, cabin class (Business/Economy), fare + currency
- Hotel segments: Date-only checkIn/checkOut (YYYY-MM-DD), nightly and total rates, city + country
- Car segments: Free-text pickup/dropoff locations, ISO 8601 pickup/dropoff times, no distance field
- Booking-level status: "Confirmed" or "Cancelled"

**How messiness appears:**
- BK-2024-0003: `"status": "Cancelled"` — must be auto-rejected, not counted in emissions
- BK-2024-0001: Business class cabin on JFK→FRA and FRA→JFK — higher emission factor
- Three currencies across bookings: USD, EUR, GBP
- Hotel nights not given directly — must calculate from checkIn/checkOut (e.g., Feb 11 → Feb 14 = 3 nights)
- **No distance fields anywhere** — must compute from airport codes via Haversine
- HAM→MUC is ~600km (short-haul); JFK→FRA is ~6,200km (long-haul) — different DEFRA emission factor bands
- Maria Schmidt (EMP-1042) appears in two separate bookings — realistic, no dedup needed
- Car rental (BK-2024-0002) has no distance driven — only rental-days can be derived
- ISO 8601 timestamps include timezone offsets (-05:00, +01:00, +00:00) — not naive datetimes

### Justification for Sample Data Shape

The sample covers: long-haul transatlantic flights (JFK↔FRA, LHR↔JFK), short-haul European flights (HAM↔WAW, HAM↔MUC), a cancelled booking to test status filtering, business vs economy cabin to test factor differentiation, car rental without distance, hotel night calculations, multi-currency, and repeat travelers. All airports are in the prototype's 20-airport lookup table, ensuring Haversine works for every flight — but a 21st unknown code would test the error path.

### What Would Break in Production

- **Unknown IATA codes**: Our lookup table has 20 airports. The full IATA database has ~10,000. An airport like "NRT" (Tokyo Narita) or "BOM" (Mumbai) would produce a warning with null distance. Production needs the full OpenFlights or OurAirports database.
- **Multi-leg/connection flights**: A JFK→FRA→WAW itinerary might appear as one booking with two flight segments, or as a single segment with a connection. Our parser treats each segment independently, which is correct for direct flights but may double-count connections.
- **Codeshare flights**: Marketing carrier (BA) differs from operating carrier (AA). The export shows the marketing carrier; emission databases may need the operating carrier.
- **Rail segments**: Eurostar, Deutsche Bahn ICE, and TGV appear as "RAIL" segments. We ignore them entirely.
- **Bleisure travel**: An employee adds personal vacation days to a business trip. The personal hotel nights and weekend flights should be excluded. No field in the export distinguishes business vs personal legs.
- **Radiative forcing multiplier**: High-altitude aviation emissions have a stronger warming effect than ground-level CO2. Some frameworks apply a 1.9x multiplier; others don't. This is an emission calculation decision, not an activity data decision, so we flag cabin class but don't apply the multiplier.
- **OAuth2 API integration**: Real Concur/Navan integration requires client-provisioned OAuth credentials, pagination (100 bookings per page), rate limiting (60 req/min), and webhook subscriptions for near-real-time sync.

------------------------------------------------------------
END OF SOURCES.md
------------------------------------------------------------
