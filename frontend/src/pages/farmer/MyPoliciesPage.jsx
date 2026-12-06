import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FileSpreadsheet, ShieldCheck } from "lucide-react";
import { api } from "../../services/api";
import { EmptyState, formatINR, StatusBadge } from "../../components/UI";

export default function MyPoliciesPage() {
  const [policies, setPolicies] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/farmers/policies")
      .then((res) => setPolicies(res.data))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            My Enrolled Policies (All Insurers)
          </h1>
          <p className="text-sm text-slate-500">
            Unified wallet of active crop and micro-insurance policies across insurance providers.
          </p>
        </div>
        <Link
          to="/farmer/policies"
          className="h-11 px-4 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2"
        >
          <ShieldCheck className="h-4 w-4" /> Browse More Plans
        </Link>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading your policies...</p>
      ) : policies.length === 0 ? (
        <EmptyState
          title="No enrolled policies yet"
          description="Compare crop and micro-insurance plans across insurers and enroll in seconds."
          action={
            <Link
              to="/farmer/policies"
              className="inline-flex h-11 px-5 items-center rounded-xl bg-forest-900 text-white text-sm font-semibold"
            >
              Compare Plans
            </Link>
          }
        />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {policies.map((p) => (
            <div key={p.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-xs font-mono text-slate-500">{p.policy_number}</span>
                  <h3 className="text-base font-bold text-slate-900">{p.policy_name}</h3>
                  <p className="text-xs font-semibold text-forest-800">{p.insurer_name}</p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <StatusBadge status={p.status} />
                  {p.is_micro_insurance && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                      MICRO-INSURANCE
                    </span>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-slate-100 text-xs">
                <div>
                  <span className="text-slate-400 block">Farm & Crop</span>
                  <span className="font-semibold text-slate-800">{p.farm_name} ({p.crop_type})</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Sum Insured</span>
                  <span className="font-bold text-forest-900 tabular-nums">{formatINR(p.sum_insured)}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Premium Paid</span>
                  <span className="font-semibold text-slate-900 tabular-nums">{formatINR(p.premium_paid)}</span>
                </div>
              </div>

              <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                <span>Valid: {p.start_date} to {p.end_date}</span>
                <span>Min Threshold: {p.min_damage_threshold_pct}% · Deductible: {p.deductible_pct}%</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
