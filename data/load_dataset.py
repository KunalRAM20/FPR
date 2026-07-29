"""
Load EEG segments and build provenance-safe EEG records.

Two responsibilities:

1. ``load_eeg_segments`` returns the raw single-channel EEG segments together
   with their binary seizure labels. It reads the real Bonn ``.txt`` files when
   present and otherwise falls back to a deterministic synthetic generator so
   the whole pipeline runs even with no network access.

2. ``load_dataset`` returns minimal EEG-only metadata. Demographics, ECG,
   reports, MRI, X-ray, patient history and daily routine remain missing unless
   a user or a linked dataset actually supplies them.
"""
from __future__ import annotations

import os
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402


# --------------------------------------------------------------------------- #
# EEG segment loading
# --------------------------------------------------------------------------- #
def _read_txt_segment(path: str) -> np.ndarray:
    signal = np.asarray(np.loadtxt(path), dtype=np.float64).squeeze()
    if signal.ndim != 1 or signal.size == 0:
        raise ValueError(f"EEG segment must be one-dimensional: {path}")
    if not np.all(np.isfinite(signal)):
        raise ValueError(f"EEG segment contains non-finite values: {path}")
    return signal


def _load_real_segments():
    """Return (segments, labels, set_names, groups) from the Bonn .txt files, or None.

    Each Bonn .txt file is one independent recording, so every segment gets its
    own group id — recording-wise grouping is therefore a no-op here and only
    matters for the chunked UCI CSV (see ``_load_uci_csv``).
    """
    segments, labels, set_names, groups = [], [], [], []
    for set_name, meta in config.BONN_SETS.items():
        set_dir = os.path.join(config.BONN_DIR, set_name)
        if not os.path.isdir(set_dir):
            return None
        txts = sorted(f for f in os.listdir(set_dir) if f.lower().endswith(".txt"))
        if len(txts) < config.N_SEGMENTS_PER_SET:
            return None
        for fname in txts:
            sig = _read_txt_segment(os.path.join(set_dir, fname))
            if sig.shape[0] < config.SEGMENT_LENGTH:
                sig = np.pad(sig, (0, config.SEGMENT_LENGTH - sig.shape[0]))
            segments.append(sig[: config.SEGMENT_LENGTH])
            labels.append(meta["label"])
            set_names.append(set_name)
            groups.append(f"{set_name}/{fname}")
    return np.array(segments), np.array(labels), set_names, groups


def _synth_segment(set_name: str, index: int) -> np.ndarray:
    """
    Deterministically synthesize one EEG-like segment for a given set.

    Healthy   -> low-amplitude alpha rhythm (~10 Hz) + light noise.
    Interictal-> alpha/theta mix with occasional sharp transients.
    Ictal     -> large-amplitude rhythmic spiking with strong high-freq content.
    """
    # Python's built-in hash is randomized between processes. CRC32 keeps the
    # documented synthetic fallback reproducible across runs and workers.
    seed = zlib.crc32(f"{set_name}:{index}".encode("utf-8"))
    rng = np.random.default_rng(seed)
    n = config.SEGMENT_LENGTH
    t = np.arange(n) / config.SAMPLING_RATE
    group = config.BONN_SETS[set_name]["group"]

    if group == "healthy":
        amp = rng.uniform(20, 45)
        sig = amp * np.sin(2 * np.pi * rng.uniform(9, 11) * t)
        sig += 0.4 * amp * np.sin(2 * np.pi * rng.uniform(5, 7) * t)
        sig += rng.normal(0, 0.25 * amp, n)
    elif group == "interictal":
        amp = rng.uniform(40, 90)
        sig = amp * np.sin(2 * np.pi * rng.uniform(4, 8) * t)
        sig += 0.5 * amp * np.sin(2 * np.pi * rng.uniform(10, 14) * t)
        sig += rng.normal(0, 0.4 * amp, n)
        # sparse interictal spikes
        for _ in range(rng.integers(3, 8)):
            c = rng.integers(0, n)
            sig[c : c + 15] += rng.uniform(1.5, 3.0) * amp * np.hanning(
                min(15, n - c)
            )
    else:  # ictal
        amp = rng.uniform(150, 400)
        base = rng.uniform(3, 6)
        sig = amp * np.sin(2 * np.pi * base * t)
        sig += 0.8 * amp * np.sin(2 * np.pi * rng.uniform(20, 34) * t)  # high freq
        sig += rng.normal(0, 0.5 * amp, n)
        # rhythmic ictal spiking
        spike_rate = rng.uniform(2.5, 4.0)
        sig += amp * np.sign(np.sin(2 * np.pi * spike_rate * t)) * (
            0.3 + 0.2 * rng.random(n)
        )
    return sig


def _load_synthetic_segments():
    segments, labels, set_names, groups = [], [], [], []
    for set_name, meta in config.BONN_SETS.items():
        for i in range(config.N_SEGMENTS_PER_SET):
            segments.append(_synth_segment(set_name, i))
            labels.append(meta["label"])
            set_names.append(set_name)
            groups.append(f"{set_name}-{i}")   # each synthetic segment independent
    return np.array(segments), np.array(labels), set_names, groups


def _uci_recording_groups(df) -> np.ndarray:
    """
    Recover the original *recording* id for each UCI row so all 23 chunks of a
    recording can be kept together during train/test splitting.

    The identifier column holds strings like ``X21.V1.791`` = chunk 21 of
    recording ``791``. The recording id is the final dot-separated token. If that
    column is missing or degenerate (e.g. every value unique or all identical),
    loading fails because the shuffled rows cannot be grouped safely.
    """
    id_col = df.columns[0]
    ids = df[id_col].astype(str)
    groups = ids.str.rsplit(".", n=1).str[-1].to_numpy()
    n_groups = len(set(groups.tolist()))
    if 1 < n_groups < len(df):
        return groups.astype(str)
    raise ValueError(
        "The UCI identifier column does not expose recording groups; refusing "
        "to create a leakage-prone train/test split."
    )


