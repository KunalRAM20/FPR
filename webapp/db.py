"""
SQLite persistence for the clinical decision-support web app.

Four tables mirror the PDR workflow:
  patients     - uploaded patient + attached EEG segment + multi-modal profile
  predictions  - model output (risk, severity, features, XAI) per patient
  reports      - the generated clinical report (draft -> validated)
  validations  - the doctor's review decision on a report
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
import unicodedata

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    age          INTEGER,
    sex          TEXT,
    eeg_source   TEXT,
    eeg_group    TEXT,
    segment_json TEXT NOT NULL,
    modality_json TEXT NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS predictions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id),
    model_name     TEXT,
    seizure_prob   REAL,
    seizure_label  INTEGER,
    severity_level INTEGER,
    severity_label TEXT,
    severity_score REAL,
    severity_method TEXT,
    features_json  TEXT,
    xai_json       TEXT,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_id INTEGER NOT NULL REFERENCES predictions(id),
    content       TEXT,
    status        TEXT DEFAULT 'draft',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS validations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id     INTEGER NOT NULL REFERENCES reports(id),
    doctor_name   TEXT,
    decision      TEXT,
    edited_content TEXT,
    notes         TEXT,
    validated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS case_files (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id),
    modality       TEXT NOT NULL,
    original_name  TEXT NOT NULL,
    stored_path    TEXT NOT NULL,
    mime_type      TEXT,
    size_bytes     INTEGER,
    source_dataset TEXT,
    sha256         TEXT,
    processing_status TEXT DEFAULT 'contextual-only',
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS file_deletion_queue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id  INTEGER NOT NULL,
    stored_path TEXT NOT NULL,
    last_error  TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(patient_id, stored_path)
);
"""


@contextmanager
def get_conn():
    """Yield one transactional connection and always release its file handle."""
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        prediction_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(predictions)")
        }
        if "severity_method" not in prediction_columns:
            conn.execute("ALTER TABLE predictions ADD COLUMN severity_method TEXT")
        file_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(case_files)")
        }
        if "sha256" not in file_columns:
            conn.execute("ALTER TABLE case_files ADD COLUMN sha256 TEXT")
        if "processing_status" not in file_columns:
            conn.execute(
                "ALTER TABLE case_files ADD COLUMN processing_status TEXT "
                "DEFAULT 'contextual-only'")


