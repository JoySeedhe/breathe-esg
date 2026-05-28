------------------------------------------------------------
START OF MODEL.md
------------------------------------------------------------

# MODEL.md — Data Model

> **Implementation note:** This document describes the data model as implemented in `backend/core/models.py`.
> The model is intentionally simpler than what a production system would require — see the tradeoffs section
> and TRADEOFFS.md for what was deliberately excluded.

---

## 1. Multi-Tenancy: Client Model

```python
class Client(models.Model):
    id         = models.UUIDField(primary_key=True, default=uuid.uuid4)
    name       = models.CharField(max_length=200)    # "Demo Corp"
    slug       = models.SlugField(unique=True)        # "demo" — used in X-Client-ID header
    created_at = models.DateTimeField(auto_now_add=True)
```

Every other model has a `ForeignKey(Client, on_delete=CASCADE)`. All API views
filter by `request.client`, which is resolved from the authenticated user's
`UserProfile` (token auth) or the `X-Client-ID` header (fallback).

## 2. User Profile: UserProfile Model

```python
class UserProfile(models.Model):
    user   = models.OneToOneField(User, related_name="profile")
    client = models.ForeignKey(Client)
    role   = models.CharField(choices=["analyst", "admin", "auditor"])
```

Links Django's built-in `User` to a `Client`. The `ClientMiddleware` resolves
`request.client` from this via the `Authorization: Token <key>` header.

Authentication flow:
1. `POST /api/auth/login/` → `{token, client_slug, username, role}`
2. Client stores token in `localStorage`
3. Every subsequent request sends `Authorization: Token <key>`
4. Middleware resolves user → UserProfile → Client

## 3. Raw Data Storage: RawDataSource Model

```python
class RawDataSource(models.Model):
    id                = models.UUIDField(primary_key=True)
    client            = models.ForeignKey(Client)
    file              = models.FileField(upload_to="raw_uploads/%Y/%m/")
    original_filename = models.CharField(max_length=500)
    file_hash         = models.CharField(max_length=64)   # SHA-256
    source_type       = models.CharField(choices=["SAP","UTILITY","TRAVEL"])
    status            = models.CharField(choices=["PENDING","PROCESSING","DONE","ERROR"])
    uploaded_at       = models.DateTimeField(auto_now_add=True)
    row_count         = models.IntegerField(default=0)
    error_count       = models.IntegerField(default=0)
    parse_errors      = models.JSONField(default=list)
```

**Immutability:** The file is never modified after creation. `file_hash` (SHA-256)
serves two purposes: (a) deduplication — reject re-uploads of identical files in
production; (b) integrity verification — an auditor can re-hash the file to confirm
it hasn't been altered.

`parse_errors` stores row-level error details (up to 50): `[{row: 3, error: "Cannot parse date"}]`.

## 4. Normalized Record: NormalizedRecord Model

```python
class NormalizedRecord(models.Model):
    id                  = models.UUIDField(primary_key=True)
    client              = models.ForeignKey(Client)
    raw_source          = models.ForeignKey(RawDataSource, null=True)

    source_type         = models.CharField()        # "SAP" | "UTILITY" | "TRAVEL"
    scope               = models.IntegerField()     # 1, 2, or 3
    activity_type       = models.CharField()        # "Diesel Consumption", "Electricity", "Long-Haul Flight"
    activity_date       = models.DateField()
    facility_name       = models.CharField()        # Plant name, service address, or flight route

    original_value      = models.FloatField()       # As reported in source
    original_unit       = models.CharField()        # "L", "GAL", "kWh", "TO", "passenger-km"

    normalized_value    = models.FloatField()       # Converted to standard unit
    normalized_unit     = models.CharField()        # "L", "m³", "kg", "kWh", "passenger-km"

    metadata            = models.JSONField()        # Source-specific fields (plant code, IATA, meter #, etc.)
    validation_status   = models.CharField()        # See status workflow below
    validation_messages = models.JSONField()        # ["Estimated meter reading", "Unit converted: GAL→L"]

    created_at          = models.DateTimeField(auto_now_add=True)
    updated_at          = models.DateTimeField(auto_now=True)
```

### Status Workflow

```
PENDING  ──► APPROVED ──► LOCKED   (terminal, immutable)
WARNING  ──┘
ERROR    ──► REJECTED              (terminal, permanently excluded)
```

Transitions are enforced in `NormalizedRecord.save()`. LOCKED records raise
`ValidationError` on any save attempt. REJECTED records cannot transition further.

