# Migration: Excel first, PostgreSQL when ready

Start with the pilot workbook. Do not run a database or deploy a network service just because this note exists. Migrate to PostgreSQL once shared writes, concurrent recruiters, growing applicant records or durable background task execution exceed the workbook's safe operating model.

Suggested production schema:
- companies (id UUID PK, display_name, slug UNIQUE, timezone); per-company configuration addresses/FAQ stored with explicit source and verification status.
- jobs (id UUID PK, company_id FK, external_portal, external_job_id, title, location, status, source_posted_at timestamptz NULL, source_precision, first_imported_at timestamptz, synced_at timestamptz); unique company/portal/external job ID where known.
- applicants (id UUID PK, company_id FK, full_name, normalized_phone, created_at); unique company/normalized phone where phone is verified; flag conflicting identities rather than silently merge.
- applications (id UUID PK, company_id FK, job_id FK, applicant_id FK, portal_candidate_id, stage, salary_as_provided, location, experience, source_received_at timestamptz NULL, source_precision, imported_at timestamptz, notes_latest); unique company/job/applicant; source portal application ID if available is an additional unique identity. Imported and source timestamps are independent.
- tasks (id UUID PK, requested_action, company_id nullable FK, job_id nullable FK, application_id nullable FK, status, owner, priority, created_at, updated_at, due_at, revision integer, result/evidence). Claim using a short DB transaction with conditional state/revision check; persist task edits and cancellation; avoid holding DB locks during external calls.
- task_events (id PK, task_id FK, actor, occurred_at timestamptz, event_type, prior_state, new_state, evidence, notes). Append-only application write policy plus restricted DB permissions.
- outbound_attempts (id PK, task_id FK, application_id FK, idempotency_key UNIQUE, recipient hash/protected number, requested_content_hash, provider_receipt, state, created_at, updated_at). Commit an attempt before calling provider; recover uncertain state by querying receipt, never by blind retries.

Use row-level authorization (company membership + least privilege), encryption/secret management, retention policies, auditable writes and backups. Preserve date-only precision separately. Display IST for Anu, save source precision and UTC instants where known. Keep applicant data private and avoid overcollecting conversation content. Never share cross-company records inadvertently.

Migration process: export the authorized workbook, validate each sheet's IDs and company relationship, quarantine duplicates/conflicts, map nullable fields without fabricating info, compare per-company/per-job counts, preserve prior task event times, rehearse against a staging database, then switch a single canonical source following approval. Workbook may become a read-only export afterward. The local Python CLI provides working business operations and tests; production adapters, DB migrations, authentication and deployment remain future implementation.
