import {
  AlertCircle,
  ChevronDown,
  ChevronRight,
  CopyCheck,
  Download,
  Eye,
  FileText,
  Filter,
  Info,
  LayoutGrid,
  List,
  Maximize2,
  ShieldAlert,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnnotatedImagePreview } from "../components/AnnotatedImagePreview";
import { CertaintyBadge, SeverityBadge, StatusBadge } from "../components/Badge";
import { ImageInspectorModal } from "../components/ImageInspectorModal";
import { ImagePreview } from "../components/ImagePreview";
import { EmptyState, MetricCard } from "../components/MetricCard";
import {
  HealthPillarPill,
  QualityGauge,
  type HealthPillarStatus,
} from "../components/QualityGauge";
import { api } from "../services/api";
import type {
  ClassDistributionResponse,
  DuplicateGroup,
  Finding,
  ReportItem,
  ScanDetail,
  ScannedImage,
  ScannedImagesResponse,
  Severity,
} from "../types/api";
import { formatBytes, formatDateTime, formatDuration } from "../utils/format";

type TabId =
  | "overview"
  | "issues"
  | "duplicates"
  | "annotations"
  | "leakage"
  | "images"
  | "reports";

const TABS: Array<{ id: TabId; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "issues", label: "Issues" },
  { id: "duplicates", label: "Duplicates" },
  { id: "annotations", label: "Annotations" },
  { id: "leakage", label: "Leakage" },
  { id: "images", label: "Images" },
  { id: "reports", label: "Reports" },
];

const SEV_COLORS: Record<string, string> = {
  CRITICAL: "#dc2626",
  HIGH: "#ea580c",
  MEDIUM: "#d97706",
  LOW: "#0284c7",
  INFO: "#64748b",
};

function isImagePath(path: string | null | undefined): boolean {
  if (!path) return false;
  return /\.(jpe?g|png|webp)$/i.test(path);
}

function pillarStatusFor(list: Finding[], disabled = false): HealthPillarStatus {
  if (disabled) return "na";
  if (list.length === 0) return "pass";
  if (list.some((f) => f.severity === "CRITICAL" || f.severity === "HIGH")) return "fail";
  return "warn";
}

