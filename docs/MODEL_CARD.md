# Model card: Bonn/UCI EEG seizure-class classifier

- Intended use: research evaluation of fixed single-channel EEG segments.
- Output: calibrated seizure-class probability, binary threshold result, and
  transparent five-band model evidence level.
- Not intended for: diagnosis, clinical severity, urgency, treatment, continuous
  monitoring, or modalities other than compatible EEG.
- Training source: Bonn/UCI-derived EEG only; inspect `models_store/metrics.json`
  for the exact artifact run.
- Evaluation: recording-group-held-out internal evaluation. UCI provides no
  dependable patient identifier, so this is not patient-disjoint or external
  clinical validation.
- Known limitations: small curated cohort, fixed sampling rate/length,
  single-channel inputs, domain shift, artifacts and demographics not adequately
  characterised.

## Measured out-of-distribution behaviour (SeizeIT2)

Local measurement, recorded here because it materially bounds where this model
may be used:

| Data | Ictal probability | Non-ictal probability |
|---|---|---|
| Bonn/UCI, 173.61 Hz single-channel (in-distribution) | about 0.98 | about 0.01 |
| SeizeIT2 behind-the-ear, 256 Hz resampled to 173.61 Hz | about 0.01 | about 0.01 |

Method: 12 ictal and 12 non-ictal Bonn segments; 57 analysis windows per case
across 4 SeizeIT2 composite cases (3 seizure anchors, 1 background anchor),
all windows 178 samples at the trained rate.

Interpretation: the classifier separates Bonn classes cleanly but returns
approximately 0.01 for **every** window of behind-the-ear wearable EEG,
seizure and background alike. It has **no discrimination** on that recording
type. A composite case will therefore show EEG evidence Level 1 even when the
anchor is a real, annotated, video-confirmed seizure.

This is a genuine transfer failure, not a defect in the analysis pipeline. The
EEG probability and its evidence tier must be treated as uninformative for any
non-Bonn-like recording. Remediation requires training or fine-tuning on
SeizeIT2-style data with an adequate cohort, which has not been done.
- Required monitoring: quality rejection, OOD, calibration, sensitivity,
  specificity, PPV/NPV, AUROC/PR-AUC, Brier/calibration error, event metrics,
  false alarms/hour, latency, subgroups and external cohorts.
