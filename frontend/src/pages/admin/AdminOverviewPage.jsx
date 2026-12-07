import React, { useEffect, useState } from "react";
import { Activity, Building2, CheckCircle2, FileText, ShieldAlert, ShieldCheck, Users } from "lucide-react";
import { api } from "../../services/api";
import { KPICard, SkeletonCards } from "../../components/UI";

export default function AdminOverviewPage() {
  const [overview, setOverview] = useState(null);
  const [logs, setLogs] = useState([]);
  const [chainStatus, setChainStatus] = useState(null);
  const [verifying, setVerifying] = useState(false);
  const [loading, setLoading] = useState(true);

  const verifyChain = async () => {
    setVerifying(true);
    try {
      const res = await api.get("/admin/audit-logs/verify");
      setChainStatus(res.data);
    } finally {
      setVerifying(false);
    }
  };

  useEffect(() => {
    Promise.all([api.get("/admin/overview"), api.get("/admin/audit-logs")])
      .then(([oRes, lRes]) => {
        setOverview(oRes.data);
        setLogs(lRes.data.slice(0, 20));
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <SkeletonCards count={4} />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            Platform Governance & System Monitoring
          </h1>
          <p className="text-sm text-slate-500">
            Cross-tenant health, claim volumes, fraud alerts, and immutable audit trail.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-200 text-xs font-bold text-emerald-700">
          <Activity className="h-3.5 w-3.5" /> API {overview?.api_health || "HEALTHY"}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Insurance Companies"
          value={overview?.insurers_count ?? 0}
          subtitle={`${overview?.published_policies_count ?? 0} published policies`}
          icon={Building2}
          accent="forest"
        />
        <KPICard
          title="Registered Users"
          value={overview?.users_count ?? 0}
          subtitle={`${overview?.enrolled_policies_count ?? 0} active enrollments`}
          icon={Users}
          accent="amber"
        />
        <KPICard
          title="Total Claims Volume"
          value={overview?.claims_count ?? 0}
          subtitle={`${overview?.high_risk_claims_count ?? 0} high/critical risk`}
          icon={ShieldAlert}
          accent="rose"
        />
        <KPICard
          title="Audit Events Logged"
          value={overview?.audit_logs_count ?? 0}
          subtitle="Decision & governance trail"
          icon={FileText}
          accent="slate"
        />
      </div>

      <div className="rounded-2xl bg-white border border-slate-200 overflow-hidden shadow-xs">
        <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold text-slate-900">Tamper-Evident Platform Audit Logs</h2>
          <button
            type="button"
            disabled={verifying}
            onClick={verifyChain}
            className="h-9 px-3.5 rounded-xl bg-forest-900 text-white text-xs font-semibold inline-flex items-center gap-1.5 hover:bg-forest-800 disabled:opacity-50"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>{verifying ? "Verifying SHA-256 Chain..." : "Verify Audit Chain"}</span>
          </button>
        </div>
        {chainStatus && (
          <div
            className={`px-5 py-3 border-b text-xs font-semibold flex items-center justify-between ${
              chainStatus.intact
                ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                : "bg-rose-50 border-rose-200 text-rose-900"
            }`}
          >
            <span className="inline-flex items-center gap-2">
              {chainStatus.intact ? <CheckCircle2 className="h-4 w-4" /> : <ShieldAlert className="h-4 w-4" />}
              {chainStatus.status} ({chainStatus.total_checked} hash-chained record(s) verified
              {chainStatus.legacy_unhashed > 0 ? `, ${chainStatus.legacy_unhashed} legacy pre-chain` : ""})
            </span>
            {!chainStatus.intact && (
              <span className="font-mono">
                First broken: {chainStatus.first_broken_id} — {chainStatus.first_broken_reason}
              </span>
            )}
          </div>
        )}
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Action</th>
                <th className="text-left px-4 py-3">Actor Role</th>
                <th className="text-left px-4 py-3">Entity</th>
                <th className="text-left px-4 py-3">Details</th>
                <th className="text-left px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="p-6 text-center text-slate-500">
                    No live audit events yet. Perform an action (enroll, claim, decision) to record events.
                  </td>
                </tr>
              ) : (
                logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">{l.action}</td>
                    <td className="px-4 py-3 text-slate-600">{l.actor_role}</td>
                    <td className="px-4 py-3 font-mono text-slate-500">
                      {l.entity_type}:{l.entity_id.slice(0, 8)}
                    </td>
                    <td className="px-4 py-3 text-slate-600 max-w-xs truncate">
                      {JSON.stringify(l.details)}
                    </td>
                    <td className="px-4 py-3 text-slate-400 tabular-nums">
                      {new Date(l.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
