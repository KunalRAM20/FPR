"""Dataset discovery and lightweight metadata adapters.

The project uses several cohorts with incompatible modalities.  This registry
makes availability and provenance explicit; it never joins subjects across
datasets and it does not load large EDF/MRI/image payloads merely to render the
web UI.
"""
from __future__ import annotations

import csv
import html
import json
import os
import re
from pathlib import Path

import config

DATA_ROOT = Path(config.DATA_DIR)
SEIZEIT2_ROOT = DATA_ROOT / "seizeit2"
SEIZEIT2_MANIFEST = DATA_ROOT / "seizeit2_subset_manifest.json"
MRI_ROOT = DATA_ROOT / "mri_ds004199"
OPENI_ROOT = DATA_ROOT / "openi"

REMOTE_DATASETS = {
    "epilepsy_mri": {
        "name": "Epilepsy FCD-II MRI",
        "modalities": ["T1 MRI", "FLAIR MRI", "lesion masks", "clinical metadata"],
        "subjects": "85 epilepsy + 85 controls",
        "status": "remote",
        "url": "https://openneuro.org/datasets/ds004199/versions/1.0.6",
        "patient_linkage": "Separate OpenNeuro cohort; not linked to SeizeIT2.",
    },
    "openi_xray": {
        "name": "Indiana University / OpenI Chest X-ray",
        "modalities": ["chest X-ray", "radiology report"],
        "subjects": "7,470 images / 3,955 reports",
        "status": "remote",
        "url": "https://openi.nlm.nih.gov/gridquery?coll=cxr",
        "patient_linkage": "Separate non-epilepsy cohort; not linked to SeizeIT2.",
    },
}


def _load_json(path: Path, fallback):
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return fallback


def _is_real_edf(path: Path) -> bool:
    """True for a materialized EDF, false for a git-annex pointer/missing file."""
    try:
        if path.stat().st_size < 256:
            return False
        with path.open("rb") as fh:
            return fh.read(8).decode("ascii", "replace").strip() == "0"
    except OSError:
        return False


def read_edf_header(path: str | Path) -> dict:
    """Read the fixed EDF header without adding a heavyweight signal package."""
    path = Path(path)
    if not _is_real_edf(path):
        raise ValueError(f"EDF is not available locally: {path}")
    with path.open("rb") as fh:
        raw = fh.read(256)

    def field(start, end):
        return raw[start:end].decode("ascii", "replace").strip()

    def number(start, end, cast=float):
        try:
            return cast(field(start, end))
        except (TypeError, ValueError):
            return None

    signal_count = number(252, 256, int)
    header_bytes = number(184, 192, int)
    signal_fields = {}
    if signal_count and header_bytes and header_bytes >= 256 + 256 * signal_count:
        with path.open("rb") as fh:
            fh.seek(256)
            signal_raw = fh.read(256 * signal_count)
        cursor = 0
        for name, width in (
                ("labels", 16), ("transducers", 80), ("physical_dimensions", 8),
                ("physical_mins", 8), ("physical_maxes", 8),
                ("digital_mins", 8), ("digital_maxes", 8),
                ("prefilters", 80), ("samples_per_record", 8),
                ("reserved", 32)):
            block = signal_raw[cursor:cursor + width * signal_count]
            signal_fields[name] = [
                block[i * width:(i + 1) * width].decode(
                    "ascii", "replace").strip()
                for i in range(signal_count)
            ]
            cursor += width * signal_count

    labels = signal_fields.get("labels", [])
    samples = signal_fields.get("samples_per_record", [])
    record_duration = number(244, 252, float)
    physical_indexes = [
        i for i, label in enumerate(labels)
        if label.lower() != "edf annotations"
    ]
    sampling_rates = []
    for i in physical_indexes:
        try:
            sampling_rates.append(float(samples[i]) / record_duration)
        except (IndexError, TypeError, ValueError, ZeroDivisionError):
            sampling_rates.append(None)

    return {
        "patient_id": field(8, 88),
        "recording_id": field(88, 168),
        "start_date": field(168, 176),
        "start_time": field(176, 184),
        "header_bytes": header_bytes,
        "data_records": number(236, 244, int),
        "record_duration_seconds": record_duration,
        "signals": signal_count,
        "physical_signals": len(physical_indexes),
        "channel_labels": [labels[i] for i in physical_indexes],
        "sampling_rates_hz": sampling_rates,
        "size_bytes": path.stat().st_size,
    }


def seizeit2_manifest() -> dict:
    return _load_json(SEIZEIT2_MANIFEST, {})


