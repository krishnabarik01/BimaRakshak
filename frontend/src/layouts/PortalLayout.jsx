import React, { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Building2,
  Calculator,
  ClipboardCheck,
  CreditCard,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareWarning,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sprout,
  Tractor,
  Users,
  X,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/AuthContext";
import LanguageSwitcher from "../components/LanguageSwitcher";
import ChatbotDrawer from "../components/ChatbotDrawer";

const NAV_BY_PORTAL = {
  farmer: [
    { to: "/farmer", labelKey: "nav.dashboard", icon: LayoutDashboard, end: true },
    { to: "/farmer/farms", labelKey: "nav.farms", icon: Tractor },
    { to: "/farmer/policies", labelKey: "nav.compare", icon: ShieldCheck },
    { to: "/farmer/my-policies", labelKey: "nav.myPolicies", icon: FileSpreadsheet },
    { to: "/farmer/calculator", labelKey: "nav.calculator", icon: Calculator },
    { to: "/farmer/claims", labelKey: "nav.claims", icon: ClipboardCheck },
    { to: "/farmer/payments", labelKey: "nav.payments", icon: CreditCard },
  ],
  insurer: [
    { to: "/insurer", labelKey: "nav.dashboard", icon: LayoutDashboard, end: true },
    { to: "/insurer/claims", labelKey: "nav.insurerClaims", icon: ClipboardCheck },
    { to: "/insurer/fraud", labelKey: "nav.fraudAlerts", icon: ShieldAlert },
    { to: "/insurer/policies", labelKey: "nav.policyBuilder", icon: FileSpreadsheet },
    { to: "/insurer/farmers", labelKey: "nav.insuredFarmers", icon: Users },
    { to: "/insurer/simulator", labelKey: "nav.attackSimulator", icon: ShieldAlert, roles: ["INSURER_ADMIN", "PLATFORM_ADMIN"] },
  ],
  admin: [
    { to: "/admin", labelKey: "nav.dashboard", icon: LayoutDashboard, end: true },
    { to: "/admin/insurers", labelKey: "nav.adminInsurers", icon: Building2 },
    { to: "/admin/users", labelKey: "nav.adminUsers", icon: Users },
    { to: "/admin/integrations", labelKey: "nav.adminIntegrations", icon: Settings },
  ],
};

export default function PortalLayout({ portal = "farmer" }) {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = (NAV_BY_PORTAL[portal] || NAV_BY_PORTAL.farmer).filter(
    (item) => !item.roles || item.roles.includes(user?.role)
  );

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Left Rail */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:fixed md:inset-y-0 bg-white border-r border-slate-200 z-30">
        <div className="flex items-center gap-2.5 px-5 py-4 border-b border-slate-100">
          <div className="h-9 w-9 rounded-xl bg-forest-900 text-white flex items-center justify-center shrink-0">
            <Sprout className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="font-display font-bold text-slate-900 text-sm truncate">
              {t("brand")}
            </p>
            <p className="text-[11px] text-slate-500 truncate">
              {user?.insurer_name || user?.role?.replace(/_/g, " ")}
            </p>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-forest-900 text-white shadow-xs"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{t(item.labelKey)}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-100">
          <div className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-200/70 mb-2">
            <p className="text-xs font-semibold text-slate-900 truncate">{user?.full_name}</p>
            <p className="text-[11px] text-slate-500 truncate">{user?.email || user?.phone}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-rose-700 hover:bg-rose-50 transition-colors"
          >
            <LogOut className="h-4 w-4" />
            <span>{t("nav.logout")}</span>
          </button>
        </div>
      </aside>

      {/* Mobile Slide-Over Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div className="fixed inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <div className="relative w-72 max-w-[85vw] bg-white h-full flex flex-col z-10 shadow-2xl">
            <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <div className="h-8 w-8 rounded-lg bg-forest-900 text-white flex items-center justify-center">
                  <Sprout className="h-4 w-4" />
                </div>
                <span className="font-bold text-slate-900 text-sm">{t("brand")}</span>
              </div>
              <button onClick={() => setMobileOpen(false)} className="p-1.5 rounded-lg text-slate-500">
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3.5 py-3 rounded-xl text-sm font-medium ${
                        isActive
                          ? "bg-forest-900 text-white"
                          : "text-slate-700 hover:bg-slate-100"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" />
                    <span>{t(item.labelKey)}</span>
                  </NavLink>
                );
              })}
            </nav>
            <div className="p-3 border-t border-slate-100">
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-3.5 py-3 rounded-xl text-sm font-medium text-rose-700 hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4" />
                <span>{t("nav.logout")}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 md:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 bg-white/95 backdrop-blur-xs border-b border-slate-200 px-4 sm:px-6 py-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="md:hidden p-2 rounded-xl border border-slate-200 text-slate-700"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold bg-forest-50 text-forest-800 border border-forest-100">
                  {portal.toUpperCase()} PORTAL
                </span>
                {user?.insurer_name && (
                  <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
                    {user.insurer_name}
                  </span>
                )}
              </div>
            </div>
          </div>

            <div className="flex items-center gap-2.5">
              {typeof navigator !== "undefined" && !navigator.onLine && (
                <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-xs font-semibold">
                  Offline Mode
                </span>
              )}
              <LanguageSwitcher />
            </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 pb-24 md:pb-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>

        {/* Mobile Bottom Quick Nav for Farmers */}
        {portal === "farmer" && (
          <nav className="md:hidden fixed bottom-0 inset-x-0 bg-white border-t border-slate-200 z-30 grid grid-cols-4 px-1 py-1.5">
            {[
              { to: "/farmer", label: "Home", icon: LayoutDashboard, end: true },
              { to: "/farmer/policies", label: "Plans", icon: ShieldCheck },
              { to: "/farmer/calculator", label: "Estimator", icon: Calculator },
              { to: "/farmer/claims", label: "ClaimSaathi", icon: ClipboardCheck },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `flex flex-col items-center justify-center py-1.5 rounded-xl text-[11px] font-medium ${
                      isActive ? "text-forest-900 font-semibold" : "text-slate-500"
                    }`
                  }
                >
                  <Icon className="h-5 w-5 mb-0.5" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        )}
      </div>

      {portal === "farmer" && <ChatbotDrawer />}
    </div>
  );
}
