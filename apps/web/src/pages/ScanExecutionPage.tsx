import { AlertCircle, ArrowRight, CheckCircle2, Loader2, OctagonX, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { StatusBadge } from "../components/Badge";
import { api } from "../services/api";
import type { ScanDetail, ScanProgress } from "../types/api";
import { formatDuration } from "../utils/format";

export function ScanExecutionPage() {
  const { scanId = "" } = useParams();
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [progress, setProgress] = useState<ScanProgress | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    if (!scanId) return;
    let active = true;
    let timer: number | undefined;

    async function poll() {
      try {
        const [detail, prog] = await Promise.all([
          api.getScan(scanId),
          api.getScanProgress(scanId),
        ]);
        if (!active) return;
        setScan(detail);
        setProgress(prog);
        setError(null);

        if (prog.status === "running" || prog.status === "pending") {
          timer = window.setTimeout(poll, 450);
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to fetch live scan progress.");
      }
    }

    poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [scanId]);

  async function handleCancel() {
    if (!scanId) return;
    setCancelling(true);
    try {
      const updated = await api.cancelScan(scanId);
      setProgress(updated);
      const detail = await api.getScan(scanId);
      setScan(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to cancel scan.");
    } finally {
      setCancelling(false);
    }
  }

  if (error) {
    return (
      <div className="max-w-2xl mx-auto p-5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 flex items-start gap-3 text-sm text-rose-700 dark:text-rose-200">
        <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
        <div>{error}</div>
      </div>
    );
  }

  if (!scan || !progress) {
    return (
      <div className="max-w-3xl mx-auto h-56 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  const isRunning = progress.status === "running" || progress.status === "pending";
  const pct = Math.max(0, Math.min(100, progress.progress_pct));

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5">
              <h2 className="text-lg font-semibold truncate">{scan.name}</h2>
              <StatusBadge status={progress.status} />
            </div>
            <p className="mt-1 text-xs font-mono text-slate-500 truncate">{scan.root_path}</p>
          </div>

          {isRunning ? (
            <button
              type="button"
              onClick={handleCancel}
              disabled={cancelling}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 disabled:opacity-60 text-white text-xs font-medium"
            >
              <OctagonX className="w-3.5 h-3.5" />
              <span>{cancelling ? "Cancelling..." : "Cancel Scan"}</span>
            </button>
          ) : (
            <Link
              to={`/app/scans/${scan.id}`}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
            >
              <span>View Full Audit Results</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          )}
        </div>

        {/* Real Progress Bar */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-slate-700 dark:text-slate-300 flex items-center gap-2">
              {isRunning && <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-600" />}
              {progress.status === "completed" && (
                <CheckCircle2 className="w-3.5 h-3.5 text-teal-600" />
              )}
              {(progress.status === "cancelled" || progress.status === "failed") && (
                <XCircle className="w-3.5 h-3.5 text-rose-600" />
              )}
              <span className="capitalize">
                {progress.current_stage.replace(/_/g, " ")}
                {progress.current_detector ? ` · ${progress.current_detector}` : ""}
              </span>
            </span>
            <span className="tabular-nums font-semibold">{pct.toFixed(1)}%</span>
          </div>

          <div className="w-full h-3 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                progress.status === "failed"
                  ? "bg-rose-500"
                  : progress.status === "cancelled"
                  ? "bg-amber-500"
                  : progress.status === "completed"
                  ? "bg-teal-500"
                  : "bg-indigo-600"
              }`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs">
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
            <div className="text-slate-500">Images Processed</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">
              {progress.files_processed} / {progress.total_files}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
            <div className="text-slate-500">Elapsed Time</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">
              {formatDuration(progress.elapsed_seconds)}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
            <div className="text-slate-500">Issues Discovered</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">
              {progress.issues_found}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
            <div className="text-slate-500">Skipped Files</div>
            <div className="text-base font-semibold tabular-nums mt-0.5">
              {progress.skipped_count}
            </div>
          </div>
        </div>

        {scan.error_message && (
          <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200">
            {scan.error_message}
          </div>
        )}
      </div>
    </div>
  );
}
