# Local SeizeIT2 development subset

This folder contains a deliberately small, complete subset of the public
SeizeIT2 dataset (OpenNeuro `ds005873`, version `1.1.0`, CC0). The retained
participants are `sub-002`, `sub-004`, `sub-007`, `sub-010`, and `sub-013`.

Each retained participant has synchronized EDF recordings for:

- behind-the-ear EEG;
- ECG;
- EMG;
- movement (accelerometer and gyroscope);
- BIDS event tables with seizure onset, duration, type, lateralization,
  localization, and vigilance where supplied.

The five-subject subset contains 120 EDF files, 24 annotated seizures, and
occupies approximately 3.133 GB. Exact counts are recorded in
`seizeit2_subset_manifest.json`.

This is suitable for building and testing a multimodal loader on a CPU laptop.
It is not large enough for an honest accuracy claim or final model validation.
All other subject paths remain as lightweight git-annex placeholders, so they
can be retrieved later without recloning the dataset.

The public metadata contains anonymized participant IDs and sex. It does not
contain names, ages, MRI, X-ray, or complete medical reports. Never manufacture
those missing fields or attach imaging from unrelated people to these IDs.

Source: https://openneuro.org/datasets/ds005873/versions/1.1.0

