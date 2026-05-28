------------------------------------------------------------
START OF DECISIONS.md
------------------------------------------------------------

# DECISIONS.md — Ambiguities Resolved

## 1. SAP Fuel & Procurement

### Ingestion Mechanism: File Upload (CSV)
Real SAP data leaves SAP via flat-file export (transaction MB51 or custom ABAP report). Enterprise integration uses IDocs or BAPIs, but every ESG platform's onboarding starts with "email us a CSV." File upload is the correct prototype mechanism because it matches how the first 6-12 months of a real client engagement work — before anyone has budget for middleware.

**Question for PM:** "Do we need to support semicolon-delimited AND comma-delimited files, or can we require one format?" (I auto-detect the delimiter by counting occurrences in the header row.)

### Subset Handled vs Ignored
**Handled (14 fields):** MBLNR, MJAHR, Buchungsdatum (posting date), BWART (movement type: 101, 201, 261, 301), Materialkurztext (material short text), WERKS (plant code), MENGE (quantity), MEINS (unit), DMBTR (amount), WAERS (currency), EBELN (PO number — parsed but not used for analysis), SGTXT (item text), SHKZG (debit/credit indicator). German column headers are mapped to internal names via a header lookup dictionary. DD.MM.YYYY dates are parsed. German decimal format (comma as decimal, period as thousands) is handled.

**Explicitly ignored:** Full EKKO/EKPO purchasing document join (PO numbers are parsed but not used for procurement analysis). IDoc/RFC real-time integration. Currency conversion to a common currency. Material master (MARA table) lookup for reliable fuel type classification — we rely on pattern matching against the material short text (Materialkurztext), which is free-form and fragile. Batch numbers, storage locations, cost centers, profit centers, and any columns beyond the 14 we map.

### Scope Assignment
- Movement types 261 (consumption for production) and 201 (goods issue to fleet) → **Scope 1**. Justification: direct combustion of fuel at a company-controlled facility.
- Movement type 101 (goods receipt / procurement) → **Scope 3 Category 1** (purchased goods). Justification: the receipt event documents upstream procurement. The corresponding 261/201 consumption posting captures the Scope 1 combustion event. This avoids double-counting.
- Movement type 301 (stock transfer) → **Excluded** (auto-rejected). Justification: internal logistics move fuel between plants without creating or consuming it. The record is created with status "rejected" so the audit trail shows we received and consciously excluded it.
- SHKZG = "H" (credit entry) → **Excluded** (auto-rejected). Justification: credit entries are reversals or corrections; counting them would double-count or negative-count.

**Question for PM:** "If a client only has 101 (receipt) data and no 261/201 (consumption) postings, should we reclassify 101 as Scope 1? This happens when the SAP system doesn't track consumption separately."

### Unit Normalization
Liquid fuels (diesel, heating oil) → normalize to **Liters (L)**. Conversion: 1 US gallon (GAL) = 3.78541 L.
Natural gas → normalize to **Cubic meters (m³)**. Conversion: 1 GJ = 26.14 m³ (approximate, depends on gas quality).
Solid fuels (coal) → normalize to **Kilograms (kg)**. Conversion: 1 metric ton (TO) = 1000 kg.
Unknown units → flag as **error**, store original value and unit unchanged.

---

## 2. Utility Electricity

### Ingestion Mechanism: File Upload (CSV)
Utility portal "Download My Data" exports are CSVs. Green Button Connect API exists but requires per-utility OAuth registration, which is a production concern. Every real client starts by emailing their facilities team to download CSVs from each utility portal. File upload is the only realistic prototype path.

**Question for PM:** "Should we also handle combined gas+electric utility exports, or electricity only? If gas, what units — therms, CCF, or MJ?" (I handle electricity only for the prototype.)

### Subset Handled vs Ignored
**Handled (10 fields):** Account Number, Meter Number, Service Address, Billing Period Start, Billing Period End, Usage (kWh), Demand (kW) — parsed but not used, Total Charges ($), Rate Code — parsed but not used, Read Type (Actual/Estimated). MM/DD/YYYY date parsing. Missing Billing Period Start dates (fall back to End date with a warning). Multiple meters per facility. Estimated read type flagging.

