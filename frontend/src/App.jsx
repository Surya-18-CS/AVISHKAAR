import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { MicroscopicBackground } from "./components/MicroscopicBackground";

const DashboardPage = lazy(() => import("./pages/DashboardPage").then((module) => ({ default: module.DashboardPage })));
const LeadsPage = lazy(() => import("./pages/LeadsPage").then((module) => ({ default: module.LeadsPage })));
const NewLeadPage = lazy(() => import("./pages/NewLeadPage").then((module) => ({ default: module.NewLeadPage })));
const LeadDetailsPage = lazy(() => import("./pages/LeadDetailsPage").then((module) => ({ default: module.LeadDetailsPage })));
const QualificationPage = lazy(() => import("./pages/QualificationPage").then((module) => ({ default: module.QualificationPage })));
const AssignmentsPage = lazy(() => import("./pages/AssignmentsPage").then((module) => ({ default: module.AssignmentsPage })));
const RepresentativesPage = lazy(() => import("./pages/RepresentativesPage").then((module) => ({ default: module.RepresentativesPage })));
const OpportunitiesPage = lazy(() => import("./pages/OpportunitiesPage").then((module) => ({ default: module.OpportunitiesPage })));
const AssistantPage = lazy(() => import("./pages/AssistantPage").then((module) => ({ default: module.AssistantPage })));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage").then((module) => ({ default: module.AnalyticsPage })));
const NotificationsPage = lazy(() => import("./pages/NotificationsPage").then((module) => ({ default: module.NotificationsPage })));
const UsersPage = lazy(() => import("./pages/UsersPage").then((module) => ({ default: module.UsersPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((module) => ({ default: module.SettingsPage })));
const HospitalAccessPage = lazy(() => import("./pages/HospitalAccessPage").then((module) => ({ default: module.HospitalAccessPage })));
const HospitalApplicationsPage = lazy(() => import("./pages/HospitalApplicationsPage").then((module) => ({ default: module.HospitalApplicationsPage })));
const HospitalPortalPage = lazy(() => import("./pages/HospitalPortalPage").then((module) => ({ default: module.HospitalPortalPage })));

function AppShell({ children, roles }) {
  return (
    <ProtectedRoute roles={roles}>
      <Layout>{children}</Layout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <MicroscopicBackground />
          <div className="app-foreground">
            <Suspense fallback={<div className="flex min-h-screen items-center justify-center text-sm font-medium text-slate-500">Loading PharmaLead AI…</div>}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/hospital-access" element={<HospitalAccessPage />} />
                <Route path="/hospital-portal" element={<AppShell roles={["hospital"]}><HospitalPortalPage /></AppShell>} />
                <Route path="/dashboard" element={<AppShell><DashboardPage /></AppShell>} />
                <Route path="/leads" element={<AppShell><LeadsPage /></AppShell>} />
                <Route path="/leads/new" element={<AppShell><NewLeadPage /></AppShell>} />
                <Route path="/leads/:id" element={<AppShell><LeadDetailsPage /></AppShell>} />
                <Route path="/qualification" element={<AppShell><QualificationPage /></AppShell>} />
                <Route path="/assignments" element={<AppShell><AssignmentsPage /></AppShell>} />
                <Route path="/representatives" element={<AppShell><RepresentativesPage /></AppShell>} />
                <Route path="/opportunities" element={<AppShell><OpportunitiesPage /></AppShell>} />
                <Route path="/assistant" element={<AppShell><AssistantPage /></AppShell>} />
                <Route path="/analytics" element={<AppShell><AnalyticsPage /></AppShell>} />
                <Route path="/notifications" element={<AppShell><NotificationsPage /></AppShell>} />
                <Route path="/users" element={<AppShell roles={["admin"]}><UsersPage /></AppShell>} />
                <Route path="/hospital-applications" element={<AppShell roles={["admin", "rep"]}><HospitalApplicationsPage /></AppShell>} />
                <Route path="/settings" element={<AppShell><SettingsPage /></AppShell>} />
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </Suspense>
          </div>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
