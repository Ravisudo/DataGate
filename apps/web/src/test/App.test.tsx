import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

function mockFetchRoutes(overrides: Record<string, unknown> = {}) {
  const defaultDashboard = {
    total_datasets: 0,
    total_scans: 0,
    completed_scans: 0,
    active_scans: 0,
    total_issues_across_latest: 0,
    critical_issues_across_latest: 0,
    recent_scans: [],
    recent_reports: [],
    quality_trend: [],
  };

  const defaultSettings = {
    default_workers: 4,
    default_phash_threshold: 8,
    default_blur_threshold: 100.0,
    default_min_width: 64,
    default_min_height: 64,
    default_max_aspect_ratio: 6.0,
    max_file_size_mb: 50,
    default_dataset_format: "yolo",
    reports_dir: "D:/DataGate/reports",
    use_hash_cache: true,
    local_only_privacy_acknowledged: true,
    telemetry_enabled: false,
    theme: "light",
    app_version: "0.1.0",
    engine_version: "0.1.0",
  };

  globalThis.fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method || "GET").toUpperCase();

    const jsonResponse = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      });

    if (url.includes("/api/auth/session")) {
      return jsonResponse({ local_auth_enabled: true, session_token: "test-token" });
    }
    if (url.includes("/api/dashboard")) {
      return jsonResponse(overrides.dashboard ?? defaultDashboard);
    }
    if (url.includes("/api/scans") && method === "GET") {
      if (url.endsWith("/findings?limit=2000")) {
        return jsonResponse(overrides.findings ?? { total: 0, limit: 2000, offset: 0, items: [] });
      }
      if (url.endsWith("/duplicates")) {
        return jsonResponse(overrides.duplicates ?? []);
      }
      if (url.endsWith("/distribution")) {
        return jsonResponse(
          overrides.distribution ?? {
            items: [],
            totals_by_class: [],
            totals_by_split: [],
            disclaimer: "Counts only.",
          }
        );
      }
      if (url.includes("/images?")) {
        return jsonResponse({ total: 0, limit: 500, offset: 0, items: [], quality_summary: {} });
      }
      if (url.match(/\/api\/scans\/[^/]+$/)) {
        return jsonResponse(overrides.scanDetail ?? {});
      }
      return jsonResponse(overrides.scans ?? []);
    }
    if (url.includes("/api/detectors")) {
      return jsonResponse([
        {
          name: "file_integrity",
          version: "1.0.0",
          category: "file_integrity",
          description: "Checks corrupted files.",
        },
      ]);
    }
    if (url.includes("/api/datasets/samples")) {
      return jsonResponse([]);
    }
    if (url.includes("/api/datasets/inspect-path") && method === "POST") {
      return jsonResponse({
        valid: true,
        root_path: "D:\\datasets\\demo",
        suggested_format: "yolo",
        sample_image_count: 10,
        sample_txt_count: 10,
        json_files: [],
        yaml_files: ["data.yaml"],
        detected_splits: ["train", "val"],
        inspection_truncated: false,
      });
    }
    if (url.includes("/api/reports")) {
      return jsonResponse(overrides.reports ?? []);
    }
    if (url.includes("/api/settings") && method === "GET") {
      return jsonResponse(overrides.settings ?? defaultSettings);
    }
    if (url.includes("/api/settings") && method === "PUT") {
      return jsonResponse(JSON.parse(String(init?.body || "{}")));
    }
    return jsonResponse({});
  }) as unknown as typeof fetch;
}

describe("DataGate Web Application", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/");
  });

  it("renders public landing page with hero, demo disclaimer, and navigation", async () => {
    mockFetchRoutes();
    render(<App />);
    expect(
      screen.getByText("Find data problems before they become AI problems.")
    ).toBeInTheDocument();
    expect(screen.getByText(/Demonstration Preview — Sample Audit Report Data/i)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Start a Free Scan/i }).length).toBeGreaterThan(0);
  });

  it("renders dashboard empty state when zero scans exist", async () => {
    window.history.pushState({}, "", "/app");
    mockFetchRoutes();
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("No dataset scans recorded yet")).toBeInTheDocument();
    });
  });

  it("validates dataset location and advances through the new scan wizard", async () => {
    window.history.pushState({}, "", "/app/scans/new");
    mockFetchRoutes();
    const user = userEvent.setup();
    render(<App />);

    const pathInput = await screen.findByPlaceholderText(/D:\\datasets\\road_detection/i);
    await user.type(pathInput, "D:\\datasets\\demo");
    await user.click(screen.getByRole("button", { name: /Continue/i }));

    await waitFor(() => {
      expect(screen.getByText("Step 2: Select Dataset Annotation Type")).toBeInTheDocument();
    });
  });

  it("renders scan audit findings with filters and expandable evidence details", async () => {
    window.history.pushState({}, "", "/app/scans/scan-123");
    mockFetchRoutes({
      scanDetail: {
        id: "scan-123",
        dataset_id: "ds-1",
        name: "Road Demo Audit",
        status: "completed",
        format: "yolo",
        root_path: "D:\\datasets\\road",
        dataset_exists_on_disk: true,
        started_at: "2026-12-05T10:00:00Z",
        completed_at: "2026-12-05T10:00:05Z",
        duration_seconds: 1.4,
        total_files: 12,
        files_processed: 12,
        skipped_files_count: 0,
        total_images: 12,
        valid_images: 11,
        corrupted_images: 1,
        total_annotations: 20,
        total_issues: 1,
        critical_count: 1,
        high_count: 0,
        medium_count: 0,
        low_count: 0,
        info_count: 0,
        quality_score: 88.5,
        engine_version: "0.1.0",
        config: {},
        summary: { categories: { file_integrity: 1 } },
        detector_runs: [],
        skipped_files: [],
      },
      findings: {
        total: 1,
        limit: 2000,
        offset: 0,
        items: [
          {
            id: 1,
            issue_id: "INT-0001",
            detector_name: "file_integrity",
            detector_version: "1.0.0",
            category: "file_integrity",
            severity: "CRITICAL",
            certainty: "DETERMINISTIC",
            title: "Corrupted or unreadable image file",
            description: "Corrupted bitstream detected.",
            file_path: "train/images/bad.jpg",
            split: "train",
            class_name: null,
            evidence: { reason: "truncated jpeg" },
            why_flagged: "Pixel decode failed.",
            possible_consequences: "Training crash.",
            recommended_next_step: "Remove or re-export file.",
            sample_paths: [],
          },
        ],
      },
    });

    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Road Demo Audit")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /Issues \(1\)/i }));
    const issueRow = await screen.findByText("Corrupted or unreadable image file");
    await user.click(issueRow);
    expect(screen.getByText("Why DataGate Flagged This")).toBeInTheDocument();
    expect(screen.getByText("Remove or re-export file.")).toBeInTheDocument();
  });

  it("loads and saves settings cleanly", async () => {
    window.history.pushState({}, "", "/app/settings");
    mockFetchRoutes();
    const user = userEvent.setup();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Scan & Worker Defaults")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /Save Settings/i }));
    await waitFor(() => {
      expect(screen.getByText("Settings saved to local SQLite workspace.")).toBeInTheDocument();
    });
  });
});
