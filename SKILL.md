---
name: recruiter-workflow
description: Manage job-linked recruiting records and a global task queue in the recruiting workbook; use company-specific business rules to prepare follow-ups and log authorized recruiting work.
---

# Recruiter workflow

Use this skill for a recruiter’s authorized candidate imports, search, interview logistics or delegated task tracking. It does not grant access to Job Hai, WhatsApp, Drive, candidate data, or permission to message someone.

## Working sequence

1. Identify the company and actual Job ID. For Chaayos, load [the company context](businesses/chaayos/context.md) and its [machine-readable configuration](businesses/chaayos/business.json). Never treat location-only reference IDs as job openings. A future business requires a separate configured candidate worksheet and business package.
2. Use the canonical workbook and [schema/CLI reference](references/workbook-tools.md). Use the existing candidate/job IDs and source application time. Deduplicate by company + Job ID + normalized phone, not name alone; stop on conflicting identity. Keep import time separate. Do not make up missing candidate fields or source timestamps.
3. When Anu asks to perform work, acknowledge briefly, create a global task linked to the job/application when known, then claim it and run in the background if that capability and authorized access are available. Leave an accessible, timestamped Activity Log row for each task transition. If asked for status, read the actual task and log; do not claim completion from a successful click or intention.
4. Before an external candidate message, resolve the exact recipient, approved wording and current task. Handle uncertain delivery conservatively: check the matching conversation/message receipt before retrying; never blindly repeat. If access is missing, the address or contact is uncertain, or changed instructions invalidate the draft, stop the send and mark Needs Attention. Read [external action boundaries](references/external-actions.md). No bundled script sends messages.
5. Record the verified outcome or specific blocker. Completed requires an actual observed result and useful evidence; Failed identifies the unsuccessful action; Needs Attention identifies exactly what Anu must do. Keep Activity Log append-only in ordinary work. Do not delete past activity when a task is cancelled. Notify Anu concisely when a meaningful result is complete or needs action.

Use the bundled local XLSX CLI for safe, scoped writes and repeatable queries. Concurrency is deliberately limited to a single CLI writer; coordinate with human edits. For a shared Drive copy or production integration, use a separately authorized connector or deployment with proper version checks. The [production migration note](references/production-migration.md) explains the later PostgreSQL path.
