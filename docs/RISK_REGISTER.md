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
| Critical | Synthetic composite mistaken for a real patient | `synthetic_composite` flag in storage; watermark on case, report and validation pages, in the report text, and in exported JSON and PDF; per-modality provenance naming each real source and stating same-person versus different-person | Export-time policy block for any external system, reviewer sign-off attesting record type, and a distinct identifier namespace for generated records |
| Critical | Model probability trusted on out-of-distribution EEG | Measured and documented transfer failure (model card); prominent on-screen "expected result, not a fault" banner; provenance records the resampling transform | Automated OOD detector that refuses to emit a probability, rather than relying on a reader noticing a banner |
| High | Composite severity read as a validated clinical scale | Every term shown with weight, measurement and rationale; caveat text on page, in report and in export; EEG tier alone cannot reach the top band | Clinical review of the weights, comparison against an established scale, and prospective evaluation before any real use |
| High | Missing modality silently lowers composite severity | Unavailable terms score zero but are flagged `available: false`, listed in `missing_inputs`, dimmed in the UI and called out as a floor rather than a reassuring result | Refuse to emit a grade below a minimum evidence quorum |
| Medium | Cross-cohort donor match over-interpreted as identity | Donor always carries `same_person_as: None`, an explicit `match_basis`, `match_level` and candidate count | Reviewer attestation that donor-derived findings were not treated as the patient's own |
