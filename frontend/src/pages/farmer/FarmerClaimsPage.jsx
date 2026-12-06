import React, { useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Download,
  MapPin,
  Plus,
} from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { EmptyState, formatINR, StatusBadge, StepProgressBar } from "../../components/UI";

const TIMELINE_STEPS = ["SUBMITTED", "UNDER_REVIEW", "INVESTIGATION", "APPROVED", "PAID"];

export default function FarmerClaimsPage() {
  const { showToast } = useToast();
  const [claims, setClaims] = useState([]);
  const [policies, setPolicies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [files, setFiles] = useState([]);

  const [form, setForm] = useState({
    farmer_policy_id: "",
    damage_cause: "FLOOD",
    incident_date: new Date().toISOString().slice(0, 10),
    claimed_damage_pct: "35",
    description: "",
    reported_latitude: "20.4792",
    reported_longitude: "86.1108",
  });

  const loadAll = () => {
    setLoading(true);
    Promise.all([api.get("/claims"), api.get("/farmers/policies")])
      .then(([cRes, pRes]) => {
        setClaims(cRes.data);
        setPolicies(pRes.data);
        if (pRes.data.length > 0 && !form.farmer_policy_id) {
          setForm((prev) => ({ ...prev, farmer_policy_id: pRes.data[0].id }));
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
  }, []);

  const captureGps = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((prev) => ({
          ...prev,
          reported_latitude: pos.coords.latitude.toFixed(6),
          reported_longitude: pos.coords.longitude.toFixed(6),
        }));
        showToast("Current location captured!");
      },
      () => showToast("GPS unavailable; keeping farm coordinates.", "warning")
    );
  };

  const handleSubmitClaim = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, String(v)));
      files.forEach((f) => fd.append("files", f));
      const res = await api.post("/claims", fd);
      showToast(`Claim ${res.data.claim_number} submitted for Officer Review!`);
      setWizardOpen(false);
      setStep(0);
      setFiles([]);
      loadAll();
    } catch (err) {
      showToast(err.response?.data?.detail || "Claim submission failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const downloadClaimReport = async (claimId, claimNumber) => {
    try {
      const res = await api.get(`/damage/claims/${claimId}/report.pdf`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${claimNumber}-damage-report.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("Could not download PDF report", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            Crop Damage Claims & Live Tracker
          </h1>
          <p className="text-sm text-slate-500">
            Submit geo-tagged evidence and follow every officer verification stage.
          </p>
        </div>
        <button
          onClick={() => setWizardOpen((v) => !v)}
          className="h-12 px-5 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center justify-center gap-2 hover:bg-forest-800"
        >
          <Plus className="h-4 w-4" />
          <span>{wizardOpen ? "Close Claim Form" : "Submit New Claim"}</span>
        </button>
      </div>

      {/* Progressive Claim Filing Wizard */}
      {wizardOpen && (
        <form
          onSubmit={handleSubmitClaim}
          className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
        >
          <StepProgressBar
            steps={["Select Policy", "Damage Details", "Photos & GPS"]}
            currentStep={step}
          />

          {step === 0 && (
            <div className="space-y-3">
              <label className="block text-xs font-semibold text-slate-700">
                Choose Active Policy
              </label>
              {policies.length === 0 ? (
                <p className="text-sm text-rose-700">You need an active policy before filing a claim.</p>
              ) : (
                <div className="grid sm:grid-cols-2 gap-3">
                  {policies.map((p) => (
                    <button
                      type="button"
                      key={p.id}
                      onClick={() => setForm({ ...form, farmer_policy_id: p.id })}
                      className={`text-left rounded-xl border p-4 min-h-[64px] transition-all ${
                        form.farmer_policy_id === p.id
                          ? "border-forest-700 bg-forest-50 ring-2 ring-forest-700/15"
                          : "border-slate-200 bg-white hover:border-slate-300"
                      }`}
                    >
                      <p className="text-xs font-mono text-slate-500">{p.policy_number}</p>
                      <p className="text-sm font-bold text-slate-900">{p.policy_name}</p>
                      <p className="text-xs text-forest-800 mt-0.5">
                        {p.insurer_name} · Cover {formatINR(p.sum_insured)}
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {step === 1 && (
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Damage Cause *</label>
                <select
                  value={form.damage_cause}
                  onChange={(e) => setForm({ ...form, damage_cause: e.target.value })}
                  className="w-full h-12 rounded-xl border border-slate-300 px-3 text-sm bg-white"
                >
                  {["FLOOD", "DROUGHT", "HAILSTORM", "CYCLONE", "PEST", "DISEASE", "UNSEASONAL_RAIN", "FIRE"].map(
                    (c) => (
                      <option key={c} value={c}>{c.replace(/_/g, " ")}</option>
                    )
                  )}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Incident Date *</label>
                <input
                  type="date"
                  required
                  value={form.incident_date}
                  onChange={(e) => setForm({ ...form, incident_date: e.target.value })}
                  className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Estimated Crop Damage % ({form.claimed_damage_pct}%)
                </label>
                <input
                  type="range"
                  min="5"
                  max="100"
                  value={form.claimed_damage_pct}
                  onChange={(e) => setForm({ ...form, claimed_damage_pct: e.target.value })}
                  className="w-full h-3 mt-3 range-forest"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description *</label>
                <textarea
                  required
                  rows={2}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Describe visible crop damage..."
                  className="w-full rounded-xl border border-slate-300 p-3 text-sm"
                />
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={captureGps}
                  className="h-11 px-4 rounded-xl bg-forest-50 text-forest-900 border border-forest-200 text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <MapPin className="h-4 w-4" /> Capture My Field GPS
                </button>
                <span className="text-xs text-slate-600 tabular-nums">
                  Pin: {form.reported_latitude}, {form.reported_longitude}
                </span>
              </div>

              <label className="block border-2 border-dashed border-slate-300 rounded-2xl p-6 text-center cursor-pointer hover:border-forest-600">
                <Camera className="h-8 w-8 text-forest-800 mx-auto mb-2" />
                <p className="text-sm font-semibold text-slate-800">
                  {files.length > 0 ? `${files.length} file(s) attached` : "Upload Crop Damage Photos / Documents"}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Auto-verified for SHA-256 duplicate hashes & EXIF integrity
                </p>
                <input
                  type="file"
                  multiple
                  accept="image/*,.pdf"
                  className="hidden"
                  onChange={(e) => setFiles(Array.from(e.target.files || []))}
                />
              </label>
            </div>
          )}

          <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between">
            <button
              type="button"
              disabled={step === 0}
              onClick={() => setStep((s) => Math.max(0, s - 1))}
              className="h-12 px-5 rounded-xl border border-slate-300 text-sm font-semibold text-slate-700 disabled:opacity-40"
            >
              Previous
            </button>
            {step < 2 ? (
              <button
                type="button"
                onClick={() => setStep((s) => s + 1)}
                className="h-12 px-6 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800"
              >
                Continue
              </button>
            ) : (
              <button
                type="submit"
                disabled={submitting || !form.farmer_policy_id}
                className="h-12 px-6 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800 inline-flex items-center gap-2"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>{submitting ? "Submitting Claim..." : "Submit Claim"}</span>
              </button>
            )}
          </div>
        </form>
      )}

      {/* Claims List with Vertical/Stepper Timeline */}
      {loading ? (
        <p className="text-sm text-slate-500">Loading claims...</p>
      ) : claims.length === 0 ? (
        <EmptyState
          title="No claims filed yet"
          description="If your crop suffered damage from flood, drought, hailstorm, or pests, file a claim above."
        />
      ) : (
        <div className="space-y-4">
          {claims.map((c) => {
            const activeIdx =
              c.status === "REJECTED"
                ? 3
                : Math.max(0, TIMELINE_STEPS.indexOf(c.status));
            return (
              <div key={c.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="text-base font-bold text-slate-900">{c.claim_number}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {c.insurer_name} · {c.policy_name} · {c.farm_name} ({c.crop_type}) · Incident {c.incident_date}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-left sm:text-right">
                      <p className="text-xs text-slate-500">
                        {c.status === "PAID" || c.status === "APPROVED" ? "Approved Payout" : "AI Recommended"}
                      </p>
                      <p className="text-lg font-extrabold text-forest-900 tabular-nums">
                        {formatINR(c.approved_payout ?? c.recommended_payout ?? 0)}
                      </p>
                    </div>
                    <button
                      onClick={() => downloadClaimReport(c.id, c.claim_number)}
                      className="h-10 px-3 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" /> Report
                    </button>
                  </div>
                </div>

                {/* Progress Timeline */}
                <div className="grid grid-cols-5 gap-2 pt-2">
                  {TIMELINE_STEPS.map((st, idx) => {
                    const label =
                      idx === 3 && c.status === "REJECTED" ? "REJECTED" : st.replace(/_/g, " ");
                    const reached = idx <= activeIdx;
                    const isRejected = idx === 3 && c.status === "REJECTED";
                    return (
                      <div key={st} className="text-center">
                        <div
                          className={`h-2 rounded-full mb-1.5 ${
                            isRejected
                              ? "bg-rose-500"
                              : reached
                              ? "bg-forest-700"
                              : "bg-slate-200"
                          }`}
                        />
                        <p
                          className={`text-[10px] font-semibold ${
                            isRejected
                              ? "text-rose-700"
                              : reached
                              ? "text-forest-900"
                              : "text-slate-400"
                          }`}
                        >
                          {label}
                        </p>
                      </div>
                    );
                  })}
                </div>

                {c.history?.length > 0 && (
                  <div className="rounded-xl bg-slate-50 border border-slate-100 p-3 space-y-1.5">
                    {c.history.slice(-3).map((h) => (
                      <div key={h.id} className="flex items-start gap-2 text-xs text-slate-600">
                        <Clock className="h-3.5 w-3.5 text-slate-400 mt-0.5 shrink-0" />
                        <span>
                          <strong>{h.to_status}</strong>: {h.note}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
