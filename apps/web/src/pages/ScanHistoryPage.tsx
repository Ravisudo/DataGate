import { ArrowRight, History, Plus } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { StatusBadge } from "../components/Badge";
import { EmptyState } from "../components/MetricCard";
import { api } from "../services/api";
import type { ScanSummary } from "../types/api";
import { formatDateTime, formatDuration } from "../utils/format";

export function ScanHistoryPage() {
  const [searchParams] = useSearchParams();
  const [scans, setScans] = useState<ScanSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState(searchParams.get("q") || "");

  useEffect(() => {
    api
      .listScans()
      .then(setScans)
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return scans.filter((s) => {
      if (statusFilter && s.status !== statusFilter) return false;
      if (q) {
        const hay = `${s.name} ${s.root_path} ${s.id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [scans, statusFilter, search]);

  if (loading) {
    return (
      <div className="h-56 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  if (scans.length === 0) {
    return (
      <EmptyState
        icon={<History className="w-5 h-5" />}
        title="No scan history yet"
        description="Run your first dataset audit to view detailed metrics, findings, and reports here."
        action={
          <Link
            to="/app/scans/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            <Plus className="w-4 h-4" />
            <span>New Scan</span>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-3.5 flex flex-wrap items-center gap-3">
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search scan name, path, or ID..."
          className="flex-1 min-w-[200px] px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
        />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by scan status"
          className="px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="running">Running</option>
          <option value="cancelled">Cancelled</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
            <tr>
              <th className="py-2.5 px-4">Scan</th>
              <th className="py-2.5 px-4">Format</th>
              <th className="py-2.5 px-4">Status</th>
              <th className="py-2.5 px-4 text-right">Images</th>
              <th className="py-2.5 px-4 text-right">Issues</th>
              <th className="py-2.5 px-4 text-right">Quality</th>
              <th className="py-2.5 px-4 text-right">Duration</th>
              <th className="py-2.5 px-4">Started</th>
              <th className="py-2.5 px-4"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {filtered.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td className="py-3 px-4">
                  <div className="font-semibold">{s.name}</div>
                  <div className="text-[11px] font-mono text-slate-500 truncate max-w-xs">
                    {s.root_path}
                  </div>
                </td>
                <td className="py-3 px-4 uppercase">{s.format}</td>
                <td className="py-3 px-4">
                  <StatusBadge status={s.status} />
                </td>
                <td className="py-3 px-4 text-right tabular-nums">{s.total_images}</td>
                <td className="py-3 px-4 text-right tabular-nums">{s.total_issues}</td>
                <td className="py-3 px-4 text-right tabular-nums font-semibold">
                  {s.quality_score ?? "—"}
                </td>
                <td className="py-3 px-4 text-right tabular-nums">
                  {formatDuration(s.duration_seconds)}
                </td>
                <td className="py-3 px-4 text-slate-500">{formatDateTime(s.started_at)}</td>
                <td className="py-3 px-4 text-right">
                  <Link
                    to={s.status === "running" ? `/app/scans/${s.id}/run` : `/app/scans/${s.id}`}
                    className="inline-flex items-center gap-1 text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                  >
                    <span>{s.status === "running" ? "Live Run" : "Audit"}</span>
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
