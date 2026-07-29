# Imaging datasets connected to this project

Small verified samples are now local. Exact identities and SHA-256 checksums
are recorded in `imaging_subset_manifest.json`; payload folders are ignored by
Git so the OpenI reuse conditions are not accidentally violated.

## Epilepsy MRI — recommended

**Open presurgery MRI dataset of people with epilepsy and FCD type II**
(OpenNeuro `ds004199`) contains 85 epilepsy participants and 85 healthy
controls. It provides T1-weighted and FLAIR MRI, manually labelled lesion masks,
acquisition metadata, and de-identified clinical/demographic features. It is an
appropriate epilepsy-specific imaging dataset and individual participants can
be downloaded selectively for a small development sample.

- Dataset: https://openneuro.org/datasets/ds004199/versions/1.0.6
- Data descriptor: https://pmc.ncbi.nlm.nih.gov/articles/PMC10359264/

These MRI participants are **not** the SeizeIT2 participants. Their images may
support a separate MRI model or upload demonstration, but must not be presented
as MRI belonging to a SeizeIT2 patient.

Local ingestion sample: `openneuro-ds004199:sub-00043` under
`data/mri_ds004199/sub-00043/anat/`. It contains a T1 MRI, FLAIR MRI, lesion ROI
and JSON sidecars (about 27.4 MiB total payload). The dataset is CC0. This one
subject validates ingestion/display only and is not enough to train an MRI
model.

## X-ray — recommended only as a separate demonstration dataset

**Indiana University/OpenI Chest X-ray Collection** contains 7,470 chest X-ray
images paired with 3,955 de-identified radiology reports. This is relatively
small compared with MIMIC-CXR and is useful for exercising an X-ray upload,
viewer, and report parser.

- Official collection information: https://openi.nlm.nih.gov/faq
- Search/browser: https://openi.nlm.nih.gov/gridquery?coll=cxr

It is not an epilepsy dataset and has no participant linkage to SeizeIT2 or the
MRI dataset. Chest X-rays should not be inputs to the seizure classifier unless
a clinically justified, patient-linked training cohort becomes available.

Local ingestion sample: `openi-iu:CXR1151` under `data/openi/CXR1151/`. It
contains two 512-pixel views and the genuine OpenI JSON report. The sample is
CC BY-NC-ND 4.0 and remains local; do not redistribute it in a public repository.

## Valid use in this project

Keep three separate namespaces and models:

1. `SeizeIT2 ID` — EEG + ECG + EMG + movement seizure detection;
2. `MRI ID` — FCD lesion detection/visualization;
3. `OpenI ID` — X-ray viewing/report demonstration.

Do not merge records across namespaces. In a real case, a clinician may upload
modalities belonging to one actual patient, but public datasets from unrelated
cohorts cannot simulate that linkage.
