# Dataset sheets

## Bonn / UCI EEG

Single-channel fixed-window EEG used for classifier training. Bonn set labels
are collapsed to seizure versus non-seizure; UCI rows are reconstructed into
recording groups to reduce chunk leakage. No reliable patient-level linkage to
the other datasets exists. Not representative validation for routine clinical
EEG.

## SeizeIT2

Multichannel wearable EEG with synchronised ECG/EMG/movement in its own subject
namespace. Behind-the-ear EEG (2 channels) and ECG/EMG at 256 Hz, movement at
25 Hz, with seizure annotations carrying onset, duration, event type,
lateralization, localization and vigilance.

**Materialisation:** only **5 of 125** participants have real payloads locally
(`sub-002`, `sub-004`, `sub-007`, `sub-010`, `sub-013`, about 3.1 GB). The
remaining 120 are git-annex pointer stubs of roughly 104 bytes and cannot be
analysed. Code must verify materialisation before use; see `_is_real_edf` in
`data/dataset_registry.py`.

**Role:** not a training source and not fused into the deployed classifier. It
is the *anchor* for generated composite cases — one participant's EEG, ECG, EMG
and movement are cropped at one annotated second. Its ECG and movement
measurements and its annotated semiology feed the composite severity rule
layer, never the model. See `docs/COMPOSITE_CASES.md`.

**Caution:** the deployed classifier has no discrimination on this recording
type (see the model card). Do not report its probabilities as SeizeIT2
performance.

## OpenNeuro ds004199 MRI

Separate epilepsy/FCD cohort with MRI and associated metadata.

**Materialisation:** the 170-row clinical table is complete and real (85 FCD,
85 healthy controls) with lesion hemisphere, lobe, histopathology, surgery and
Engel outcome. Only **`sub-00043`** has downloaded imaging volumes; all other
subjects' NIfTI files are pointer stubs.

**Cohort property:** this is a **paediatric** cohort (ages 3–13 at scan). A
composite case therefore never adopts a donor's age or sex — the donor supplies
lesion topology and histopathology only, and the composite patient is
constrained to an adult band. This invariant is asserted in
`src/synthesis/coherence.py` and tested.

**Linkage:** never joined to another cohort by identity. A composite selects a
donor by *modality match* — the donor's recorded hemisphere and lobe against
the anchor's recorded lateralization and localization — and always reports the
donor as a different person together with the match criteria.

## OpenI chest X-ray

Separate non-epilepsy chest X-ray/report collection.

**Materialisation:** exactly one case (`CXR1151`, two PNG views plus report
JSON). Its impression is normal, and it belongs to a general radiology
collection with no relationship to either epilepsy cohort.

**Role:** ancillary display context only. It is not a seizure-model input, is
explicitly excluded from composite severity scoring, and must not be joined to
another dataset identity.
