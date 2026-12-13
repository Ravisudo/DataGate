import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CopyCheck,
  FileCheck2,
  FolderSearch,
  GitCompare,
  HardDrive,
  Lock,
  ScanLine,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { DataGateLogo } from "../layouts/AppLayout";

const DEMO_FINDINGS = [
  {
    id: "LEAK-0001",
    severity: "CRITICAL",
    certainty: "DETERMINISTIC",
    title: "Cross-split exact duplicate leakage (train, val)",
    file: "train/images/frame_0142.jpg",
    evidence: "SHA-256 9f3c2a1b8e... appears identically in train and val splits.",
  },
  {
    id: "INT-0002",
    severity: "CRITICAL",
    certainty: "DETERMINISTIC",
    title: "Corrupted or unreadable image file",
    file: "train/images/cam03_0098.jpg",
    evidence: "Truncated JPEG bitstream failed Pillow full pixel decode.",
  },
  {
    id: "ANN-VAL-0004",
    severity: "HIGH",
    certainty: "DETERMINISTIC",
    title: "Out-of-range YOLO normalized coordinates",
    file: "val/labels/frame_0031.txt",
    evidence: "Line 3 x_center=1.24 exceeds allowed [0.0, 1.0] bounds.",
  },
  {
    id: "QUAL-0007",
    severity: "MEDIUM",
    certainty: "HEURISTIC",
    title: "Possible blurry or low-detail image (heuristic)",
    file: "test/images/frame_0211.jpg",
    evidence: "Laplacian variance = 38.4 (below configured threshold 100.0). Review visually.",
  },
];

const FAQS = [
  {
    q: "Does DataGate upload my training images to the cloud?",
    a: "No. Release 1 operates strictly locally on 127.0.0.1. Dataset files stay on your disk, scans run read-only, and zero telemetry is enabled.",
  },
  {
    q: "Does DataGate modify, rename, or delete my dataset files?",
    a: "Never. All discovery, hashing, image decoding, and annotation checks are strictly read-only. Only metadata, hashes, and audit reports are stored in your local workspace.",
  },
  {
    q: "Can DataGate guarantee my model will train accurately?",
    a: "No tool can guarantee model convergence or semantic label truth. DataGate identifies detectable file corruption, duplicate/leakage overlap, structural annotation defects, and heuristic quality signals for human review.",
  },
  {
    q: "Do I need a GPU to run DataGate?",
    a: "No. All detectors use CPU-friendly algorithms (streaming SHA-256, 2D-DCT perceptual hashing, OpenCV Laplacian variance, Pillow verification, and deterministic parsers) designed for standard laptops.",
  },
];

