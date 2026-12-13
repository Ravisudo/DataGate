import { AlertCircle, Download, ExternalLink, FileSpreadsheet, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState } from "../components/MetricCard";
import { api } from "../services/api";
import type { ReportItem, ScanSummary } from "../types/api";
import { formatBytes, formatDateTime } from "../utils/format";

export function ReportsPage() {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [scans, setScans] = useState<ScanSummary[]>([]);
  const [selectedScanId, setSelectedScanId] = useState("");
  const [selectedFmt, setSelectedFmt] = useState<"html" | "json" | "csv">("html");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listReports(), api.listScans("completed")])
      .then(([reps, completed]) => {
        setReports(reps);
        setScans(completed);
        if (completed.length > 0) setSelectedScanId(completed[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load reports."))
      .finally(() => setLoading(false));
  }, []);

  async function handleCreateReport() {
    if (!selectedScanId) return;
    setError(null);
    setCreating(true);
    try {
      const rep = await api.createReport(selectedScanId, selectedFmt);
      setReports((prev) => [rep, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    } finally {
      setCreating(false);
    }
  }

  if (loading) {
    return (
      <div className="h-56 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[220px]">
            <label className="block text-xs font-medium mb-1">Completed Scan</label>
            <select
              value={selectedScanId}
              onChange={(e) => setSelectedScanId(e.target.value)}
              disabled={scans.length === 0}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              {scans.length === 0 ? (
                <option value="">No completed scans available</option>
              ) : (
                scans.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.total_images} imgs · {s.total_issues} issues)
                  </option>
                ))
              )}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Export Format</label>
            <select
              value={selectedFmt}
              onChange={(e) => setSelectedFmt(e.target.value as "html" | "json" | "csv")}
              className="px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="html">HTML Report</option>
              <option value="json">JSON Report</option>
              <option value="csv">CSV Findings</option>
            </select>
          </div>
          <button
            type="button"
            onClick={handleCreateReport}
            disabled={!selectedScanId || creating}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-xs font-medium"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{creating ? "Generating..." : "Generate Report"}</span>
          </button>
        </div>
        {error && (
          <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-200 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {reports.length === 0 ? (
        <EmptyState
          icon={<FileSpreadsheet className="w-5 h-5" />}
          title="No reports exported yet"
          description="Generate a reproducible HTML, JSON, or CSV audit report from any completed scan."
          action={
            scans.length === 0 ? (
              <Link
                to="/app/scans/new"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
              >
                Start a Scan
              </Link>
            ) : undefined
          }
        />
      ) : (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
              <tr>
                <th className="py-2.5 px-4">Scan</th>
                <th className="py-2.5 px-4">Format</th>
                <th className="py-2.5 px-4">Output File Path</th>
                <th className="py-2.5 px-4 text-right">Size</th>
                <th className="py-2.5 px-4">Generated</th>
                <th className="py-2.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {reports.map((rep) => (
                <tr key={rep.id}>
                  <td className="py-3 px-4 font-medium">
                    <Link
                      to={`/app/scans/${rep.scan_id}`}
                      className="text-indigo-600 dark:text-indigo-400 hover:underline"
                    >
                      {rep.scan_name || rep.scan_id.slice(0, 8)}
                    </Link>
                  </td>
                  <td className="py-3 px-4 uppercase font-semibold">{rep.format}</td>
                  <td className="py-3 px-4 font-mono text-[11px] text-slate-500">
                    {rep.file_path}
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums">
                    {formatBytes(rep.file_size_bytes)}
                  </td>
                  <td className="py-3 px-4 text-slate-500">{formatDateTime(rep.created_at)}</td>
                  <td className="py-3 px-4 text-right">
                    <div className="inline-flex items-center gap-3">
                      {rep.format === "html" && (
                        <a
                          href={api.getReportUrl(rep.id, false)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          <span>View</span>
                        </a>
                      )}
                      <a
                        href={api.getReportUrl(rep.id, true)}
                        className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download</span>
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