def seizeit2_subjects() -> list[dict]:
    """Return only the intentionally retained, complete local subjects."""
    manifest = seizeit2_manifest()
    subjects = []
    for row in manifest.get("selected_subjects", []):
        subject = dict(row)
        root = SEIZEIT2_ROOT / subject["id"] / "ses-01"
        directories = {"eeg": "eeg", "ecg": "ecg", "emg": "emg",
                       "movement": "mov"}
        local_by_modality = {
            modality: sum(
                1 for path in (root / directory).glob("*.edf")
                if _is_real_edf(path)
            ) if (root / directory).exists() else 0
            for modality, directory in directories.items()
        }
        subject["local_by_modality"] = local_by_modality
        subject["local_files"] = sum(local_by_modality.values())
        subject["complete"] = all(
            int(subject.get(modality, 0)) > 0 and
            local_by_modality[modality] == int(subject.get(modality, 0))
            for modality in directories
        )
        subjects.append(subject)
    return subjects


def _run_number(path: Path) -> int | None:
    match = re.search(r"_run-(\d+)_", path.name)
    return int(match.group(1)) if match else None


def seizeit2_runs(subject_id: str) -> list[dict]:
    allowed = {s["id"] for s in seizeit2_subjects() if s.get("complete")}
    if subject_id not in allowed:
        raise KeyError(f"Unknown or incomplete SeizeIT2 subject: {subject_id}")
    session = SEIZEIT2_ROOT / subject_id / "ses-01"
    runs: dict[int, dict] = {}
    for modality in ("eeg", "ecg", "emg", "mov"):
        for path in (session / modality).glob("*.edf"):
            run = _run_number(path)
            if run is None or not _is_real_edf(path):
                continue
            item = runs.setdefault(
                run, {"run": run, "modalities": {}, "events": [], "warnings": []})
            header = read_edf_header(path)
            sidecar = _load_json(path.with_suffix(".json"), {})
            declared_channels = sidecar.get(f"{modality.upper()}ChannelCount")
            try:
                declared_channels = int(declared_channels)
            except (TypeError, ValueError):
                declared_channels = None
            if (declared_channels is not None and
                    declared_channels != header["physical_signals"]):
                item["warnings"].append(
                    f"{modality.upper()} sidecar declares {declared_channels} "
                    f"channels; EDF contains {header['physical_signals']}. "
                    "EDF header is authoritative.")
            item["modalities"][modality] = {
                "path": str(path.relative_to(SEIZEIT2_ROOT)).replace("\\", "/"),
                "header": header,
                "sidecar": sidecar,
            }
    for path in (session / "eeg").glob("*_events.tsv"):
        run = _run_number(path)
        if run not in runs:
            continue
        try:
            with path.open(encoding="utf-8", newline="") as fh:
                runs[run]["events"] = list(csv.DictReader(fh, delimiter="\t"))
        except OSError:
            pass
    for item in runs.values():
        item["complete"] = set(item["modalities"]) == {"eeg", "ecg", "emg", "mov"}
        kinds = [event.get("eventType", "") for event in item["events"]]
        item["event_summary"] = {
            "seizure": sum(kind.startswith("sz") for kind in kinds),
            "background": sum(kind == "bckg" for kind in kinds),
            "artifact": sum(kind == "impd" for kind in kinds),
        }
    return [runs[key] for key in sorted(runs)]


def dataset_catalog() -> list[dict]:
    manifest = seizeit2_manifest()
    local_imaging = {
        sample["dataset_id"]: sample
        for sample in imaging_samples() if sample.get("available")
    }
    bonn_csv = Path(config.BONN_DIR) / "Epileptic Seizure Recognition.csv"
    catalog = [
        {
            "id": "bonn_uci",
            "name": "Bonn / UCI EEG",
            "modalities": ["single-channel EEG", "binary seizure label"],
            "subjects": "500 recordings / 11,500 chunks",
            "status": "local" if bonn_csv.exists() else "missing",
            "local_path": str(bonn_csv),
            "prediction_supported": True,
            "patient_linkage": "Active model training/evaluation cohort.",
        },
        {
            "id": "seizeit2",
            "name": "SeizeIT2 compact subset",
            "modalities": ["EEG", "ECG", "EMG", "movement", "seizure events"],
            "subjects": f"{manifest.get('totals', {}).get('subjects', 0)} retained participants",
            "status": "local" if any(s.get("complete") for s in seizeit2_subjects()) else "missing",
            "local_path": str(SEIZEIT2_ROOT),
            "prediction_supported": False,
            "patient_linkage": "Modalities are synchronized within each SeizeIT2 participant.",
        },
    ]
    for dataset_id, info in REMOTE_DATASETS.items():
        item = {"id": dataset_id, "prediction_supported": False, **info}
        sample = local_imaging.get(dataset_id)
        if sample:
            item.update({
                "status": "local",
                "local_sample": sample["sample_id"],
                "subjects": f"1 local sample; full source: {info['subjects']}",
                "local_path": str(MRI_ROOT if dataset_id == "epilepsy_mri" else OPENI_ROOT),
            })
        catalog.append(item)
    return catalog


