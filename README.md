# Breathe ESG — Analyst Review Dashboard

A Django REST + React prototype for ingesting, normalising, and reviewing ESG activity data from three enterprise sources (SAP fuel & procurement, utility electricity, corporate travel) before sign-off by auditors.

## Live Demo

**URL:** https://breathe-esg-i67u.onrender.com

| Field    | Value        |
|----------|--------------|
| Username | `monika`     |
| Password | `esgMonika@` |

> The app may take 30–60 seconds to wake up on the first visit (Render free tier spins down after inactivity).

---

## Project Structure

```
breathe-esg/
├── backend/               # Django REST API
│   ├── config/            # Settings, URLs, WSGI
│   └── core/
│       ├── models.py      # Client, UserProfile, RawDataSource, NormalizedRecord, AuditEntry
│       ├── views.py       # Login, Upload, Records, Stats, BatchAction, Lock
│       ├── serializers.py
│       ├── middleware.py  # Token → UserProfile → Client resolution
│       └── parsers/
│           ├── sap_parser.py      # SAP CSV (German headers, decimals, movement types)
│           ├── utility_parser.py  # Utility CSV (billing periods, estimated reads)
│           └── travel_parser.py   # Travel JSON (Haversine, cabin class, hotels, cars)
├── frontend/              # React + Vite + MUI
│   └── src/
│       ├── App.jsx        # Dashboard with stats, charts, filters, batch actions
│       ├── theme.js       # MUI green theme (#2e9844 / #306D29)
│       └── components/
│           ├── Login.jsx
│           ├── FileUpload.jsx   # Upload + history panel
│           ├── RecordsTable.jsx # Paginated MUI table
│           └── RecordDetail.jsx # Side panel with audit trail + lock
├── docs/
│   ├── MODEL.md      # Data model and design decisions
│   ├── DECISIONS.md  # Every ambiguity resolved + PM questions
│   ├── TRADEOFFS.md  # Three deliberate exclusions
│   └── SOURCES.md    # Real-world format research per source
└── sample_data/
    ├── sap_fuel_export.csv      # 10 rows — German headers, mixed units
    ├── utility_electricity.csv  # 12 rows — billing periods, estimated reads
    └── travel_bookings.json     # 5 bookings, 14 segments — Haversine flights
```

---

## Running Locally

**Requirements:** Python 3.12, Node 20

```bash
# Backend
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_client          # creates monika / esgMonika@
python manage.py seed_sample_data     # seeds 36 demo records
python manage.py runserver 8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev                           # opens http://localhost:5173
```

Access the app at **http://localhost:5173** (Vite proxies `/api` → port 8000).

---

## Sample Data Files

Upload these from `sample_data/` using the Ingest Data panel:

| File | Source Type | Records | Notable edge cases |
|---|---|---|---|
| `sap_fuel_export.csv` | SAP Fuel & Procurement | 10 | German headers, DD.MM.YYYY dates, `12.500,000` decimals, GAL→L conversion, stock transfer auto-rejected |
| `utility_electricity.csv` | Utility Electricity | 12 | Billing periods misaligned to calendar months, one estimated read, missing start date |
| `travel_bookings.json` | Corporate Travel | 14 | Haversine flight distances, business class warnings, hotel night calculation, car rental (no distance), cancelled booking |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/login/` | Returns auth token + client info |
| POST | `/api/upload/` | Upload SAP/Utility/Travel file |
| GET  | `/api/records/` | Paginated, filterable records list |
| GET  | `/api/records/<id>/` | Full record detail + audit trail |
| POST | `/api/records/batch-action/` | Bulk approve or reject |
| POST | `/api/records/<id>/lock/` | Lock approved record for audit |
| GET  | `/api/stats/` | Counts by status, scope, source + upload history |

---

## Key Design Decisions

See [docs/DECISIONS.md](docs/DECISIONS.md) for the full rationale. Headlines:

- **SAP:** CSV flat-file upload (matches real client onboarding). Movement type determines scope: 261/201 → Scope 1, 101 → Scope 3, 301 → excluded.
- **Utility:** CSV upload. Billing periods stored as-is (proration is a reporting concern, not a storage concern).
- **Travel:** JSON upload. Flight distances calculated via Haversine + 9% DEFRA uplift. Car rentals stored as rental-days — no fabricated distance.

## Deliberate Exclusions

See [docs/TRADEOFFS.md](docs/TRADEOFFS.md). In brief:
1. **Emission factors** — factor databases are version-controlled, methodology-specific, framework-dependent.
2. **Calendar-month proration** — contentious in auditing; stored raw to preserve fidelity.
3. **Real-time API connectors** — every real pilot phase starts with file uploads.
