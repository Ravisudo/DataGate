import { AlertCircle, CheckCircle2, Save, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useTheme } from "../hooks/useTheme";
import { api } from "../services/api";
import type { DatasetFormat, SettingsPayload } from "../types/api";

export function SettingsPage() {
  const { setTheme } = useTheme();
  const [settings, setSettings] = useState<SettingsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((res) => {
        setSettings(res);
        setTheme(res.theme);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load settings."))
      .finally(() => setLoading(false));
  }, [setTheme]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setError(null);
    setSavedNotice(null);
    try {
      const updated = await api.updateSettings(settings);
      setSettings(updated);
      setTheme(updated.theme);
      setSavedNotice("Settings saved to local SQLite workspace.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  if (loading || !settings) {
    return (
      <div className="max-w-3xl h-72 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
    );
  }

  return (
    <form onSubmit={handleSave} className="max-w-3xl space-y-6">
      {error && (
        <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-200 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {savedNotice && (
        <div className="p-3.5 rounded-xl bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 text-xs text-teal-800 dark:text-teal-200 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{savedNotice}</span>
        </div>
      )}

      {/* Scan Defaults */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
        <h2 className="text-sm font-semibold border-b border-slate-200 dark:border-slate-800 pb-2">
          Scan &amp; Worker Defaults
        </h2>
        <div className="grid sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block font-medium mb-1">Default Worker Threads (1–16)</label>
            <input
              type="number"
              min={1}
              max={16}
              value={settings.default_workers}
              onChange={(e) =>
                setSettings({ ...settings, default_workers: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Default Dataset Format</label>
            <select
              value={settings.default_dataset_format}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  default_dataset_format: e.target.value as DatasetFormat,
                })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="yolo">YOLO Object Detection</option>
              <option value="coco">COCO JSON</option>
              <option value="unlabelled">Unlabelled Images</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block font-medium mb-1">Report Storage Directory</label>
            <input
              type="text"
              value={settings.reports_dir}
              onChange={(e) => setSettings({ ...settings, reports_dir: e.target.value })}
              className="w-full px-3 py-2 font-mono rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <label className="inline-flex items-center gap-2 sm:col-span-2 cursor-pointer">
            <input
              type="checkbox"
              checked={settings.use_hash_cache}
              onChange={(e) => setSettings({ ...settings, use_hash_cache: e.target.checked })}
            />
            <span>Cache SHA-256 &amp; pHash digests in local SQLite for faster rescans</span>
          </label>
        </div>
      </div>

      {/* Quality & Duplicate Thresholds */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4">
        <h2 className="text-sm font-semibold border-b border-slate-200 dark:border-slate-800 pb-2">
          Duplicate &amp; Image-Quality Thresholds
        </h2>
        <div className="grid sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-medium mb-1">pHash Max Distance (0–32)</label>
            <input
              type="number"
              min={0}
              max={32}
              value={settings.default_phash_threshold}
              onChange={(e) =>
                setSettings({ ...settings, default_phash_threshold: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Blur Laplacian Threshold</label>
            <input
              type="number"
              min={0}
              step="any"
              value={settings.default_blur_threshold}
              onChange={(e) =>
                setSettings({ ...settings, default_blur_threshold: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Max File Size (MB)</label>
            <input
              type="number"
              min={1}
              value={settings.max_file_size_mb}
              onChange={(e) =>
                setSettings({ ...settings, max_file_size_mb: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Min Width (px)</label>
            <input
              type="number"
              min={1}
              value={settings.default_min_width}
              onChange={(e) =>
                setSettings({ ...settings, default_min_width: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Min Height (px)</label>
            <input
              type="number"
              min={1}
              value={settings.default_min_height}
              onChange={(e) =>
                setSettings({ ...settings, default_min_height: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
          <div>
            <label className="block font-medium mb-1">Max Aspect Ratio</label>
            <input
              type="number"
              min={1.1}
              step="any"
              value={settings.default_max_aspect_ratio}
              onChange={(e) =>
                setSettings({ ...settings, default_max_aspect_ratio: Number(e.target.value) })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>
        </div>
      </div>

      {/* Appearance & Privacy */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 space-y-4 text-xs">
        <h2 className="text-sm font-semibold border-b border-slate-200 dark:border-slate-800 pb-2">
          Appearance, Privacy &amp; Version
        </h2>
        <div className="grid sm:grid-cols-2 gap-4 items-center">
          <div>
            <label className="block font-medium mb-1">Interface Theme</label>
            <select
              value={settings.theme}
              onChange={(e) =>
                setSettings({ ...settings, theme: e.target.value as "light" | "dark" })
              }
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </div>
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-1.5 font-semibold text-teal-600 dark:text-teal-400">
              <ShieldCheck className="w-4 h-4" />
              <span>Telemetry Disabled (Enforced)</span>
            </div>
            <div className="mt-1 text-slate-500">
              App v{settings.app_version} · Engine v{settings.engine_version}
            </div>
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-xs font-medium shadow-sm"
        >
          <Save className="w-4 h-4" />
          <span>{saving ? "Saving..." : "Save Settings"}</span>
        </button>
      </div>
    </form>
  );
}
