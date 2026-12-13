import { HelpCircle } from "lucide-react";
import type { ReactNode } from "react";

export function MetricCard({
  label,
  value,
  subtext,
  accentClass = "text-slate-900 dark:text-slate-100",
  tooltip,
}: {
  label: string;
  value: string | number;
  subtext?: string;
  accentClass?: string;
  tooltip?: string;
}) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {label}
        </span>
        {tooltip && (
          <span title={tooltip} className="text-slate-400 hover:text-slate-600 cursor-help">
            <HelpCircle className="w-3.5 h-3.5" />
          </span>
        )}
      </div>
      <div className={`mt-2 text-2xl font-semibold tabular-nums ${accentClass}`}>{value}</div>
      {subtext && (
        <div className="mt-1 text-xs text-slate-500 dark:text-slate-400 truncate">{subtext}</div>
      )}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="bg-white dark:bg-slate-900 border border-dashed border-slate-300 dark:border-slate-700 rounded-xl p-10 text-center flex flex-col items-center">
      <div className="w-11 h-11 rounded-full bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mb-3">
        {icon}
      </div>
      <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
      <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400 max-w-md">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
