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
    </div>
  );
}
