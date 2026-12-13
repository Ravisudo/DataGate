export type DatasetFormat = "yolo" | "coco" | "unlabelled";
export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "INFO";
export type Certainty = "DETERMINISTIC" | "HEURISTIC" | "REVIEW_RECOMMENDED";
export type ScanStatus = "pending" | "running" | "completed" | "cancelled" | "failed";

export interface HealthResponse {
  status: string;
  product: string;
  version: string;
  engine: string;
  local_mode: boolean;
  telemetry_enabled: boolean;
  database_ready: boolean;
}

export interface InspectPathResponse {
  valid: boolean;
  root_path: string;
  suggested_format: DatasetFormat;
  sample_image_count: number;
  sample_txt_count: number;
  json_files: string[];
  yaml_files: string[];
  detected_splits: string[];
  inspection_truncated: boolean;
}

export interface DirectoryPickerResponse {
  selected: boolean;
  path?: string | null;
  cancelled: boolean;
  message?: string | null;
}

export interface SampleDatasetInfo {
  name: string;
  path: string;
  format: DatasetFormat;
  description: string;
}

export interface DetectorMeta {
  name: string;
  version: string;
  category: string;
  description: string;
}

export interface ScanSummary {
  id: string;
  dataset_id: string;
  name: string;
  status: ScanStatus;
  format: DatasetFormat;
  root_path: string;
  dataset_exists_on_disk: boolean;
  started_at: string;
  completed_at?: string | null;
  duration_seconds: number;
  total_files: number;
  files_processed: number;
  skipped_files_count: number;
  total_images: number;
  valid_images: number;
  corrupted_images: number;
  total_annotations: number;
  total_issues: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  info_count: number;
  quality_score?: number | null;
  engine_version: string;
}

export interface DetectorRun {
  detector_name: string;
  detector_version: string;
  status: string;
  issues_count: number;
  duration_ms: number;
  summary: Record<string, unknown>;
}

export interface ScanDetail extends ScanSummary {
  config: Record<string, unknown>;
  summary: Record<string, unknown>;
  error_message?: string | null;
  detector_runs: DetectorRun[];
  skipped_files: Array<{
    relative_path: string;
    reason: string;
    file_size_bytes: number;
  }>;
}

export interface ScanProgress {
  scan_id: string;
  status: ScanStatus;
  current_stage: string;
  current_detector: string;
  files_processed: number;
  total_files: number;
  progress_pct: number;
  elapsed_seconds: number;
  issues_found: number;
  skipped_count: number;
  severity_counts: Record<string, number>;
  updated_at?: string | null;
}

export interface Finding {
  id: number;
  issue_id: string;
  detector_name: string;
  detector_version: string;
  category: string;
  severity: Severity;
  certainty: Certainty;
  title: string;
  description: string;
  file_path?: string | null;
  split?: string | null;
  class_name?: string | null;
  evidence: Record<string, unknown>;
  why_flagged: string;
  possible_consequences: string;
  recommended_next_step: string;
  sample_paths: string[];
}

export interface FindingsListResponse {
  total: number;
  limit: number;
  offset: number;
  items: Finding[];
}

export interface DuplicateGroupMember {
  scanned_image_id?: string | null;
  relative_path: string;
  split: string;
  sha256?: string | null;
  phash?: string | null;
  hamming_distance_to_anchor: number;
  similarity_to_anchor: number;
  file_size_bytes: number;
  width?: number | null;
  height?: number | null;
}

export interface DuplicateGroup {
  id: string;
  group_type: "exact" | "near";
  signature: string;
  max_hamming_distance: number;
  min_similarity: number;
  splits_involved: string[];
  is_cross_split: boolean;
  member_count: number;
  members: DuplicateGroupMember[];
}

export interface ClassDistributionResponse {
  items: Array<{
    split: string;
    class_id: number;
    class_name: string;
    image_count: number;
    annotation_count: number;
  }>;
  totals_by_class: Array<{
    class_id: number;
    class_name: string;
    image_count: number;
    annotation_count: number;
  }>;
  totals_by_split: Array<{
    split: string;
    image_count: number;
    annotation_count: number;
  }>;
  disclaimer: string;
}

export interface ScannedImageBox {
  class_id?: number | null;
  class_name: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  area_ratio?: number | null;
  valid: boolean;
  error?: string | null;
}

export interface ScannedImage {
  id: string;
  relative_path: string;
  split: string;
  file_size_bytes: number;
  width?: number | null;
  height?: number | null;
  aspect_ratio?: number | null;
  format_name?: string | null;
  color_mode?: string | null;
  is_grayscale: boolean;
  mean_r?: number | null;
  mean_g?: number | null;
  mean_b?: number | null;
  std_brightness?: number | null;
  blur_score?: number | null;
  sha256?: string | null;
  phash?: string | null;
  is_corrupted: boolean;
  is_valid: boolean;
  annotation_count: number;
  labels: string[];
  boxes?: ScannedImageBox[];
}

