# Interconnected composite cases

## 1. The problem

The project's stated contribution is an end-to-end system combining multi-modal
patient data (EEG, ECG, MRI, X-ray, reports, history, daily routine) into a
five-level severity grade, an AI-drafted report and a doctor validation
workflow.

The workflow exists. The multi-modal part could not be demonstrated, because
**no public cohort in this repository contains one patient with all of those
modalities.** Three disjoint cohorts are present, and `data/dataset_registry.py`
deliberately refuses to join them by identity:

| Cohort | Modalities | Patients shared with others |
|---|---|---|
| Bonn/UCI | single-channel EEG + binary label | none; no patient IDs at all |
| SeizeIT2 | EEG, ECG, EMG, movement, seizure annotations | none |
| OpenNeuro ds004199 | T1/FLAIR MRI + clinical row | none |
| OpenI | chest X-ray + report | none |

Fabricating a linkage would have been dishonest. Leaving the pipeline
undemonstrable would have left the central claim untested. The composite
generator is the third option.

## 2. The approach

Build one *internally coherent* case from real files, anchored on a single real
moment, and state exactly what is real, what is matched and what is derived.

### 2.1 The anchor fixes everything else

One real annotated moment in one real SeizeIT2 participant is selected: a
seizure event (`eventType` beginning `sz_`) or a seizure-free background window.
The anchor fixes the participant, the run, the second, and the recorded
semiology. Everything downstream is a function of it — change the anchor and
the heart rate, movement trace, matched lesion, medication load and routine text
all change with it.

### 2.2 Same-person modalities

EEG, ECG, EMG and movement are cropped from that participant's own recordings
at the same seconds. These four are genuinely same-person, same-moment. They
are the strongest claim the data can support, and they are marked
`same_person_as: "anchor"`.

Only the requested window is read (`preload=False` then `crop`), so an 18–33 MB
EDF is never fully loaded.

### 2.3 Cross-cohort matching, never identity

The MRI donor is selected from ds004199 by matching recorded findings:

| Anchor lateralization | Donor hemisphere |
|---|---|
| `left` | `L` |
| `right` | `R` |

| Anchor localization | Acceptable donor lobes |
|---|---|
| `temp` | `TL`, `TL,OL`, `TL,PL` |
| `cen_par` | `PL`, `FL,PL`, `TL,PL` |
| `un` / `n/a` | unconstrained |

Matching relaxes in stated stages — hemisphere and lobe, then hemisphere only,
then cohort only — and the stage actually used is reported as `match_level`,
alongside `match_basis` and the number of candidates considered. The donor
always carries `same_person_as: None`.

The chest X-ray is the single local OpenI case, always flagged
`real-unrelated-cohort` and excluded from severity scoring.

### 2.4 Derived fields

No cohort publishes an adult patient history, medication list or daily routine.
These are computed from facts that *are* real:

| Derived field | Real basis |
|---|---|
| medication count | seizures per 24 h, counted from the annotation files |
| daily routine timing | that participant's own awake/asleep seizure split |
| medical history | annotated semiology, event counts, monitored hours, donor lesion |
| prior seizures | direct count from the annotation files |
| baseline heart rate | R-peak analysis of that participant's own ECG |

The seeded generator only chooses *between clinically equivalent options* — which
agent from an appropriate drug class, which plausible onset age within a band.
It never invents a finding. Every such field is tagged `derived` with its
rationale.

### 2.5 The age-conflict rule

ds004199 is paediatric (ages 3–13); SeizeIT2 is adult epilepsy-monitoring-unit
data. A composite therefore **never** adopts the donor's age or sex. The donor
supplies lesion topology and histopathology only. The composite patient is
constrained to an adult band, the donor's own age is displayed separately as the
donor's, and the invariant is asserted in code and covered by a test.

## 3. Composite severity

The calibrated EEG evidence tier (`src/models/severity.py`) is untouched and
remains the only model-derived number. Beside it, composite cases receive an
additive grade in `src/models/composite_severity.py`:

