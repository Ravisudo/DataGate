import { expect, test } from "@playwright/test";

test.describe("DataGate Live End-to-End Workflow", () => {
  test("full workflow: landing -> wizard -> YOLO & COCO scans -> audit tabs -> reports -> compare -> settings", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => {
      pageErrors.push(err.message);
    });

    // 1. Public Landing Page
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: "Find data problems before they become AI problems." })
    ).toBeVisible();
    await expect(page.getByText(/Demonstration Preview — Sample Audit Report Data/i)).toBeVisible();
    await page.getByRole("button", { name: "Box Inspector" }).click();
    await expect(page.getByText("Interactive Sample & Box Inspector")).toBeVisible();
    await page.getByRole("button", { name: "Duplicates & Leakage" }).click();
    await expect(page.getByText("Exact SHA-256 Cross-Split Group")).toBeVisible();

    await page.getByRole("link", { name: /Start a Free Scan/i }).first().click();
    await expect(page).toHaveURL(/\/app\/scans\/new/);

    // 2. Scan 1: YOLO Demo via 7-step Scan Wizard
    await page.getByRole("button", { name: /yolo_demo/i }).click();
    await expect(page.getByText("Directory Validated")).toBeVisible();

    // Advance Steps 1 -> 7
    for (let i = 0; i < 6; i++) {
      await page.getByRole("button", { name: /Continue/i }).click();
    }
    await page.getByRole("button", { name: /Launch Dataset Scan/i }).click();
    await expect(page).toHaveURL(/\/app\/scans\/[^/]+\/run/);

    // 3. Wait for live completion and enter Audit Results
    await page.getByRole("link", { name: /View Full Audit Results/i }).waitFor({ timeout: 30_000 });
    await page.getByRole("link", { name: /View Full Audit Results/i }).click();
    await expect(page).toHaveURL(/\/app\/scans\/[^/]+$/);

    // Overview tab + 5-pillar health check + box size footprint
    await expect(page.getByText("Detector Execution & Versions")).toBeVisible();
    await expect(page.getByText("Bounding Box Footprint Distribution")).toBeVisible();
    await expect(page.getByRole("button", { name: /File Integrity/i })).toBeVisible();

    // Issues tab: filter CRITICAL and expand first finding + verify preview image
    await page.getByRole("button", { name: /^Issues \(/i }).click();
    await page.getByLabel("Filter by severity").selectOption("CRITICAL");
    const firstIssue = page.locator("button").filter({ hasText: "INT-" }).first();
    await firstIssue.click();
    await expect(page.getByText("Why DataGate Flagged This")).toBeVisible();

    // Duplicates tab
    await page.getByRole("button", { name: /^Duplicates \(/i }).click();
    await expect(page.getByText(/Exact SHA-256/i).first()).toBeVisible();
    // Verify at least one duplicate preview thumbnail loaded cleanly
    await expect
      .poll(async () => {
        return await page.locator("img").first().evaluate((el: HTMLImageElement) => el.naturalWidth);
      })
      .toBeGreaterThan(0);

    // Annotations tab
    await page.getByRole("button", { name: /^Annotations$/i }).click();
    await expect(page.getByText("Class Annotation Distribution")).toBeVisible();

    // Leakage tab
    await page.getByRole("button", { name: /^Leakage \(/i }).click();
    await expect(page.getByText("Leakage Evaluation Note:")).toBeVisible();

    // Images tab: histograms + grid + open sample inspector modal
    await page.getByRole("button", { name: /^Images$/i }).click();
    await expect(page.getByText("Mean Blur Score")).toBeVisible();
    await expect(page.getByText("Sharpness / Blur Score Distribution")).toBeVisible();
    await page.getByLabel("Sort images").selectOption("annotations_desc");
    await page.locator("button").filter({ hasText: "scene_003.jpg" }).first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByText("Parsed Bounding Boxes")).toBeVisible();
    await page.getByLabel("Close inspector").click();

    // Reports tab: export HTML, JSON, CSV
    await page.getByRole("button", { name: /^Reports$/i }).click();
    await page.getByRole("button", { name: "Generate HTML" }).click();
    await page.getByRole("button", { name: "Generate JSON" }).click();
    await page.getByRole("button", { name: "Generate CSV" }).click();
    await expect(page.getByRole("link", { name: "Download" }).first()).toBeVisible();

    // 4. Scan 2: COCO Demo
    await page.goto("/app/scans/new");
    await page.getByRole("button", { name: /coco_demo/i }).click();
    await expect(page.getByText("Directory Validated")).toBeVisible();
    for (let i = 0; i < 6; i++) {
      await page.getByRole("button", { name: /Continue/i }).click();
    }
    await page.getByRole("button", { name: /Launch Dataset Scan/i }).click();
    await page.getByRole("link", { name: /View Full Audit Results/i }).waitFor({ timeout: 30_000 });

    // 5. Comparisons
    await page.goto("/app/comparisons");
    await page.getByRole("button", { name: /Compare Versions/i }).click();
    await expect(page.getByText("File & Annotation Changes")).toBeVisible();

    // 6. Dashboard, Datasets, Reports, Docs, Settings
    await page.goto("/app");
    await expect(page.getByText("Datasets Audited")).toBeVisible();
    await expect(page.getByText("Quality Index Trend")).toBeVisible();

    await page.goto("/app/datasets");
    await expect(page.getByRole("heading", { name: "yolo_demo" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "coco_demo" })).toBeVisible();

    await page.goto("/app/reports");
    const dlPromise = page.waitForEvent("download");
    await page.getByRole("link", { name: "Download" }).first().click();
    const download = await dlPromise;
    expect(download.suggestedFilename()).toMatch(/\.(html|json|csv)$/);

    await page.goto("/app/docs");
    await expect(page.getByText("CLI Reference")).toBeVisible();

    await page.goto("/app/settings");
    await page.getByRole("button", { name: /Save Settings/i }).click();
    await expect(page.getByText("Settings saved to local SQLite workspace.")).toBeVisible();

    // 7. Mobile viewport responsive sanity check
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/app");
    await expect(page.getByLabel("Open navigation menu")).toBeVisible();

    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });
});
