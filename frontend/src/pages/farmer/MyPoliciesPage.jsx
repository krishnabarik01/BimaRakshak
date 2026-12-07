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
          {policies.map((p) => {
            const sumInsured = Number(p.sum_insured || 0);
            const paid = Number(p.total_paid || 0);
            const approvedUnpaid = Number(
              p.approved_unpaid ?? Math.max(0, Number(p.total_approved || 0) - paid)
            );
            const remaining = Number(
              p.remaining_sum_insured ?? Math.max(0, sumInsured - Number(p.total_approved || 0))
            );
            const paidPct = sumInsured > 0 ? Math.min(100, (paid / sumInsured) * 100) : 0;
            const approvedPct =
              sumInsured > 0 ? Math.min(Math.max(0, 100 - paidPct), (approvedUnpaid / sumInsured) * 100) : 0;
            const remainingPct = Math.max(0, 100 - paidPct - approvedPct);
            const usedPct = Number(
              p.used_pct ?? p.damage_compensated_pct ?? (100 - remainingPct)
            ).toFixed(1);

            return (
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

                {/* Sum Insured Ledger Stacked Progress Bar */}
                <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-700">Sum Insured Ledger</span>
                    <span className="font-bold text-slate-900 tabular-nums">{usedPct}% used</span>
                  </div>
                  <div className="h-3 w-full rounded-full bg-slate-200 overflow-hidden flex">
                    {paidPct > 0 && (
                      <div
                        style={{ width: `${paidPct}%` }}
                        className="bg-emerald-600 h-full transition-all"
                        title={`Paid: ${formatINR(paid)}`}
                      />
                    )}
                    {approvedPct > 0 && (
                      <div
                        style={{ width: `${approvedPct}%` }}
                        className="bg-amber-400 h-full transition-all"
                        title={`Approved (unpaid): ${formatINR(approvedUnpaid)}`}
                      />
                    )}
                    {remainingPct > 0 && (
                      <div
                        style={{ width: `${remainingPct}%` }}
                        className="bg-slate-200 h-full transition-all"
                        title={`Remaining: ${formatINR(remaining)}`}
                      />
                    )}
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-[11px] tabular-nums">
                    <div>
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <span className="h-2 w-2 rounded-full bg-emerald-600" /> Paid
                      </span>
                      <p className="font-bold text-emerald-800">{formatINR(paid)}</p>
                    </div>
                    <div>
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <span className="h-2 w-2 rounded-full bg-amber-400" /> Approved Unpaid
                      </span>
                      <p className="font-bold text-amber-800">{formatINR(approvedUnpaid)}</p>
                    </div>
                    <div>
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <span className="h-2 w-2 rounded-full bg-slate-400" /> Remaining
                      </span>
                      <p className="font-bold text-forest-900">{formatINR(remaining)}</p>
                    </div>
                  </div>
                  <p className="text-[11px] text-slate-600 pt-1 border-t border-slate-200/70">
                    {p.status === "ACTIVE" && remaining > 0
                      ? `Remaining balance stays available for new damage until ${p.end_date}.`
                      : p.status === "EXHAUSTED" || remaining <= 0
                      ? "Sum insured fully utilized. Enroll in a new policy for a new season."
                      : `Policy ${p.status.toLowerCase()} (valid till ${p.end_date}).`}
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-100 text-xs">
                  <div>
                    <span className="text-slate-400 block">Farm & Crop</span>
                    <span className="font-semibold text-slate-800">{p.farm_name} ({p.crop_type})</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Total Cover</span>
                    <span className="font-bold text-forest-900 tabular-nums">{formatINR(p.sum_insured)}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Premium Paid</span>
                    <span className="font-semibold text-slate-900 tabular-nums">{formatINR(p.premium_paid)}</span>
                  </div>
                </div>

                <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                  <span>Valid till: {p.end_date}</span>
                  <span>
                    Threshold: {p.min_damage_threshold_pct}% · Deductible: {p.deductible_pct}% ({p.deductible_scope === "PER_CLAIM" ? "Per Claim" : "Once/Policy"})
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
