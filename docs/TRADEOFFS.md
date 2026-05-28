------------------------------------------------------------
START OF TRADEOFFS.md
------------------------------------------------------------

# TRADEOFFS.md — What I Deliberately Did Not Build

## 1. Emission Factor Calculation Engine

**What I'm not building:** A module that takes normalized activity data (liters of diesel, kWh of electricity, passenger-km of flights) and multiplies by emission factors from a factor database to produce kgCO2e values. This is the core mathematical engine of a carbon accounting platform.

**Why it's excluded from a 4-day prototype:** The assignment explicitly says "No real emission calculations; just normalize activity data and assign scope." But beyond that instruction, emission factors are not simple constants. They depend on the grid region (eGRID subregion for US electricity; national grid factor for EU), the specific fuel blend (B7 diesel vs B100 biodiesel), the reporting framework chosen (GHG Protocol, SECR for UK, CSRD for EU), and the factor publication year (DEFRA 2024 vs 2023 factors differ). Hard-coding DEFRA 2024 factors would produce numbers that look right but encode a specific methodology choice that should be a product decision, not a prototype assumption. A real emission engine is a separate service with version-controlled factor databases, methodology selection per client, and audit trails recording which factors were applied to which records. Building a toy version of this would be worse than building none — it would give stakeholders false confidence in numbers that aren't methodology-correct.

**Consequence of not having it:** The prototype shows normalized activity data (12,500 L of diesel, 42,500 kWh of electricity, 6,200 passenger-km of flights) with scope assignment, but does not produce kgCO2e totals. An evaluator cannot see a "total carbon footprint" number. The prototype remains valuable because: (a) the hard part is getting messy source data correctly normalized and scope-assigned — that's what we demonstrate; (b) multiplying by a factor is mathematically trivial once the activity data is clean; (c) the audit trail, review workflow, and data model are fully exercised without the calculation step.

**What I'd build next:** An `EmissionFactor` model with fields (category, subcategory, region, year, methodology, factor_value, factor_unit, source_reference). A compute step that runs after analyst approval, producing `EmissionResult` records linked back to `NormalizedRecord`. The factor database would be a separate, versioned, admin-managed dataset — not hard-coded.

## 2. Calendar-Month Proration for Utility Billing Periods

**What I'm not building:** A reporting layer that takes utility billing periods (e.g., Jan 15 – Feb 14: 42,500 kWh) and allocates consumption proportionally to calendar months (e.g., ~55% to January, ~45% to February) to enable month-over-month or quarter-over-quarter dashboards.

**Why it's excluded from a 4-day prototype:** Proration methodology is contentious in ESG auditing. Linear proration (daily average × days in month) is simplest but ignores seasonality — January electricity consumption in Hamburg is fundamentally different from July due to heating loads and daylight hours. Degree-day-adjusted proration is more accurate but requires external weather data (heating degree days and cooling degree days by location). Some auditors accept linear proration; others challenge it. Baking a proration method into the prototype without PM guidance would either (a) produce numbers that get challenged in the first audit review, or (b) create rework when the PM says "actually we need degree-day adjustment for EU facilities and linear for US." The correct prototype decision is to store the raw billing period and consumption exactly as reported, preserving the original data for any proration method to be applied downstream.

**Consequence of not having it:** The analyst sees records with activity dates that span billing periods (Jan 15 – Feb 14), not clean calendar months. A dashboard showing "January electricity consumption" cannot be built without the proration layer. The prototype remains valuable because: (a) the raw billing period data is correctly stored with full fidelity; (b) the analyst can still review, approve, and lock records by billing period; (c) any future proration service can operate on the stored data without re-ingestion.

**What I'd build next:** A configurable `ProrationService` that supports at least two methods (linear daily average, degree-day-adjusted), with the method selection stored per client in their reporting configuration. The service would produce `ProratedRecord` entries allocated to calendar months, linked back to the source `NormalizedRecord` for auditability.

## 3. Real-Time API Integration (Concur/Navan/Utility APIs)

**What I'm not building:** OAuth2-based connectors that pull data directly from the Concur v4 Itinerary API, the Navan /v1/bookings endpoint, and Green Button Connect utility APIs on a scheduled or webhook-triggered basis.

**Why it's excluded from a 4-day prototype:** API integration is plumbing, not insight. Each connector requires: per-client OAuth credential management (stored in a vault, not the database), rate limiting and backoff (Concur's API allows 60 requests/minute), pagination handling (100 bookings per page with cursor tokens), webhook endpoints for real-time push notifications, a job queue (Celery + Redis) for background processing, retry logic with exponential backoff for transient failures, and monitoring/alerting for failed syncs. Each connector is 2-3 days of work on its own. For a prototype evaluated on data model quality and engineering judgment, the file upload path exercises 100% of the same parsing, normalization, scope assignment, and review logic. The value of the prototype is in what happens after data arrives, not how it arrives. Moreover, every real client engagement starts with file uploads during the pilot phase — API integration comes in month 3-6 after the data model and review workflow are validated with real client data.

**Consequence of not having it:** Data ingestion requires manual action (someone downloads a file and uploads it). There's no automated sync, no "last synced 5 minutes ago" indicator, no incremental updates. The prototype remains valuable because: (a) the complete data pipeline (parse → normalize → scope-assign → review → approve → lock → audit trail) is demonstrated end-to-end; (b) file upload is how real clients actually provide data during pilot phase; (c) the `RawUpload` model and parser architecture are designed to be called by either a file upload view or an API connector — the downstream pipeline is connector-agnostic.

**What I'd build next:** A Celery-based connector framework with a `Connector` model (client FK, source_type, credentials_vault_ref, cron_schedule, last_sync_at, sync_status) and per-source adapter classes that implement `fetch() → transform() → create_raw_upload_and_records()`. Credentials would live in AWS Secrets Manager or HashiCorp Vault, referenced by ID, never stored in the application database. A `ConnectorRun` log table would track every sync attempt with status, record count, and error details.

------------------------------------------------------------
END OF TRADEOFFS.md
------------------------------------------------------------
