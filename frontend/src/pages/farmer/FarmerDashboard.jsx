import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Calculator,
  ClipboardCheck,
  CloudRain,
  ShieldAlert,
  ShieldCheck,
  Sprout,
  Tractor,
  Wallet,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { formatINR, KPICard, SkeletonCards, StatusBadge } from "../../components/UI";

export default function FarmerDashboard() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [policies, setPolicies] = useState([]);
  const [claims, setClaims] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [weather, setWeather] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([
      api.get("/farmers/dashboard"),
      api.get("/farmers/policies"),
      api.get("/claims"),
      api.get("/notifications"),
      api.get("/weather/current?latitude=20.4792&longitude=86.1108"),
    ])
      .then(([d, p, c, n, w]) => {
        if (d.status === "fulfilled") setStats(d.value.data);
        if (p.status === "fulfilled") setPolicies((p.value.data || []).slice(0, 3));
        if (c.status === "fulfilled") setClaims((c.value.data || []).slice(0, 3));
        if (n.status === "fulfilled") setNotifications((n.value.data || []).slice(0, 4));
        if (w.status === "fulfilled") setWeather(w.value.data);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <SkeletonCards count={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Greeting Header */}
      <div className="rounded-2xl bg-gradient-to-r from-forest-900 to-forest-800 text-white p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-emerald-200">
            {user?.village ? `${user.village}, ${user.district}` : "Unified Farmer Shield"}
          </p>
          <h1 className="text-2xl font-display font-bold mt-1">
            {t("farmer.hello")}, {user?.full_name}
          </h1>
          <p className="text-sm text-emerald-100 mt-1">
            Manage farms, compare multi-insurer plans, and track proportional crop damage payouts.
          </p>
        </div>
        {weather?.weather && weather.weather.temperature_c != null && (
          <div className="rounded-xl bg-white/10 border border-white/20 px-4 py-3 flex items-center gap-3 shrink-0">
            <CloudRain className="h-7 w-7 text-amber-300" />
            <div className="text-xs">
              <p className="font-semibold text-white">
                {weather.weather.temperature_c}°C · Rain {weather.weather.rainfall_mm_7d ?? 0} mm
              </p>
              <p className="text-emerald-100">{weather.weather.advisory}</p>
            </div>
          </div>
        )}
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title={t("farmer.protectedCover")}
          value={formatINR(stats?.total_sum_insured)}
          subtitle={`Across ${stats?.insurers_count || 0} insurer(s)`}
          icon={ShieldCheck}
          accent="forest"
        />
        <KPICard
          title={t("farmer.activePolicies")}
          value={stats?.active_policies_count ?? 0}
          subtitle={`${stats?.farms_count || 0} registered farm plot(s)`}
          icon={Sprout}
          accent="amber"
        />
        <KPICard
          title={t("farmer.openClaims")}
          value={stats?.open_claims_count ?? 0}
          subtitle={`${stats?.total_claims_count || 0} total claims filed`}
          icon={ClipboardCheck}
          accent="slate"
        />
        <KPICard
          title={t("farmer.payoutsReceived")}
          value={formatINR(stats?.total_payouts_received)}
          subtitle={`Premiums paid: ${formatINR(stats?.total_premium_paid)}`}
          icon={Wallet}
          accent="forest"
        />
      </div>

      {/* Tap-Friendly Quick Actions (48px+ targets) */}
      <div>
        <h2 className="text-sm font-bold text-slate-700 uppercase tracking-wider mb-3">
          {t("farmer.quickActions")}
        </h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Link
            to="/farmer/farms"
            className="min-h-[64px] rounded-2xl bg-white border border-slate-200 p-4 flex items-center gap-3 hover:border-forest-600 transition-colors shadow-xs"
          >
            <div className="h-10 w-10 rounded-xl bg-forest-50 text-forest-800 flex items-center justify-center shrink-0">
              <Tractor className="h-5 w-5" />
            </div>
            <span className="text-sm font-semibold text-slate-900">{t("farmer.registerFarm")}</span>
          </Link>
          <Link
            to="/farmer/policies"
            className="min-h-[64px] rounded-2xl bg-white border border-slate-200 p-4 flex items-center gap-3 hover:border-forest-600 transition-colors shadow-xs"
          >
            <div className="h-10 w-10 rounded-xl bg-amber-50 text-harvest-700 flex items-center justify-center shrink-0">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <span className="text-sm font-semibold text-slate-900">{t("farmer.comparePlans")}</span>
          </Link>
          <Link
            to="/farmer/calculator"
            className="min-h-[64px] rounded-2xl bg-white border border-slate-200 p-4 flex items-center gap-3 hover:border-forest-600 transition-colors shadow-xs"
          >
            <div className="h-10 w-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center shrink-0">
              <Calculator className="h-5 w-5" />
            </div>
            <span className="text-sm font-semibold text-slate-900">{t("farmer.simulatePayout")}</span>
          </Link>
          <Link
            to="/farmer/claims"
            className="min-h-[64px] rounded-2xl bg-forest-900 text-white p-4 flex items-center gap-3 hover:bg-forest-800 transition-colors shadow-xs"
          >
            <div className="h-10 w-10 rounded-xl bg-white/15 flex items-center justify-center shrink-0">
              <ClipboardCheck className="h-5 w-5" />
            </div>
            <span className="text-sm font-semibold">{t("farmer.submitClaim")}</span>
          </Link>
        </div>
      </div>

      {/* Active Policies + Weather/Scam Alerts */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-bold text-slate-900">Recent Claims & Policies</h2>
            <Link to="/farmer/claims" className="text-xs font-semibold text-forest-800 inline-flex items-center gap-1 hover:underline">
              View all claims <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {claims.length === 0 ? (
            <p className="text-sm text-slate-500 py-6 text-center">No claims submitted yet.</p>
          ) : (
            <div className="space-y-3">
              {claims.map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-slate-200 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{c.claim_number}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {c.insurer_name} · {c.crop_type} · {c.damage_cause}
                    </p>
                  </div>
                  <div className="text-left sm:text-right">
                    <p className="text-sm font-bold text-forest-900 tabular-nums">
                      {formatINR(c.approved_payout ?? c.recommended_payout ?? c.claimed_amount)}
                    </p>
                    <p className="text-[11px] text-slate-500 tabular-nums">
                      Assessed Damage: {c.assessed_damage_pct ?? c.claimed_damage_pct}%
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {policies.length > 0 && (
            <div className="mt-5 pt-4 border-t border-slate-100">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
                Active Cover Across Insurers
              </p>
              <div className="grid sm:grid-cols-2 gap-2.5">
                {policies.map((p) => (
                  <div key={p.id} className="rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-900">{p.policy_name}</span>
                      {p.is_micro_insurance && (
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                          MICRO
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-500 mt-0.5">{p.insurer_name}</p>
                    <p className="text-xs font-semibold text-forest-800 mt-1.5 tabular-nums">
                      Cover: {formatINR(p.sum_insured)} ({p.area_insured_acres} ac)
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-harvest-600" />
            {t("farmer.weatherAlerts")}
          </h2>
          {notifications.map((n) => (
            <div
              key={n.id}
              className={`rounded-xl border p-3.5 text-xs ${
                n.category === "WEATHER_ALERT"
                  ? "bg-amber-50 border-amber-200 text-amber-900"
                  : n.category === "SCAM_AWARENESS"
                  ? "bg-rose-50 border-rose-200 text-rose-900"
                  : "bg-slate-50 border-slate-200 text-slate-800"
              }`}
            >
              <div className="flex items-center gap-1.5 font-bold mb-1">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>{n.title}</span>
              </div>
              <p className="leading-relaxed opacity-90">{n.message}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