**Explicitly ignored:** Demand (kW) data — relevant for cost allocation and grid capacity, not emissions. MWh conversion — would be simple (`× 1000`) but our sample data uses kWh only. Cumulative meter readings (where you subtract previous from current to get consumption) — we only handle per-period consumption rows. Gas, water, and steam utility data. PDF bill parsing. Green Button XML format.

### Scope Assignment
All utility electricity → **Scope 2** (purchased electricity). Justification: GHG Protocol categorizes purchased electricity as Scope 2 regardless of the grid mix. Location-based vs market-based Scope 2 methodology is an emission factor concern (which grid factor to apply), not an activity data classification concern.

**Question for PM:** "Do any facilities have on-site solar with net metering? If so, should we subtract self-generated electricity from purchased, or is that tracked separately?"

### Unit Normalization
Electricity → **kWh**. If the source reports MWh, multiply by 1000. If kWh, store as-is. If any other unit, flag as error.

### Billing Period Proration
**Decision:** Store the billing period as-is (start date + end date). Do NOT prorate to calendar months in the database. The `activity_date` field stores the billing period start; `activity_end_date` stores the end. A reporting layer (not built in this prototype) would handle calendar-month allocation.

**Why:** Proration is a reporting concern, not a storage concern. If we bake linear proration into the stored record, we destroy the original billing period information. Different reporting frameworks require different allocation methods (linear daily average, degree-day-adjusted, or simply report by billing period). Preserving the raw period lets any method be applied downstream.

**Question for PM:** "What proration method do auditors expect? Linear (daily average × days in month)? Degree-day-adjusted? Or just report by billing period?"

---

## 3. Corporate Travel Bookings

### Ingestion Mechanism: File Upload (JSON)
Concur and Navan both have REST APIs, but API integration requires the client's IT team to provision OAuth credentials and configure scopes. The prototype intake is a JSON file that mirrors what you'd get from a one-time API export or a scheduled data dump. This is realistic for pilot phase — API integration comes months later.

**Question for PM:** "Should we handle Concur XML format in addition to JSON? Some legacy Concur installations only export XML."

### Subset Handled vs Ignored
**Handled (3 segment types):** Flights (with Haversine distance calculation from IATA codes, 9% DEFRA uplift, cabin class, short/long-haul classification), Hotels (night count from checkIn/checkOut, city + country for emission factor selection), Car rentals (rental-days from pickup/dropoff times).

**Explicitly ignored:** Rail segments (Eurostar, DB ICE, TGV). Multi-leg/connection flights — each segment is treated independently; a JFK→FRA→WAW connection is two separate records. Codeshare flights — we use the marketing carrier from the export, not the operating carrier. Bleisure travel filtering — no field distinguishes business from personal legs. Radiative forcing multiplier for high-altitude aviation (1.9x) — this is an emission calculation concern, not activity data. Frequent-flyer-related upgrades that change cabin class retroactively.

### Scope Assignment
All travel segments → **Scope 3 Category 6** (business travel). Justification: GHG Protocol classifies all employee business travel as Scope 3.

### Unit Normalization
Flights → **passenger-km** (Haversine great-circle distance × 1.09 DEFRA uplift). Short-haul: < 1500 km. Long-haul: ≥ 1500 km. If airport code is unknown, distance = null and record is flagged with warning.
Hotels → **nights** (derived from checkOut − checkIn dates, minimum 1).
Car rentals → **rental-days** (derived from dropoffTime − pickupTime, minimum 1). No distance estimation — we refuse to fabricate "average daily km" numbers.

### Cancelled Booking Handling
**Decision:** Parse but auto-reject. Create a NormalizedRecord with `status="rejected"` and warning "Cancelled booking — excluded from emission accounting."

**Why:** Same principle as SAP transfer movements. The audit trail should show we received and consciously excluded these bookings, rather than silently dropping them. An analyst can see the rejected record and verify it was correctly excluded.

### Flight Distance Calculation
**Decision:** Hard-code a lookup table of 20 common IATA airport codes with lat/lon coordinates. Calculate great-circle distance using Haversine formula. Apply 9% uplift (DEFRA methodology). Classify as short-haul (< 1500 km) or long-haul (≥ 1500 km).

If an airport code is not in our lookup table, we set distance to 0, flag the record with a warning ("Unknown airport: XXX"), and leave it for analyst review. Production needs the full IATA database (~10,000 airports).

