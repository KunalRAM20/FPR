# Clinical safety and limitations

This software is research decision support for qualified professionals. It is
not a diagnosis, treatment system, validated medical device, or replacement for
clinical judgement.

The deployed model answers only whether one narrowly compatible EEG window has
model evidence resembling the seizure class in Bonn/UCI training data. Its
Level 1–5 output is a calibrated probability tier. It does not assess clinical
severity, urgency, seizure type, prognosis, or treatment. ECG, MRI, X-ray,
documents, routine, and history do not affect the model output.

## Two distinct severity outputs

1. **EEG evidence tier** — the calibrated, model-derived probability band
   described above. Unchanged, and the only model output on any screen.
2. **Composite clinical severity** — an additive rule layer shown *only* for
   generated composite cases. It is arithmetic over stated inputs, not a model,
   and every term is displayed with its weight, its measurement and the reason
   it fired. It still conveys no urgency, treatment or diagnosis. It is not a
   validated clinical severity scale and has never been compared against one.

The composite grade exists to demonstrate multi-modal decision support. It must
not be read as a clinical triage score.

## Synthetic composite cases

The application can generate composite cases that combine real recordings from
unrelated public cohorts. These describe **no real person**. Controls:

- every composite is stamped `synthetic_composite` in storage;
- a watermark appears on the case page, the report page, the validation page,
  the generated report text, the exported JSON and the exported PDF;
- a per-modality provenance table names the real source of each item and states
  explicitly whether it came from the same person or a different one;
- derived fields (age, history, medication, routine) are labelled `derived`.

A composite must never be used to demonstrate clinical accuracy, be presented
as a case study of a real patient, or enter a real clinical record. Its EEG
probability is additionally uninformative because of the transfer failure
documented in the model card.

No medicine, dose, start/stop direction, or definitive treatment plan may be
generated. Final exports require doctor approval. Before clinical use, complete
an approved intended-use statement, hazard analysis and safety case, external
and prospective evaluation, human-factors testing, clinical governance,
post-market monitoring design, and jurisdiction-specific legal/regulatory
assessment.
