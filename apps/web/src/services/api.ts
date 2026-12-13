import type {
  ClassDistributionResponse,
  ComparisonResponse,
  CreateScanPayload,
  DashboardSummary,
  DatasetItem,
  DetectorMeta,
  DirectoryPickerResponse,
  DuplicateGroup,
  FindingsListResponse,
  HealthResponse,
  InspectPathResponse,
  ReportItem,
  SampleDatasetInfo,
  ScanDetail,
  ScanProgress,
  ScanSummary,
  ScannedImagesResponse,
  SettingsPayload,
} from "../types/api";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status = 500, code = "api_error") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

let cachedSessionToken: string | null = null;

async function ensureSessionToken(): Promise<string | null> {
  if (cachedSessionToken) return cachedSessionToken;
  try {
    const res = await fetch("/api/auth/session", { method: "GET" });
    if (!res.ok) return null;
    const data = (await res.json()) as { session_token?: string };
    cachedSessionToken = data.session_token ?? null;
    return cachedSessionToken;
  } catch {
    return null;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers: Record<string, string> = {
    "X-DataGate-Request": "web-ui",
    ...(init.headers as Record<string, string> | undefined),
  };

  if (init.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  if (method !== "GET" && method !== "HEAD") {
    const token = await ensureSessionToken();
    if (token) {
      headers["X-DataGate-Token"] = token;
    }
  }

  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed with HTTP ${res.status}`;
    let code = "api_error";
    try {
      const payload = await res.json();
      if (typeof payload.detail === "string") {
        detail = payload.detail;
      } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        detail = payload.detail.map((d: { msg?: string }) => d.msg || "").filter(Boolean).join("; ");
      }
      if (typeof payload.error === "string") {
        code = payload.error;
      }
    } catch {
      // Fallback to HTTP status text
    }
    throw new ApiError(detail, res.status, code);
  }
  return (await res.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>("/api/health"),
  getDashboard: () => request<DashboardSummary>("/api/dashboard"),
  getDetectors: () => request<DetectorMeta[]>("/api/detectors"),
  listDatasets: () => request<DatasetItem[]>("/api/datasets"),
  listSamples: () => request<SampleDatasetInfo[]>("/api/datasets/samples"),
  inspectPath: (path: string) =>
    request<InspectPathResponse>("/api/datasets/inspect-path", {
      method: "POST",
      body: JSON.stringify({ path }),
    }),
  pickDirectory: (initialDir?: string) => {
    const q = initialDir ? `?initial_dir=${encodeURIComponent(initialDir)}` : "";
    return request<DirectoryPickerResponse>(`/api/system/pick-directory${q}`, { method: "POST" });
  },
  createScan: (payload: CreateScanPayload) =>
    request<ScanSummary>("/api/scans", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listScans: (status?: string) => {
    const q = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<ScanSummary[]>(`/api/scans${q}`);
  },
  getScan: (scanId: string) => request<ScanDetail>(`/api/scans/${encodeURIComponent(scanId)}`),
  getScanProgress: (scanId: string) =>
    request<ScanProgress>(`/api/scans/${encodeURIComponent(scanId)}/progress`),
  cancelScan: (scanId: string) =>
    request<ScanProgress>(`/api/scans/${encodeURIComponent(scanId)}/cancel`, {
      method: "POST",
    }),
  getFindings: (
    scanId: string,
    params: {
      severity?: string;
      detector?: string;
      category?: string;
      split?: string;
      class_name?: string;
      search?: string;
      limit?: number;
      offset?: number;
    } = {}
  ) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== null) {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<FindingsListResponse>(
      `/api/scans/${encodeURIComponent(scanId)}/findings${suffix}`
    );
  },
  getDuplicates: (scanId: string, groupType?: "exact" | "near") => {
    const q = groupType ? `?group_type=${groupType}` : "";
    return request<DuplicateGroup[]>(`/api/scans/${encodeURIComponent(scanId)}/duplicates${q}`);
  },
  getDistribution: (scanId: string) =>
    request<ClassDistributionResponse>(`/api/scans/${encodeURIComponent(scanId)}/distribution`),
  getImages: (
    scanId: string,
    params: {
      split?: string;
      only_issues?: boolean;
      search?: string;
      sort_by?: string;
      limit?: number;
      offset?: number;
    } = {}
  ) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== null) {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<ScannedImagesResponse>(
      `/api/scans/${encodeURIComponent(scanId)}/images${suffix}`
    );
  },
  getPreviewUrl: (scanId: string, relativePath: string) =>
    `/api/scans/${encodeURIComponent(scanId)}/preview?path=${encodeURIComponent(relativePath)}`,
  createComparison: (baseScanId: string, targetScanId: string) =>
    request<ComparisonResponse>("/api/comparisons", {
      method: "POST",
      body: JSON.stringify({ base_scan_id: baseScanId, target_scan_id: targetScanId }),
    }),
  listComparisons: () => request<ComparisonResponse[]>("/api/comparisons"),
  createReport: (scanId: string, format: "html" | "json" | "csv") =>
    request<ReportItem>("/api/reports", {
      method: "POST",
      body: JSON.stringify({ scan_id: scanId, format }),
    }),
  listReports: (scanId?: string) => {
    const q = scanId ? `?scan_id=${encodeURIComponent(scanId)}` : "";
    return request<ReportItem[]>(`/api/reports${q}`);
  },
  getReportUrl: (reportId: string, download = false) =>
    `/api/reports/${encodeURIComponent(reportId)}${download ? "?download=1" : ""}`,
  getSettings: () => request<SettingsPayload>("/api/settings"),
  updateSettings: (payload: SettingsPayload) =>
    request<SettingsPayload>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
