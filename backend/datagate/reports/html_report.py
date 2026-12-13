"""Self-contained, offline-capable professional HTML audit report renderer."""

from typing import Any, Dict

from jinja2 import Environment, select_autoescape

from datagate.reports.json_report import build_report_payload

_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DataGate Audit Report — {{ payload.scan.name }}</title>
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #475569;
      --accent: #2563eb;
      --critical: #dc2626;
      --high: #ea580c;
      --medium: #d97706;
      --low: #0284c7;
      --info: #64748b;
      --teal: #0d9488;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; padding: 32px 24px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
      background: var(--bg); color: var(--text); line-height: 1.5;
    }
    .container { max-width: 1120px; margin: 0 auto; }
    .header {
      background: #0f172a; color: #f8fafc; padding: 28px 32px;
      border-radius: 12px; margin-bottom: 24px;
      display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 16px;
    }
    .brand { font-size: 13px; letter-spacing: 0.08em; text-transform: uppercase; color: #93c5fd; font-weight: 700; }
    h1 { margin: 6px 0 4px; font-size: 24px; font-weight: 700; }
    .subtitle { color: #cbd5e1; font-size: 14px; margin: 0; }
    .meta-pill {
      background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.16);
      padding: 10px 14px; border-radius: 8px; font-size: 12px; color: #e2e8f0;
    }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 14px; margin-bottom: 24px; }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 16px 18px;
    }
    .card-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600; }
    .card-val { font-size: 26px; font-weight: 700; margin-top: 4px; }
    section { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 22px 24px; margin-bottom: 20px; }
    h2 { margin: 0 0 14px; font-size: 17px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { color: var(--muted); font-weight: 600; background: #f8fafc; }
    code { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; background: #f1f5f9; padding: 2px 5px; border-radius: 4px; }
    .badge {
      display: inline-block; padding: 2px 8px; border-radius: 999px;
      font-size: 11px; font-weight: 700; color: #fff;
    }
    .sev-CRITICAL { background: var(--critical); }
    .sev-HIGH { background: var(--high); }
    .sev-MEDIUM { background: var(--medium); }
    .sev-LOW { background: var(--low); }
    .sev-INFO { background: var(--info); }
    .cert { font-size: 11px; padding: 2px 7px; border-radius: 4px; background: #e2e8f0; color: #334155; font-weight: 600; }
    .muted { color: var(--muted); font-size: 13px; }
    .notice {
      background: #f1f5f9; border-left: 4px solid var(--accent);
      padding: 12px 16px; border-radius: 6px; font-size: 13px; color: #1e293b;
    }
    ul { margin: 8px 0 0; padding-left: 20px; }
    li { margin-bottom: 6px; }
    @media print { body { background: #fff; padding: 0; } section, .card { break-inside: avoid; } }
  </style>
</head>
<body>
<div class="container">
  <div class="header">
    <div>
      <div class="brand">DataGate AI Dataset Audit Report</div>
      <h1>{{ payload.scan.name }}</h1>
      <p class="subtitle">Dataset path: <code>{{ payload.scan.root_path }}</code> · Format: <strong>{{ payload.scan.format | upper }}</strong></p>
    </div>
    <div class="meta-pill">
      <div><strong>Scan ID:</strong> <code>{{ payload.scan.id }}</code></div>
      <div><strong>Status:</strong> {{ payload.scan.status | upper }} · <strong>Duration:</strong> {{ "%.2f"|format(payload.scan.duration_seconds) }}s</div>
      <div><strong>Generated:</strong> {{ payload.generated_at }}</div>
      <div><strong>Engine:</strong> DataGate v{{ payload.generator.engine_version }}</div>
    </div>
  </div>

  <div class="grid">
    <div class="card"><div class="card-label">Quality Index</div><div class="card-val" style="color: var(--teal);">{{ payload.scan.quality_score if payload.scan.quality_score is not none else "N/A" }}</div></div>
    <div class="card"><div class="card-label">Images Inspected</div><div class="card-val">{{ payload.scan.total_images }}</div></div>
    <div class="card"><div class="card-label">Annotations</div><div class="card-val">{{ payload.scan.total_annotations }}</div></div>
    <div class="card"><div class="card-label">Total Findings</div><div class="card-val">{{ payload.scan.total_issues }}</div></div>
    <div class="card"><div class="card-label">Critical / High</div><div class="card-val" style="color: var(--critical);">{{ payload.scan.critical_count }} / {{ payload.scan.high_count }}</div></div>
    <div class="card"><div class="card-label">Skipped Files</div><div class="card-val">{{ payload.scan.skipped_files_count }}</div></div>
  </div>

  <section>
    <h2>1. Scan Configuration &amp; Detector Versions</h2>
    <table>
      <thead><tr><th>Detector</th><th>Version</th><th>Status</th><th>Findings</th><th>Runtime (ms)</th></tr></thead>
      <tbody>
        {% for d in payload.detector_runs %}
        <tr>
          <td><code>{{ d.detector_name }}</code></td>
          <td>v{{ d.detector_version }}</td>
          <td>{{ d.status }}</td>
          <td>{{ d.issues_count }}</td>
          <td>{{ "%.1f"|format(d.duration_ms) }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    <p class="muted" style="margin-top: 12px;">
      Configured thresholds — Workers: <code>{{ payload.scan.config.workers }}</code>,
      pHash max distance: <code>{{ payload.scan.config.phash_max_distance }}</code>,
      Blur Laplacian threshold: <code>{{ payload.scan.config.blur_laplacian_threshold }}</code>,
      Min resolution: <code>{{ payload.scan.config.min_width }}x{{ payload.scan.config.min_height }}</code>,
      Max aspect ratio: <code>{{ payload.scan.config.max_aspect_ratio }}</code>,
      Max file size: <code>{{ payload.scan.config.max_file_size_mb }} MB</code>.
    </p>
  </section>

  {% if payload.class_distribution %}
  <section>
    <h2>2. Class Distribution Summary</h2>
    <table>
      <thead><tr><th>Split</th><th>Class ID</th><th>Class Name</th><th>Images</th><th>Annotations</th></tr></thead>
      <tbody>
        {% for row in payload.class_distribution %}
        <tr>
          <td>{{ row.split }}</td>
          <td>{{ row.class_id }}</td>
          <td>{{ row.class_name }}</td>
          <td>{{ row.image_count }}</td>
          <td>{{ row.annotation_count }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </section>
  {% endif %}

  {% if payload.duplicate_groups %}
  <section>
    <h2>3. Duplicate &amp; Near-Duplicate Groups ({{ payload.duplicate_groups | length }})</h2>
    <table>
      <thead><tr><th>Type</th><th>Cross-Split</th><th>Count</th><th>Max Distance / Min Similarity</th><th>Member Files</th></tr></thead>
      <tbody>
        {% for g in payload.duplicate_groups %}
        <tr>
          <td><strong>{{ g.group_type | upper }}</strong></td>
          <td>{{ "YES" if g.is_cross_split else "No" }} ({{ g.splits_involved | join(", ") }})</td>
          <td>{{ g.member_count }}</td>
          <td>{{ g.max_hamming_distance }} bits / {{ "%.1f"|format(g.min_similarity * 100) }}%</td>
          <td>{% for m in g.members %}<div><code>{{ m.relative_path }}</code> ({{ m.split }})</div>{% endfor %}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </section>
  {% endif %}

  <section>
    <h2>4. Detailed Audit Findings ({{ payload.findings | length }})</h2>
    {% if not payload.findings %}
      <p class="muted">No detectable issues matched the active rules and thresholds in this scan.</p>
    {% else %}
    <table>
      <thead>
        <tr>
          <th>ID</th>
          <th>Severity</th>
          <th>Detector</th>
          <th>Target / Split</th>
          <th>Finding &amp; Recommended Action</th>
        </tr>
      </thead>
      <tbody>
        {% for f in payload.findings %}
        <tr>
          <td><code>{{ f.issue_id }}</code></td>
          <td>
            <span class="badge sev-{{ f.severity }}">{{ f.severity }}</span>
            <div style="margin-top:4px;"><span class="cert">{{ f.certainty }}</span></div>
          </td>
          <td><code>{{ f.detector_name }}</code></td>
          <td>
            {% if f.file_path %}<div><code>{{ f.file_path }}</code></div>{% endif %}
            {% if f.split %}<div class="muted">Split: {{ f.split }}</div>{% endif %}
            {% if f.class_name %}<div class="muted">Class: {{ f.class_name }}</div>{% endif %}
          </td>
          <td>
            <strong>{{ f.title }}</strong>
            <div>{{ f.description }}</div>
            {% if f.why_flagged %}<div class="muted"><em>Why flagged:</em> {{ f.why_flagged }}</div>{% endif %}
            {% if f.recommended_next_step %}<div class="muted"><em>Next step:</em> {{ f.recommended_next_step }}</div>{% endif %}
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% endif %}
  </section>

  <section>
    <h2>5. Methodology, Severity Scale &amp; Limitations</h2>
    <ul>
      {% for sev, desc in payload.severity_methodology.items() %}
      <li><strong>{{ sev }}:</strong> {{ desc }}</li>
      {% endfor %}
    </ul>
    <div class="notice" style="margin-top: 14px;">
      <strong>Scope &amp; Limitations:</strong>
      <ul>
        {% for lim in payload.limitations %}
        <li>{{ lim }}</li>
        {% endfor %}
      </ul>
    </div>
  </section>
</div>
</body>
</html>
"""

_JINJA_ENV = Environment(autoescape=select_autoescape(["html", "xml"]))


def render_html_report(scan_bundle: Dict[str, Any]) -> str:
    payload = build_report_payload(scan_bundle)
    template = _JINJA_ENV.from_string(_HTML_TEMPLATE)
    return template.render(payload=payload)
