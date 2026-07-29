# Prioritised risk register

| Priority | Risk | Current control | Required before real-patient deployment |
|---|---|---|---|
| Critical | Unauthenticated PHI access | None | Managed identity, MFA-ready RBAC and tenant tests |
| Critical | Research model misapplied clinically | Disclaimers, narrow compatibility, honest statuses | Intended use, external/prospective validation and safety case |
| Critical | Local unencrypted PHI | Generated names and authorised-route placeholder only | Encrypted object store, keys, access policy, DICOM de-identification |
| High | Cross-tenant disclosure | No tenant concept | Organisation-scoped schema and deny-by-default queries |
| High | Poor EEG quality/OOD output | Finite/length/rate checks | Metadata-aware quality gates, OOD and abstention |
| High | Synchronous inference failure | Atomic report insert | Queue, retries, idempotency, monitoring and rollback |
| Medium | Malicious upload | Allowlist, size and selected magic checks | Malware scanner, parser sandbox, archive policy |
| Medium | Incomplete audit trail | Immutable AI draft and review rows | Append-only signed audit events and actor identity |
