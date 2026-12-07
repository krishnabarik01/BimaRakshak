import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, getPortalHomeForRole, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import ProtectedRoute from "./components/ProtectedRoute";
import PortalLayout from "./layouts/PortalLayout";

import LoginPage from "./pages/auth/LoginPage";
import RegisterPage from "./pages/auth/RegisterPage";

import FarmerDashboard from "./pages/farmer/FarmerDashboard";
import FarmsPage from "./pages/farmer/FarmsPage";
import PolicyComparePage from "./pages/farmer/PolicyComparePage";
import MyPoliciesPage from "./pages/farmer/MyPoliciesPage";
import DamageCalculatorPage from "./pages/farmer/DamageCalculatorPage";
import FarmerClaimsPage from "./pages/farmer/FarmerClaimsPage";
import PaymentsPage from "./pages/farmer/PaymentsPage";

import InsurerDashboard from "./pages/insurer/InsurerDashboard";
import InsurerClaimsPage from "./pages/insurer/InsurerClaimsPage";
import FraudAlertsPage from "./pages/insurer/FraudAlertsPage";
import InsurerPoliciesPage from "./pages/insurer/InsurerPoliciesPage";
import InsurerFarmersPage from "./pages/insurer/InsurerFarmersPage";
import AttackSimulatorPage from "./pages/insurer/AttackSimulatorPage";

import AdminOverviewPage from "./pages/admin/AdminOverviewPage";
import AdminInsurersPage from "./pages/admin/AdminInsurersPage";
import AdminUsersPage from "./pages/admin/AdminUsersPage";
import AdminIntegrationsPage from "./pages/admin/AdminIntegrationsPage";

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={getPortalHomeForRole(user.role)} replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/" element={<HomeRedirect />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            {/* Farmer Portal */}
            <Route
              path="/farmer"
              element={
                <ProtectedRoute allowedRoles={["FARMER"]}>
                  <PortalLayout portal="farmer" />
                </ProtectedRoute>
              }
            >
              <Route index element={<FarmerDashboard />} />
              <Route path="farms" element={<FarmsPage />} />
              <Route path="policies" element={<PolicyComparePage />} />
              <Route path="my-policies" element={<MyPoliciesPage />} />
              <Route path="calculator" element={<DamageCalculatorPage />} />
              <Route path="claims" element={<FarmerClaimsPage />} />
              <Route path="payments" element={<PaymentsPage />} />
            </Route>

            {/* Insurance Company Portal */}
            <Route
              path="/insurer"
              element={
                <ProtectedRoute
                  allowedRoles={["INSURER_ADMIN", "INSURER_OFFICER", "INVESTIGATOR"]}
                >
                  <PortalLayout portal="insurer" />
                </ProtectedRoute>
              }
            >
              <Route index element={<InsurerDashboard />} />
              <Route path="claims" element={<InsurerClaimsPage />} />
              <Route path="fraud" element={<FraudAlertsPage />} />
              <Route path="policies" element={<InsurerPoliciesPage />} />
              <Route path="farmers" element={<InsurerFarmersPage />} />
              <Route
                path="simulator"
                element={
                  <ProtectedRoute allowedRoles={["INSURER_ADMIN", "PLATFORM_ADMIN"]}>
                    <AttackSimulatorPage />
                  </ProtectedRoute>
                }
              />
            </Route>

            {/* Platform Admin Portal */}
            <Route
              path="/admin"
              element={
                <ProtectedRoute allowedRoles={["PLATFORM_ADMIN"]}>
                  <PortalLayout portal="admin" />
                </ProtectedRoute>
              }
            >
              <Route index element={<AdminOverviewPage />} />
              <Route path="insurers" element={<AdminInsurersPage />} />
              <Route path="users" element={<AdminUsersPage />} />
              <Route path="integrations" element={<AdminIntegrationsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
