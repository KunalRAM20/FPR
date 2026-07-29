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
- Required monitoring: quality rejection, OOD, calibration, sensitivity,
  specificity, PPV/NPV, AUROC/PR-AUC, Brier/calibration error, event metrics,
  false alarms/hour, latency, subgroups and external cohorts.