| Term | Source | Max |
|---|---|---|
| EEG evidence tier | existing calibrated tier, `(level - 1) x 0.5` | 2.0 |
| Ictal heart-rate rise | R-peak analysis of the participant's own ECG | 1.0 |
| Recorded seizure burden | counted from the real annotation files | 1.0 |
| Impaired awareness | annotated `eventType` (`_ia_`) | 0.5 |
| Motor / hyperkinetic semiology | annotated `eventType` (`_m_`) | 0.5 |
| Structural MRI finding | matched donor's clinical row | 0.5 |

Design properties, each deliberate:

- **Not a model.** Arithmetic over stated inputs, checkable by hand.
- **Corroboration required.** A maximal EEG tier alone reaches 2.0 of 5.5, so
  it cannot by itself produce a maximal composite grade.
- **Missing data is visible.** An unavailable term scores zero but is flagged
  `available: false`, listed in `missing_inputs`, dimmed in the UI and described
  as a floor rather than a reassuring result.
- **Background windows are not scored as ictal.** A heart-rate change across a
  seizure-free window is ordinary variability; the measurement is still shown,
  but it scores zero and the term is relabelled.

## 4. Known limitation: the model does not transfer

Measured locally, and the single most important caveat for anyone reading a
composite report:

| Data | Ictal probability | Non-ictal probability |
|---|---|---|
| Bonn/UCI (in-distribution) | about 0.98 | about 0.01 |
| SeizeIT2 behind-the-ear (out-of-distribution) | about 0.01 | about 0.01 |

The classifier returns roughly 0.01 for **every** window of resampled
behind-the-ear EEG, seizure and background alike. A composite therefore shows
EEG evidence Level 1 even on a real, video-confirmed seizure.

This is a genuine transfer failure, surfaced prominently rather than hidden. It
also demonstrates the value of the composite layer: on a representative case the
EEG model saw nothing, while real ictal tachycardia (67 → 95 bpm), real seizure
burden (15 in 99 h), real hyperkinetic semiology and a lesional MRI still graded
the case Composite Level 4.

Remediation requires training or fine-tuning on SeizeIT2-style data with an
adequate cohort. That is out of scope here and is not claimed.

## 5. Safety controls

A composite describes no real person. Controls:

- `synthetic_composite: True` persisted in the patient record;
- watermark on the case page, report page, validation page, generated report
  text, exported JSON and exported PDF (first and last lines of the PDF);
- `case.record_type: "synthetic-composite"` in the export schema;
- per-modality provenance naming each real source file and stating same-person
  versus different-person;
- composite-specific limitations prepended to the export;
- derived fields individually labelled.

Composites are deliberately *not* gated behind `RESEARCH_SANDBOX_ENABLED`. The
watermark and provenance are the safety control, and the demonstration path must
work out of the box. They are also distinct from the legacy
`_is_legacy_simulated_context` guard: legacy demo records are read-only because
their provenance is unknown, whereas a composite's provenance is fully known and
recorded, so it is allowed through validation and export while watermarked.

## 6. Reproducibility

Every case is built from a seed, shown on the case page and in the report. The
same seed reproduces the identical case: same anchor, same signal window, same
donor, same derived fields. Verified by test.

## 7. Where the code lives

| File | Role |
|---|---|
| `src/synthesis/anchors.py` | anchor discovery, participant profiles |
| `src/synthesis/signals.py` | windowed EDF reads, resampling, heart rate, movement, EMG |
| `src/synthesis/linkage.py` | MRI donor matching, X-ray context |
| `src/synthesis/coherence.py` | derived clinical fields, age-conflict rule |
| `src/synthesis/case_builder.py` | assembly and provenance |
| `src/models/composite_severity.py` | itemised multi-modal grade |
| `tests/test_synthesis.py` | invariants: same-person, linkage, determinism, age, watermark |

Tunables live in `config.py`: `COMPOSITE_SEVERITY_WEIGHTS`,
`COMPOSITE_SEVERITY_THRESHOLDS`, `COMPOSITE_ANALYSIS_SECONDS`.

## 8. What this is not

- Not a real patient, and not a case study.
- Not evidence of clinical accuracy, and not a validation cohort.
- Not a validated clinical severity scale.
- Not a substitute for obtaining a genuinely linked multi-modal dataset, which
  remains the correct long-term fix.
