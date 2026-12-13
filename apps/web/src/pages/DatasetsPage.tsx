import { AlertTriangle, CheckCircle2, Database, FolderPlus, RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { StatusBadge } from "../components/Badge";
import { EmptyState } from "../components/MetricCard";
import { api } from "../services/api";
import type { DatasetItem } from "../types/api";
import { formatDateTime } from "../utils/format";

export function DatasetsPage() {
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listDatasets()
      .then(setDatasets)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load datasets."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="h-48 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  if (error) {
    return (
      <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-sm text-rose-700 dark:text-rose-200">
        {error}
      </div>
    );
  }

  if (datasets.length === 0) {
    return (
      <EmptyState
        icon={<Database className="w-5 h-5" />}
        title="No local datasets registered yet"
        description="Datasets appear here automatically when you scan a local directory. Your source images remain untouched on disk."
        action={
          <Link
            to="/app/scans/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium"
          >
            <FolderPlus className="w-4 h-4" />
            <span>Connect Local Dataset</span>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-500">
          Showing {datasets.length} local dataset directory(s). Missing/moved folders are flagged
          without deleting historical scan records.
        </p>
        <Link
          to="/app/scans/new"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
        >
          <FolderPlus className="w-3.5 h-3.5" />
          <span>Scan Another Directory</span>
        </Link>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {datasets.map((ds) => (
          <div
            key={ds.id}
            className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm flex flex-col justify-between gap-4"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="text-base font-semibold truncate">{ds.name}</h3>
                  <div className="text-xs font-mono text-slate-500 truncate mt-0.5">
                    {ds.root_path}
                  </div>
                </div>
                <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-semibold uppercase">
                  {ds.format}
                </span>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
                {ds.exists_on_disk ? (
                  <span className="inline-flex items-center gap-1 text-teal-600 dark:text-teal-400 font-medium">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Directory accessible
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-400 font-medium">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    Directory moved or missing on disk
                  </span>
                )}
                {ds.latest_status && <StatusBadge status={ds.latest_status} />}
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 pt-3 border-t border-slate-100 dark:border-slate-800 text-xs">
                <div>
                  <div className="text-slate-500">Total Scans</div>
                  <div className="font-semibold mt-0.5">{ds.total_scans}</div>
                </div>
                <div>
                  <div className="text-slate-500">Latest Images</div>
                  <div className="font-semibold mt-0.5">{ds.latest_total_images ?? "—"}</div>
                </div>
                <div>
                  <div className="text-slate-500">Quality Index</div>
                  <div className="font-semibold mt-0.5">{ds.latest_quality_score ?? "—"}</div>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 pt-2">
              <span className="text-[11px] text-slate-500">
                Last scan: {formatDateTime(ds.last_scan_at)}
              </span>
              <div className="flex items-center gap-2">
                {ds.latest_scan_id && (
                  <Link
                    to={`/app/scans/${ds.latest_scan_id}`}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium"
                  >
                    Latest Report
                  </Link>
                )}
                {ds.exists_on_disk && (
                  <Link
                    to={`/app/scans/new?path=${encodeURIComponent(ds.root_path)}&format=${ds.format}`}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
                  >
                    <RefreshCw className="w-3 h-3" />
                    <span>Rescan</span>
                  </Link>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
