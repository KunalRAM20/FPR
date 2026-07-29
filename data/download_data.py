"""
Download the Bonn University EEG dataset into ``data/bonn/``.

The dataset consists of five ZIP archives (Z, O, N, F, S), each holding 100
single-channel EEG segments stored as plain-text files (one integer sample per
line, 4097 lines per file).

    Z / O -> healthy volunteers      (label 0)
    N / F -> interictal (seizure-free) (label 0)
    S     -> ictal (active seizure)   (label 1)

The original University of Bonn link is frequently offline, so several public
mirrors are attempted in turn. If every mirror fails, the pipeline still works:
``data/load_dataset.py`` falls back to a deterministic synthetic-EEG generator.

Usage:
    python data/download_data.py
"""
from __future__ import annotations

import io
import os
import sys
import zipfile

# Allow running as a script (``python data/download_data.py``)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402

# Candidate mirrors per set. Each entry is a list of URLs tried in order.
# The archives are named after the set letter used in the original release.
# The first URL is the canonical University-of-Bonn path (works from an
# unrestricted network); the GitHub entries are community mirrors.
_CANON = "http://epileptologie-bonn.de/cms/upload/workgroup/lehnertz"
MIRRORS = {
    s: [
        f"{_CANON}/{s}.zip",
        f"https://raw.githubusercontent.com/prasadseemakurthi/"
        f"Deep-Learning-Bonn-EEG/master/{s}.zip",
    ]
    for s in ("Z", "O", "N", "F", "S")
}

# Original authoritative source, printed in the help message.
ORIGINAL_SOURCE = (
    "https://www.ukbonn.de/epileptologie/arbeitsgruppen/ag-lehnertz-"
    "neurophysik/downloads-epileptologie-data/"
)
# Easiest-to-obtain real form: the UCI "Epileptic Seizure Recognition" CSV,
# which is the Bonn data reshaped to 178-sample rows with labels 1-5 (1 = ictal).
# Place it at data/bonn/Epileptic Seizure Recognition.csv and the loader uses it.
UCI_SOURCE = "https://www.kaggle.com/datasets/harunshimanto/epileptic-seizure-recognition"


def _set_dir(set_name: str) -> str:
    return os.path.join(config.BONN_DIR, set_name)


def is_set_present(set_name: str) -> bool:
    """Return True if the set folder already holds its 100 .txt segments."""
    d = _set_dir(set_name)
    if not os.path.isdir(d):
        return False
    txts = [f for f in os.listdir(d) if f.lower().endswith(".txt")]
    return len(txts) >= config.N_SEGMENTS_PER_SET


def _download_zip(url: str, timeout: int = 60) -> bytes | None:
    try:
        import requests

        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200 and resp.content[:2] == b"PK":
            return resp.content
        return None
    except Exception:
        return None


def _extract_zip(content: bytes, set_name: str) -> int:
    """Extract every .txt member of the archive into the set folder."""
    dest = _set_dir(set_name)
    os.makedirs(dest, exist_ok=True)
    count = 0
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        for member in zf.namelist():
            if not member.lower().endswith(".txt"):
                continue
            data = zf.read(member)
            fname = os.path.basename(member) or f"{set_name}{count + 1:03d}.txt"
            with open(os.path.join(dest, fname), "wb") as fh:
                fh.write(data)
            count += 1
    return count


def download_set(set_name: str) -> bool:
    if is_set_present(set_name):
        print(f"[skip] Set {set_name} already present.")
        return True
    for url in MIRRORS.get(set_name, []):
        print(f"[try ] {set_name}: {url}")
        content = _download_zip(url)
        if content is None:
            continue
        n = _extract_zip(content, set_name)
        if is_set_present(set_name):
            print(f"[ ok ] Set {set_name}: extracted {n} archive files; "
                  f"at least {config.N_SEGMENTS_PER_SET} segments are present.")
            return True
        print(f"[warn] Set {set_name}: archive yielded only {n} text files; "
              "trying the next mirror.")
    print(f"[fail] Set {set_name}: no mirror reachable.")
    return False


def download_all() -> bool:
    print("Downloading Bonn University EEG dataset into:", config.BONN_DIR)
    # Do not short-circuit after one failed mirror: every set should still be
    # attempted so a transient failure cannot prevent the remaining downloads.
    results = [download_set(s) for s in config.BONN_SETS]
    ok = all(results)
    print()
    if ok:
        print("All sets downloaded successfully.")
    else:
        print("=" * 70)
        print("Some sets could not be downloaded automatically.")
        print("The pipeline will fall back to a deterministic SYNTHETIC EEG")
        print("generator so every stage still runs. To use the REAL data, either:")
        print()
        print(" A) Download the five archives (Z, O, N, F, S) from the original")
        print("    Bonn source and unzip their .txt files under")
        print(f"    {config.BONN_DIR}\\<SET>\\  :")
        print("   ", ORIGINAL_SOURCE)
        print()
        print(" B) Download the UCI 'Epileptic Seizure Recognition' CSV (Bonn data,")
        print("    reshaped) and place it at:")
        print(f"    {os.path.join(config.BONN_DIR, 'Epileptic Seizure Recognition.csv')}")
        print("   ", UCI_SOURCE)
        print("=" * 70)
    return ok


if __name__ == "__main__":
    download_all()