# --------------------------------------------------------------------------- #
# Patients
# --------------------------------------------------------------------------- #
def create_patient(name, age, sex, eeg_source, eeg_group, segment, modality) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO patients
               (name, age, sex, eeg_source, eeg_group, segment_json, modality_json)
               VALUES (?,?,?,?,?,?,?)""",
            (name, age, sex, eeg_source, eeg_group,
             json.dumps(list(map(float, segment))), json.dumps(modality)),
        )
        return cur.lastrowid


def get_patient(pid: int):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM patients WHERE id=?", (pid,)).fetchone()


def list_patients():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM patients ORDER BY created_at DESC, id DESC").fetchall()


def find_patients_by_exact_name(name: str):
    """Return every Unicode-aware, case-insensitive exact name match."""
    wanted = unicodedata.normalize("NFKC", str(name).strip()).casefold()
    if not wanted:
        return []
    return [
        row for row in list_patients()
        if unicodedata.normalize("NFKC", row["name"].strip()).casefold() == wanted
    ]


def _patient_delete_counts(conn, patient_id: int) -> dict:
    row = conn.execute(
        """SELECT
             (SELECT COUNT(*) FROM predictions WHERE patient_id=?) predictions,
             (SELECT COUNT(*) FROM reports r JOIN predictions p
                ON r.prediction_id=p.id WHERE p.patient_id=?) reports,
             (SELECT COUNT(*) FROM validations v JOIN reports r
                ON v.report_id=r.id JOIN predictions p
                ON r.prediction_id=p.id WHERE p.patient_id=?) validations,
             (SELECT COUNT(*) FROM case_files WHERE patient_id=?) files""",
        (patient_id, patient_id, patient_id, patient_id),
    ).fetchone()
    return dict(row)


def patient_delete_summary(patient_id: int):
    """Preview the exact database graph removed with a patient."""
    with get_conn() as conn:
        patient = conn.execute(
            "SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        if patient is None:
            return None
        return {"patient": dict(patient),
                **_patient_delete_counts(conn, patient_id)}


def delete_patient(patient_id: int):
    """Delete one patient and every dependent row in a single transaction."""
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        patient = conn.execute(
            "SELECT * FROM patients WHERE id=?", (patient_id,)).fetchone()
        if patient is None:
            return None
        result = {"patient": dict(patient),
                  **_patient_delete_counts(conn, patient_id)}
        paths = conn.execute(
            "SELECT stored_path FROM case_files WHERE patient_id=?",
            (patient_id,),
        ).fetchall()
        for row in paths:
            conn.execute(
                """INSERT OR IGNORE INTO file_deletion_queue
                   (patient_id, stored_path) VALUES (?,?)""",
                (patient_id, row["stored_path"]),
            )

        conn.execute(
            """DELETE FROM validations WHERE report_id IN (
                   SELECT r.id FROM reports r JOIN predictions p
                     ON r.prediction_id=p.id WHERE p.patient_id=?)""",
            (patient_id,),
        )
        conn.execute(
            """DELETE FROM reports WHERE prediction_id IN (
                   SELECT id FROM predictions WHERE patient_id=?)""",
            (patient_id,),
        )
        conn.execute("DELETE FROM predictions WHERE patient_id=?", (patient_id,))
        conn.execute("DELETE FROM case_files WHERE patient_id=?", (patient_id,))
        conn.execute("DELETE FROM patients WHERE id=?", (patient_id,))
        result["stored_paths"] = [row["stored_path"] for row in paths]
        return result


def complete_file_deletions(patient_id: int, stored_paths: list[str]):
    """Remove successfully erased files from the persistent retry queue."""
    if not stored_paths:
        return
    with get_conn() as conn:
        conn.executemany(
            "DELETE FROM file_deletion_queue WHERE patient_id=? AND stored_path=?",
            [(patient_id, path) for path in stored_paths],
        )


def record_file_deletion_failures(patient_id: int,
                                  failures: list[tuple[str, str]]):
    """Keep the error for files that need a later removal retry."""
    if not failures:
        return
    with get_conn() as conn:
        conn.executemany(
            """UPDATE file_deletion_queue SET last_error=?
               WHERE patient_id=? AND stored_path=?""",
            [(error, patient_id, path) for path, error in failures],
        )


def list_pending_file_deletions():
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM file_deletion_queue ORDER BY id").fetchall()


def create_case_file(patient_id: int, modality: str, original_name: str,
                     stored_path: str, mime_type: str | None, size_bytes: int,
                     source_dataset: str | None = None, sha256: str | None = None,
                     processing_status: str = "contextual-only") -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO case_files
               (patient_id, modality, original_name, stored_path, mime_type,
                size_bytes, source_dataset, sha256, processing_status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (patient_id, modality, original_name, stored_path, mime_type,
             int(size_bytes), source_dataset, sha256, processing_status),
        )
        return cur.lastrowid


def list_case_files(patient_id: int):
    with get_conn() as conn:
        return conn.execute(
            """SELECT * FROM case_files WHERE patient_id=?
               ORDER BY modality, id""", (patient_id,)).fetchall()


def get_case_file(file_id: int):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM case_files WHERE id=?", (file_id,)).fetchone()


# --------------------------------------------------------------------------- #
# Predictions
# --------------------------------------------------------------------------- #
def _insert_prediction(conn, patient_id, prediction: dict) -> int:
    sev = prediction["severity"]
    cur = conn.execute(
        """INSERT INTO predictions
           (patient_id, model_name, seizure_prob, seizure_label,
            severity_level, severity_label, severity_score,
            severity_method, features_json, xai_json)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (patient_id, prediction.get("model_name"),
         prediction["seizure_probability"], prediction["seizure_prediction"],
         sev["level"], sev["label"], sev["score"],
         sev.get("grading_basis"),
         json.dumps(prediction.get("features", {})),
         json.dumps(prediction.get("xai", {}))),
    )
    return cur.lastrowid


def create_prediction(patient_id, prediction: dict) -> int:
    with get_conn() as conn:
        return _insert_prediction(conn, patient_id, prediction)


