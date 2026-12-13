import { ImageOff } from "lucide-react";
import { useState } from "react";
import { api } from "../services/api";

export function ImagePreview({
  scanId,
  relativePath,
  alt,
  className = "w-28 h-20",
  unavailableReason,
}: {
  scanId: string;
  relativePath: string;
  alt?: string;
  className?: string;
  unavailableReason?: string;
}) {
  const [failed, setFailed] = useState(false);

  if (failed || unavailableReason) {
    return (
      <div
        className={`${className} rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 flex flex-col items-center justify-center text-[11px] text-slate-400 p-2 text-center`}
      >
        <ImageOff className="w-4 h-4 mb-1" />
        <span>{unavailableReason || "Preview unavailable"}</span>
      </div>
    );
  }

  return (
    <img
      src={api.getPreviewUrl(scanId, relativePath)}
      alt={alt || relativePath}
      loading="lazy"
      onError={() => setFailed(true)}
      className={`${className} rounded-lg border border-slate-200 dark:border-slate-700 object-cover bg-slate-100 dark:bg-slate-800`}
    />
  );
}
