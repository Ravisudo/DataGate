import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";

export function QualityGauge({ score }: { score: number | null | undefined }) {
  const numeric = score ?? 0;
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  const progress = Math.max(0, Math.min(100, numeric));
  const dashOffset = circumference - (progress / 100) * circumference;

  const strokeColor =
    score === null || score === undefined
      ? "#94a3b8"
      : numeric >= 85
      ? "#0d9488"
      : numeric >= 60
      ? "#d97706"
      : "#dc2626";

  const label =
    score === null || score === undefined
      ? "N/A"
      : numeric >= 85
      ? "Healthy"
      : numeric >= 60
      ? "Review"
      : "At Risk";

  return (
    <div className="flex items-center gap-3">
      <div className="relative w-20 h-20 shrink-0">
        <svg viewBox="0 0 84 84" className="w-full h-full -rotate-90">
          <circle
            cx="42"
            cy="42"
            r={radius}
            fill="none"
            stroke="currentColor"
            className="text-slate-200 dark:text-slate-800"
            strokeWidth="7"
          />
          <circle
            cx="42"
            cy="42"
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-lg font-bold tabular-nums leading-none">
            {score !== null && score !== undefined ? Math.round(score) : "—"}
          </span>
          <span className="text-[10px] text-slate-500 mt-0.5">/ 100</span>
        </div>
      </div>
      <div>
        <div className="text-[11px] uppercase tracking-wider font-semibold text-slate-500">
          Quality Index
        </div>
        <div className="text-sm font-semibold mt-0.5" style={{ color: strokeColor }}>
          {label}
        </div>
        <div className="text-[11px] text-slate-500">Weighted heuristic score</div>
      </div>
    </div>
  );
}

export type HealthPillarStatus = "pass" | "warn" | "fail" | "na";

export function HealthPillarPill({
  label,
  status,
  count,
  onClick,
}: {
  label: string;
  status: HealthPillarStatus;
  count: number;
  onClick?: () => void;
}) {
  const styles: Record<HealthPillarStatus, string> = {
    pass: "bg-teal-50/80 border-teal-200 text-teal-800 dark:bg-teal-950/40 dark:border-teal-800 dark:text-teal-300",
    warn: "bg-amber-50/80 border-amber-200 text-amber-800 dark:bg-amber-950/40 dark:border-amber-800 dark:text-amber-300",
    fail: "bg-rose-50/80 border-rose-200 text-rose-800 dark:bg-rose-950/40 dark:border-rose-800 dark:text-rose-300",
    na: "bg-slate-100 border-slate-200 text-slate-500 dark:bg-slate-800/60 dark:border-slate-700 dark:text-slate-400",
  };

  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-2 rounded-xl border text-left transition-all hover:shadow-sm ${styles[status]}`}
    >
      <div className="flex items-center justify-between gap-2 text-xs font-semibold">
        <span>{label}</span>
        {status === "pass" && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
        {status === "warn" && <AlertTriangle className="w-3.5 h-3.5 shrink-0" />}
        {status === "fail" && <XCircle className="w-3.5 h-3.5 shrink-0" />}
      </div>
      <div className="mt-0.5 text-[11px] opacity-80">
        {status === "na" ? "Not applicable" : count === 0 ? "All checks clean" : `${count} finding(s)`}
      </div>
    </button>
  );
}
