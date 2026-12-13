import { BookOpen, ShieldCheck, Terminal } from "lucide-react";

export function DocsPage() {
  return (
    <div className="max-w-4xl space-y-6">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400 text-xs font-semibold uppercase">
          <BookOpen className="w-4 h-4" />
          <span>DataGate Quick Reference</span>
        </div>
        <h2 className="text-lg font-bold">Interpreting Audit Findings &amp; Certainty</h2>
        <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
          DataGate classifies every finding by <strong>Severity</strong> (CRITICAL, HIGH, MEDIUM,
          LOW, INFO) and <strong>Certainty</strong> (Deterministic vs. Heuristic / Review
          Recommended). Deterministic issues represent verified mathematical or syntactic conditions
          such as zero-byte files, identical SHA-256 hashes, or out-of-range bounding boxes.
          Heuristic findings—such as Laplacian blur variance, near-duplicate pHash groups, and class
          count ratios—require human judgment before modifying your dataset.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-3">
        <div className="flex items-center gap-2 text-slate-700 dark:text-slate-300 text-xs font-semibold uppercase">
          <Terminal className="w-4 h-4" />
          <span>CLI Reference</span>
        </div>
        <pre className="p-4 rounded-lg bg-slate-950 text-slate-200 font-mono text-xs overflow-x-auto leading-relaxed">
{`datagate --help
datagate version
datagate doctor
datagate scan "D:\\datasets\\my_yolo" --format yolo --output "D:\\DataGate\\reports" --report-format all
datagate scan "D:\\datasets\\my_coco" --format coco --fail-on-critical
datagate report <scan-id> --format html
datagate compare <base-scan-id> <target-scan-id>
datagate serve --host 127.0.0.1 --port 8420`}
        </pre>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-2.5 text-xs text-slate-600 dark:text-slate-400">
        <div className="flex items-center gap-2 text-teal-600 dark:text-teal-400 font-semibold uppercase">
          <ShieldCheck className="w-4 h-4" />
          <span>Local-First Security &amp; Privacy Guarantees</span>
        </div>
        <p>• All scans execute read-only on local directories selected by you.</p>
        <p>• Backend binds to <code>127.0.0.1</code> only and validates Host and Origin headers.</p>
        <p>• Image preview endpoints resolve canonical paths strictly inside scanned dataset roots.</p>
        <p>• No telemetry, external cloud uploads, or dataset script execution occur.</p>
      </div>
    </div>
  );
}
