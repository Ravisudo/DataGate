import { AlertCircle, GitCompare } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState, MetricCard } from "../components/MetricCard";
import { api } from "../services/api";
import type { ComparisonResponse, ScanSummary } from "../types/api";
import { formatBytes, formatDateTime } from "../utils/format";

export function ComparisonsPage() {
  const [searchParams] = useSearchParams();
  const [scans, setScans] = useState<ScanSummary[]>([]);
  const [baseId, setBaseId] = useState(searchParams.get("base") || "");
  const [targetId, setTargetId] = useState("");
  const [result, setResult] = useState<ComparisonResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listScans("completed"), api.listComparisons()])
      .then(([completed, history]) => {
        setScans(completed);
        if (!baseId && completed.length >= 2) {
          setBaseId(completed[1].id);
          setTargetId(completed[0].id);
        } else if (baseId && completed.length >= 2 && !targetId) {
          const other = completed.find((s) => s.id !== baseId);
          if (other) setTargetId(other.id);
        }
        if (history.length > 0 && !result) {
          setResult(history[0]);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  async function handleCompare() {
    setError(null);
    if (!baseId || !targetId) {
      setError("Select both a base scan and a target scan.");
      return;
    }
    if (baseId === targetId) {
      setError("Base scan and target scan must be two distinct scans.");
      return;
    }
    setComparing(true);
    try {
      const comp = await api.createComparison(baseId, targetId);
      setResult(comp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to compare scans.");
    } finally {
      setComparing(false);
    }
  }

  if (loading) {
    return (
      <div className="h-56 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  if (scans.length < 2) {
    return (
      <EmptyState
        icon={<GitCompare className="w-5 h-5" />}
        title="At least two completed scans are needed"
        description="Run two dataset scans (for example before and after fixing labels or adding images) to compare version deltas, new issues, and resolved defects."
        action={
          <Link
            to="/app/scans/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            Run a Scan
          </Link>
        }
      />
    );
  }

  const s = result?.summary;

  return (
    <div className="space-y-6">
      {/* Selector Bar */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
        <div className="grid md:grid-cols-3 gap-4 items-end">
          <div>
            <label className="block text-xs font-medium mb-1">Baseline Scan (Version A)</label>
            <select
              value={baseId}
              onChange={(e) => setBaseId(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">Select baseline scan...</option>
              {scans.map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.name} ({sc.total_images} imgs · {formatDateTime(sc.started_at)})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Target Scan (Version B)</label>
            <select
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
              className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">Select target scan...</option>
              {scans.map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.name} ({sc.total_images} imgs · {formatDateTime(sc.started_at)})
                </option>
              ))}
            </select>
          </div>
          <div>
            <button
              type="button"
              onClick={handleCompare}
              disabled={comparing}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-xs font-medium"
            >
              <GitCompare className="w-4 h-4" />
              <span>{comparing ? "Comparing..." : "Compare Versions"}</span>
            </button>
          </div>
        </div>
        {error && (
          <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-200 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {s && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <MetricCard
              label="Images Delta"
              value={`${s.deltas.images_delta >= 0 ? "+" : ""}${s.deltas.images_delta}`}
              subtext={`${s.base_scan.total_images} → ${s.target_scan.total_images}`}
            />
            <MetricCard
              label="Size Delta"
              value={formatBytes(Math.abs(s.deltas.size_bytes_delta))}
              subtext={s.deltas.size_bytes_delta >= 0 ? "Dataset grew" : "Dataset shrank"}
            />
            <MetricCard
              label="New Issues"
              value={s.new_issues_count}
              accentClass={
                s.new_issues_count > 0 ? "text-rose-600 dark:text-rose-400" : "text-teal-600"
              }
              subtext="Regressions introduced"
            />
            <MetricCard
              label="Resolved Issues"
              value={s.resolved_issues_count}
              accentClass="text-teal-600 dark:text-teal-400"
              subtext="Fixed since baseline"
            />
            <MetricCard
              label="Quality Delta"
              value={
                s.deltas.quality_score_delta !== null && s.deltas.quality_score_delta !== undefined
                  ? `${s.deltas.quality_score_delta >= 0 ? "+" : ""}${s.deltas.quality_score_delta}`
                  : "—"
              }
              subtext={`${s.base_scan.quality_score ?? "—"} → ${s.target_scan.quality_score ?? "—"}`}
            />
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3 text-xs">
              <h3 className="text-sm font-semibold">File &amp; Annotation Changes</h3>
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950">
                  <div className="text-slate-500">Added Images</div>
                  <div className="text-base font-semibold mt-0.5">{s.added_images_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950">
                  <div className="text-slate-500">Removed Images</div>
                  <div className="text-base font-semibold mt-0.5">{s.removed_images_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950">
                  <div className="text-slate-500">Changed Hashes</div>
                  <div className="text-base font-semibold mt-0.5">{s.changed_hashes_count}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950">
                  <div className="text-slate-500">Changed Annotations</div>
                  <div className="text-base font-semibold mt-0.5">{s.changed_annotations_count}</div>
                </div>
              </div>
              <div className="pt-2 text-slate-500">
                Duplicate group delta: Exact {s.duplicate_groups_delta.base_exact} →{" "}
                {s.duplicate_groups_delta.target_exact}, Near {s.duplicate_groups_delta.base_near} →{" "}
                {s.duplicate_groups_delta.target_near}
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold mb-3">Class Distribution Changes</h3>
              {s.class_distribution_changes.length === 0 ? (
                <p className="text-xs text-slate-500">No class annotation records to compare.</p>
              ) : (
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={s.class_distribution_changes}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                      <XAxis dataKey="class_name" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="base_annotations" name="Base" fill="#94a3b8" />
                      <Bar dataKey="target_annotations" name="Target" fill="#4f46e5" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6 text-xs">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold mb-3 text-rose-600 dark:text-rose-400">
                New Issues Introduced ({s.new_issues_count})
              </h3>
              {s.new_issues.length === 0 ? (
                <p className="text-slate-500">No new issues introduced.</p>
              ) : (
                <ul className="space-y-2 max-h-64 overflow-y-auto">
                  {s.new_issues.map((iss, idx) => (
                    <li
                      key={idx}
                      className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800"
                    >
                      <div className="font-semibold">
                        [{String(iss.severity)}] {String(iss.title)}
                      </div>
                      {iss.file_path ? (
                        <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                          {String(iss.file_path)}
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold mb-3 text-teal-600 dark:text-teal-400">
                Resolved Issues ({s.resolved_issues_count})
              </h3>
              {s.resolved_issues.length === 0 ? (
                <p className="text-slate-500">No resolved issues compared to baseline.</p>
              ) : (
                <ul className="space-y-2 max-h-64 overflow-y-auto">
                  {s.resolved_issues.map((iss, idx) => (
                    <li
                      key={idx}
                      className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800"
                    >
                      <div className="font-semibold">
                        [{String(iss.severity)}] {String(iss.title)}
                      </div>
                      {iss.file_path ? (
                        <div className="font-mono text-[11px] text-slate-500 mt-0.5">
                          {String(iss.file_path)}
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
