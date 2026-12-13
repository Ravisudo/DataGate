import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { ComparisonsPage } from "./pages/ComparisonsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DatasetsPage } from "./pages/DatasetsPage";
import { DocsPage } from "./pages/DocsPage";
import { LandingPage } from "./pages/LandingPage";
import { NewScanWizardPage } from "./pages/NewScanWizardPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ScanExecutionPage } from "./pages/ScanExecutionPage";
import { ScanHistoryPage } from "./pages/ScanHistoryPage";
import { ScanResultsPage } from "./pages/ScanResultsPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route
          path="/app/*"
          element={
            <AppLayout>
              <Routes>
                <Route index element={<DashboardPage />} />
                <Route path="datasets" element={<DatasetsPage />} />
                <Route path="scans" element={<ScanHistoryPage />} />
                <Route path="scans/new" element={<NewScanWizardPage />} />
                <Route path="scans/:scanId/run" element={<ScanExecutionPage />} />
                <Route path="scans/:scanId" element={<ScanResultsPage />} />
                <Route path="comparisons" element={<ComparisonsPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="docs" element={<DocsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/app" replace />} />
              </Routes>
            </AppLayout>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
