import React, { useState } from "react";
import { AlertTriangle, Play, ShieldAlert, ShieldCheck, Zap } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { RiskBadge } from "../../components/UI";

const SCENARIO_BUTTONS = [
  { id: "reused_photo", label: "Reused Photo (SHA-256)" },
  { id: "resized_duplicate_photo", label: "Resized Photo (pHash)" },
  { id: "gps_20km_away", label: "GPS 20 km Away" },
  { id: "multi_insurer_overlap", label: "Same Plot, 2 Insurers" },
  { id: "edited_photo_exif", label: "Edited Photo EXIF" },
  { id: "late_claim", label: "Late Claim (>7 days)" },
  { id: "fake_village_cluster", label: "Fake Village Cluster" },
];

export default function AttackSimulatorPage() {
  const { showToast } = useToast();
  const [results, setResults] = useState([]);
  const [running, setRunning] = useState(false);

  const runSimulation = async (scenarioId = null) => {
    setRunning(true);
    try {
      const res = await api.post("/fraud/simulate-attack", scenarioId ? { scenario: scenarioId } : {});
      setResults(res.data.scenarios || []);
      showToast(
        scenarioId
          ? `Simulated ${scenarioId.replace(/_/g, " ")} (dry-run)`
          : `Simulated all ${res.data.scenarios?.length || 0} adversarial scenarios (dry-run)`
      );
    } catch (err) {
      showToast(err.response?.data?.detail || "Simulator disabled or failed", "error");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            InsurerShield AI — Fraud Attack Simulator
          </h1>
          <p className="text-sm text-slate-500">
            Dry-run adversarial scenarios through the real scoring, pHash, EXIF, and intake validation pipeline (nothing saved to DB).
          </p>
        </div>
        <button
          type="button"
          disabled={running}
          onClick={() => runSimulation(null)}
          className="h-11 px-5 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2 hover:bg-forest-800 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          <span>{running ? "Running Dry-Run..." : "Run All 7 Attacks"}</span>
        </button>
      </div>

      <div className="rounded-2xl bg-white border border-slate-200 p-4 flex flex-wrap gap-2">
        {SCENARIO_BUTTONS.map((sc) => (
          <button
            key={sc.id}
            type="button"
            disabled={running}
            onClick={() => runSimulation(sc.id)}
            className="h-10 px-3.5 rounded-xl bg-slate-100 hover:bg-forest-50 hover:text-forest-900 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 transition-colors"
          >
            <Zap className="h-3.5 w-3.5 text-amber-600" />
            <span>{sc.label}</span>
          </button>
        ))}
      </div>

      {results.length > 0 && (
        <div className="grid md:grid-cols-2 gap-4">
          {results.map((r) => (
            <div key={r.scenario_id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[11px] font-mono uppercase text-slate-400">DRY-RUN SCENARIO</span>
                  <h3 className="text-base font-bold text-slate-900">{r.title}</h3>
                </div>
                <RiskBadge level={r.risk_level} score={r.risk_score} />
              </div>
              <p className="text-xs text-slate-600">{r.description}</p>

              {r.would_block_at_intake && (
                <div className="rounded-xl bg-amber-50 border border-amber-300 px-3 py-2 text-xs font-semibold text-amber-900 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700" />
                  <span>{r.intake_reason}</span>
                </div>
              )}

              <div className="space-y-1.5">
                <p className="text-[11px] font-bold uppercase text-rose-700">Hard Rule Flags</p>
                {r.hard_rule_flags?.length > 0 ? (
                  r.hard_rule_flags.map((f, i) => (
                    <div key={i} className="rounded-lg bg-rose-50 border border-rose-200 px-2.5 py-1.5 text-xs text-rose-900">
                      <ShieldAlert className="h-3.5 w-3.5 inline mr-1" />
                      <strong>{f.label}:</strong> {f.explanation}
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500">None triggered (caught by model contributions).</p>
                )}
              </div>

              <div className="space-y-1 pt-2 border-t border-slate-100">
                <p className="text-[11px] font-bold uppercase text-slate-500">Top Model Contributions (SHAP)</p>
                {(r.model_contributions || []).slice(0, 3).map((c, i) => (
                  <div key={i} className="flex items-center justify-between text-xs text-slate-700">
                    <span>{c.label}</span>
                    <span className="font-mono font-bold">
                      {c.impact_score >= 0 ? `+${c.impact_score.toFixed(3)}` : c.impact_score.toFixed(3)}
                    </span>
                  </div>
                ))}
              </div>

              {r.extra_signals?.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-1">
                  {r.extra_signals.map((sig, i) => (
                    <span key={i} className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[10px] font-mono">
                      <ShieldCheck className="h-3 w-3 text-forest-700" /> {sig}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
