"""One structured fact source for approved JSON and PDF exports."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from src.processing import processing_manifest

DISCLAIMER = (
    "Decision support for qualified healthcare professionals. This research "
    "model is not a diagnosis, treatment plan, validated clinical severity "
    "scale, or substitute for clinician judgement."
)


def build_report_schema(bundle, validation, files) -> dict:
    if validation is None or validation["decision"] not in {"approve", "modify"}:
        raise ValueError("A doctor-approved report is required for final export.")
    reviewed = validation["edited_content"] or bundle["content"]
    try:
        xai_payload = json.loads(bundle.get("xai_json") or "{}")
        if not isinstance(xai_payload, dict):
            xai_payload = {}
    except (TypeError, ValueError, json.JSONDecodeError):
        xai_payload = {}

    windows = xai_payload.get("window_analysis", [])
    if not isinstance(windows, list):
        windows = []
    events = xai_payload.get("candidate_events", [])
    if not isinstance(events, list):
        events = []
    return {
        "schema": {"name": "epilepsy-cdss-report", "version": "1.0"},
        "report": {
            "reference_id": f"report-{bundle['report_id']}",
            "status": "doctor-approved",
            "version": int(validation["id"]),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "ai_draft_preserved": True,
        },
        "case": {
            "internal_patient_id": str(bundle["patient_id"]),
            "patient_name": bundle["name"],
            "age": bundle["age"],
            "biological_sex": bundle["sex"],
        },
        "analysis": {
            "question": "Does this EEG segment contain model evidence consistent with a seizure?",
            "model_name": bundle["model_name"],
            "seizure_class_probability": bundle["seizure_prob"],
            "model_evidence_level": {
                "level": bundle["severity_level"],
                "label": bundle["severity_label"],
                "basis": bundle["severity_method"],
            },
            "clinical_severity": "Not assessed by this model; requires clinician assessment.",
            "urgency": "Not assessed by this model; follow local clinical protocols.",
            "modalities": processing_manifest(files, eeg_processed=True),
            "window_level_analysis": windows,
            "candidate_model_evidence_events": events,
        },
        "doctor_review": {
            "doctor_name": validation["doctor_name"],
            "decision": validation["decision"],
            "reviewed_content": reviewed,
            "notes": validation["notes"],
            "reviewed_at": validation["validated_at"],
        },
        "limitations": [
            "The deployed classifier accepts only a narrowly compatible single-channel Bonn/UCI-style EEG window.",
            "Uploaded ECG, MRI, X-ray and documents are contextual only.",
            "The five-level output is a probability tier, not clinical severity.",
        ],
        "disclaimer": DISCLAIMER,
    }


def as_json_bytes(report: dict) -> bytes:
    return json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8")


def as_pdf_bytes(report: dict) -> bytes:
    """Create a small server-side PDF from the same controlled schema."""
    lines = [
        "DOCTOR-REVIEWED CLINICAL DECISION-SUPPORT REPORT",
        f"Reference: {report['report']['reference_id']}",
        f"Patient ID: {report['case']['internal_patient_id']}",
        f"Doctor: {report['doctor_review']['doctor_name']}",
        f"Decision: {report['doctor_review']['decision']}",
        f"EEG probability: {report['analysis']['seizure_class_probability']:.1%}",
        "Clinical severity: Not assessed by this model.",
        "Urgency: Not assessed by this model.",
        "",
        report["doctor_review"]["reviewed_content"],
        "",
        report["disclaimer"],
    ]
    text = "\\n".join(lines).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    text = text.encode("latin-1", "replace").decode("latin-1")
    stream = f"BT /F1 10 Tf 50 760 Td 12 TL ({text.replace(chr(10), ') Tj T* (')}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(out)