def create_prediction_and_report(patient_id: int, prediction: dict,
                                 content: str) -> tuple[int, int]:
    """Create a prediction and its report atomically."""
    with get_conn() as conn:
        prediction_id = _insert_prediction(conn, patient_id, prediction)
        cur = conn.execute(
            "INSERT INTO reports (prediction_id, content) VALUES (?,?)",
            (prediction_id, content),
        )
        return prediction_id, cur.lastrowid


def get_prediction(pred_id: int):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM predictions WHERE id=?", (pred_id,)).fetchone()


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #
def create_report(prediction_id, content) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO reports (prediction_id, content) VALUES (?,?)",
            (prediction_id, content))
        return cur.lastrowid


def get_report(report_id: int):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()


def get_report_bundle(report_id: int):
    """Return joined report + prediction + patient rows for rendering."""
    with get_conn() as conn:
        return conn.execute(
            """SELECT r.id AS report_id, r.content, r.status, r.created_at,
                      p.id AS prediction_id, p.model_name, p.seizure_prob,
                      p.seizure_label, p.severity_level, p.severity_label,
                      p.severity_score, p.features_json, p.xai_json,
                      p.severity_method,
                      pt.id AS patient_id, pt.name, pt.age, pt.sex,
                      pt.eeg_source, pt.eeg_group, pt.modality_json
               FROM reports r
               JOIN predictions p ON r.prediction_id = p.id
               JOIN patients pt ON p.patient_id = pt.id
               WHERE r.id=?""", (report_id,)).fetchone()


def update_report_status(report_id: int, status: str):
    with get_conn() as conn:
        conn.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))


def list_reports(include_legacy: bool = False):
    with get_conn() as conn:
        where = "" if include_legacy else "WHERE p.severity_method IS NOT NULL"
        return conn.execute(
            f"""SELECT r.id AS report_id, r.status, r.created_at,
                      pt.name, p.severity_level, p.severity_label, p.seizure_prob,
                      p.severity_method
               FROM reports r
               JOIN predictions p ON r.prediction_id = p.id
               JOIN patients pt ON p.patient_id = pt.id
               {where}
               ORDER BY r.created_at DESC, r.id DESC""").fetchall()


# --------------------------------------------------------------------------- #
# Validations
# --------------------------------------------------------------------------- #
def create_validation(report_id, doctor_name, decision, edited_content, notes):
    status = {"approve": "approved", "modify": "modified",
              "reject": "rejected"}.get(decision, "reviewed")
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO validations
               (report_id, doctor_name, decision, edited_content, notes)
               VALUES (?,?,?,?,?)""",
            (report_id, doctor_name, decision, edited_content, notes))
        # The report row is the immutable AI draft. Doctor-authored content is
        # versioned in validations and must never overwrite that source record.
        conn.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))


def get_validation(report_id: int):
    with get_conn() as conn:
        return conn.execute(
            """SELECT * FROM validations WHERE report_id=?
               ORDER BY validated_at DESC, id DESC LIMIT 1""",
            (report_id,)).fetchone()


def dashboard_stats():
    with get_conn() as conn:
        stats = {
            "patients": conn.execute("SELECT COUNT(*) c FROM patients").fetchone()["c"],
            "predictions": conn.execute(
                "SELECT COUNT(*) c FROM predictions WHERE severity_method IS NOT NULL"
            ).fetchone()["c"],
            "reports": conn.execute(
                """SELECT COUNT(*) c FROM reports r JOIN predictions p
                     ON r.prediction_id=p.id
                     WHERE p.severity_method IS NOT NULL"""
            ).fetchone()["c"],
            "validated": conn.execute(
                """SELECT COUNT(*) c FROM reports r JOIN predictions p
                     ON r.prediction_id=p.id
                     WHERE r.status!='draft' AND p.severity_method IS NOT NULL"""
            ).fetchone()["c"],
            "legacy_reports": conn.execute(
                """SELECT COUNT(*) c FROM reports r JOIN predictions p
                     ON r.prediction_id=p.id WHERE p.severity_method IS NULL"""
            ).fetchone()["c"],
            "pending_file_deletions": conn.execute(
                "SELECT COUNT(*) c FROM file_deletion_queue"
            ).fetchone()["c"],
        }
    return stats