export function LandingPage() {
  const [demoTab, setDemoTab] = useState<"findings" | "inspector" | "duplicates" | "distribution">(
    "findings"
  );
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-30 bg-white/90 dark:bg-slate-950/90 backdrop-blur border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="bg-slate-950 p-1 rounded-lg">
              <DataGateLogo compact />
            </div>
            <span className="font-semibold text-base tracking-tight">DataGate</span>
            <span className="hidden sm:inline-block text-[11px] px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800 font-medium">
              Local Beta v0.1
            </span>
          </div>

          <nav className="hidden md:flex items-center gap-6 text-sm text-slate-600 dark:text-slate-300">
            <a href="#problems-detected" className="hover:text-slate-900 dark:hover:text-white">
              Problems Detected
            </a>
            <a href="#how-it-works" className="hover:text-slate-900 dark:hover:text-white">
              How It Works
            </a>
            <a href="#security" className="hover:text-slate-900 dark:hover:text-white">
              Local Security
            </a>
            <a href="#formats" className="hover:text-slate-900 dark:hover:text-white">
              Formats
            </a>
            <a href="#pricing" className="hover:text-slate-900 dark:hover:text-white">
              Plans
            </a>
            <a href="#faq" className="hover:text-slate-900 dark:hover:text-white">
              FAQ
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/app"
              className="text-sm font-medium text-slate-700 dark:text-slate-200 hover:text-indigo-600 px-3 py-1.5"
            >
              Dashboard
            </Link>
            <Link
              to="/app/scans/new"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium shadow-sm transition-colors"
            >
              <span>Start a Free Scan</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* 1. Hero */}
      <section className="relative pt-16 pb-14 px-4 sm:px-6 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/40 overflow-hidden">
        <div
          className="absolute inset-0 pointer-events-none opacity-45 dark:opacity-20"
          style={{
            backgroundImage: "radial-gradient(#cbd5e1 1px, transparent 1px)",
            backgroundSize: "24px 24px",
          }}
        />
        <div className="relative max-w-5xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-medium text-slate-700 dark:text-slate-300 mb-6">
            <ShieldCheck className="w-3.5 h-3.5 text-teal-600 dark:text-teal-400" />
            <span>Local-First AI Dataset Quality-Control Infrastructure · CPU-Only</span>
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-slate-900 dark:text-white leading-tight">
            Find data problems before they become AI problems.
          </h1>
          <p className="mt-5 text-lg text-slate-600 dark:text-slate-300 max-w-3xl mx-auto">
            DataGate helps machine-learning teams audit datasets, detect quality issues and validate
            AI training data before it enters production.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/app/scans/new"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm shadow-sm transition-colors"
            >
              <span>Start a Free Scan</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
            <a
              href="#problems-detected"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-800 dark:text-slate-200 font-medium text-sm transition-colors"
            >
              <span>Explore Features</span>
            </a>
          </div>
          <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
            Supports YOLO, COCO JSON, and unlabelled image folders on Windows, macOS, and Linux.
          </p>
        </div>

        {/* 2. Product Demonstration (Explicitly Labelled Demo Preview) */}
        <div className="relative max-w-5xl mx-auto mt-12">
          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-xl overflow-hidden">
            <div className="px-4 py-3 bg-slate-900 text-slate-200 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800">
              <div className="flex items-center gap-2 text-xs font-medium">
                <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                  Demonstration Preview — Sample Audit Report Data
                </span>
                <span className="text-slate-400 hidden sm:inline">
                  Illustrative findings from a synthetic YOLO inspection
                </span>
              </div>
              <div className="flex items-center gap-1 bg-slate-800 p-1 rounded-lg text-xs">
                {(
                  [
                    ["findings", "Sample Findings"],
                    ["inspector", "Box Inspector"],
                    ["duplicates", "Duplicates & Leakage"],
                    ["distribution", "Class Distribution"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setDemoTab(key)}
                    className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                      demoTab === key
                        ? "bg-indigo-600 text-white"
                        : "text-slate-300 hover:text-white"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="p-5">
              {demoTab === "findings" && (
                <div className="space-y-2.5">
                  {DEMO_FINDINGS.map((f) => (
                    <div
                      key={f.id}
                      className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <code className="text-xs font-mono text-slate-500">{f.id}</code>
                          <span
                            className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                              f.severity === "CRITICAL"
                                ? "bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300"
                                : f.severity === "HIGH"
                                ? "bg-orange-100 text-orange-700 dark:bg-orange-950 dark:text-orange-300"
                                : "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
                            }`}
                          >
                            {f.severity}
                          </span>
                          <span className="text-[11px] px-1.5 py-0.5 rounded bg-slate-200/70 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                            {f.certainty}
                          </span>
                          <span className="text-sm font-medium">{f.title}</span>
                        </div>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          File: <code>{f.file}</code> — {f.evidence}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {demoTab === "inspector" && (
                <div className="grid md:grid-cols-5 gap-4 items-center">
                  <div className="md:col-span-3 rounded-xl bg-slate-950 border border-slate-800 p-3">
                    <svg viewBox="0 0 400 220" className="w-full h-48 rounded-lg bg-slate-900">
                      <rect x="0" y="150" width="400" height="70" fill="#1e293b" />
                      <line x1="0" y1="150" x2="400" y2="150" stroke="#334155" strokeWidth="2" />
                      <rect x="42" y="88" width="110" height="78" rx="4" fill="#10b981" fillOpacity="0.14" stroke="#10b981" strokeWidth="2" />
                      <text x="46" y="83" fill="#34d399" fontSize="10" fontWeight="bold">vehicle (valid)</text>
                      <rect x="205" y="102" width="54" height="74" rx="4" fill="#6366f1" fillOpacity="0.16" stroke="#6366f1" strokeWidth="2" />
                      <text x="208" y="97" fill="#a5b4fc" fontSize="10" fontWeight="bold">pedestrian (valid)</text>
                      <rect x="332" y="72" width="84" height="62" rx="4" fill="#f43f5e" fillOpacity="0.2" stroke="#f43f5e" strokeWidth="2" strokeDasharray="5 3" />
                      <text x="292" y="65" fill="#fb7185" fontSize="10" fontWeight="bold">out-of-bounds box !</text>
                    </svg>
                  </div>
                  <div className="md:col-span-2 space-y-2.5 text-xs">
                    <div className="font-semibold text-sm">Interactive Sample &amp; Box Inspector</div>
                    <p className="text-slate-500 dark:text-slate-400">
                      Inspect parsed YOLO &amp; COCO bounding boxes overlaid directly on local image
                      thumbnails, alongside Laplacian sharpness, RGB distributions, and SHA-256 / pHash
                      fingerprints.
                    </p>
                    <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-1 font-mono text-[11px]">
                      <div>Sharpness: 214.8 Laplacian Var</div>
                      <div>Resolution: 640 × 480 px (4:3)</div>
                      <div className="text-rose-600 dark:text-rose-400">1 box overflows canvas x &gt; 1.0</div>
                    </div>
                  </div>
                </div>
              )}

              {demoTab === "duplicates" && (
                <div className="grid sm:grid-cols-2 gap-4 text-sm">
                  <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800">
                    <div className="text-xs uppercase font-semibold text-rose-600 dark:text-rose-400">
                      Exact SHA-256 Cross-Split Group
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Identical byte digest <code>9f3c2a1b8e4d...</code> detected in both{" "}
                      <code>train</code> and <code>val</code>.
                    </p>
                    <ul className="mt-3 text-xs font-mono space-y-1 text-slate-700 dark:text-slate-300">
                      <li>• train/images/frame_0142.jpg (640x480)</li>
                      <li>• val/images/frame_0142_copy.jpg (640x480)</li>
                    </ul>
                  </div>
                  <div className="p-4 rounded-lg border border-slate-200 dark:border-slate-800">
                    <div className="text-xs uppercase font-semibold text-amber-600 dark:text-amber-400">
                      Near-Duplicate Perceptual Cluster (pHash)
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Hamming distance 3/64 bits (95.3% similarity heuristic — human review recommended).
                    </p>
                    <ul className="mt-3 text-xs font-mono space-y-1 text-slate-700 dark:text-slate-300">
                      <li>• train/images/cam_01_a.png</li>
                      <li>• test/images/cam_01_reencoded.jpg</li>
                    </ul>
                  </div>
                </div>
              )}

              {demoTab === "distribution" && (
                <div className="space-y-3 text-sm">
                  <p className="text-xs text-slate-500">
                    Sample split distribution check (demonstration values). DataGate measures label
                    counts across splits without claiming demographic or domain bias solely from unequal counts.
                  </p>
                  <div className="grid sm:grid-cols-3 gap-3">
                    {[
                      ["vehicle", "1,420 train / 310 val / 290 test", "Present in all splits"],
                      ["pedestrian", "410 train / 95 val / 88 test", "Present in all splits"],
                      ["cyclist", "64 train / 0 val / 12 test", "Missing in val split"],
                    ].map(([cls, counts, note]) => (
                      <div
                        key={cls}
                        className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800"
                      >
                        <div className="font-semibold">{cls}</div>
                        <div className="text-xs text-slate-500 mt-1">{counts}</div>
                        <div className="text-xs text-indigo-600 dark:text-indigo-400 mt-1.5 font-medium">
                          {note}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* 3. Dataset Problems Detected */}
      <section id="problems-detected" className="py-16 px-4 sm:px-6 max-w-7xl mx-auto">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight">Dataset problems detected automatically</h2>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
            Every detector returns structured evidence, certainty classification (Deterministic vs.
            Heuristic), and concrete remediation steps.
          </p>
        </div>
        <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              icon: <AlertTriangle className="w-5 h-5 text-rose-500" />,
              title: "File Integrity & Corruption",
              desc: "Zero-byte images, truncated bitstreams, decompression bombs, oversized files, missing images, and unsafe symlinks.",
            },
            {
              icon: <CopyCheck className="w-5 h-5 text-indigo-500" />,
              title: "Exact & Near Duplicates",
              desc: "Streaming SHA-256 byte matching plus 64-bit 2D-DCT perceptual hashing (pHash) with configurable Hamming thresholds.",
            },
            {
              icon: <FileCheck2 className="w-5 h-5 text-orange-500" />,
              title: "YOLO & COCO Validation",
              desc: "Out-of-range coordinates, zero-area boxes, malformed lines/JSON, orphan labels, empty files, and unmapped classes.",
            },
            {
              icon: <ScanLine className="w-5 h-5 text-amber-500" />,
              title: "Cross-Split Leakage",
              desc: "Flags identical SHA-256 hashes, perceptual overlap, and repeated identifiers crossing train/val/test boundaries.",
            },
            {
              icon: <FolderSearch className="w-5 h-5 text-sky-500" />,
              title: "Image Quality Heuristics",
              desc: "Resolution bounds, extreme aspect ratios, channel/grayscale checks, and Laplacian variance blur indicators.",
            },
            {
              icon: <CheckCircle2 className="w-5 h-5 text-teal-500" />,
              title: "Class & Split Distribution",
              desc: "Per-split example and annotation counts, imbalance ratios, and classes absent from train/val/test.",
            },
            {
              icon: <GitCompare className="w-5 h-5 text-violet-500" />,
              title: "Version Comparison",
              desc: "Diff two completed scans to inspect added/removed images, changed hashes, resolved issues, and new regressions.",
            },
            {
              icon: <Terminal className="w-5 h-5 text-slate-600 dark:text-slate-300" />,
              title: "CLI & Audit Reports",
              desc: "Export self-contained HTML, structured JSON, and formula-safe CSV reports from both the UI and `datagate` CLI.",
            },
          ].map((item) => (
            <div
              key={item.title}
              className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 shadow-sm"
            >
              <div className="mb-3">{item.icon}</div>
              <h3 className="font-semibold text-sm">{item.title}</h3>
              <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                {item.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* 4. How DataGate Works & 5. Developer Workflow */}
      <section
        id="how-it-works"
        className="py-14 px-4 sm:px-6 bg-white dark:bg-slate-900/50 border-y border-slate-200 dark:border-slate-800"
      >
        <div className="max-w-7xl mx-auto grid lg:grid-cols-2 gap-10 items-start">
          <div>
            <h2 className="text-2xl font-bold tracking-tight">How DataGate works</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              A single shared Python scanning engine powers both the local web console and the CLI.
            </p>
            <ol className="mt-6 space-y-4">
              {[
                [
                  "1. Safe Read-Only Discovery",
                  "Walks your local dataset folder without following escaping symlinks, respects decompression limits, and infers splits.",
                ],
                [
                  "2. Streaming Image & Hash Inspection",
                  "Computes chunked SHA-256 digests, 64-bit pHashes, dimensions, color stats, and Laplacian blur scores in bounded worker pools.",
                ],
                [
                  "3. Format Parsing & Modular Detectors",
                  "Parses YOLO or COCO schemas and runs deterministic integrity, annotation, distribution, and leakage detectors.",
                ],
                [
                  "4. Evidence Inspection & Export",
                  "Review findings with thumbnails and exact coordinates, compare dataset versions, and export HTML/JSON/CSV reports.",
                ],
              ].map(([stepTitle, stepDesc]) => (
                <li
                  key={stepTitle}
                  className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-950/50"
                >
                  <div className="font-semibold text-sm">{stepTitle}</div>
                  <div className="mt-1 text-xs text-slate-600 dark:text-slate-400">{stepDesc}</div>
                </li>
              ))}
            </ol>
          </div>

          <div>
            <h2 className="text-2xl font-bold tracking-tight">Built for real developer workflows</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              Run interactive audits in the browser or script automated quality checks from your terminal.
            </p>
            <div className="mt-6 rounded-xl bg-slate-950 text-slate-200 p-5 font-mono text-xs space-y-3 border border-slate-800">
              <div className="text-slate-400"># Check local environment readiness</div>
              <div>$ datagate doctor</div>
              <div className="text-slate-400 pt-2"># Scan a YOLO dataset and export HTML + JSON reports</div>
              <div>$ datagate scan "D:\datasets\road_objects" --format yolo --output ./reports --report-format all</div>
              <div className="text-slate-400 pt-2"># Fail CI/automation when CRITICAL defects exist</div>
              <div>$ datagate scan "D:\datasets\coco_v2" --format coco --fail-on-critical</div>
              <div className="text-slate-400 pt-2"># Launch local web interface &amp; API on 127.0.0.1:8420</div>
              <div>$ datagate serve --open-browser</div>
            </div>
          </div>
        </div>
      </section>

      {/* 6. Security & 7. Supported Formats */}
      <section id="security" className="py-16 px-4 sm:px-6 max-w-7xl mx-auto grid lg:grid-cols-2 gap-8">
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <div className="flex items-center gap-2 text-teal-600 dark:text-teal-400 text-xs font-semibold uppercase tracking-wider">
            <Lock className="w-4 h-4" />
            <span>Local-First Privacy &amp; Security</span>
          </div>
          <h3 className="mt-2 text-xl font-bold">Your datasets never leave your machine</h3>
          <ul className="mt-4 space-y-2.5 text-sm text-slate-600 dark:text-slate-400">
            <li>• Service binds strictly to <code>127.0.0.1</code> with localhost Host/Origin guards.</li>
            <li>• Read-only dataset access: DataGate never edits, renames, or deletes source files.</li>
            <li>• Path-traversal &amp; symlink-escape checks block reads outside selected dataset folders.</li>
            <li>• Pillow pixel limits &amp; byte caps protect against malformed or bomb images.</li>
            <li>• Zero telemetry and zero third-party model/API uploads in Release 1.</li>
          </ul>
        </div>

        <div id="formats" className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-6">
          <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400 text-xs font-semibold uppercase tracking-wider">
            <HardDrive className="w-4 h-4" />
            <span>Supported Dataset Formats</span>
          </div>
          <h3 className="mt-2 text-xl font-bold">Release 1 image formats &amp; roadmap</h3>
          <div className="mt-4 space-y-3 text-sm">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">Image Files (Supported Now)</div>
              <div className="text-xs text-slate-500 mt-0.5">
                JPG / JPEG, PNG, and WEBP inside directory-based train/val/test or flat layouts.
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">Annotation Formats (Supported Now)</div>
              <div className="text-xs text-slate-500 mt-0.5">
                YOLO Object Detection (.txt + data.yaml / classes.txt), COCO JSON Object Detection, and Unlabelled datasets.
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <div className="font-semibold">Extensible Architecture (Future Releases)</div>
              <div className="text-xs text-slate-500 mt-0.5">
                Modular parser registry prepared for Segmentation Masks, Audio, Video, Document OCR, and Multimodal datasets.
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 8. Pricing Hypotheses */}
      <section
        id="pricing"
        className="py-16 px-4 sm:px-6 bg-white dark:bg-slate-900/50 border-y border-slate-200 dark:border-slate-800"
      >
        <div className="max-w-7xl mx-auto">
          <div className="max-w-2xl">
            <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              Pricing Hypotheses (Validation Roadmap)
            </span>
            <h2 className="mt-1 text-2xl font-bold tracking-tight">
              Free local Release 1 MVP — planned commercial tiers
            </h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">
              Release 1 runs completely free and locally with no billing integration. The tiers below
              represent future commercial packaging hypotheses.
            </p>
          </div>
          <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                name: "Community",
                tag: "Available Now (Local MVP)",
                features: ["Local CPU scanning", "YOLO, COCO & Unlabelled", "HTML/JSON/CSV reports", "CLI & Local Web UI"],
              },
              {
                name: "Developer",
                tag: "Planned Hypothesis",
                features: ["GitHub Actions CI quality gates", "Scheduled local/repo checks", "Extended detector packs", "Version diff history"],
              },
              {
                name: "Team",
                tag: "Planned Hypothesis",
                features: ["Shared team audit workspace", "Review assignments & sign-off", "Role-based permissions", "Workflow webhooks"],
              },
              {
                name: "Enterprise",
                tag: "Planned Hypothesis",
                features: ["Private VPC / air-gapped deploy", "Custom validation rule packs", "Compliance audit retention", "Training pipeline connectors"],
              },
            ].map((tier) => (
              <div
                key={tier.name}
                className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl p-5 flex flex-col justify-between"
              >
                <div>
                  <div className="text-base font-bold">{tier.name}</div>
                  <div className="text-xs text-indigo-600 dark:text-indigo-400 font-medium mt-0.5">
                    {tier.tag}
                  </div>
                  <ul className="mt-4 space-y-2 text-xs text-slate-600 dark:text-slate-400">
                    {tier.features.map((feat) => (
                      <li key={feat}>• {feat}</li>
                    ))}
                  </ul>
                </div>
                <Link
                  to="/app/scans/new"
                  className="mt-5 inline-flex justify-center items-center px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium"
                >
                  Use Local MVP Free
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 9. FAQ */}
      <section id="faq" className="py-16 px-4 sm:px-6 max-w-4xl mx-auto">
        <h2 className="text-2xl font-bold tracking-tight text-center">Frequently asked questions</h2>
        <div className="mt-8 space-y-3">
          {FAQS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div
                key={item.q}
                className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full px-5 py-4 text-left flex items-center justify-between gap-4 font-medium text-sm"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`w-4 h-4 text-slate-400 transition-transform ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {isOpen && (
                  <div className="px-5 pb-4 text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* 10. Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 py-8 px-4 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <div>
            <strong className="text-slate-800 dark:text-slate-200">DataGate</strong> — Find data
            problems before they become AI problems. Local-first MIT open-source edition.
          </div>
          <div className="flex items-center gap-5">
            <Link to="/app" className="hover:text-slate-800 dark:hover:text-slate-200">
              Overview
            </Link>
            <Link to="/app/scans/new" className="hover:text-slate-800 dark:hover:text-slate-200">
              Start Scan
            </Link>
            <Link to="/app/docs" className="hover:text-slate-800 dark:hover:text-slate-200">
              Documentation
            </Link>
            <Link to="/app/settings" className="hover:text-slate-800 dark:hover:text-slate-200">
              Privacy &amp; Settings
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
