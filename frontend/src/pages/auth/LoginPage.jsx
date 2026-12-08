import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Lock, Phone, ShieldCheck, Sprout } from "lucide-react";
import { useTranslation } from "react-i18next";
import { getPortalHomeForRole, useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { API_BASE_URL, IS_API_CONFIG_MISSING_IN_PROD } from "../../services/api";
import LanguageSwitcher from "../../components/LanguageSwitcher";

const DEMO_ACCOUNTS = [
  { label: "Farmer (Ramesh, Odisha)", id: "9876543210", pass: "Farmer@123", role: "FARMER" },
  { label: "Insurer Officer (AgriSure)", id: "officer@agrisure.in", pass: "Demo@123", role: "INSURER_OFFICER" },
  { label: "Insurer Admin (AgriSure)", id: "admin@agrisure.in", pass: "Demo@123", role: "INSURER_ADMIN" },
  { label: "Field Investigator (KisanShield)", id: "investigator@kisanshield.in", pass: "Demo@123", role: "INVESTIGATOR" },
  { label: "Platform Admin", id: "admin@bimarakshak.in", pass: "Admin@123", role: "PLATFORM_ADMIN" },
];

export default function LoginPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [identifier, setIdentifier] = useState("9876543210");
  const [password, setPassword] = useState("Farmer@123");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(identifier.trim(), password);
      showToast(`Welcome back, ${user.full_name}`);
      navigate(getPortalHomeForRole(user.role), { replace: true });
    } catch (err) {
      if (!err.response) {
        setError(
          IS_API_CONFIG_MISSING_IN_PROD
            ? "VITE_API_BASE_URL is not configured for this deployed frontend. Set it in Vercel Environment Variables to your deployed backend URL (ending in /api/v1) and redeploy."
            : `Cannot reach backend API at ${API_BASE_URL}. Ensure the backend server is running and CORS allows ${window.location.origin}.`
        );
      } else if (err.response.status >= 500) {
        setError(
          err.response?.data?.detail ||
            "Backend server error during sign in. Check DATABASE_URL, JWT_SECRET, and Supabase connectivity."
        );
      } else {
        setError(err.response?.data?.detail || "Invalid credentials. Please check and retry.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const applyDemo = (acc) => {
    setIdentifier(acc.id);
    setPassword(acc.pass);
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      {/* Brand Narrative Panel */}
      <div className="hidden lg:flex flex-col justify-between bg-forest-900 text-white p-12 relative overflow-hidden">
        <div className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-2xl bg-white/15 flex items-center justify-center border border-white/20">
            <Sprout className="h-6 w-6 text-emerald-200" />
          </div>
          <div>
            <h1 className="text-xl font-display font-bold">{t("brand")}</h1>
            <p className="text-xs text-emerald-200">{t("tagline")}</p>
          </div>
        </div>

        <div className="max-w-lg space-y-6">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-harvest-500/20 border border-harvest-500/40 text-amber-200 text-xs font-semibold">
            <ShieldCheck className="h-3.5 w-3.5" /> Multi-Insurer Crop & Micro-Insurance
          </span>
          <h2 className="text-4xl font-display font-extrabold leading-tight">
            Fair payouts for partial crop damage. Fraud protection powered by AI.
          </h2>
          <p className="text-emerald-100/90 text-base leading-relaxed">
            Compare plans across AgriSure, KisanShield, and BharatCrop. Simulate proportional
            compensation down to 0.25 acres, submit photo-verified claims, and empower officers
            with transparent XGBoost risk explainability.
          </p>
          <div className="grid grid-cols-3 gap-4 pt-4 border-t border-white/15">
            <div>
              <p className="text-2xl font-bold tabular-nums">₹145</p>
              <p className="text-xs text-emerald-200">Micro cover from /acre</p>
            </div>
            <div>
              <p className="text-2xl font-bold tabular-nums">30%→30%</p>
              <p className="text-xs text-emerald-200">Proportional payout</p>
            </div>
            <div>
              <p className="text-2xl font-bold tabular-nums">EN/HI/OR</p>
              <p className="text-xs text-emerald-200">Multilingual Sahayak</p>
            </div>
          </div>
        </div>

        <p className="text-xs text-emerald-200/80">
          Human-in-the-loop governance: AI assists assessment; authorized Insurer Officers approve payouts.
        </p>
      </div>

      {/* Login Form */}
      <div className="flex flex-col justify-center px-6 py-10 sm:px-12 lg:px-16">
        <div className="w-full max-w-md mx-auto">
          <div className="flex items-center justify-between mb-8">
            <div className="flex items-center gap-2 lg:hidden">
              <div className="h-9 w-9 rounded-xl bg-forest-900 text-white flex items-center justify-center">
                <Sprout className="h-5 w-5" />
              </div>
              <span className="font-bold text-slate-900">{t("brand")}</span>
            </div>
            <LanguageSwitcher />
          </div>

          <h2 className="text-2xl font-display font-bold text-slate-900">{t("auth.welcome")}</h2>
          <p className="mt-1.5 text-sm text-slate-500">{t("auth.subtitle")}</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-700">
                {error}
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                {t("auth.identifier")}
              </label>
              <div className="relative">
                <Phone className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type="text"
                  required
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-forest-700"
                  placeholder="9876543210 or officer@agrisure.in"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                {t("auth.password")}
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-forest-700"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full h-12 rounded-xl bg-forest-900 text-white font-semibold text-sm flex items-center justify-center gap-2 hover:bg-forest-800 transition-colors disabled:opacity-60"
            >
              <span>{submitting ? "Signing in..." : t("auth.signIn")}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-5 text-center">
            <Link
              to="/register"
              className="text-sm font-semibold text-forest-800 hover:underline"
            >
              {t("auth.registerFarmer")}
            </Link>
          </div>

          <div className="mt-7 pt-6 border-t border-slate-200">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              {t("auth.demoTitle")} (Click to autofill)
            </p>
            <div className="grid grid-cols-1 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.id}
                  type="button"
                  onClick={() => applyDemo(acc)}
                  className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-white border border-slate-200 hover:border-forest-600 text-left transition-colors"
                >
                  <span className="text-xs font-semibold text-slate-800">{acc.label}</span>
                  <span className="text-[11px] font-mono text-slate-500">{acc.id}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
