import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert, ArrowRight } from "lucide-react";
import { api } from "../../services/api";
import { EmptyState, formatINR, RiskBadge, StatusBadge } from "../../components/UI";

export default function FraudAlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/fraud/alerts?min_score=45")
      .then((res) => setAlerts(res.data))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">
          AI Fraud Alerts Queue
        </h1>
        <p className="text-sm text-slate-500">
          Suspicious claims ranked by XGBoost + Isolation Forest anomaly risk score with per-claim SHAP explanations.
        </p>
        <p className="text-xs text-slate-400 italic mt-0.5">
          Prototype model trained on synthetic data. Advisory only.
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Scanning claims...</p>
      ) : alerts.length === 0 ? (
        <EmptyState title="No high-risk alerts" description="All recent claims fall within normal risk thresholds." />
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <div
              key={a.id}
              className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="space-y-2 flex-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <ShieldAlert className="h-4 w-4 text-rose-600" />
                  <span className="font-mono font-bold text-slate-900">{a.claim_number}</span>
                  <RiskBadge level={a.fraud_risk_level} score={a.fraud_score} />
                  <StatusBadge status={a.status} />
                </div>
                <p className="text-xs text-slate-600">
                  <strong>{a.farmer_name}</strong> · {a.village}, {a.district} · {a.crop_type} ({a.damage_cause}) · Claimed {formatINR(a.claimed_amount)}
                </p>
                <div className="flex flex-wrap gap-2">
                  {(a.fraud_reasons || []).slice(0, 3).map((r, i) => (
                    <span
                      key={i}
                      className="text-[11px] px-2.5 py-1 rounded-lg bg-rose-50 text-rose-800 border border-rose-100"
                    >
                      {r.label}: {r.explanation}
                    </span>
                  ))}
                </div>
              </div>
              <Link
                to="/insurer/claims"
                className="h-10 px-4 rounded-xl bg-forest-900 text-white text-xs font-semibold inline-flex items-center gap-1.5 shrink-0 self-start lg:self-center"
              >
                Review in Queue <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