def _load_uci_csv():
    """
    Load the UCI 'Epileptic Seizure Recognition' CSV (Bonn data reshaped to
    178-sample rows, label column y in 1..5 where 1 = ictal). Returns
    (segments, labels, set_names, groups) or None if the file is absent.
    """
    import glob

    matches = glob.glob(os.path.join(config.BONN_DIR, "*eizure*ecognition*.csv"))
    if not matches:
        return None
    import pandas as pd

    df = pd.read_csv(matches[0])
    y_col = "y" if "y" in df.columns else df.columns[-1]
    id_col = df.columns[0]
    feature_cols = [
        c for c in df.columns
        if c not in (id_col, y_col) and str(c).upper().startswith("X")
    ]
    if len(feature_cols) != 178:
        # Fall back only when exactly 178 numeric columns remain after excluding
        # the identifier and label.
        candidates = [c for c in df.columns if c not in (id_col, y_col)]
        feature_cols = [c for c in candidates if df[c].dtype.kind in "biufc"]
    if len(feature_cols) != 178:
        raise ValueError(
            f"Expected 178 UCI EEG columns, found {len(feature_cols)}."
        )
    x = df[feature_cols]
    segments = x.to_numpy(dtype=np.float64)
    if not np.all(np.isfinite(segments)):
        raise ValueError("UCI EEG data contains non-finite values.")
    y = df[y_col].to_numpy()
    if not set(np.unique(y)).issubset({1, 2, 3, 4, 5}):
        raise ValueError("UCI labels must be integers in the range 1..5.")
    labels = (y == 1).astype(int)                      # class 1 = seizure
    # Preserve the five original Bonn sets represented by UCI labels:
    # 1=ictal, 2/5=interictal, 3=healthy eyes closed, 4=healthy eyes open.
    uci_to_bonn = {1: "S", 2: "F", 3: "O", 4: "Z", 5: "N"}
    set_names = [uci_to_bonn.get(int(v), "N") for v in y]
    groups = _uci_recording_groups(df)
    return segments, labels, set_names, groups


def load_eeg_segments(verbose: bool = True):
    """
    Load EEG segments.

    Preference order: real Bonn .txt files -> UCI CSV (reshaped Bonn) ->
    deterministic synthetic fallback.

    Returns
    -------
    segments : np.ndarray, shape (n, L)   (L = 4097 for Bonn, 178 for UCI)
    labels   : np.ndarray, shape (n,)     (1 = seizure/ictal, 0 = non-seizure)
    set_names: list[str]                  (Bonn set each segment came from)
    groups   : np.ndarray, shape (n,)     (recording id — keep chunks of one
                                           recording together when splitting)
    source   : str                        ("real", "real-uci" or "synthetic")
    """
    real = _load_real_segments()
    if real is not None:
        segments, labels, set_names, groups = real
        if verbose:
            print(f"[data] Loaded {len(segments)} REAL Bonn EEG segments.")
        return segments, labels, set_names, np.asarray(groups, dtype=object), "real"

    uci = _load_uci_csv()
    if uci is not None:
        segments, labels, set_names, groups = uci
        if verbose:
            print(f"[data] Loaded {len(segments)} REAL EEG rows from UCI CSV "
                  f"(reshaped Bonn data); {len(set(groups.tolist()))} recordings.")
        return segments, labels, set_names, np.asarray(groups, dtype=object), "real-uci"

    segments, labels, set_names, groups = _load_synthetic_segments()
    if verbose:
        print(
            f"[data] Real Bonn files not found — generated {len(segments)} "
            "SYNTHETIC EEG segments (deterministic fallback)."
        )
    return segments, labels, set_names, np.asarray(groups, dtype=object), "synthetic"


def build_patient_record(segment, label, set_name, index) -> dict:
    """Return honest EEG-only metadata; never infer a patient profile."""
    return {
        "index": int(index),
        "set": set_name,
        "seizure_label": int(label),
        "eeg_group": config.BONN_SETS[set_name]["group"],
        "age": None,
        "sex": None,
        "heart_rate_bpm": None,
        "medication": None,
        "medical_history": None,
        "daily_routine": None,
        "mri_impression": None,
        "xray_impression": None,
        "data_provenance": {
            "EEG": "Bonn/UCI",
            "clinical_fields": "not provided",
            "model_inputs": ["EEG"],
        },
    }


def load_dataset(verbose: bool = True):
    """
    Model-training load with provenance-safe EEG-only records.

    Returns (segments, labels, records, groups, source) where ``records`` is a
    list of records holding EEG identity/group metadata and explicit missing
    clinical fields; no demographics or extra modalities are synthesized, and
    ``groups`` are recording ids used for leakage-free, recording-wise splitting.
    """
    segments, labels, set_names, groups, source = load_eeg_segments(verbose=verbose)
    records = [
        build_patient_record(segments[i], labels[i], set_names[i], i)
        for i in range(len(segments))
    ]
    return segments, labels, records, groups, source


if __name__ == "__main__":
    seg, lab, recs, grp, src = load_dataset()
    print(f"source={src}  n={len(seg)}  seizure={int(sum(lab))}  "
          f"non-seizure={len(lab) - int(sum(lab))}  recordings={len(set(grp.tolist()))}")
    print("example record:", recs[-1])
