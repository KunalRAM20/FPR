# Dataset sheets

## Bonn / UCI EEG

Single-channel fixed-window EEG used for classifier training. Bonn set labels
are collapsed to seizure versus non-seizure; UCI rows are reconstructed into
recording groups to reduce chunk leakage. No reliable patient-level linkage to
the other datasets exists. Not representative validation for routine clinical
EEG.

## SeizeIT2

Multichannel wearable EEG with synchronised ECG/EMG/movement in its own subject
namespace. Registry/display context only in this application; no deployed
SeizeIT2 processor or fusion model.

## OpenNeuro ds004199 MRI

Separate epilepsy/FCD cohort with MRI and associated metadata. Ingestion/display
sample only. Never linked to Bonn, SeizeIT2, or OpenI identities.

## OpenI chest X-ray

Separate non-epilepsy chest X-ray/report collection used only to exercise
ingestion/display. It is not a seizure-model input and must not be joined to
another dataset identity.