The analyst can:
- **Approve** records from PENDING/WARNING/ERROR → APPROVED
- **Reject** records from PENDING/WARNING/ERROR → REJECTED (permanently excluded, not re-queued)
- **Lock** records from APPROVED → LOCKED (immutable for audit)

### Scope Assignment Rules (deterministic, not analyst-editable)

| Source  | Condition                    | Scope | Justification                              |
|---------|------------------------------|-------|--------------------------------------------|
| SAP     | BWART 261/201 (consumption)  | 1     | Direct combustion at company facility      |
| SAP     | BWART 101 (goods receipt)    | 3     | Upstream procurement of fuel               |
| SAP     | BWART 301 (stock transfer)   | —     | Excluded (auto-rejected)                   |
| UTILITY | All electricity              | 2     | Purchased electricity (GHG Protocol)       |
| TRAVEL  | All segments                 | 3     | Category 6: employee business travel       |

### Indexes

```python
Index(fields=["client", "validation_status"])  # "show me all pending for my client"
Index(fields=["client", "scope"])              # "show me all Scope 1 for my client"
Index(fields=["client", "source_type"])        # "show me all SAP records"
```

### Why a Single Table

All three sources converge into one table. The analyst dashboard is one query,
not a UNION across three tables. Source-specific fields (SAP plant code, meter
number, IATA codes, flight number) go into `metadata` (JSONField) — nothing is
lost, but the analyst works on a unified schema.

## 5. Audit Trail: AuditEntry Model

```python
class AuditEntry(models.Model):
    id                = models.UUIDField(primary_key=True)
    normalized_record = models.ForeignKey(NormalizedRecord, related_name="audit_entries")
    user              = models.ForeignKey(User, null=True)
    timestamp         = models.DateTimeField(auto_now_add=True)
    action            = models.CharField()          # CREATED / APPROVED / REJECTED / LOCKED
    previous_status   = models.CharField()
    new_status        = models.CharField()
    comment           = models.TextField()
```

**Immutability enforced at the model layer:**
- `save()` raises `ValidationError` if `self.pk` already exists (prevents updates)
- `delete()` always raises `ValidationError`

Every status change — including record creation — produces one `AuditEntry`.
Entries are created by views, never by direct API call. The `AuditEntry` viewset
(not yet exposed via API) would be list/retrieve only.

## 6. Unit Conversion

Conversion is a dictionary in each parser, not a database model. This is correct
for a prototype with a fixed set of conversions (physical constants don't need admin UI):

```python
# SAP parser
UNIT_CONVERSIONS = {
    ("L",   "liquid"): ("L",  1.0),
    ("LTR", "liquid"): ("L",  1.0),
    ("GAL", "liquid"): ("L",  3.78541),   # US gallon
    ("M3",  "gas"):    ("m³", 1.0),
    ("GJ",  "gas"):    ("m³", 26.14),     # approx. natural gas
    ("TO",  "solid"):  ("kg", 1000.0),    # metric ton
    ("T",   "solid"):  ("kg", 1000.0),
    ("KG",  "solid"):  ("kg", 1.0),
}
```

Unknown `(unit, category)` pairs → record created with original value, `WARNING` status,
and message `"Unknown unit 'BBL' for liquid — stored as-is"`.

## 7. Chain of Custody

```
[1] Upload → RawDataSource created (file stored, SHA-256 hash computed)
[2] Parser → one NormalizedRecord per parseable row
              • raw_source FK → links to source file
              • original_value/unit → exactly as reported
              • normalized_value/unit → converted to standard
              • facility_name → human-readable location
              • metadata → full source-specific data preserved
[3] AuditEntry created for each record: action=CREATED
[4] Analyst reviews → APPROVED or REJECTED
[5] AuditEntry created for each action (user, timestamp, comment)
[6] APPROVED → LOCKED → immutable forever
```

## 8. What Production Would Add

- `PlantLookup` model (per-client plant-to-facility mapping, uploaded by admin)
- `UserProfile.role` enforcement via DRF permissions (currently stored, not enforced)
- Row-level security at PostgreSQL via `CREATE POLICY` for hard tenant isolation
- `EmissionFactor` model + `EmissionResult` (excluded — see TRADEOFFS.md)
- SHA-256 deduplication check before creating a new `RawDataSource`
- `source_row_number` (not stored — would allow row-level traceability to the original file)

------------------------------------------------------------
END OF MODEL.md
------------------------------------------------------------
