"""Structured JSON audit report renderer."""

import json
from datetime import datetime, timezone
from typing import Any, Dict

from datagate import ENGINE_NAME, __version__
from datagate.core.enums import SEVERITY_EXPLANATIONS


def build_report_payload(scan_bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Assemble reproducible structured report data from persisted scan records."""
    return {
        "report_schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "generator": {
            "product": "DataGate",
            "engine": ENGINE_NAME,
            "engine_version": __version__,
        },
        "scan": scan_bundle["scan"],
        "detector_runs": scan_bundle["detector_runs"],
        "severity_methodology": SEVERITY_EXPLANATIONS,
        "quality_metrics": scan_bundle["quality_metrics"],
        "class_distribution": scan_bundle["class_distribution"],
        "duplicate_groups": scan_bundle["duplicate_groups"],
        "skipped_files": scan_bundle["skipped_files"],
        "findings": scan_bundle["findings"],
        "limitations": [
            "DataGate checks detectable file, image-metric, duplicate, structural, and geometric anomalies; it does not guarantee model convergence or semantic ground-truth accuracy.",
            "Blur (Laplacian variance), brightness/contrast heuristics, perceptual near-duplicates (pHash), and cross-split near-duplicate warnings require human visual review.",
            "Class count imbalance measures dataset annotation counts only and does not by itself establish demographic or domain bias.",
        ],
    }


def render_json_report(scan_bundle: Dict[str, Any]) -> str:
    payload = build_report_payload(scan_bundle)
    return json.dumps(payload, indent=2, default=str)