export function ScanResultsPage() {
  const { scanId = "" } = useParams();
  const [tab, setTab] = useState<TabId>("overview");
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [duplicates, setDuplicates] = useState<DuplicateGroup[]>([]);
  const [distribution, setDistribution] = useState<ClassDistributionResponse | null>(null);
  const [imagesData, setImagesData] = useState<ScannedImagesResponse | null>(null);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters for Issues tab
  const [sevFilter, setSevFilter] = useState("");
  const [detFilter, setDetFilter] = useState("");
  const [splitFilter, setSplitFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [searchFilter, setSearchFilter] = useState("");
  const [expandedIssueId, setExpandedIssueId] = useState<number | null>(null);

  // Images gallery controls
  const [imgSearch, setImgSearch] = useState("");
  const [imgSplitFilter, setImgSplitFilter] = useState("");
  const [imgOnlyIssues, setImgOnlyIssues] = useState(false);
  const [imgSortBy, setImgSortBy] = useState("path");
  const [imgViewMode, setImgViewMode] = useState<"grid" | "table">("grid");
  const [showOverlayBoxes, setShowOverlayBoxes] = useState(true);
  const [inspectedImage, setInspectedImage] = useState<ScannedImage | null>(null);

  // Report generation
  const [generatingFmt, setGeneratingFmt] = useState<string | null>(null);

  useEffect(() => {
    if (!scanId) return;
    let active = true;
    setLoading(true);
    Promise.all([
      api.getScan(scanId),
      api.getFindings(scanId, { limit: 2000 }),
      api.getDuplicates(scanId),
      api.getDistribution(scanId),
      api.getImages(scanId, { limit: 500 }),
      api.listReports(scanId),
    ])
      .then(([s, f, d, dist, imgs, reps]) => {
        if (!active) return;
        setScan(s);
        setFindings(f.items);
        setDuplicates(d);
        setDistribution(dist);
        setImagesData(imgs);
        setReports(reps);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load scan audit.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [scanId]);

  const imageByPath = useMemo(() => {
    const map = new Map<string, ScannedImage>();
    for (const img of imagesData?.items || []) {
      map.set(img.relative_path, img);
    }
    return map;
  }, [imagesData]);

  const detectorOptions = useMemo(
    () => Array.from(new Set(findings.map((f) => f.detector_name))).sort(),
    [findings]
  );
  const splitOptions = useMemo(
    () => Array.from(new Set(findings.map((f) => f.split).filter(Boolean) as string[])).sort(),
    [findings]
  );
  const classOptions = useMemo(
    () =>
      Array.from(new Set(findings.map((f) => f.class_name).filter(Boolean) as string[])).sort(),
    [findings]
  );
  const imageSplitOptions = useMemo(
    () => Array.from(new Set((imagesData?.items || []).map((i) => i.split))).sort(),
    [imagesData]
  );

  const filteredFindings = useMemo(() => {
    const q = searchFilter.trim().toLowerCase();
    return findings.filter((f) => {
      if (sevFilter && f.severity !== sevFilter) return false;
      if (detFilter && f.detector_name !== detFilter) return false;
      if (splitFilter && !(f.split || "").includes(splitFilter)) return false;
      if (classFilter && f.class_name !== classFilter) return false;
      if (q) {
        const hay = `${f.file_path || ""} ${f.title} ${f.description} ${f.issue_id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [findings, sevFilter, detFilter, splitFilter, classFilter, searchFilter]);

  const integrityFindings = useMemo(
    () => findings.filter((f) => f.category === "file_integrity"),
    [findings]
  );
  const duplicateFindings = useMemo(
    () => findings.filter((f) => f.category === "duplicates"),
    [findings]
  );
  const qualityFindings = useMemo(
    () => findings.filter((f) => f.category === "image_quality"),
    [findings]
  );
  const leakageFindings = useMemo(
    () => findings.filter((f) => f.category === "dataset_leakage"),
    [findings]
  );
  const annotationFindings = useMemo(
    () => findings.filter((f) => f.category === "annotations"),
    [findings]
  );
  const crossSplitGroups = useMemo(
    () => duplicates.filter((g) => g.is_cross_split),
    [duplicates]
  );

  const filteredImages = useMemo(() => {
    if (!imagesData) return [];
    const q = imgSearch.trim().toLowerCase();
    const rows = imagesData.items.filter((img) => {
      if (imgSplitFilter && img.split !== imgSplitFilter) return false;
      if (imgOnlyIssues && img.is_valid && !img.is_corrupted) return false;
      if (q && !img.relative_path.toLowerCase().includes(q)) return false;
      return true;
    });
    const sorted = [...rows];
    if (imgSortBy === "blur_asc") {
      sorted.sort((a, b) => (a.blur_score ?? 9e9) - (b.blur_score ?? 9e9));
    } else if (imgSortBy === "blur_desc") {
      sorted.sort((a, b) => (b.blur_score ?? -1) - (a.blur_score ?? -1));
    } else if (imgSortBy === "size_desc") {
      sorted.sort((a, b) => b.file_size_bytes - a.file_size_bytes);
    } else if (imgSortBy === "annotations_desc") {
      sorted.sort((a, b) => b.annotation_count - a.annotation_count);
    }
    return sorted;
  }, [imagesData, imgSearch, imgSplitFilter, imgOnlyIssues, imgSortBy]);

  async function handleGenerateReport(fmt: "html" | "json" | "csv") {
    if (!scanId) return;
    setGeneratingFmt(fmt);
    try {
      const created = await api.createReport(scanId, fmt);
      setReports((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    } finally {
      setGeneratingFmt(null);
    }
  }

  function applyQuickTriage(preset: "all" | "critical" | "blur" | "boxes" | "dups" | "leak") {
    setSplitFilter("");
    setClassFilter("");
    setSearchFilter("");
    if (preset === "all") {
      setSevFilter("");
      setDetFilter("");
    } else if (preset === "critical") {
      setSevFilter("CRITICAL");
      setDetFilter("");
    } else if (preset === "blur") {
      setSevFilter("");
      setDetFilter("image_quality");
    } else if (preset === "boxes") {
      setSevFilter("");
      setDetFilter("annotation_validation");
    } else if (preset === "dups") {
      setSevFilter("");
      setDetFilter("exact_duplicates");
    } else if (preset === "leak") {
      setSevFilter("");
      setDetFilter("dataset_leakage");
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-32 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
        <div className="h-80 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error || !scan) {
    return (
      <div className="p-5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 flex items-start gap-3 text-sm text-rose-700 dark:text-rose-200">
        <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
        <div>{error || "Scan not found."}</div>
      </div>
    );
  }

  const sevChartData = (["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"] as Severity[]).map((s) => ({
    severity: s,
    count:
      s === "CRITICAL"
        ? scan.critical_count
        : s === "HIGH"
        ? scan.high_count
        : s === "MEDIUM"
        ? scan.medium_count
        : s === "LOW"
        ? scan.low_count
        : scan.info_count,
  }));

  const categoriesObj = (scan.summary?.categories as Record<string, number>) || {};
  const catChartData = Object.entries(categoriesObj).map(([cat, count]) => ({
    category: cat.replace(/_/g, " "),
    count,
  }));

  const boxBucketsObj = (scan.summary?.box_size_buckets as Record<string, number>) || {};
  const boxBucketData = Object.entries(boxBucketsObj).map(([bucket, count]) => ({
    bucket,
    count,
  }));

  const resolutionBucketData = Object.entries(
    imagesData?.quality_summary.resolution_buckets || {}
  ).map(([bucket, count]) => ({ bucket, count }));

  const blurBucketData = Object.entries(imagesData?.quality_summary.blur_buckets || {}).map(
    ([bucket, count]) => ({ bucket, count })
  );

  const blurThreshold = Number(scan.config?.blur_laplacian_threshold ?? 100);

  return (
    <div className="space-y-5">
      {/* Header Scorecard Banner */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="flex items-start sm:items-center gap-5 flex-col sm:flex-row min-w-0">
            <QualityGauge score={scan.quality_score} />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-lg font-bold tracking-tight">{scan.name}</h2>
                <StatusBadge status={scan.status} />
                <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-semibold uppercase">
                  {scan.format}
                </span>
              </div>
              <div className="mt-1 text-xs font-mono text-slate-500 break-all">
                {scan.root_path}
              </div>
              <div className="mt-1.5 text-xs text-slate-500">
                Started {formatDateTime(scan.started_at)} · Duration{" "}
                {formatDuration(scan.duration_seconds)} · Engine v{scan.engine_version}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {(["html", "json", "csv"] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                onClick={() => handleGenerateReport(fmt)}
                disabled={generatingFmt !== null}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium transition-colors"
              >
                <Download className="w-3.5 h-3.5" />
                <span>{generatingFmt === fmt ? "Exporting..." : `Export ${fmt.toUpperCase()}`}</span>
              </button>
            ))}
          </div>
        </div>

        {/* 5-Pillar Health Check Strip (Roboflow / CleanVision style) */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5 pt-4 border-t border-slate-100 dark:border-slate-800">
          <HealthPillarPill
            label="File Integrity"
            status={pillarStatusFor(integrityFindings)}
            count={integrityFindings.length}
            onClick={() => {
              setTab("issues");
              setDetFilter("file_integrity");
              setSevFilter("");
            }}
          />
          <HealthPillarPill
            label="Duplicates"
            status={pillarStatusFor(duplicateFindings)}
            count={duplicateFindings.length}
            onClick={() => setTab("duplicates")}
          />
          <HealthPillarPill
            label="Image Quality"
            status={pillarStatusFor(qualityFindings)}
            count={qualityFindings.length}
            onClick={() => {
              setTab("issues");
              setDetFilter("image_quality");
              setSevFilter("");
            }}
          />
          <HealthPillarPill
            label="Annotations"
            status={pillarStatusFor(annotationFindings, scan.format === "unlabelled")}
            count={annotationFindings.length}
            onClick={() => setTab("annotations")}
          />
          <HealthPillarPill
            label="Split Leakage"
            status={pillarStatusFor(leakageFindings)}
            count={leakageFindings.length}
            onClick={() => setTab("leakage")}
          />
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <MetricCard
          label="Images"
          value={scan.total_images}
          subtext={`${scan.corrupted_images} corrupted`}
        />
        <MetricCard
          label="Annotations"
          value={scan.total_annotations}
          subtext={`${scan.skipped_files_count} skipped files`}
        />
        <MetricCard
          label="Total Issues"
          value={scan.total_issues}
          subtext={`Crit ${scan.critical_count} · High ${scan.high_count}`}
        />
        <MetricCard
          label="Duplicate Groups"
          value={duplicates.length}
          subtext={`${crossSplitGroups.length} cross-split`}
        />
        <MetricCard
          label="Leakage Findings"
          value={leakageFindings.length}
          accentClass={
            leakageFindings.length > 0
              ? "text-rose-600 dark:text-rose-400"
              : "text-teal-600 dark:text-teal-400"
          }
          subtext="Cross-split overlap checks"
        />
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200 dark:border-slate-800 flex items-center gap-1 overflow-x-auto">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2.5 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap ${
              tab === t.id
                ? "border-indigo-600 text-indigo-600 dark:text-indigo-400"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            {t.label}
            {t.id === "issues" && ` (${findings.length})`}
            {t.id === "duplicates" && ` (${duplicates.length})`}
            {t.id === "leakage" && ` (${leakageFindings.length})`}
          </button>
        ))}
      </div>

      {/* Tab 1: Overview */}
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold mb-3">Issues by Severity</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={sevChartData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="severity" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Findings" radius={[6, 6, 0, 0]}>
                      {sevChartData.map((entry) => (
                        <Cell key={entry.severity} fill={SEV_COLORS[entry.severity]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold mb-3">Issues by Category</h3>
              {catChartData.length === 0 ? (
                <div className="h-56 flex items-center justify-center text-xs text-slate-500">
                  Zero issues found across all categories.
                </div>
              ) : (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={catChartData} layout="vertical" margin={{ left: 30 }}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                      <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                      <YAxis
                        type="category"
                        dataKey="category"
                        tick={{ fontSize: 11 }}
                        width={120}
                      />
                      <Tooltip />
                      <Bar dataKey="count" fill="#4f46e5" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {scan.format !== "unlabelled" && boxBucketData.length > 0 && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h3 className="text-sm font-semibold">Bounding Box Footprint Distribution</h3>
                  <p className="text-xs text-slate-500">
                    Box area relative to image canvas (helps choose anchor scales and input resolution)
                  </p>
                </div>
              </div>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={boxBucketData}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" name="Bounding Boxes" fill="#0d9488" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Detector Execution Summary */}
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">
              Detector Execution &amp; Versions
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
                  <tr>
                    <th className="py-2.5 px-4">Detector</th>
                    <th className="py-2.5 px-4">Version</th>
                    <th className="py-2.5 px-4">Status</th>
                    <th className="py-2.5 px-4 text-right">Issues</th>
                    <th className="py-2.5 px-4 text-right">Duration (ms)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {scan.detector_runs.map((d) => (
                    <tr key={d.detector_name}>
                      <td className="py-2.5 px-4 font-mono">{d.detector_name}</td>
                      <td className="py-2.5 px-4">v{d.detector_version}</td>
                      <td className="py-2.5 px-4 capitalize text-teal-600 dark:text-teal-400">
                        {d.status}
                      </td>
                      <td className="py-2.5 px-4 text-right tabular-nums font-medium">
                        {d.issues_count}
                      </td>
                      <td className="py-2.5 px-4 text-right tabular-nums">
                        {d.duration_ms.toFixed(1)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {scan.skipped_files.length > 0 && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
              <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">
                Skipped Files Recorded ({scan.skipped_files.length})
              </div>
              <div className="max-h-60 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                {scan.skipped_files.map((sf, idx) => (
                  <div key={idx} className="px-5 py-2.5 flex justify-between gap-4">
                    <code className="font-mono text-slate-800 dark:text-slate-200">
                      {sf.relative_path}
                    </code>
                    <span className="text-slate-500">{sf.reason}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="p-4 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-start gap-2.5 text-xs text-slate-600 dark:text-slate-400">
            <Info className="w-4 h-4 text-indigo-500 shrink-0 mt-0.5" />
            <div>
              <strong>Methodology &amp; Limitations:</strong> Deterministic findings (corrupted
              bitstreams, exact SHA-256 matches, out-of-range coordinates) reflect verified data
              checks. Heuristic signals (Laplacian blur score, brightness anomalies, perceptual pHash
              similarity, and class count imbalance) require human inspection and do not by themselves
              prove defective samples or dataset bias.
            </div>
          </div>
        </div>
      )}

      {/* Tab 2: Issues */}
      {tab === "issues" && (
        <div className="space-y-4">
          {/* Quick Triage Chips */}
          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                ["all", "All Findings"],
                ["critical", "Critical Only"],
                ["blur", "Blur & Quality"],
                ["boxes", "Annotation Rules"],
                ["dups", "Exact Duplicates"],
                ["leak", "Split Leakage"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => applyQuickTriage(key)}
                className="px-3 py-1 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:border-indigo-500 text-xs font-medium transition-colors"
              >
                {label}
              </button>
            ))}
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Filter className="w-3.5 h-3.5" />
              <span>Filter:</span>
            </div>
            <select
              value={sevFilter}
              onChange={(e) => setSevFilter(e.target.value)}
              aria-label="Filter by severity"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">All Severities</option>
              {["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"].map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <select
              value={detFilter}
              onChange={(e) => setDetFilter(e.target.value)}
              aria-label="Filter by detector"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">All Detectors</option>
              {detectorOptions.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
            <select
              value={splitFilter}
              onChange={(e) => setSplitFilter(e.target.value)}
              aria-label="Filter by split"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">All Splits</option>
              {splitOptions.map((sp) => (
                <option key={sp} value={sp}>
                  {sp}
                </option>
              ))}
            </select>
            <select
              value={classFilter}
              onChange={(e) => setClassFilter(e.target.value)}
              aria-label="Filter by class"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">All Classes</option>
              {classOptions.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <input
              type="search"
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
              placeholder="Search file path or title..."
              className="flex-1 min-w-[180px] px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
          </div>

          {filteredFindings.length === 0 ? (
            <EmptyState
              icon={<ShieldAlert className="w-5 h-5" />}
              title="No matching issues"
              description="No findings matched the current filter criteria."
            />
          ) : (
            <div className="space-y-2.5">
              {filteredFindings.map((f) => {
                const isOpen = expandedIssueId === f.id;
                const matchedImg = f.file_path ? imageByPath.get(f.file_path) : undefined;
                const previewPath = isImagePath(f.file_path)
                  ? f.file_path!
                  : f.sample_paths.find((p) => isImagePath(p));
                return (
                  <div
                    key={f.id}
                    className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() => setExpandedIssueId(isOpen ? null : f.id)}
                      className="w-full px-4 py-3 text-left flex items-start justify-between gap-4 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                    >
                      <div className="space-y-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <code className="text-[11px] text-slate-500">{f.issue_id}</code>
                          <SeverityBadge severity={f.severity} />
                          <CertaintyBadge certainty={f.certainty} />
                          <span className="text-sm font-semibold">{f.title}</span>
                        </div>
                        <div className="text-xs text-slate-500 flex flex-wrap gap-3">
                          {f.file_path && (
                            <span>
                              File: <code>{f.file_path}</code>
                            </span>
                          )}
                          {f.split && <span>Split: {f.split}</span>}
                          {f.class_name && <span>Class: {f.class_name}</span>}
                          <span>Detector: {f.detector_name}</span>
                        </div>
                      </div>
                      {isOpen ? (
                        <ChevronDown className="w-4 h-4 text-slate-400 shrink-0 mt-1" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-slate-400 shrink-0 mt-1" />
                      )}
                    </button>

                    {isOpen && (
                      <div className="px-4 pb-4 pt-3 border-t border-slate-100 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/60 grid md:grid-cols-3 gap-4 text-xs">
                        <div className="md:col-span-2 space-y-2.5">
                          <div>
                            <div className="font-semibold text-slate-700 dark:text-slate-200">
                              Description
                            </div>
                            <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                              {f.description}
                            </p>
                          </div>
                          <div>
                            <div className="font-semibold text-slate-700 dark:text-slate-200">
                              Why DataGate Flagged This
                            </div>
                            <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                              {f.why_flagged}
                            </p>
                          </div>
                          <div>
                            <div className="font-semibold text-slate-700 dark:text-slate-200">
                              Possible Consequences
                            </div>
                            <p className="mt-0.5 text-slate-600 dark:text-slate-400">
                              {f.possible_consequences}
                            </p>
                          </div>
                          <div>
                            <div className="font-semibold text-teal-700 dark:text-teal-400">
                              Suggested Next Step
                            </div>
                            <p className="mt-0.5 text-slate-700 dark:text-slate-300">
                              {f.recommended_next_step}
                            </p>
                          </div>
                          <div>
                            <div className="font-semibold text-slate-700 dark:text-slate-200">
                              Measurement / Evidence
                            </div>
                            <pre className="mt-1 p-2.5 rounded-lg bg-slate-900 text-slate-200 overflow-x-auto text-[11px]">
                              {JSON.stringify(f.evidence, null, 2)}
                            </pre>
                          </div>
                        </div>

                        <div className="space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-slate-700 dark:text-slate-200">
                              Visual Evidence Preview
                            </span>
                            {matchedImg && (
                              <button
                                type="button"
                                onClick={() => setInspectedImage(matchedImg)}
                                className="inline-flex items-center gap-1 text-[11px] text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                              >
                                <Maximize2 className="w-3 h-3" />
                                <span>Full Inspector</span>
                              </button>
                            )}
                          </div>
                          {previewPath ? (
                            <AnnotatedImagePreview
                              scanId={scan.id}
                              relativePath={previewPath}
                              boxes={matchedImg?.boxes || []}
                              className="w-full h-44"
                              unavailableReason={
                                f.title.includes("Zero-byte") || f.title.includes("Corrupted")
                                  ? "Corrupted / unreadable image"
                                  : undefined
                              }
                            />
                          ) : (
                            <div className="p-4 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 text-slate-400">
                              Non-image annotation/metadata record.
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Duplicates */}
      {tab === "duplicates" && (
        <div className="space-y-4">
          {duplicates.length === 0 ? (
            <EmptyState
              icon={<CopyCheck className="w-5 h-5" />}
              title="No exact or near-duplicate groups found"
              description="All inspected valid images have unique SHA-256 digests and pHash distances above the configured threshold."
            />
          ) : (
            duplicates.map((grp) => (
              <div
                key={grp.id}
                className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold uppercase ${
                        grp.group_type === "exact"
                          ? "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300"
                          : "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
                      }`}
                    >
                      {grp.group_type === "exact" ? "Exact SHA-256" : "Near-Duplicate (pHash)"}
                    </span>
                    {grp.is_cross_split && (
                      <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-600 text-white">
                        Cross-Split ({grp.splits_involved.join(", ")})
                      </span>
                    )}
                    <span className="text-xs text-slate-500">
                      {grp.member_count} images · Max Hamming {grp.max_hamming_distance} bits · Min
                      Similarity {(grp.min_similarity * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>
                {grp.group_type === "near" && (
                  <p className="text-xs text-slate-500">
                    Heuristic match: visually similar scenes or burst frames are not always true
                    duplicates. Review previews below before pruning.
                  </p>
                )}
                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {grp.members.map((m) => {
                    const matched = imageByPath.get(m.relative_path);
                    return (
                      <button
                        key={m.relative_path}
                        type="button"
                        onClick={() => matched && setInspectedImage(matched)}
                        className="text-left p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-indigo-400 bg-slate-50 dark:bg-slate-950 space-y-2 text-xs transition-colors"
                      >
                        <ImagePreview
                          scanId={scan.id}
                          relativePath={m.relative_path}
                          className="w-full h-28"
                        />
                        <div className="font-mono text-[11px] break-all">{m.relative_path}</div>
                        <div className="text-[11px] text-slate-500 flex justify-between">
                          <span>
                            {m.split} · {m.width && m.height ? `${m.width}x${m.height}` : "—"}
                          </span>
                          <span className="font-semibold">
                            {(m.similarity_to_anchor * 100).toFixed(1)}%
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Tab 4: Annotations */}
      {tab === "annotations" && (
        <div className="space-y-5">
          {distribution && distribution.totals_by_class.length > 0 && (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-4">
              <div>
                <h3 className="text-sm font-semibold">Class Annotation Distribution</h3>
                <p className="text-xs text-slate-500 mt-0.5">{distribution.disclaimer}</p>
              </div>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={distribution.totals_by_class}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="class_name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar
                      dataKey="annotation_count"
                      name="Annotations"
                      fill="#4f46e5"
                      radius={[6, 6, 0, 0]}
                    />
                    <Bar dataKey="image_count" name="Images" fill="#0d9488" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
                    <tr>
                      <th className="py-2 px-3">Split</th>
                      <th className="py-2 px-3">Class ID</th>
                      <th className="py-2 px-3">Class Name</th>
                      <th className="py-2 px-3 text-right">Images</th>
                      <th className="py-2 px-3 text-right">Annotations</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {distribution.items.map((row, i) => (
                      <tr key={i}>
                        <td className="py-2 px-3">{row.split}</td>
                        <td className="py-2 px-3 tabular-nums">{row.class_id}</td>
                        <td className="py-2 px-3 font-medium">{row.class_name}</td>
                        <td className="py-2 px-3 text-right tabular-nums">{row.image_count}</td>
                        <td className="py-2 px-3 text-right tabular-nums">
                          {row.annotation_count}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="text-sm font-semibold">
              Annotation Validation &amp; Anomaly Findings ({annotationFindings.length})
            </h3>
            {annotationFindings.length === 0 ? (
              <p className="text-xs text-slate-500">No annotation defects detected.</p>
            ) : (
              <div className="divide-y divide-slate-200 dark:divide-slate-800 text-xs">
                {annotationFindings.map((f) => (
                  <div key={f.id} className="py-3 space-y-1 flex items-start justify-between gap-4">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <SeverityBadge severity={f.severity} />
                        <CertaintyBadge certainty={f.certainty} />
                        <span className="font-semibold">{f.title}</span>
                      </div>
                      <p className="text-slate-600 dark:text-slate-400">{f.description}</p>
                      <p className="text-slate-500">Next step: {f.recommended_next_step}</p>
                    </div>
                    {f.file_path && imageByPath.get(f.file_path) && (
                      <button
                        type="button"
                        onClick={() => setInspectedImage(imageByPath.get(f.file_path!)!)}
                        className="shrink-0 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-[11px] font-medium"
                      >
                        Inspect Boxes
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 5: Leakage */}
      {tab === "leakage" && (
        <div className="space-y-4">
          <div className="p-4 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400">
            <strong>Leakage Evaluation Note:</strong> Exact SHA-256 matches across splits are
            deterministic duplicates. Perceptual near-duplicate matches and repeated image
            identifiers indicate leakage risk and warrant visual review, as sequential frames from
            fixed scenes can appear similar without constituting true split leakage.
          </div>

          {leakageFindings.length === 0 ? (
            <EmptyState
              icon={<CopyCheck className="w-5 h-5" />}
              title="No cross-split leakage findings"
              description="No exact duplicates, perceptual near-duplicates, or repeated image identifiers crossed named split boundaries."
            />
          ) : (
            <div className="space-y-3">
              {leakageFindings.map((f) => (
                <div
                  key={f.id}
                  className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 space-y-3"
                >
                  <div className="flex items-center gap-2 flex-wrap">
                    <SeverityBadge severity={f.severity} />
                    <CertaintyBadge certainty={f.certainty} />
                    <span className="text-sm font-semibold">{f.title}</span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-400">{f.description}</p>
                  {f.sample_paths.length > 0 && (
                    <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
                      {f.sample_paths.slice(0, 8).map((p) => (
                        <button
                          key={p}
                          type="button"
                          onClick={() => imageByPath.get(p) && setInspectedImage(imageByPath.get(p)!)}
                          className="text-left p-2 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-indigo-400 text-[11px] space-y-1.5"
                        >
                          <ImagePreview scanId={scan.id} relativePath={p} className="w-full h-24" />
                          <div className="font-mono break-all">{p}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 6: Images */}
      {tab === "images" && imagesData && (
        <div className="space-y-4">
          <div className="grid sm:grid-cols-4 gap-3">
            <MetricCard
              label="Mean Blur Score"
              value={imagesData.quality_summary.mean_blur_score ?? "—"}
              subtext={`Min ${imagesData.quality_summary.min_blur_score ?? "—"} · Max ${
                imagesData.quality_summary.max_blur_score ?? "—"
              }`}
            />
            <MetricCard
              label="Grayscale Images"
              value={imagesData.quality_summary.grayscale_count ?? 0}
            />
            <MetricCard
              label="Corrupted Images"
              value={imagesData.quality_summary.corrupted_count ?? 0}
            />
            <MetricCard label="Total Inspected" value={imagesData.total} />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            {resolutionBucketData.length > 0 && (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
                <h3 className="text-xs font-semibold mb-2">Image Resolution Distribution</h3>
                <div className="h-40">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={resolutionBucketData}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                      <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Images" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
            {blurBucketData.length > 0 && (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4">
                <h3 className="text-xs font-semibold mb-2">
                  Sharpness / Blur Score Distribution (Laplacian Var)
                </h3>
                <div className="h-40">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={blurBucketData}>
                      <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                      <XAxis dataKey="bucket" tick={{ fontSize: 10 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
                      <Tooltip />
                      <Bar dataKey="count" name="Images" fill="#0d9488" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-3">
            <input
              type="search"
              value={imgSearch}
              onChange={(e) => setImgSearch(e.target.value)}
              placeholder="Filter image paths..."
              className="flex-1 min-w-[180px] px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            />
            <select
              value={imgSplitFilter}
              onChange={(e) => setImgSplitFilter(e.target.value)}
              aria-label="Filter images by split"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="">All Splits</option>
              {imageSplitOptions.map((sp) => (
                <option key={sp} value={sp}>
                  {sp}
                </option>
              ))}
            </select>
            <select
              value={imgSortBy}
              onChange={(e) => setImgSortBy(e.target.value)}
              aria-label="Sort images"
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-950"
            >
              <option value="path">Sort: Path (A–Z)</option>
              <option value="blur_asc">Sort: Blurriest First</option>
              <option value="blur_desc">Sort: Sharpest First</option>
              <option value="size_desc">Sort: Largest File</option>
              <option value="annotations_desc">Sort: Most Annotations</option>
            </select>
            <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
              <input
                type="checkbox"
                checked={imgOnlyIssues}
                onChange={(e) => setImgOnlyIssues(e.target.checked)}
              />
              <span>Issues only</span>
            </label>
            <button
              type="button"
              onClick={() => setShowOverlayBoxes((v) => !v)}
              className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border text-xs font-medium ${
                showOverlayBoxes
                  ? "border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                  : "border-slate-200 dark:border-slate-700"
              }`}
            >
              <Eye className="w-3.5 h-3.5" />
              <span>Boxes</span>
            </button>
            <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 overflow-hidden">
              <button
                type="button"
                onClick={() => setImgViewMode("grid")}
                className={`p-1.5 ${
                  imgViewMode === "grid"
                    ? "bg-indigo-600 text-white"
                    : "bg-white dark:bg-slate-950 text-slate-500"
                }`}
                aria-label="Grid view"
              >
                <LayoutGrid className="w-3.5 h-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setImgViewMode("table")}
                className={`p-1.5 ${
                  imgViewMode === "table"
                    ? "bg-indigo-600 text-white"
                    : "bg-white dark:bg-slate-950 text-slate-500"
                }`}
                aria-label="Table view"
              >
                <List className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {imgViewMode === "grid" ? (
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
              {filteredImages.map((img) => {
                const isBlurry =
                  img.blur_score !== null &&
                  img.blur_score !== undefined &&
                  img.blur_score < blurThreshold;
                return (
                  <button
                    key={img.id}
                    type="button"
                    onClick={() => setInspectedImage(img)}
                    className="group text-left bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-indigo-500 rounded-xl p-2.5 transition-all hover:shadow-md space-y-2"
                  >
                    <AnnotatedImagePreview
                      scanId={scan.id}
                      relativePath={img.relative_path}
                      boxes={showOverlayBoxes ? img.boxes || [] : []}
                      showLabels={false}
                      className="w-full h-36"
                      unavailableReason={
                        img.is_corrupted
                          ? "Corrupted / unreadable"
                          : !img.is_valid
                          ? "Oversized / invalid"
                          : undefined
                      }
                    />
                    <div className="flex items-center justify-between gap-2 text-[11px]">
                      <span className="font-mono truncate text-slate-700 dark:text-slate-300">
                        {img.relative_path}
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] shrink-0">
                        {img.split}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500">
                      <span>
                        {img.width && img.height ? `${img.width}×${img.height}` : "—"} ·{" "}
                        {img.annotation_count} box{img.annotation_count === 1 ? "" : "es"}
                      </span>
                      <span
                        className={`tabular-nums font-medium ${
                          isBlurry ? "text-amber-600 dark:text-amber-400" : ""
                        }`}
                      >
                        {img.blur_score !== null && img.blur_score !== undefined
                          ? `Blur ${img.blur_score.toFixed(0)}`
                          : img.is_corrupted
                          ? "Corrupt"
                          : "—"}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          ) : (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
                  <tr>
                    <th className="py-2.5 px-3">Preview</th>
                    <th className="py-2.5 px-3">Relative Path</th>
                    <th className="py-2.5 px-3">Split</th>
                    <th className="py-2.5 px-3">Dimensions</th>
                    <th className="py-2.5 px-3 text-right">Size</th>
                    <th className="py-2.5 px-3 text-right">Blur Var</th>
                    <th className="py-2.5 px-3 text-right">Boxes</th>
                    <th className="py-2.5 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {filteredImages.map((img) => (
                    <tr
                      key={img.id}
                      onClick={() => setInspectedImage(img)}
                      className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40"
                    >
                      <td className="py-2 px-3">
                        <ImagePreview
                          scanId={scan.id}
                          relativePath={img.relative_path}
                          className="w-14 h-10"
                          unavailableReason={
                            img.is_corrupted
                              ? "Corrupt"
                              : !img.is_valid
                              ? "Invalid"
                              : undefined
                          }
                        />
                      </td>
                      <td className="py-2 px-3 font-mono text-[11px]">{img.relative_path}</td>
                      <td className="py-2 px-3">{img.split}</td>
                      <td className="py-2 px-3 tabular-nums">
                        {img.width && img.height ? `${img.width}x${img.height}` : "—"}
                      </td>
                      <td className="py-2 px-3 text-right tabular-nums">
                        {formatBytes(img.file_size_bytes)}
                      </td>
                      <td className="py-2 px-3 text-right tabular-nums">
                        {img.blur_score !== null && img.blur_score !== undefined
                          ? img.blur_score.toFixed(1)
                          : "—"}
                      </td>
                      <td className="py-2 px-3 text-right tabular-nums">{img.annotation_count}</td>
                      <td className="py-2 px-3">
                        {img.is_corrupted ? (
                          <span className="text-rose-600 font-semibold">Corrupted</span>
                        ) : !img.is_valid ? (
                          <span className="text-amber-600 font-semibold">Invalid/Oversized</span>
                        ) : (
                          <span className="text-teal-600 font-medium">Valid</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tab 7: Reports */}
      {tab === "reports" && (
        <div className="space-y-5">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-semibold">Export Reproducible Audit Reports</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Reports embed scan timestamps, detector versions, configuration, evidence, and
                methodology limitations.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {(["html", "json", "csv"] as const).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => handleGenerateReport(fmt)}
                  disabled={generatingFmt !== null}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-xs font-medium"
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Generate {fmt.toUpperCase()}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-4 text-xs">
            <div className="font-semibold mb-1">Equivalent CLI Command</div>
            <code className="block p-2.5 rounded-lg bg-slate-950 text-slate-200 font-mono overflow-x-auto">
              datagate report {scan.id} --format html
            </code>
          </div>

          {reports.length === 0 ? (
            <EmptyState
              icon={<FileText className="w-5 h-5" />}
              title="No reports exported for this scan yet"
              description="Click Generate HTML, JSON, or CSV above to build a downloadable report file."
            />
          ) : (
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-950 text-slate-500">
                  <tr>
                    <th className="py-2.5 px-4">Format</th>
                    <th className="py-2.5 px-4">File Path</th>
                    <th className="py-2.5 px-4 text-right">Size</th>
                    <th className="py-2.5 px-4">Created</th>
                    <th className="py-2.5 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {reports.map((rep) => (
                    <tr key={rep.id}>
                      <td className="py-2.5 px-4 uppercase font-semibold">{rep.format}</td>
                      <td className="py-2.5 px-4 font-mono text-[11px]">{rep.file_path}</td>
                      <td className="py-2.5 px-4 text-right">{formatBytes(rep.file_size_bytes)}</td>
                      <td className="py-2.5 px-4">{formatDateTime(rep.created_at)}</td>
                      <td className="py-2.5 px-4 text-right space-x-3">
                        {rep.format === "html" && (
                          <a
                            href={api.getReportUrl(rep.id, false)}
                            target="_blank"
                            rel="noreferrer"
                            className="text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                          >
                            View
                          </a>
                        )}
                        <a
                          href={api.getReportUrl(rep.id, true)}
                          className="text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
                        >
                          Download
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="text-xs text-slate-500">
            Want to compare this scan with another version?{" "}
            <Link
              to={`/app/comparisons?base=${scan.id}`}
              className="text-indigo-600 dark:text-indigo-400 hover:underline font-medium"
            >
              Open Dataset Comparisons →
            </Link>
          </div>
        </div>
      )}

      {inspectedImage && (
        <ImageInspectorModal
          scanId={scan.id}
          image={inspectedImage}
          findings={findings}
          blurThreshold={blurThreshold}
          onClose={() => setInspectedImage(null)}
        />
      )}
    </div>
  );
}
