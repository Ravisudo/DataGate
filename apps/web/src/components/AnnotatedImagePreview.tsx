import { ImageOff } from "lucide-react";
import { useState } from "react";
import { api } from "../services/api";
import type { ScannedImageBox } from "../types/api";

const BOX_PALETTE = [
  "#10b981", // emerald
  "#6366f1", // indigo
  "#06b6d4", // cyan
  "#f59e0b", // amber
  "#8b5cf6", // violet
  "#ec4899", // pink
];

function colorForBox(box: ScannedImageBox): string {
  if (!box.valid) return "#f43f5e";
  const idx = Math.abs(box.class_id ?? 0) % BOX_PALETTE.length;
  return BOX_PALETTE[idx];
}

export function AnnotatedImagePreview({
  scanId,
  relativePath,
  boxes = [],
  showBoxes = true,
  showLabels = true,
  unavailableReason,
  className = "w-full h-44",
}: {
  scanId: string;
  relativePath: string;
  boxes?: ScannedImageBox[];
  showBoxes?: boolean;
  showLabels?: boolean;
  unavailableReason?: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);

  if (failed || unavailableReason) {
    return (
      <div
        className={`${className} rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-800/80 flex flex-col items-center justify-center text-[11px] text-slate-400 p-3 text-center`}
      >
        <ImageOff className="w-4 h-4 mb-1" />
        <span>{unavailableReason || "Preview unavailable"}</span>
      </div>
    );
  }

  return (
    <div
      className={`${className} relative rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-950/90 overflow-hidden flex items-center justify-center`}
    >
      <div className="relative inline-block max-w-full max-h-full">
        <img
          src={api.getPreviewUrl(scanId, relativePath)}
          alt={relativePath}
          loading="lazy"
          onError={() => setFailed(true)}
          className="block max-w-full max-h-full object-contain select-none"
        />

        {showBoxes && boxes.length > 0 && (
          <svg
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            className="absolute inset-0 w-full h-full pointer-events-none"
          >
            {boxes.map((b, idx) => {
              const stroke = colorForBox(b);
              const x1 = Math.max(0, Math.min(1, b.x1)) * 100;
              const y1 = Math.max(0, Math.min(1, b.y1)) * 100;
              const x2 = Math.max(0, Math.min(1, b.x2)) * 100;
              const y2 = Math.max(0, Math.min(1, b.y2)) * 100;
              const w = Math.max(0.8, x2 - x1);
              const h = Math.max(0.8, y2 - y1);
              return (
                <g key={idx}>
                  <rect
                    x={x1}
                    y={y1}
                    width={w}
                    height={h}
                    fill={stroke}
                    fillOpacity={b.valid ? 0.12 : 0.2}
                    stroke={stroke}
                    strokeWidth={b.valid ? 1.1 : 1.6}
                    strokeDasharray={b.valid ? undefined : "3 2"}
                    vectorEffect="non-scaling-stroke"
                  />
                </g>
              );
            })}
          </svg>
        )}

        {showBoxes && showLabels && boxes.length > 0 && (
          <div className="absolute inset-0 pointer-events-none overflow-hidden">
            {boxes.slice(0, 12).map((b, idx) => {
              const bg = colorForBox(b);
              const leftPct = Math.max(0, Math.min(88, b.x1 * 100));
              const topPct = Math.max(0, Math.min(90, b.y1 * 100));
              return (
                <span
                  key={idx}
                  style={{
                    left: `${leftPct}%`,
                    top: `${topPct}%`,
                    backgroundColor: bg,
                  }}
                  className="absolute text-[9px] leading-none font-semibold text-white px-1 py-0.5 rounded-sm shadow-sm whitespace-nowrap"
                >
                  {b.class_name}
                  {!b.valid ? " !" : ""}
                </span>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