def selected_seizeit2_subject(subject_id: str) -> dict:
    for subject in seizeit2_subjects():
        if subject["id"] == subject_id and subject.get("complete"):
            return subject
    raise KeyError(subject_id)


def _file_info(path: Path, kind: str) -> dict:
    return {
        "name": path.name,
        "path": str(path),
        "kind": kind,
        "size_bytes": path.stat().st_size if path.is_file() else 0,
    }


def _report_section(abstract: str, label: str) -> str | None:
    match = re.search(
        rf"<b>{re.escape(label)}:\s*</b>(.*?)(?:</p>|$)", abstract,
        flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    return html.unescape(re.sub(r"<[^>]+>", "", match.group(1))).strip()


def imaging_samples() -> list[dict]:
    """Return only verified local imaging samples, in isolated namespaces."""
    samples = []

    subject_id = "sub-00043"
    anat = MRI_ROOT / subject_id / "anat"
    nifti = sorted(anat.glob("*.nii.gz")) if anat.exists() else []
    sidecars = sorted(anat.glob("*.json")) if anat.exists() else []
    participant = {}
    participants = MRI_ROOT / "participants.tsv"
    try:
        with participants.open(encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                if row.get("participant_id") == subject_id:
                    participant = row
                    break
    except OSError:
        pass
    samples.append({
        "dataset_id": "epilepsy_mri",
        "sample_id": subject_id,
        "composite_id": f"openneuro-ds004199:{subject_id}",
        "title": f"OpenNeuro MRI {subject_id}",
        "available": len(nifti) == 3 and all(p.stat().st_size > 1000 for p in nifti),
        "files": ([_file_info(p, "NIfTI") for p in nifti] +
                  [_file_info(p, "JSON sidecar") for p in sidecars]),
        "metadata": {
            "group": participant.get("group"),
            "sex": participant.get("sex"),
            "age at scan": participant.get("age_scan"),
            "MRI diagnosis": participant.get("mri_diagnosis"),
            "lesion hemisphere": participant.get("hemisphere"),
            "lesion lobe": participant.get("lobe"),
            "histopathology": participant.get("histopathology"),
        },
        "license": "CC0",
        "source_url": REMOTE_DATASETS["epilepsy_mri"]["url"],
        "note": "Real deidentified epilepsy MRI subject; not linked to any EEG/X-ray ID.",
    })

    case_id = "CXR1151"
    case_root = OPENI_ROOT / case_id
    images = sorted(case_root.glob("*.png")) if case_root.exists() else []
    report_path = case_root / "report.json"
    report = _load_json(report_path, {})
    first = report.get("list", [{}])[0] if report.get("list") else {}
    abstract = first.get("abstract", "")
    files = [_file_info(p, "PNG X-ray") for p in images]
    if report_path.exists():
        files.append(_file_info(report_path, "OpenI JSON report"))
    samples.append({
        "dataset_id": "openi_xray",
        "sample_id": case_id,
        "composite_id": f"openi-iu:{case_id}",
        "title": f"OpenI chest X-ray {case_id}",
        "available": len(images) == 2 and all(p.stat().st_size > 1000 for p in images),
        "files": files,
        "images": [p.name for p in images],
        "metadata": {
            "indication": _report_section(abstract, "Indication"),
            "findings": _report_section(abstract, "Findings"),
            "impression": first.get("impression"),
            "problem": first.get("Problems"),
        },
        "license": "CC BY-NC-ND 4.0",
        "source_url": REMOTE_DATASETS["openi_xray"]["url"],
        "note": "Real deidentified chest X-ray case; unrelated to the epilepsy cohorts.",
    })
    return samples


def imaging_sample(dataset_id: str, sample_id: str) -> dict:
    for sample in imaging_samples():
        if (sample["dataset_id"] == dataset_id and
                sample["sample_id"] == sample_id and sample["available"]):
            return sample
    raise KeyError((dataset_id, sample_id))
