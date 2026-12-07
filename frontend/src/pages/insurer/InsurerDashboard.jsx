import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ClipboardCheck, ShieldAlert, ShieldCheck, Users, Wallet } from "lucide-react";
import { api } from "../../services/api";
import { formatINR, KPICard, SkeletonCards } from "../../components/UI";

const RISK_COLORS = {
  LOW: "#16a34a",
  MEDIUM: "#d97706",
  HIGH: "#ea580c",
  CRITICAL: "#e11d48",
};

export default function InsurerDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/claims/insurer/analytics")
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <SkeletonCards count={4} />;
  const kpis = data?.kpis || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">
          Insurer Operations & Risk Dashboard
        </h1>
        <p className="text-sm text-slate-500">
          Tenant-isolated portfolio telemetry, claims throughput, and AI fraud triage.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Active Policies"
          value={kpis.active_policies ?? 0}
          subtitle={`${kpis.unique_farmers ?? 0} insured farmers`}
          icon={ShieldCheck}
          accent="forest"
        />
        <KPICard
          title="Open Claims Queue"
          value={kpis.open_claims ?? 0}
          subtitle="Awaiting officer or field review"
          icon={ClipboardCheck}
          accent="amber"
        />
        <KPICard
          title="High/Critical Fraud Alerts"
          value={kpis.fraud_alerts ?? 0}
          subtitle="XGBoost + Isolation Forest flagged"
          icon={ShieldAlert}
          accent="rose"
        />
        <KPICard
          title="Total Payouts & Loss Ratio"
          value={formatINR(kpis.total_payouts)}
          subtitle={`Loss Ratio: ${kpis.loss_ratio_pct ?? 0}% (Prem ${formatINR(kpis.total_premiums)})`}
          icon={Wallet}
          accent="forest"
        />
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
          <h2 className="text-base font-bold text-slate-900 mb-4">Claims by Lifecycle Status</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.claims_by_status || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#14532d" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
          <h2 className="text-base font-bold text-slate-900 mb-4">AI Fraud Risk Distribution</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data?.fraud_risk_distribution || []}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={88}
                  paddingAngle={3}
                >
                  {(data?.fraud_risk_distribution || []).map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] || "#64748b"} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap justify-center gap-3 text-xs mt-1">
            {Object.entries(RISK_COLORS).map(([k, color]) => (
              <span key={k} className="inline-flex items-center gap-1.5 font-medium text-slate-600">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
                {k}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
        <h2 className="text-base font-bold text-slate-900 mb-4">Claims by Peril / Damage Cause</h2>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.claims_by_cause || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="count" fill="#d97706" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* InsurerShield AI Fairness Panel */}
      {data?.fairness && (
        <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                InsurerShield AI — Algorithmic Fairness & Disparity Monitor
              </h2>
              <p className="text-xs text-slate-500">{data.fairness.advisory}</p>
            </div>
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold border ${
                Number(data.fairness.max_flag_gap_pct || 0) >= 30
                  ? "bg-amber-50 text-amber-800 border-amber-300"
                  : "bg-emerald-50 text-emerald-700 border-emerald-200"
              }`}
            >
              Max Flag-Rate Gap: {data.fairness.max_flag_gap_pct ?? 0}%
            </span>
          </div>

          <div className="grid md:grid-cols-3 gap-4 text-xs">
            {[
              { title: "By District", rows: data.fairness.by_district || [] },
              { title: "By Crop Type", rows: data.fairness.by_crop || [] },
              { title: "By Farm-Size Bucket", rows: data.fairness.by_farm_size || [] },
            ].map((panel) => (
              <div key={panel.title} className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-2">
                <h3 className="font-bold text-slate-800">{panel.title}</h3>
                {panel.rows.length === 0 ? (
                  <p className="text-slate-400">No claims data</p>
                ) : (
                  <div className="space-y-1.5 tabular-nums">
                    {panel.rows.map((r) => (
                      <div key={r.group} className="flex items-center justify-between gap-2 bg-white rounded-lg px-2.5 py-1.5 border border-slate-200/70">
                        <span className="font-medium text-slate-700 truncate">
                          {r.group} ({r.claim_count})
                        </span>
                        <span className="text-slate-600 shrink-0">
                          Flag <strong>{r.flag_rate_pct}%</strong> · Avg {r.avg_risk_score}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
