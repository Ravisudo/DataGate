import { AlertTriangle, CheckCircle2, Eye, EyeOff, X } from "lucide-react";
import { useState } from "react";
import type { Finding, ScannedImage } from "../types/api";
import { formatBytes } from "../utils/format";
import { AnnotatedImagePreview } from "./AnnotatedImagePreview";
import { SeverityBadge } from "./Badge";

export function ImageInspectorModal({
  scanId,
  image,
  findings,
  blurThreshold = 100,
  onClose,
}: {
  scanId: string;
  image: ScannedImage;
  findings: Finding[];
  blurThreshold?: number;
  onClose: () => void;
}) {
  const [showBoxes, setShowBoxes] = useState(true);
  const [showLabels, setShowLabels] = useState(true);

  const boxes = image.boxes || [];
  const linkedFindings = findings.filter(
    (f) => f.file_path === image.relative_path || f.sample_paths.includes(image.relative_path)
  );
  const blurPct =
    image.blur_score !== null && image.blur_score !== undefined
      ? Math.min(100, (image.blur_score / Math.max(250, blurThreshold * 2.5)) * 100)
      : 0;
  const isBlurry =
    image.blur_score !== null &&
    image.blur_score !== undefined &&
    image.blur_score < blurThreshold;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={`Inspect image ${image.relative_path}`}
    >
      <div
        className="w-full max-w-5xl max-h-[90vh] overflow-y-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-4 sticky top-0 bg-white/95 dark:bg-slate-900/95 backdrop-blur z-10">
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                Sample Inspector
              </span>
              <span className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-medium">
                {image.split}
              </span>
              {image.is_corrupted ? (
                <span className="text-[11px] px-2 py-0.5 rounded bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300 font-semibold">
                  Corrupted
                </span>
              ) : (
                <span className="text-[11px] px-2 py-0.5 rounded bg-teal-100 text-teal-700 dark:bg-teal-950 dark:text-teal-300 font-medium">
                  Readable
                </span>
              )}
            </div>
            <div className="mt-0.5 font-mono text-xs text-slate-700 dark:text-slate-300 truncate">
              {image.relative_path}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {boxes.length > 0 && (
              <>
                <button
                  type="button"
                  onClick={() => setShowBoxes((v) => !v)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  {showBoxes ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
                  <span>{showBoxes ? "Boxes On" : "Boxes Off"}</span>
                </button>
                <button
                  type="button"
                  onClick={() => setShowLabels((v) => !v)}
                  className="px-2.5 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  {showLabels ? "Labels On" : "Labels Off"}
                </button>
              </>
            )}
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Close inspector"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="p-5 grid lg:grid-cols-5 gap-5">
          {/* Canvas Left */}
          <div className="lg:col-span-3 space-y-3">
            <AnnotatedImagePreview
              scanId={scanId}
              relativePath={image.relative_path}
              boxes={boxes}
              showBoxes={showBoxes}
              showLabels={showLabels}
              unavailableReason={
                image.is_corrupted
                  ? "Corrupted / zero-byte file cannot be decoded"
                  : !image.is_valid
                  ? "Oversized or invalid image skipped by guard"
                  : undefined
              }
              className="w-full h-80 sm:h-96"
            />

            {boxes.length > 0 && (
              <div className="bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
                <div className="px-3.5 py-2 border-b border-slate-200 dark:border-slate-800 text-xs font-semibold flex justify-between">
                  <span>Parsed Bounding Boxes ({boxes.length})</span>
                  <span className="text-slate-500 font-normal">Normalized [x1, y1, x2, y2]</span>
                </div>
                <div className="max-h-40 overflow-y-auto">
                  <table className="w-full text-left text-[11px]">
                    <thead className="text-slate-500 bg-slate-100/70 dark:bg-slate-900">
                      <tr>
                        <th className="py-1.5 px-3">Class</th>
                        <th className="py-1.5 px-3 font-mono">Coords</th>
                        <th className="py-1.5 px-3 text-right">Area</th>
                        <th className="py-1.5 px-3">Check</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                      {boxes.map((b, i) => (
                        <tr key={i}>
                          <td className="py-1.5 px-3 font-medium">{b.class_name}</td>
                          <td className="py-1.5 px-3 font-mono text-slate-500">
                            [{b.x1.toFixed(3)}, {b.y1.toFixed(3)}, {b.x2.toFixed(3)},{" "}
                            {b.y2.toFixed(3)}]
                          </td>
                          <td className="py-1.5 px-3 text-right tabular-nums">
                            {b.area_ratio !== null && b.area_ratio !== undefined
                              ? `${(b.area_ratio * 100).toFixed(2)}%`
                              : "—"}
                          </td>
                          <td className="py-1.5 px-3">
                            {b.valid ? (
                              <span className="inline-flex items-center gap-1 text-teal-600 dark:text-teal-400">
                                <CheckCircle2 className="w-3 h-3" /> Valid
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-rose-600 dark:text-rose-400 font-medium">
                                <AlertTriangle className="w-3 h-3" /> {b.error || "Invalid"}
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          {/* Telemetry Right */}
          <div className="lg:col-span-2 space-y-4 text-xs">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
              <div className="font-semibold text-slate-800 dark:text-slate-200">
                Image Metadata &amp; Fingerprints
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <div className="text-slate-500">Dimensions</div>
                  <div className="font-semibold tabular-nums">
                    {image.width && image.height ? `${image.width} × ${image.height} px` : "—"}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">File Size</div>
                  <div className="font-semibold tabular-nums">
                    {formatBytes(image.file_size_bytes)}
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Format / Mode</div>
                  <div className="font-medium">
                    {image.format_name || "—"} ({image.color_mode || "—"})
                  </div>
                </div>
                <div>
                  <div className="text-slate-500">Aspect Ratio</div>
                  <div className="font-semibold tabular-nums">{image.aspect_ratio ?? "—"}</div>
                </div>
              </div>

              {image.sha256 && (
                <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1">
                  <div className="text-slate-500">SHA-256 Digest</div>
                  <div className="font-mono text-[10px] break-all text-slate-600 dark:text-slate-400">
                    {image.sha256}
                  </div>
                </div>
              )}
              {image.phash && (
                <div className="space-y-1">
                  <div className="text-slate-500">64-bit Perceptual Hash (pHash)</div>
                  <div className="font-mono text-[11px] text-slate-700 dark:text-slate-300">
                    0x{image.phash}
                  </div>
                </div>
              )}
            </div>

            {/* Quality Signal Bars */}
            {image.is_valid && (
              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
                <div className="font-semibold text-slate-800 dark:text-slate-200">
                  Quality &amp; Color Telemetry
                </div>
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-500">Sharpness (Laplacian Var)</span>
                    <span
                      className={`font-semibold tabular-nums ${
                        isBlurry ? "text-amber-600 dark:text-amber-400" : "text-teal-600 dark:text-teal-400"
                      }`}
                    >
                      {image.blur_score?.toFixed(1) ?? "—"}
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${isBlurry ? "bg-amber-500" : "bg-teal-500"}`}
                      style={{ width: `${blurPct}%` }}
                    />
                  </div>
                  <div className="text-[10px] text-slate-400 mt-1">
                    Threshold &lt; {blurThreshold} flagged as possible blur heuristic
                  </div>
                </div>

                {image.mean_r !== null && image.mean_r !== undefined && (
                  <div className="space-y-1.5 pt-1">
                    <div className="text-slate-500">Mean RGB Channels (0–255)</div>
                    {[
                      ["R", image.mean_r, "bg-rose-500"],
                      ["G", image.mean_g ?? 0, "bg-emerald-500"],
                      ["B", image.mean_b ?? 0, "bg-sky-500"],
                    ].map(([ch, val, cls]) => (
                      <div key={String(ch)} className="flex items-center gap-2">
                        <span className="w-3 font-mono text-slate-500">{ch}</span>
                        <div className="flex-1 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                          <div
                            className={`h-full ${cls}`}
                            style={{ width: `${Math.min(100, (Number(val) / 255) * 100)}%` }}
                          />
                        </div>
                        <span className="w-9 text-right tabular-nums">{Number(val).toFixed(0)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Linked Findings */}
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2">
              <div className="font-semibold text-slate-800 dark:text-slate-200">
                Findings for This Image ({linkedFindings.length})
              </div>
              {linkedFindings.length === 0 ? (
                <p className="text-slate-500">No issues flagged for this image.</p>
              ) : (
                <ul className="space-y-2 max-h-40 overflow-y-auto">
                  {linkedFindings.map((f) => (
                    <li
                      key={f.id}
                      className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800"
                    >
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <SeverityBadge severity={f.severity} />
                        <span className="font-medium">{f.title}</span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-1">{f.description}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
