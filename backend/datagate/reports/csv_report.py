"""CSV findings report renderer with spreadsheet formula-injection sanitization."""

import csv
import io
import json
from typing import Any, Dict

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def render_csv_report(scan_bundle: Dict[str, Any]) -> str:
    """Render findings to RFC-4180 CSV with formula-injection protection."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "issue_id",
            "severity",
            "certainty",
            "category",
            "detector_name",
            "detector_version",
            "file_path",
            "split",
            "class_name",
            "title",
            "description",
            "why_flagged",
            "possible_consequences",
            "recommended_next_step",
            "evidence_json",
        ]
    )

    for f in scan_bundle.get("findings", []):
        writer.writerow(
            [
                _csv_safe(f.get("issue_id")),
                _csv_safe(f.get("severity")),
                _csv_safe(f.get("certainty")),
                _csv_safe(f.get("category")),
                _csv_safe(f.get("detector_name")),
                _csv_safe(f.get("detector_version")),
                _csv_safe(f.get("file_path") or ""),
                _csv_safe(f.get("split") or ""),
                _csv_safe(f.get("class_name") or ""),
                _csv_safe(f.get("title")),
                _csv_safe(f.get("description")),
                _csv_safe(f.get("why_flagged")),
                _csv_safe(f.get("possible_consequences")),
                _csv_safe(f.get("recommended_next_step")),
                _csv_safe(json.dumps(f.get("evidence") or {}, default=str)),
            ]
        )
    return buf.getvalue()