### Car Rental Without Distance
**Decision:** Store as `rental-days` only. Do not estimate distance.

**Why:** Estimating "average daily km driven" is pure fabrication. Some frameworks suggest 100 km/day as a default, but this varies wildly by rental purpose (city hotel transfers vs cross-country client visits). Better to store what we know (days) and let the analyst or the client provide actual odometer readings.

---

## Cross-Cutting Decisions

### Multi-Tenancy Approach
**Decision:** Simple FK-based tenancy. Every model has `client = ForeignKey(Client)`. Every ViewSet filters by `request.user.userprofile.client`. No middleware header injection, no URL path prefixing, no schema-per-tenant.

**Why:** For a prototype with <100 clients, FK-based filtering is the correct trade-off. It works with standard Django ORM, requires no middleware magic, and is transparent to debug. The downside is that every query must include the client filter — a forgotten `.filter(client=...)` leaks data. I mitigate this with a `ClientFilterMixin` on all ViewSets that injects the filter automatically.

**What I'd do differently in production:** Row-level security at the PostgreSQL level (using `CREATE POLICY`) or schema-per-tenant (using django-tenants) for hard data isolation guarantees.

### Auth Choice
**Decision:** Django REST Framework TokenAuthentication. One user belongs to one client via a UserProfile model. No cross-client access. Simple `/api/login/` endpoint that returns a token.

**Why:** Token auth is the simplest DRF auth that works for both browser-based and API-based access. It's stateless, easy to test with curl, and sufficient for a prototype. No JWT complexity, no session cookie management.

**What production needs:** SSO/SAML for enterprise clients. Role-based permissions (admin, analyst, auditor, viewer) per client. Possibly OAuth2 for API consumers.

### Parsing/Validation Strategy: Errors vs Warnings

**Error** = record cannot be created. The row is logged in the upload's error list but no NormalizedRecord is produced. The analyst sees the error count on the upload and can examine the error details.
Examples: cannot parse date, cannot parse quantity, quantity is zero or negative, invalid JSON structure.

**Warning** = record is created but flagged for attention. The NormalizedRecord is created with status "pending" and the warning message stored in the `warnings` JSON array. The analyst sees a ⚠️ indicator in the records table and can drill into warnings in the detail view.
Examples: estimated meter reading, unknown plant code, unit conversion applied (GAL → L), business class cabin, missing billing period start date, unknown airport code, car rental with no distance data, stock transfer (auto-rejected), cancelled booking (auto-rejected).

**Why this split:** Errors represent data that is structurally unparseable — we can't produce a meaningful record. Warnings represent data that parsed successfully but has quality concerns the analyst should review. The analyst can filter the records table by status or by warning count to prioritize review.

---

## Questions I'd Clarify Before Building Production

1. **Plant code master**: "Do we have a maintained plant-to-facility mapping from SAP T001W, or does each client need to upload one? How often does it change?"
2. **Emission factors**: "Which emission factor database? DEFRA, EPA eGRID, IPCC? Do different clients use different frameworks? Do we version factors by year?"
3. **Scope 2 methodology**: "Location-based or market-based Scope 2? Both? Does the client supply REC/GO certificates for market-based?"
4. **Billing period proration**: "Linear daily average, or degree-day-adjusted? Does the auditor accept either?"
5. **Double-counting safeguard**: "If SAP has both 101 (receipt) and 261 (consumption) for the same fuel, do we report both Scope 3 and Scope 1, or does the client want only consumption?"
6. **Car rental distance**: "Should we require the traveler to submit actual odometer readings, or accept a default km/day estimate?"
7. **Radiative forcing**: "Should we apply the 1.9x aviation multiplier? Some frameworks require it (SECR); others don't (GHG Protocol basic)."
8. **Role-based access**: "Who can approve records — any analyst, or only a senior reviewer? Can the same person who uploaded a file approve its records?"
9. **Data retention**: "How long must raw uploads be retained? Are there GDPR implications for storing traveler names?"
10. **Real-time integration timeline**: "When do we expect to build Concur/Navan API connectors? Before or after the first client goes live?"

------------------------------------------------------------
END OF DECISIONS.md
------------------------------------------------------------