export interface ScannedImagesResponse {
  total: number;
  limit: number;
  offset: number;
  items: ScannedImage[];
  quality_summary: {
    resolution_buckets?: Record<string, number>;
    blur_buckets?: Record<string, number>;
    mean_blur_score?: number | null;
    min_blur_score?: number | null;
    max_blur_score?: number | null;
    grayscale_count?: number;
    corrupted_count?: number;
  };
}

export interface DatasetItem {
  id: string;
  name: string;
  root_path: string;
  format: DatasetFormat;
  exists_on_disk: boolean;
  created_at: string;
  last_scan_at?: string | null;
  total_scans: number;
  latest_scan_id?: string | null;
  latest_status?: ScanStatus | null;
  latest_quality_score?: number | null;
  latest_total_images?: number | null;
  latest_total_issues?: number | null;
}

export interface ComparisonSummary {
  base_scan: {
    id: string;
    name: string;
    version: string;
    started_at: string;
    total_images: number;
    total_annotations: number;
    total_issues: number;
    quality_score?: number | null;
    total_size_bytes: number;
    mean_blur_score?: number | null;
    corrupted_images: number;
  };
  target_scan: {
    id: string;
    name: string;
    version: string;
    started_at: string;
    total_images: number;
    total_annotations: number;
    total_issues: number;
    quality_score?: number | null;
    total_size_bytes: number;
    mean_blur_score?: number | null;
    corrupted_images: number;
  };
  deltas: {
    images_delta: number;
    annotations_delta: number;
    issues_delta: number;
    size_bytes_delta: number;
    quality_score_delta?: number | null;
    corrupted_images_delta: number;
    mean_blur_delta?: number | null;
  };
  added_images_count: number;
  added_images: string[];
  removed_images_count: number;
  removed_images: string[];
  changed_hashes_count: number;
  changed_hashes: Array<{
    relative_path: string;
    base_sha256: string;
    target_sha256: string;
  }>;
  changed_annotations_count: number;
  changed_annotations: Array<{
    relative_path: string;
    base_annotation_count: number;
    target_annotation_count: number;
    base_labels: string[];
    target_labels: string[];
  }>;
  new_issues_count: number;
  new_issues: Array<Record<string, unknown>>;
  resolved_issues_count: number;
  resolved_issues: Array<Record<string, unknown>>;
  duplicate_groups_delta: {
    base_exact: number;
    target_exact: number;
    exact_delta: number;
    base_near: number;
    target_near: number;
    near_delta: number;
  };
  class_distribution_changes: Array<{
    class_name: string;
    base_annotations: number;
    target_annotations: number;
    delta: number;
  }>;
}

export interface ComparisonResponse {
  id: string;
  base_scan_id: string;
  target_scan_id: string;
  created_at: string;
  summary: ComparisonSummary;
}

export interface ReportItem {
  id: string;
  scan_id: string;
  scan_name?: string | null;
  format: "html" | "json" | "csv";
  file_path: string;
  file_size_bytes: number;
  created_at: string;
}

export interface SettingsPayload {
  default_workers: number;
  default_phash_threshold: number;
  default_blur_threshold: number;
  default_min_width: number;
  default_min_height: number;
  default_max_aspect_ratio: number;
  max_file_size_mb: number;
  default_dataset_format: DatasetFormat;
  reports_dir: string;
  use_hash_cache: boolean;
  local_only_privacy_acknowledged: boolean;
  telemetry_enabled: boolean;
  theme: "light" | "dark";
  app_version: string;
  engine_version: string;
}

export interface DashboardSummary {
  total_datasets: number;
  total_scans: number;
  completed_scans: number;
  active_scans: number;
  total_issues_across_latest: number;
  critical_issues_across_latest: number;
  recent_scans: ScanSummary[];
  recent_reports: ReportItem[];
  quality_trend: Array<{
    scan_id: string;
    name: string;
    started_at: string;
    quality_score?: number | null;
    total_issues: number;
    critical_count: number;
  }>;
}

export interface CreateScanPayload {
  dataset_path: string;
  scan_name?: string;
  dataset_format: DatasetFormat;
  enabled_detectors?: string[];
  split_folders?: Record<string, string>;
  class_names?: Record<number, string>;
  coco_annotation_files?: string[];
  workers?: number;
  phash_max_distance?: number;
  blur_laplacian_threshold?: number;
  min_width?: number;
  min_height?: number;
  max_aspect_ratio?: number;
  max_file_size_mb?: number;
  min_bbox_area_ratio?: number;
  max_bbox_area_ratio?: number;
  imbalance_ratio_threshold?: number;
  use_hash_cache?: boolean;
}
