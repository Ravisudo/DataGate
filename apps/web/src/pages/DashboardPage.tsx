import {
  AlertCircle,
  ArrowRight,
  Database,
  Download,
  FileSpreadsheet,
  FolderSearch,
  Plus,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatusBadge } from "../components/Badge";
import { EmptyState, MetricCard } from "../components/MetricCard";
import { api } from "../services/api";
import type { DashboardSummary } from "../types/api";
import { formatBytes, formatDateTime, formatDuration } from "../utils/format";

export function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .getDashboard()
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="h-24 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse"
            />
          ))}
        </div>
        <div className="h-64 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/40 p-5 flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
        <div>
          <h2 className="text-sm font-semibold text-rose-800 dark:text-rose-200">
            Unable to load workspace summary
          </h2>
          <p className="mt-1 text-xs text-rose-700 dark:text-rose-300">
            {error || "Ensure the local DataGate backend service is running on 127.0.0.1:8420."}
          </p>
        </div>
      </div>
    );
  }

  if (data.total_scans === 0) {
    return (
      <div className="space-y-6">
        <EmptyState
          icon={<FolderSearch className="w-5 h-5" />}
          title="No dataset scans recorded yet"
          description="Connect a local YOLO, COCO JSON, or unlabelled image directory to audit image integrity, duplicates, annotations, class distributions, and split leakage."
          action={
            <Link
              to="/app/scans/new"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium shadow-sm"
            >
              <Plus className="w-4 h-4" />
              <span>Run Your First Dataset Scan</span>
            </Link>
          }
        />

        <div className="grid md:grid-cols-3 gap-4">
          {[
            [
              "1. Strictly Read-Only",
              "DataGate inspects files in place and never edits, moves, or deletes your dataset.",
            ],
            [
              "2. Evidence First",
              "Every issue records file paths, metrics, certainty classification, and next steps.",
            ],
            [
              "3. Sample Datasets Included",
              "Try the built-in sample_data/yolo_demo or coco_demo datasets inside the New Scan wizard.",
            ],
          ].map(([title, body]) => (
            <div
              key={title}
              className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4"
            >
              <div className="text-sm font-semibold">{title}</div>
              <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">{body}</div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  const trendData = data.quality_trend.map((t, idx) => ({
    label: `#${idx + 1} ${t.name.slice(0, 14)}`,
    score: t.quality_score ?? 0,
    issues: t.total_issues,
  }));

  return (
    <div className="space-y-6">
      {/* KPI row */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Datasets Audited"
          value={data.total_datasets}
          subtext={`${data.total_scans} total scan runs`}
          tooltip="Distinct local dataset directories scanned in this workspace."
        />
        <MetricCard
          label="Completed Scans"
          value={data.completed_scans}
          subtext={
            data.active_scans > 0 ? `${data.active_scans} scan(s) currently running` : "All scans idle"
          }
          accentClass="text-teal-600 dark:text-teal-400"
        />
        <MetricCard
          label="Issues (Latest Scans)"
          value={data.total_issues_across_latest}
          subtext="Summed across latest completed scan per dataset"
          accentClass="text-amber-600 dark:text-amber-400"
        />
        <MetricCard
          label="Critical Issues"
          value={data.critical_issues_across_latest}
          subtext="Corrupted images, missing refs, zero-area boxes, exact leakage"
          accentClass={
            data.critical_issues_across_latest > 0
              ? "text-rose-600 dark:text-rose-400"
              : "text-teal-600 dark:text-teal-400"
          }
        />
      </div>

      {/* Quality trend + Quick action */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-sm font-semibold">Quality Index Trend</h2>
              <p className="text-xs text-slate-500">
                Heuristic quality index across completed scans (0–100 scale)
              </p>
            </div>
            <Link
              to="/app/comparisons"
              className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
            >
              Compare Versions →
            </Link>
          </div>
          {trendData.length < 2 ? (
            <div className="h-52 flex items-center justify-center text-xs text-slate-500 text-center px-6 border border-dashed border-slate-200 dark:border-slate-800 rounded-lg">
              At least 2 completed scans are required to display a quality trend line. Run a second scan
              after fixing issues or switching datasets.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#cbd5e1" opacity={0.35} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Line
                    type="monotone"
                    dataKey="score"
                    name="Quality Index"
                    stroke="#4f46e5"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Recent Reports</h2>
              <Link
                to="/app/reports"
                className="text-xs text-indigo-600 dark:text-indigo-400 hover:underline"
              >
                View all
              </Link>
            </div>
            {data.recent_reports.length === 0 ? (
              <p className="mt-4 text-xs text-slate-500">
                No audit reports generated yet. Open any completed scan and export HTML, JSON, or CSV.
              </p>
            ) : (
              <ul className="mt-3 space-y-2.5">
                {data.recent_reports.slice(0, 5).map((rep) => (
                  <li
                    key={rep.id}
                    className="flex items-center justify-between gap-2 text-xs p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800"
                  >
                    <div className="min-w-0">
                      <div className="font-medium truncate flex items-center gap-1.5">
                        <FileSpreadsheet className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
                        <span className="truncate">{rep.scan_name || rep.scan_id.slice(0, 8)}</span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">
                        {rep.format.toUpperCase()} · {formatBytes(rep.file_size_bytes)}
                      </div>
                    </div>
                    <a
                      href={api.getReportUrl(rep.id, true)}
                      className="p-1.5 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
                      title="Download report"
                    >
                      <Download className="w-3.5 h-3.5" />
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <Link
            to="/app/scans/new"
            className="mt-5 inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Start Quick Scan</span>
          </Link>
        </div>
      </div>

      {/* Recent Scans Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-slate-400" />
            <h2 className="text-sm font-semibold">Recent Dataset Scans</h2>
          </div>
          <Link
            to="/app/scans"
            className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
          >
            All Scans →
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-950/60 text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="py-2.5 px-4 font-medium">Scan Name</th>
                <th className="py-2.5 px-4 font-medium">Format</th>
                <th className="py-2.5 px-4 font-medium">Status</th>
                <th className="py-2.5 px-4 font-medium text-right">Images</th>
                <th className="py-2.5 px-4 font-medium text-right">Issues</th>
                <th className="py-2.5 px-4 font-medium text-right">Quality</th>
                <th className="py-2.5 px-4 font-medium text-right">Duration</th>
                <th className="py-2.5 px-4 font-medium">Started</th>
                <th className="py-2.5 px-4 font-medium"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {data.recent_scans.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-3 px-4">
                    <div className="font-medium text-slate-900 dark:text-slate-100">{s.name}</div>
                    <div className="text-[11px] font-mono text-slate-500 truncate max-w-xs">
                      {s.root_path}
                    </div>
                  </td>
                  <td className="py-3 px-4 uppercase font-medium text-slate-600 dark:text-slate-300">
                    {s.format}
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge status={s.status} />
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums">{s.total_images}</td>
                  <td className="py-3 px-4 text-right tabular-nums">
                    <div className="inline-flex items-center gap-1.5">
                      <span className="font-semibold">{s.total_issues}</span>
                      {s.critical_count > 0 && (
                        <span className="px-1.5 py-0.5 rounded bg-rose-50 dark:bg-rose-950 text-rose-700 dark:text-rose-300 text-[10px] font-semibold">
                          {s.critical_count} crit
                        </span>
                      )}
                      {s.high_count > 0 && (
                        <span className="px-1.5 py-0.5 rounded bg-orange-50 dark:bg-orange-950 text-orange-700 dark:text-orange-300 text-[10px] font-semibold">
                          {s.high_count} high
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums font-semibold">
                    {s.quality_score !== null && s.quality_score !== undefined ? (
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          s.quality_score >= 85
                            ? "bg-teal-50 text-teal-700 dark:bg-teal-950 dark:text-teal-300"
                            : s.quality_score >= 60
                            ? "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
                            : "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300"
                        }`}
                      >
                        {s.quality_score}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="py-3 px-4 text-right tabular-nums">
                    {formatDuration(s.duration_seconds)}
                  </td>
                  <td className="py-3 px-4 text-slate-500">{formatDateTime(s.started_at)}</td>
                  <td className="py-3 px-4 text-right">
                    <Link
                      to={s.status === "running" ? `/app/scans/${s.id}/run` : `/app/scans/${s.id}`}
                      className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 font-medium hover:underline"
                    >
                      <span>{s.status === "running" ? "Monitor" : "Inspect"}</span>
                      <ArrowRight className="w-3 h-3" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
