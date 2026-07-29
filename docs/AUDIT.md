# Repository audit and implementation plan

## Current architecture and data flow

Flask routes in `webapp/app.py` write SQLite rows through `webapp/db.py`.
Case registration stores structured fields as JSON, a numeric EEG window as
JSON, and attachments on local disk. Compatible EEG is converted to engineered
features, classified by the persisted calibrated model, explained, rendered as
an AI draft, and then reviewed by a named doctor. Training uses Bonn/UCI data;
the dataset registry separately exposes SeizeIT2, MRI, and OpenI assets.

## Demo-only and hardcoded behaviour

- The registration page previously mixed manual intake with random Bonn rows and
  SeizeIT2 subjects. They are now gated behind a development-only research
  sandbox, off by default and prohibited when `CDSS_ENV=production`.
- Bonn/UCI inference is hard-limited to 178 or 4097 values at 173.61 Hz.
- Probability bands and review considerations are fixed configuration/rules,
  not clinical severity evidence or treatment advice.
- Synthetic EEG remains in the loader for software tests, but training and
  patient registration reject it.
- SQLite IDs, local paths, a process-local session secret, synchronous
  inference, and name lookup are prototype limitations.

## What ML actually processes

Only a finite, one-dimensional, fixed-length Bonn/UCI-compatible EEG array is
processed by the deployed classifier. SeizeIT2 EEG/ECG/EMG is browsed or stored
but is not passed to that classifier. MRI, X-ray, ECG, reports, imaging data,
history, routine, and clinician-entered impressions are stored/displayed
context. The new processor contract reports them as `contextual-only` with no
model or generated findings.

## Validity, generalisation and leakage risks

The code groups UCI chunks from one reconstructed recording during evaluation,
which reduces chunk leakage. UCI lacks reliable patient identity, so results are
not patient-disjoint and are not external clinical validation. Bonn is small,
curated, single-channel, artifact-poor data and does not establish performance
on routine long, multi-channel recordings. There is no prospective validation,
subgroup validation, OOD detector, quality gate beyond basic numeric checks,
false-alarm/hour evaluation, drift monitoring, or linked multimodal cohort.

## Current evaluation limitations

- Classical ML metrics are reported for the Bonn/UCI path only.
- Baseline validation runs under `unittest`; the workspace has no `pytest`.
- There is no completed EDF/BDF long-recording evaluation pipeline, event-level
  scoring, or subject-disjoint web evaluation yet.
- The reviewer/export workflow preserves a generated draft and a reviewer
  version, but remains document-centric rather than a full research workflow
  with window-level timelines.

## Security, privacy and clinical-safety gaps

Implemented safeguards include CSRF checking, parameterised SQL, generated
storage names, path containment, extension/size/selected-magic validation,
SHA-256 provenance, immutable AI drafts, clinician-gated final exports, and
explicit unsupported-modality results. Missing controls include authentication,
RBAC, tenant isolation, MFA, encryption, malware scanning, rate limiting,
session expiry, DICOM de-identification, PHI-safe central logging, retention
automation, backup/restore tests, and incident response operations.

## Database and deployment limitations

SQLite and local file storage are suitable only for development. The schema is
not tenant-aware, uses sequential public identifiers, and has no migration
framework, job queue, idempotency keys, object-store abstraction, or immutable
append-only audit service. Flask's development server is not a production
deployment.

## Phased plan

1. Safety baseline: isolate sandbox, truthful labels, validated uploads,
   provenance, typed modality outcomes, immutable drafts, structured reviewed
   export, tests and documentation.
2. Identity/platform: OIDC or equivalent, RBAC, organisations, UUIDs,
   PostgreSQL/Alembic, worker queue, audit events, encryption, retention.
3. ML platform: EDF/BDF metadata and windowing, montage/quality policy, registry,
   compatibility checks, abstention/OOD, external-validation and drift tooling.
4. Clinical programme: intended-use approval, prospective evaluation, usability,
   clinical safety case, jurisdiction-specific regulatory assessment.

## Requirement traceability

| Requirement | Change/evidence | Test |
|---|---|---|
| Isolate demo data | `CDSS_RESEARCH_SANDBOX`; guarded routes/UI | existing synthetic rejection |
| Honest modality handling | `src/processing/processors.py` | unsupported modality test |
| Safe upload baseline | `webapp/file_security.py`; hash DB columns | magic mismatch test |
| Preserve AI draft | doctor edit no longer updates `reports.content` | structured export test |
| Doctor-gated final | JSON/PDF export routes and schema | approval-required test |
| Same facts in exports | one structured schema drives both | PDF/JSON fact test |
| Model tier is not severity | UI/report language and limitations | existing tier tests |
| Real EEG file parsing | `src/processing/eeg_recording.py` | CSV/TXT/NPY parse + sampling-rate and channel-name tests |
| Long-recording windowing | `src/processing/eeg_recording.py` | `/predict` window-analysis payload test |
| EDF/BDF support | `src/processing/eeg_recording.py` via `mne` | EDF and BDF round-trip tests (writing needs `edfio`) |
| Dataset separation | `data/dataset_registry.py`, `data/load_dataset.py` | existing dataset tests |
| Main-flow EEG simplification | `webapp/app.py`, templates, README | EEG-first routes/templates; evidence-tier wording aligned across dashboard, validate, generated draft |

Phase 2–4 requirements are blockers, not completed claims.
