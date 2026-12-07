import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  Search,
  ShieldAlert,
  UserCheck,
  Wallet,
  XCircle,
} from "lucide-react";
import { api, getBackendAssetUrl } from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import {
  formatINR,
  ModalDrawer,
  RiskBadge,
  StatusBadge,
} from "../../components/UI";

export default function InsurerClaimsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const [claims, setClaims] = useState([]);
  const [investigators, setInvestigators] = useState([]);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [riskFilter, setRiskFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [selected, setSelected] = useState(null);
  const [decisionReason, setDecisionReason] = useState("");
  const [approvedPayout, setApprovedPayout] = useState("");
  const [assignInvId, setAssignInvId] = useState("");
  const [invNotes, setInvNotes] = useState("");
  const [acting, setActing] = useState(false);

  const canDecide = ["INSURER_OFFICER", "INSURER_ADMIN"].includes(user?.role);

  const loadClaims = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (riskFilter !== "ALL") params.set("risk_level", riskFilter);
    if (search.trim()) params.set("search", search.trim());

    Promise.all([
      api.get(`/claims?${params.toString()}`),
      canDecide ? api.get("/claims/insurer/investigators") : Promise.resolve({ data: [] }),
    ])
      .then(([cRes, iRes]) => {
        setClaims(cRes.data);
        setInvestigators(iRes.data);
        if (iRes.data.length > 0 && !assignInvId) setAssignInvId(iRes.data[0].id);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadClaims();
  }, [statusFilter, riskFilter]);

  const openClaim = (claim) => {
    setSelected(claim);
    setApprovedPayout("");
    setDecisionReason("");
    setInvNotes(claim.investigation_notes || "");
  };

  const handleDecision = async (decision) => {
    if (!selected) return;
    if (decisionReason.trim().length < 5) {
      showToast("Please provide a decision reason (min 5 characters).", "warning");
      return;
    }
    setActing(true);
    try {
      const res = await api.post(`/claims/${selected.id}/decision`, {
        decision,
        approved_payout: decision === "APPROVED" ? Number(approvedPayout) : null,
        reason: decisionReason,
      });
      setSelected(res.data);
      showToast(`Claim ${res.data.claim_number} marked ${decision}.`);
      loadClaims();
    } catch (err) {
      showToast(err.response?.data?.detail || "Action failed", "error");
    } finally {
      setActing(false);
    }
  };

  const handleAssignInvestigator = async () => {
    if (!selected || !assignInvId) return;
    setActing(true);
    try {
      const res = await api.post(`/claims/${selected.id}/assign-investigator`, {
        investigator_id: assignInvId,
        notes: invNotes || "Field verification requested by officer.",
      });
      setSelected(res.data);
      showToast("Investigator assigned & claim moved to INVESTIGATION.");
      loadClaims();
    } catch (err) {
      showToast(err.response?.data?.detail || "Assignment failed", "error");
    } finally {
      setActing(false);
    }
  };

  const handleSaveInvNotes = async () => {
    if (!selected || invNotes.trim().length < 5) return;
    setActing(true);
    try {
      const res = await api.post(`/claims/${selected.id}/investigation-notes`, {
        investigation_notes: invNotes,
      });
      setSelected(res.data);
      showToast("Investigation notes saved.");
      loadClaims();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not save notes", "error");
    } finally {
      setActing(false);
    }
  };

  const handleSettle = async () => {
    if (!selected) return;
    setActing(true);
    try {
      const res = await api.post(`/claims/${selected.id}/settle`, {
        payment_method: "DBT_BANK",
      });
      setSelected(res.data);
      showToast(`Payout settled! Ref: ${res.data.settlement_reference}`);
      loadClaims();
    } catch (err) {
      showToast(err.response?.data?.detail || "Settlement failed", "error");
    } finally {
      setActing(false);
    }
  };

  const exportFile = async (format) => {
    try {
      const res = await api.get(`/claims/export?format=${format}`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `claims-register.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("Export failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            InsurerShield AI — Claims Workbench & Officer Triage
          </h1>
          <p className="text-sm text-slate-500">
            AI recommends damage % and fraud score; human officers hold sole authority to approve or reject.
          </p>
        </div>
        {canDecide && (
          <div className="flex gap-2">
            <button
              onClick={() => exportFile("csv")}
              className="h-10 px-3.5 rounded-xl border border-slate-300 bg-white text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> CSV
            </button>
            <button
              onClick={() => exportFile("pdf")}
              className="h-10 px-3.5 rounded-xl border border-slate-300 bg-white text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> PDF
            </button>
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="rounded-2xl bg-white border border-slate-200 p-4 flex flex-wrap gap-3 items-center justify-between">
        <div className="flex flex-wrap gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-300 px-3 text-xs font-semibold bg-white"
          >
            <option value="ALL">All Statuses</option>
            {["SUBMITTED", "UNDER_REVIEW", "INVESTIGATION", "INFO_REQUESTED", "APPROVED", "PAID", "REJECTED"].map(
              (s) => (
                <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
              )
            )}
          </select>
          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-300 px-3 text-xs font-semibold bg-white"
          >
            <option value="ALL">All Fraud Risks</option>
            {["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((r) => (
              <option key={r} value={r}>{r} Risk</option>
            ))}
          </select>
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadClaims()}
            placeholder="Search claim #, farmer, crop..."
            className="w-full h-10 rounded-xl border border-slate-300 pl-9 pr-3 text-xs"
          />
        </div>
      </div>

      {/* Claims Table */}
      <div className="rounded-2xl bg-white border border-slate-200 overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3.5">Claim</th>
                <th className="text-left px-4 py-3.5">Farmer & Plot</th>
                <th className="text-left px-4 py-3.5">Peril</th>
                <th className="text-right px-4 py-3.5">Assessed %</th>
                <th className="text-right px-4 py-3.5">Rec. Payout</th>
                <th className="text-left px-4 py-3.5">Fraud Risk</th>
                <th className="text-left px-4 py-3.5">Status</th>
                <th className="text-right px-4 py-3.5">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={8} className="p-8 text-center text-slate-500">Loading claims...</td>
                </tr>
              ) : claims.length === 0 ? (
                <tr>
                  <td colSpan={8} className="p-8 text-center text-slate-500">No matching claims found.</td>
                </tr>
              ) : (
                claims.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3.5">
                      <span className="font-mono font-bold text-slate-900">{c.claim_number}</span>
                      <div className="text-[11px] text-slate-400">{c.incident_date}</div>
                      {c.fast_track_eligible && (
                        <div className="flex flex-wrap items-center gap-1 mt-1">
                          <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold text-[10px]">
                            Fast-track eligible
                          </span>
                          {c.sla_hours_remaining !== null && c.sla_hours_remaining !== undefined && (
                            <span className="px-1.5 py-0.5 rounded bg-sky-100 text-sky-800 font-semibold text-[10px] tabular-nums">
                              {c.sla_hours_remaining >= 0
                                ? `SLA: ${c.sla_hours_remaining}h left`
                                : `SLA: +${Math.abs(c.sla_hours_remaining)}h overdue`}
                            </span>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-slate-900">{c.farmer_name}</div>
                      <div className="text-[11px] text-slate-500">
                        {c.district} · {c.crop_type}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 font-medium text-slate-700">{c.damage_cause}</td>
                    <td className="px-4 py-3.5 text-right font-semibold tabular-nums">
                      {c.assessed_damage_pct ?? c.claimed_damage_pct}%
                    </td>
                    <td className="px-4 py-3.5 text-right font-bold text-forest-900 tabular-nums">
                      {formatINR(c.approved_payout ?? c.recommended_payout ?? c.claimed_amount)}
                    </td>
                    <td className="px-4 py-3.5">
                      <RiskBadge level={c.fraud_risk_level} score={c.fraud_score} />
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <button
                        onClick={() => openClaim(c)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-forest-900 text-white font-semibold hover:bg-forest-800"
                      >
                        <Eye className="h-3.5 w-3.5" /> Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Slide-Over Claim Intelligence Workbench */}
      <ModalDrawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? `Claim ${selected.claim_number} — Intelligence Review` : ""}
        wide
      >
        {selected && (
          <div className="space-y-6">
            <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900 flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0" />
              <span>
                <strong>Governance Guardrail:</strong> AI damage & fraud scores are advisory only. Human Officer review is mandatory.
              </span>
            </div>

            {/* Summary Strip */}
            <div className="grid sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-400 block">Farmer & Crop</span>
                <span className="font-bold text-slate-900">{selected.farmer_name}</span>
                <span className="block text-slate-500">{selected.crop_type} · {selected.village}</span>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-400 block">Claimed vs Assessed (This Event)</span>
                <span className="font-bold text-slate-900 tabular-nums">
                  {selected.claimed_damage_pct}% vs {selected.assessed_damage_pct ?? "—"}%
                </span>
                <span className="block text-slate-500">
                  Damage already compensated: {Number(selected.damage_compensated_pct ?? 0).toFixed(1)}%
                  {selected.damage_assessment_json?.ndvi_is_simulated !== false && " · NDVI: SIMULATED (demo)"}
                </span>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-400 block">CropLoss Advisory Range</span>
                <span className="font-bold text-forest-900 text-sm tabular-nums">
                  {selected.damage_assessment_json?.payout_estimate?.indicative_min_payout != null
                    ? `${formatINR(selected.damage_assessment_json.payout_estimate.indicative_min_payout)} – ${formatINR(selected.damage_assessment_json.payout_estimate.indicative_max_payout)}`
                    : formatINR(selected.recommended_payout)}
                </span>
                <span className="block text-slate-500">Remaining: {formatINR(selected.remaining_sum_insured ?? selected.sum_insured)}</span>
                {selected.fast_track_eligible && (
                  <span className="inline-block mt-1 px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold text-[10px]">
                    MicroShield Fast-track eligible
                    {selected.sla_hours_remaining != null ? ` · SLA ${selected.sla_hours_remaining}h` : ""}
                  </span>
                )}
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-400 block">Fraud Score & Status</span>
                <div className="mt-1 flex flex-col gap-1">
                  <RiskBadge level={selected.fraud_risk_level} score={selected.fraud_score} />
                  <StatusBadge status={selected.status} />
                </div>
              </div>
            </div>

            {/* Policy Sum Insured Ledger Card */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900">Policy Sum Insured Ledger</h3>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-500">Valid till {selected.policy_valid_till || "—"}</span>
                  {selected.policy_status && <StatusBadge status={selected.policy_status} />}
                </div>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs tabular-nums">
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <span className="text-slate-400 block">Sum Insured</span>
                  <span className="font-bold text-slate-900 text-sm">{formatINR(selected.sum_insured)}</span>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <span className="text-slate-400 block">Already Paid</span>
                  <span className="font-bold text-emerald-700 text-sm">{formatINR(selected.total_paid ?? 0)}</span>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <span className="text-slate-400 block">Remaining Cover</span>
                  <span className="font-bold text-forest-900 text-sm">
                    {formatINR(selected.remaining_sum_insured ?? selected.sum_insured)}
                  </span>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <span className="text-slate-400 block">Damage Already Compensated</span>
                  <span className="font-bold text-amber-700 text-sm">
                    {Number(selected.damage_compensated_pct ?? 0).toFixed(1)}%
                  </span>
                </div>
              </div>
            </div>

            {/* AI Fraud Explainability: Hard Rule Flags + SHAP Model Contributions */}
            <div className="rounded-2xl border border-slate-200 p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-slate-900">
                  InsurerShield AI — Fraud & Anomaly Explainability
                </h3>
                <span className="text-[11px] text-slate-500">
                  {selected.fraud_model_notice || "Prototype model trained on synthetic data. Advisory only."}
                </span>
              </div>

              {/* Section 1: Hard Rule Flags */}
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-rose-700">
                  Hard Rule Flags
                </p>
                {(selected.fraud_hard_rules || []).length > 0 ? (
                  <div className="space-y-1.5 text-xs">
                    {selected.fraud_hard_rules.map((r, i) => (
                      <div key={i} className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-rose-900">
                        <strong>{r.label}</strong>: {r.explanation}
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">
                    No hard rule violations triggered.
                  </p>
                )}
              </div>

              {/* Section 2: Model Contributions (SHAP) */}
              <div className="space-y-2 pt-2 border-t border-slate-100">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Model Contributions (Per-Claim SHAP Values)
                </p>
                {(selected.fraud_model_contributions || selected.fraud_reasons || []).length > 0 && (
                  <div className="h-44">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        layout="vertical"
                        data={selected.fraud_model_contributions?.length > 0 ? selected.fraud_model_contributions : selected.fraud_reasons}
                        margin={{ left: 20, right: 20 }}
                      >
                        <XAxis type="number" tick={{ fontSize: 10 }} />
                        <YAxis
                          type="category"
                          dataKey="label"
                          width={175}
                          tick={{ fontSize: 10 }}
                        />
                        <Tooltip />
                        <Bar dataKey="impact_score" fill="#d97706" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
                <div className="space-y-1.5 text-xs">
                  {(selected.fraud_model_contributions?.length > 0 ? selected.fraud_model_contributions : selected.fraud_reasons || []).map((r, i) => (
                    <div
                      key={i}
                      className={`rounded-lg px-3 py-2 flex items-center justify-between gap-2 ${
                        r.direction === "DECREASES_RISK"
                          ? "bg-emerald-50/70 text-emerald-900"
                          : "bg-slate-50 text-slate-700"
                      }`}
                    >
                      <span>
                        <strong>{r.label}</strong>: {r.explanation}
                      </span>
                      <span className="font-mono text-[11px] font-bold shrink-0">
                        {Number(r.impact_score) >= 0 ? `+${Number(r.impact_score).toFixed(3)}` : Number(r.impact_score).toFixed(3)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <p className="text-[11px] text-slate-500 italic pt-1 border-t border-slate-100">
                Prototype model trained on synthetic data. Advisory only.
              </p>
            </div>

            {/* Field Evidence & Weather */}
            <div className="grid sm:grid-cols-2 gap-4">
              <div className="rounded-2xl border border-slate-200 p-4 space-y-2">
                <h3 className="text-sm font-bold text-slate-900">Uploaded Field Evidence</h3>
                {selected.evidence?.length > 0 ? (
                  selected.evidence.map((ev) => (
                    <div key={ev.id} className="rounded-xl border border-slate-200 overflow-hidden">
                      <img
                        src={getBackendAssetUrl(ev.file_url)}
                        alt={ev.file_name}
                        className="w-full h-36 object-cover bg-slate-100"
                      />
                      <div className="p-2.5 text-[11px] space-y-1">
                        <div className="flex items-center justify-between gap-1.5">
                          <span className="font-semibold truncate">{ev.file_name}</span>
                          <div className="flex items-center gap-1 shrink-0">
                            {ev.exif_metadata?.unverified_source && (
                              <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">
                                UNVERIFIED SOURCE
                              </span>
                            )}
                            {ev.is_duplicate_hash && (
                              <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-800 font-bold">
                                DUPLICATE / NEAR-DUP
                              </span>
                            )}
                          </div>
                        </div>
                        <p className="font-mono text-slate-400 truncate">SHA256: {ev.sha256_hash}</p>
                        {ev.phash && <p className="font-mono text-slate-400 truncate">pHash: {ev.phash}</p>}
                        {ev.exif_metadata?.exif_flags?.length > 0 && (
                          <div className="flex flex-wrap gap-1 pt-1">
                            {ev.exif_metadata.exif_flags.map((flag, fi) => (
                              <span key={fi} className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[10px]">
                                {flag}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-slate-500">No photos attached.</p>
                )}
              </div>

              <div className="rounded-2xl border border-slate-200 p-4 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-900">Weather & Telemetry Snapshot</h3>
                  {selected.weather_snapshot?.source === "unavailable" || selected.weather_snapshot?.severity_score == null ? (
                    <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-bold text-[10px]">
                      Weather unverified
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-bold text-[10px]">
                      {selected.weather_snapshot?.source}
                    </span>
                  )}
                </div>
                {selected.weather_snapshot?.source === "unavailable" || selected.weather_snapshot?.severity_score == null ? (
                  <p className="text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2.5">
                    Weather unverified — Open-Meteo archive/forecast telemetry was unavailable; weather signal treated as neutral.
                  </p>
                ) : (
                  <>
                    <p><strong>Temperature:</strong> {selected.weather_snapshot?.temperature_c ?? "—"} °C</p>
                    <p><strong>7-Day Rainfall:</strong> {selected.weather_snapshot?.rainfall_mm_7d ?? "—"} mm</p>
                    <p><strong>Wind Speed:</strong> {selected.weather_snapshot?.windspeed_kmh ?? "—"} km/h</p>
                    <p><strong>Severity Score:</strong> {selected.weather_snapshot?.severity_score ?? "—"}</p>
                  </>
                )}
                <p><strong>Advisory:</strong> {selected.weather_snapshot?.advisory ?? "Weather unverified"}</p>
                <p className="text-slate-500">
                  <strong>NDVI ({selected.damage_assessment_json?.ndvi_is_simulated !== false ? "SIMULATED demo" : "Satellite"}):</strong>{" "}
                  {selected.ndvi_score ?? "—"}
                </p>
                <p className="pt-2 border-t border-slate-100 text-slate-600">{selected.description}</p>
              </div>
            </div>

            {/* Investigator Notes / Assignment */}
            <div className="rounded-2xl border border-slate-200 p-4 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Field Investigation Workflow</h3>
              <textarea
                rows={2}
                value={invNotes}
                onChange={(e) => setInvNotes(e.target.value)}
                placeholder="Field verification notes..."
                className="w-full rounded-xl border border-slate-300 p-2.5 text-xs"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={acting}
                  onClick={handleSaveInvNotes}
                  className="h-9 px-3.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Save Investigation Notes
                </button>
                {canDecide && investigators.length > 0 && selected.status !== "PAID" && (
                  <div className="flex items-center gap-2">
                    <select
                      value={assignInvId}
                      onChange={(e) => setAssignInvId(e.target.value)}
                      className="h-9 rounded-xl border border-slate-300 px-2.5 text-xs bg-white"
                    >
                      {investigators.map((inv) => (
                        <option key={inv.id} value={inv.id}>{inv.full_name}</option>
                      ))}
                    </select>
                    <button
                      type="button"
                      disabled={acting}
                      onClick={handleAssignInvestigator}
                      className="h-9 px-3.5 rounded-xl bg-amber-600 text-white text-xs font-semibold inline-flex items-center gap-1 hover:bg-amber-700"
                    >
                      <UserCheck className="h-3.5 w-3.5" /> Assign Investigator
                    </button>
                  </div>
                )}
              </div>
            </div>

            {/* Officer Decision & Settlement Panel (RBAC) */}
            {canDecide && selected.status !== "PAID" && (
              <div className="rounded-2xl border-2 border-forest-800/20 bg-forest-50/40 p-4 space-y-3">
                <h3 className="text-sm font-bold text-slate-900">
                  Authorized Officer Decision & Settlement
                </h3>
                {selected.status !== "APPROVED" ? (
                  <>
                    <div className="grid sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Approved Payout (INR) — Max {formatINR(selected.remaining_sum_insured ?? selected.sum_insured)}
                        </label>
                        <input
                          type="number"
                          step="0.01"
                          required
                          placeholder={`Enter <= ${formatINR(selected.remaining_sum_insured ?? selected.sum_insured)}`}
                          value={approvedPayout}
                          onChange={(e) => setApprovedPayout(e.target.value)}
                          className={`w-full h-10 rounded-xl border bg-white px-3 text-sm tabular-nums ${
                            Number(approvedPayout || 0) > Number(selected.remaining_sum_insured ?? selected.sum_insured ?? 0)
                              ? "border-rose-500 ring-2 ring-rose-500/20"
                              : "border-slate-300"
                          }`}
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Officer Decision Reason *
                        </label>
                        <input
                          value={decisionReason}
                          onChange={(e) => setDecisionReason(e.target.value)}
                          placeholder="e.g. Field photo & NDVI drop verified"
                          className="w-full h-10 rounded-xl border border-slate-300 bg-white px-3 text-sm"
                        />
                      </div>
                    </div>
                    {Number(approvedPayout || 0) > Number(selected.remaining_sum_insured ?? selected.sum_insured ?? 0) && (
                      <div className="rounded-xl bg-rose-50 border border-rose-300 px-3 py-2 text-xs font-semibold text-rose-800 flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
                        <span>
                          Approved payout ({formatINR(approvedPayout)}) exceeds remaining sum insured (
                          {formatINR(selected.remaining_sum_insured ?? selected.sum_insured ?? 0)}). Reduce amount to approve.
                        </span>
                      </div>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={
                          acting ||
                          Number(approvedPayout || 0) <= 0 ||
                          Number(approvedPayout || 0) > Number(selected.remaining_sum_insured ?? selected.sum_insured ?? 0)
                        }
                        onClick={() => handleDecision("APPROVED")}
                        className="h-10 px-4 rounded-xl bg-forest-900 text-white text-xs font-semibold inline-flex items-center gap-1.5 hover:bg-forest-800 disabled:opacity-45 disabled:cursor-not-allowed"
                      >
                        <CheckCircle2 className="h-4 w-4" /> Approve Claim
                      </button>
                      <button
                        type="button"
                        disabled={acting}
                        onClick={() => handleDecision("INFO_REQUESTED")}
                        className="h-10 px-4 rounded-xl bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700"
                      >
                        Request More Info
                      </button>
                      <button
                        type="button"
                        disabled={acting}
                        onClick={() => handleDecision("REJECTED")}
                        className="h-10 px-4 rounded-xl bg-rose-600 text-white text-xs font-semibold inline-flex items-center gap-1.5 hover:bg-rose-700"
                      >
                        <XCircle className="h-4 w-4" /> Reject Claim
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="flex items-center justify-between gap-4">
                    <div className="text-xs text-slate-700">
                      Approved for <strong>{formatINR(selected.approved_payout)}</strong>. Ready for DBT payout settlement.
                    </div>
                    <button
                      type="button"
                      disabled={acting}
                      onClick={handleSettle}
                      className="h-11 px-5 rounded-xl bg-forest-900 text-white text-xs font-semibold inline-flex items-center gap-1.5 hover:bg-forest-800"
                    >
                      <Wallet className="h-4 w-4" /> Mark Payout Settled (DBT)
                    </button>
                  </div>
                )}
              </div>
            )}

            {selected.status === "PAID" && (
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-900">
                <strong>Settled:</strong> {formatINR(selected.approved_payout)} paid · Reference:{" "}
                <span className="font-mono">{selected.settlement_reference}</span>
              </div>
            )}
          </div>
        )}
      </ModalDrawer>
    </div>
  );
}
