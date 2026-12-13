import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  FolderOpen,
  Play,
  Search,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import type {
  DatasetFormat,
  DetectorMeta,
  InspectPathResponse,
  SampleDatasetInfo,
} from "../types/api";

const STEPS = [
  "Dataset Location",
  "Dataset Type",
  "Splits & Classes",
  "Detectors",
  "Thresholds",
  "Review",
  "Start Scan",
];

export function NewScanWizardPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [step, setStep] = useState(0);
  const [datasetPath, setDatasetPath] = useState(searchParams.get("path") || "");
  const [scanName, setScanName] = useState("");
  const [format, setFormat] = useState<DatasetFormat>(
    (searchParams.get("format") as DatasetFormat) || "yolo"
  );
  const [inspectResult, setInspectResult] = useState<InspectPathResponse | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [pickerMessage, setPickerMessage] = useState<string | null>(null);
  const [samples, setSamples] = useState<SampleDatasetInfo[]>([]);

  const [trainDir, setTrainDir] = useState("train");
  const [valDir, setValDir] = useState("val");
  const [testDir, setTestDir] = useState("test");
  const [classMappingText, setClassMappingText] = useState("");

  const [detectors, setDetectors] = useState<DetectorMeta[]>([]);
  const [selectedDetectors, setSelectedDetectors] = useState<string[]>([]);

  const [workers, setWorkers] = useState(4);
  const [phashThreshold, setPhashThreshold] = useState(8);
  const [blurThreshold, setBlurThreshold] = useState(100);
  const [minWidth, setMinWidth] = useState(64);
  const [minHeight, setMinHeight] = useState(64);
  const [maxAspectRatio, setMaxAspectRatio] = useState(6);
  const [maxFileSizeMb, setMaxFileSizeMb] = useState(50);
  const [imbalanceThreshold, setImbalanceThreshold] = useState(10);
  const [useHashCache, setUseHashCache] = useState(true);

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .getDetectors()
      .then((rows) => {
        setDetectors(rows);
        setSelectedDetectors(rows.map((r) => r.name));
      })
      .catch(() => {});

    api
      .listSamples()
      .then(setSamples)
      .catch(() => {});

    api
      .getSettings()
      .then((s) => {
        setWorkers(s.default_workers);
        setPhashThreshold(s.default_phash_threshold);
        setBlurThreshold(s.default_blur_threshold);
        setMinWidth(s.default_min_width);
        setMinHeight(s.default_min_height);
        setMaxAspectRatio(s.default_max_aspect_ratio);
        setMaxFileSizeMb(s.max_file_size_mb);
        setUseHashCache(s.use_hash_cache);
        if (!searchParams.get("format")) {
          setFormat(s.default_dataset_format);
        }
      })
      .catch(() => {});
  }, [searchParams]);

  async function handleInspectPath(pathToInspect?: string) {
    const target = (pathToInspect ?? datasetPath).trim();
    if (!target) {
      setError("Enter a local directory path or select a folder first.");
      return false;
    }
    setInspectLoading(true);
    setError(null);
    setPickerMessage(null);
    try {
      const res = await api.inspectPath(target);
      setInspectResult(res);
      setDatasetPath(res.root_path);
      if (!searchParams.get("format")) {
        setFormat(res.suggested_format);
      }
      if (!scanName) {
        const segs = res.root_path.split(/[\\/]/).filter(Boolean);
        setScanName(`${segs[segs.length - 1] || "dataset"} Audit`);
      }
      return true;
    } catch (err) {
      setInspectResult(null);
      setError(err instanceof Error ? err.message : "Failed to validate directory path.");
      return false;
    } finally {
      setInspectLoading(false);
    }
  }

  async function handlePickDirectory() {
    setPickerMessage(null);
    setError(null);
    try {
      const res = await api.pickDirectory(datasetPath || undefined);
      if (res.selected && res.path) {
        setDatasetPath(res.path);
        await handleInspectPath(res.path);
      } else if (res.message) {
        setPickerMessage(res.message);
      }
    } catch (err) {
      setPickerMessage(
        err instanceof Error
          ? err.message
          : "Native folder picker unavailable; paste a local directory path below."
      );
    }
  }

  function parseClassNames(): { parsed: Record<number, string>; err?: string } {
    const trimmed = classMappingText.trim();
    if (!trimmed) return { parsed: {} };
    const mapping: Record<number, string> = {};
    for (const line of trimmed.split(/\r?\n/)) {
      const row = line.trim();
      if (!row) continue;
      const parts = row.split(/[:=,]/);
      if (parts.length < 2) {
        return {
          parsed: {},
          err: `Invalid class mapping line '${row}'. Use format '0: person'.`,
        };
      }
      const idNum = Number(parts[0].trim());
      const label = parts.slice(1).join(":").trim();
      if (!Number.isInteger(idNum) || idNum < 0 || !label) {
        return {
          parsed: {},
          err: `Class ID must be a non-negative integer with a name ('${row}').`,
        };
      }
      mapping[idNum] = label;
    }
    return { parsed: mapping };
  }

  async function handleNext() {
    setError(null);
    if (step === 0) {
      const ok = await handleInspectPath();
      if (!ok) return;
    }
    if (step === 2) {
      const { err } = parseClassNames();
      if (err) {
        setError(err);
        return;
      }
    }
    if (step === 3 && selectedDetectors.length === 0) {
      setError("Select at least one detector to run.");
      return;
    }
    setStep((s) => Math.min(STEPS.length - 1, s + 1));
  }

  async function handleStartScan() {
    setError(null);
    const { parsed: classNames, err } = parseClassNames();
    if (err) {
      setError(err);
      return;
    }
    setSubmitting(true);
    try {
      const scan = await api.createScan({
        dataset_path: datasetPath.trim(),
        scan_name: scanName.trim() || undefined,
        dataset_format: format,
        enabled_detectors: selectedDetectors,
        split_folders: { train: trainDir, val: valDir, test: testDir },
        class_names: classNames,
        workers,
        phash_max_distance: phashThreshold,
        blur_laplacian_threshold: blurThreshold,
        min_width: minWidth,
        min_height: minHeight,
        max_aspect_ratio: maxAspectRatio,
        max_file_size_mb: maxFileSizeMb,
        imbalance_ratio_threshold: imbalanceThreshold,
        use_hash_cache: useHashCache,
      });
      navigate(`/app/scans/${scan.id}/run`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start scan.");
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Stepper bar */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 overflow-x-auto">
        <div className="flex items-center justify-between min-w-[640px] gap-2">
          {STEPS.map((label, idx) => {
            const done = idx < step;
            const active = idx === step;
            return (
              <button
                key={label}
                type="button"
                onClick={() => idx <= step && setStep(idx)}
                disabled={idx > step}
                className="flex items-center gap-2 text-left disabled:opacity-50"
              >
                <span
                  className={`w-6 h-6 rounded-full text-xs font-semibold flex items-center justify-center shrink-0 ${
                    done
                      ? "bg-teal-600 text-white"
                      : active
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400"
                  }`}
                >
                  {done ? <Check className="w-3.5 h-3.5" /> : idx + 1}
                </span>
                <span
                  className={`text-xs font-medium whitespace-nowrap ${
                    active ? "text-slate-900 dark:text-white" : "text-slate-500"
                  }`}
                >
                  {label}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 flex items-start gap-2.5 text-sm text-rose-700 dark:text-rose-200">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div>{error}</div>
        </div>
      )}

      {/* Step Card */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6 shadow-sm space-y-5">
        {step === 0 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 1: Select Local Dataset Location</h2>
              <p className="mt-1 text-xs text-slate-500">
                Browsers cannot read arbitrary disk paths directly, so DataGate uses the local
                127.0.0.1 backend folder picker or direct validated path inspection. Scans are
                strictly read-only.
              </p>
            </div>

            <div className="space-y-2">
              <label htmlFor="dataset-path" className="block text-xs font-medium">
                Local Dataset Directory Path
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  id="dataset-path"
                  type="text"
                  value={datasetPath}
                  onChange={(e) => setDatasetPath(e.target.value)}
                  placeholder="e.g. D:\datasets\road_detection"
                  className="flex-1 px-3 py-2 text-sm font-mono rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                />
                <button
                  type="button"
                  onClick={handlePickDirectory}
                  className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium shrink-0"
                >
                  <FolderOpen className="w-4 h-4" />
                  <span>Browse Local Folder</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleInspectPath()}
                  disabled={inspectLoading}
                  className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-900 dark:bg-slate-700 hover:bg-slate-800 text-white text-xs font-medium shrink-0"
                >
                  <Search className="w-3.5 h-3.5" />
                  <span>{inspectLoading ? "Inspecting..." : "Inspect"}</span>
                </button>
              </div>
              {pickerMessage && <p className="text-xs text-amber-600">{pickerMessage}</p>}
            </div>

            <div>
              <label htmlFor="scan-name" className="block text-xs font-medium mb-1">
                Scan Name (optional)
              </label>
              <input
                id="scan-name"
                type="text"
                value={scanName}
                onChange={(e) => setScanName(e.target.value)}
                placeholder="Auto-named from directory if left blank"
                className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
              />
            </div>

            {inspectResult && (
              <div className="p-4 rounded-xl bg-teal-50/70 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800 text-xs space-y-1.5">
                <div className="flex items-center gap-1.5 font-semibold text-teal-800 dark:text-teal-300">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Directory Validated</span>
                </div>
                <div>
                  Suggested format: <strong className="uppercase">{inspectResult.suggested_format}</strong> ·
                  Images sampled: <strong>{inspectResult.sample_image_count}</strong> ·
                  Splits detected:{" "}
                  <strong>
                    {inspectResult.detected_splits.length > 0
                      ? inspectResult.detected_splits.join(", ")
                      : "single pool"}
                  </strong>
                </div>
              </div>
            )}

            {samples.length > 0 && (
              <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
                <div className="text-xs font-semibold text-slate-600 dark:text-slate-400 mb-2">
                  Built-In Demonstration Sample Datasets (Synthetic QA Data)
                </div>
                <div className="grid sm:grid-cols-3 gap-2.5">
                  {samples.map((smp) => (
                    <button
                      key={smp.name}
                      type="button"
                      onClick={() => {
                        setDatasetPath(smp.path);
                        setFormat(smp.format);
                        setScanName(`${smp.name} Demo Scan`);
                        handleInspectPath(smp.path);
                      }}
                      className="text-left p-3 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-indigo-400 bg-slate-50 dark:bg-slate-950 transition-colors"
                    >
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span>{smp.name}</span>
                        <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300">
                          {smp.format}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500 line-clamp-2">{smp.description}</p>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </>
        )}

        {step === 1 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 2: Select Dataset Annotation Type</h2>
              <p className="mt-1 text-xs text-slate-500">
                Choose how DataGate should parse labels and validate annotations.
              </p>
            </div>
            <div className="grid sm:grid-cols-3 gap-3">
              {(
                [
                  [
                    "yolo",
                    "YOLO Object Detection",
                    "Directory of images + .txt normalized boxes (plus optional data.yaml or classes.txt).",
                  ],
                  [
                    "coco",
                    "COCO JSON Detection",
                    "COCO JSON annotation file(s) referencing images, categories, and pixel [x,y,w,h] boxes.",
                  ],
                  [
                    "unlabelled",
                    "Unlabelled Images",
                    "Pure image collection audited for corruption, duplicates, blur, resolution, and cross-split leakage.",
                  ],
                ] as const
              ).map(([fmtKey, title, desc]) => (
                <button
                  key={fmtKey}
                  type="button"
                  onClick={() => setFormat(fmtKey)}
                  className={`p-4 rounded-xl border text-left transition-colors ${
                    format === fmtKey
                      ? "border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40"
                      : "border-slate-200 dark:border-slate-800 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold">{title}</span>
                    {inspectResult?.suggested_format === fmtKey && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-teal-100 dark:bg-teal-950 text-teal-700 dark:text-teal-300 font-medium">
                        Auto-detected
                      </span>
                    )}
                  </div>
                  <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{desc}</p>
                </button>
              ))}
            </div>
          </>
        )}

        {step === 2 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 3: Configure Dataset Splits &amp; Class Map</h2>
              <p className="mt-1 text-xs text-slate-500">
                Standard split folder aliases (<code>train</code>, <code>val</code>/<code>valid</code>,{" "}
                <code>test</code>) are detected automatically. Customize folder names if yours differ.
              </p>
            </div>
            <div className="grid sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-medium mb-1">Training Folder</label>
                <input
                  type="text"
                  value={trainDir}
                  onChange={(e) => setTrainDir(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Validation Folder</label>
                <input
                  type="text"
                  value={valDir}
                  onChange={(e) => setValDir(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Testing Folder</label>
                <input
                  type="text"
                  value={testDir}
                  onChange={(e) => setTestDir(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
            </div>

            {format === "yolo" && (
              <div>
                <label className="block text-xs font-medium mb-1">
                  Optional Class Name Override (one per line, e.g. <code>0: vehicle</code>)
                </label>
                <textarea
                  rows={4}
                  value={classMappingText}
                  onChange={(e) => setClassMappingText(e.target.value)}
                  placeholder="Leave blank to load from data.yaml or classes.txt automatically"
                  className="w-full px-3 py-2 text-xs font-mono rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
            )}
          </>
        )}

        {step === 3 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 4: Select Quality Detectors</h2>
              <p className="mt-1 text-xs text-slate-500">
                Choose which independent checks run during this scan.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 gap-3">
              {detectors.map((d) => {
                const checked = selectedDetectors.includes(d.name);
                return (
                  <label
                    key={d.name}
                    className={`p-3.5 rounded-xl border cursor-pointer flex items-start gap-3 ${
                      checked
                        ? "border-indigo-500 bg-indigo-50/40 dark:bg-indigo-950/30"
                        : "border-slate-200 dark:border-slate-800"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => {
                        setSelectedDetectors((prev) =>
                          e.target.checked ? [...prev, d.name] : prev.filter((x) => x !== d.name)
                        );
                      }}
                      className="mt-0.5 rounded border-slate-300"
                    />
                    <div className="text-xs">
                      <div className="font-semibold flex items-center gap-2">
                        <code>{d.name}</code>
                        <span className="text-[10px] text-slate-400">v{d.version}</span>
                      </div>
                      <p className="mt-1 text-slate-500 dark:text-slate-400">{d.description}</p>
                    </div>
                  </label>
                );
              })}
            </div>
          </>
        )}

        {step === 4 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 5: Configure Thresholds &amp; Workers</h2>
              <p className="mt-1 text-xs text-slate-500">
                Prefilled from your workspace defaults. Tune thresholds for this specific dataset.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="block font-medium mb-1">Worker Threads (1–16)</label>
                <input
                  type="number"
                  min={1}
                  max={16}
                  value={workers}
                  onChange={(e) => setWorkers(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">pHash Max Hamming Distance (0–32)</label>
                <input
                  type="number"
                  min={0}
                  max={32}
                  value={phashThreshold}
                  onChange={(e) => setPhashThreshold(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Blur Laplacian Variance Min</label>
                <input
                  type="number"
                  min={0}
                  step="any"
                  value={blurThreshold}
                  onChange={(e) => setBlurThreshold(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Min Image Width (px)</label>
                <input
                  type="number"
                  min={1}
                  value={minWidth}
                  onChange={(e) => setMinWidth(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Min Image Height (px)</label>
                <input
                  type="number"
                  min={1}
                  value={minHeight}
                  onChange={(e) => setMinHeight(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Max Aspect Ratio (:1)</label>
                <input
                  type="number"
                  min={1.1}
                  step="any"
                  value={maxAspectRatio}
                  onChange={(e) => setMaxAspectRatio(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Max File Size Guard (MB)</label>
                <input
                  type="number"
                  min={1}
                  value={maxFileSizeMb}
                  onChange={(e) => setMaxFileSizeMb(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="block font-medium mb-1">Class Imbalance Ratio Threshold</label>
                <input
                  type="number"
                  min={1.5}
                  step="any"
                  value={imbalanceThreshold}
                  onChange={(e) => setImbalanceThreshold(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950"
                />
              </div>
              <div className="flex items-center pt-5">
                <label className="inline-flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useHashCache}
                    onChange={(e) => setUseHashCache(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  <span>Reuse SQLite SHA-256 / pHash cache</span>
                </label>
              </div>
            </div>
          </>
        )}

        {step === 5 && (
          <>
            <div>
              <h2 className="text-base font-semibold">Step 6: Review Scan Configuration</h2>
              <p className="mt-1 text-xs text-slate-500">
                Verify target directory, format, splits, and detector thresholds before starting.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 gap-4 text-xs bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
              <div>
                <div className="text-slate-500">Dataset Path</div>
                <div className="font-mono font-medium mt-0.5 break-all">{datasetPath}</div>
              </div>
              <div>
                <div className="text-slate-500">Scan Name &amp; Format</div>
                <div className="font-medium mt-0.5">
                  {scanName || "(auto)"} · <span className="uppercase">{format}</span>
                </div>
              </div>
              <div>
                <div className="text-slate-500">Split Folder Mapping</div>
                <div className="font-mono mt-0.5">
                  train={trainDir}, val={valDir}, test={testDir}
                </div>
              </div>
              <div>
                <div className="text-slate-500">Active Detectors ({selectedDetectors.length})</div>
                <div className="font-mono mt-0.5">{selectedDetectors.join(", ")}</div>
              </div>
              <div>
                <div className="text-slate-500">Quality &amp; Duplicate Thresholds</div>
                <div className="mt-0.5">
                  pHash &lt;= {phashThreshold} bits, Blur &lt; {blurThreshold}, Min {minWidth}x{minHeight}px
                </div>
              </div>
              <div>
                <div className="text-slate-500">Execution Safety</div>
                <div className="mt-0.5 flex items-center gap-1 text-teal-600 dark:text-teal-400 font-medium">
                  <ShieldCheck className="w-3.5 h-3.5" /> Read-only · Local 127.0.0.1 · {workers} worker(s)
                </div>
              </div>
            </div>
          </>
        )}

        {step === 6 && (
          <div className="text-center py-6 space-y-4">
            <div className="w-12 h-12 rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mx-auto">
              <Play className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold">Step 7: Ready to Start Scan</h2>
              <p className="mt-1 text-xs text-slate-500 max-w-md mx-auto">
                DataGate will inspect <code>{datasetPath}</code> in read-only mode and stream real
                progress from the backend engine. You can cancel safely at any time.
              </p>
            </div>
            <button
              type="button"
              onClick={handleStartScan}
              disabled={submitting}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-medium shadow-sm"
            >
              <Play className="w-4 h-4" />
              <span>{submitting ? "Starting Scan..." : "Launch Dataset Scan"}</span>
            </button>
          </div>
        )}

        {/* Navigation footer */}
        <div className="pt-4 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <button
            type="button"
            onClick={() => setStep((s) => Math.max(0, s - 1))}
            disabled={step === 0 || submitting}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back</span>
          </button>

          {step < STEPS.length - 1 && (
            <button
              type="button"
              onClick={handleNext}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium"
            >
              <span>Continue</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
