import React, { useEffect, useState } from "react";
import {
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Download,
  MapPin,
  Mic,
  MicOff,
  Plus,
  Volume2,
  WifiOff,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { EmptyState, formatINR, StatusBadge, StepProgressBar } from "../../components/UI";
import { listClaimDrafts, removeClaimDraft, saveClaimDraft } from "../../utils/offlineQueue";

const TIMELINE_STEPS = ["SUBMITTED", "UNDER_REVIEW", "INVESTIGATION", "APPROVED", "PAID"];
const SPEECH_LANG_MAP = { en: "en-IN", hi: "hi-IN", or: "or-IN" };

export default function FarmerClaimsPage() {
  const { i18n } = useTranslation();
  const { showToast } = useToast();
  const [claims, setClaims] = useState([]);
  const [policies, setPolicies] = useState([]);
  const [queuedDrafts, setQueuedDrafts] = useState([]);
  const [isOnline, setIsOnline] = useState(typeof navigator !== "undefined" ? navigator.onLine : true);
  const [listening, setListening] = useState(false);
  const [loading, setLoading] = useState(true);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [files, setFiles] = useState([]);

  const [captureMeta, setCaptureMeta] = useState([]);
  const [gpsMeta, setGpsMeta] = useState({ accuracy_m: null, captured_at: null });

  const [form, setForm] = useState({
    farmer_policy_id: "",
    damage_cause: "FLOOD",
    incident_date: new Date().toISOString().slice(0, 10),
    claimed_damage_pct: "35",
    description: "",
    reported_latitude: "20.4792",
    reported_longitude: "86.1108",
  });

  const refreshQueue = async () => {
    try {
      const drafts = await listClaimDrafts();
      setQueuedDrafts(drafts || []);
    } catch {
      setQueuedDrafts([]);
    }
  };

  const discardQueuedDraft = async (draftId) => {
    await removeClaimDraft(draftId);
    await refreshQueue();
    showToast("Queued draft discarded.");
  };

  const syncQueuedDrafts = async () => {
    if (syncing) return;
    setSyncing(true);
    try {
      const drafts = await listClaimDrafts();
      if (!drafts?.length) return;
      let synced = 0;
      let lastError = "";
      let networkOffline = false;
      for (const d of drafts) {
        try {
          const fd = new FormData();
          Object.entries(d.form || {}).forEach(([k, v]) => fd.append(k, String(v ?? "")));
          fd.append("capture_metadata", JSON.stringify(d.captureMeta || []));
          (d.files || []).forEach((f) => {
            const blob = new Blob([f.buffer], { type: f.type || "image/jpeg" });
            fd.append("files", blob, f.name);
          });
          await api.post("/claims", fd);
          await removeClaimDraft(d.id);
          synced += 1;
        } catch (err) {
          if (!err.response) {
            networkOffline = true;
            break;
          }
          const detail = err.response?.data?.detail;
          lastError = Array.isArray(detail)
            ? detail.map((item) => item?.msg || JSON.stringify(item)).join("; ")
            : detail || `Sync failed (HTTP ${err.response.status})`;
        }
      }
      await refreshQueue();
      if (synced > 0) {
        showToast(`Synced ${synced} queued offline claim(s)!`);
        loadAll();
      }
      if (lastError) {
        showToast(lastError, "error");
      } else if (networkOffline && synced === 0) {
        showToast("Backend server unreachable; draft kept queued.", "warning");
      }
    } finally {
      setSyncing(false);
    }
  };

  const loadAll = () => {
    setLoading(true);
    Promise.all([api.get("/claims"), api.get("/farmers/policies")])
      .then(([cRes, pRes]) => {
        setClaims(cRes.data);
        setPolicies(pRes.data);
        const firstEligible = pRes.data.find(
          (p) => p.status === "ACTIVE" && Number(p.remaining_sum_insured ?? p.sum_insured ?? 0) > 0
        );
        if (firstEligible && !form.farmer_policy_id) {
          setForm((prev) => ({ ...prev, farmer_policy_id: firstEligible.id }));
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
    refreshQueue();
    const handleOnline = () => {
      setIsOnline(true);
      syncQueuedDrafts();
    };
    const handleOffline = () => setIsOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  const captureGps = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const ts = new Date().toISOString();
        setForm((prev) => ({
          ...prev,
          reported_latitude: pos.coords.latitude.toFixed(6),
          reported_longitude: pos.coords.longitude.toFixed(6),
        }));
        setGpsMeta({
          accuracy_m: pos.coords.accuracy ? Number(pos.coords.accuracy.toFixed(1)) : null,
          captured_at: ts,
        });
        showToast("Current location & accuracy captured!");
      },
      () => showToast("GPS unavailable; keeping farm coordinates.", "warning")
    );
  };

  const attachFilesWithCapture = (selectedList, method) => {
    if (!selectedList?.length) return;
    const nowIso = new Date().toISOString();
    const buildMeta = (lat, lon, acc) =>
      selectedList.map((file) => ({
        file,
        meta: {
          capture_method: method,
          latitude: lat,
          longitude: lon,
          accuracy_m: acc,
          captured_at: nowIso,
        },
      }));

    const appendEntries = (entries) => {
      setFiles((prev) => [...prev, ...entries.map((e) => e.file)]);
      setCaptureMeta((prev) => [...prev, ...entries.map((e) => e.meta)]);
    };

    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = Number(pos.coords.latitude.toFixed(6));
          const lon = Number(pos.coords.longitude.toFixed(6));
          const acc = pos.coords.accuracy ? Number(pos.coords.accuracy.toFixed(1)) : null;
          setForm((prev) => ({
            ...prev,
            reported_latitude: String(lat),
            reported_longitude: String(lon),
          }));
          setGpsMeta({ accuracy_m: acc, captured_at: nowIso });
          appendEntries(buildMeta(lat, lon, acc));
        },
        () => {
          appendEntries(
            buildMeta(Number(form.reported_latitude), Number(form.reported_longitude), gpsMeta.accuracy_m)
          );
        },
        { timeout: 3000 }
      );
    } else {
      appendEntries(
        buildMeta(Number(form.reported_latitude), Number(form.reported_longitude), gpsMeta.accuracy_m)
      );
    }
  };

  const SpeechRec =
    typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;

  const startVoiceInput = () => {
    if (!SpeechRec || listening) return;
    const rec = new SpeechRec();
    rec.lang = SPEECH_LANG_MAP[i18n.language] || "en-IN";
    rec.interimResults = false;
    rec.onstart = () => setListening(true);
    rec.onerror = () => {
      // Fall back to en-IN if regional speech pack (e.g. or-IN) is unavailable
      if (rec.lang !== "en-IN") {
        showToast("Speech language fallback to en-IN.", "warning");
      }
      setListening(false);
    };
    rec.onend = () => setListening(false);
    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setForm((prev) => ({
          ...prev,
          description: prev.description ? `${prev.description} ${transcript}` : transcript,
        }));
      }
    };
    rec.start();
  };

  const readStatusAloud = (claim) => {
    if (!canSpeak) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(
      `Claim ${claim.claim_number} for ${claim.crop_type} is currently ${claim.status.replace(/_/g, " ")}. ` +
        (claim.approved_payout ? `Approved payout is ${claim.approved_payout} rupees.` : "")
    );
    utter.lang = SPEECH_LANG_MAP[i18n.language] || "en-IN";
    window.speechSynthesis.speak(utter);
  };

  const handleSubmitClaim = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    if (!navigator.onLine) {
      await saveClaimDraft({ form, captureMeta, files });
      await refreshQueue();
      showToast("Offline - draft saved & queued for auto-submit when online.", "warning");
      setWizardOpen(false);
      setStep(0);
      setFiles([]);
      setCaptureMeta([]);
      setSubmitting(false);
      return;
    }
    try {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, String(v)));
      fd.append("capture_metadata", JSON.stringify(captureMeta));
      files.forEach((f) => fd.append("files", f));
      const res = await api.post("/claims", fd);
      showToast(`Claim ${res.data.claim_number} submitted for Officer Review!`);
      setWizardOpen(false);
      setStep(0);
      setFiles([]);
      setCaptureMeta([]);
      loadAll();
    } catch (err) {
      if (!err.response) {
        await saveClaimDraft({ form, captureMeta, files });
        await refreshQueue();
        showToast("Offline - draft saved & queued for auto-submit when online.", "warning");
        setWizardOpen(false);
        setStep(0);
        setFiles([]);
        setCaptureMeta([]);
      } else {
        showToast(err.response?.data?.detail || "Claim submission failed", "error");
      }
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
            ClaimSaathi AI — Crop Damage Claims & Tracker
          </h1>
          <p className="text-sm text-slate-500">
            Submit geo-tagged evidence (with offline draft queuing & voice input) and track officer verification.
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

      {(!isOnline || queuedDrafts.length > 0) && (
        <div className="rounded-2xl bg-amber-50 border border-amber-300 px-4 py-3 text-xs text-amber-900 space-y-2">
          <div className="flex items-center justify-between gap-2 font-bold">
            <span className="inline-flex items-center gap-2">
              <WifiOff className="h-4 w-4 text-amber-700" />
              {!isOnline ? "Offline — draft saved locally" : "Queued offline drafts ready to sync"}
            </span>
            {isOnline && queuedDrafts.length > 0 && (
              <button
                type="button"
                disabled={syncing}
                onClick={syncQueuedDrafts}
                className="px-3 py-1 rounded-lg bg-amber-700 text-white font-semibold disabled:opacity-60"
              >
                {syncing ? "Syncing..." : `Sync Now (${queuedDrafts.length})`}
              </button>
            )}
          </div>
          {queuedDrafts.map((d) => (
            <div key={d.id} className="flex items-center justify-between gap-2 rounded-xl bg-white border border-amber-200 px-3 py-2">
              <span>
                {d.form?.damage_cause} ({d.form?.claimed_damage_pct}%) · {d.files?.length || 0} photo(s)
              </span>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-bold text-[10px]">
                  Queued
                </span>
                <button
                  type="button"
                  disabled={syncing}
                  onClick={() => discardQueuedDraft(d.id)}
                  className="px-2 py-0.5 rounded-md border border-rose-200 text-rose-700 hover:bg-rose-50 font-semibold text-[11px] disabled:opacity-50"
                >
                  Discard
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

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
                  {policies.map((p) => {
                    const remaining = Number(
                      p.remaining_sum_insured ?? Math.max(0, Number(p.sum_insured || 0) - Number(p.total_approved || 0))
                    );
                    const disabledReason =
                      p.status === "EXHAUSTED" || remaining <= 0
                        ? "Exhausted — ₹0 remaining balance"
                        : p.status === "EXPIRED"
                        ? `Expired on ${p.end_date}`
                        : p.status !== "ACTIVE"
                        ? `Policy ${p.status.toLowerCase()}`
                        : null;
                    const isDisabled = Boolean(disabledReason);
                    return (
                      <button
                        type="button"
                        key={p.id}
                        disabled={isDisabled}
                        onClick={() => !isDisabled && setForm({ ...form, farmer_policy_id: p.id })}
                        className={`text-left rounded-xl border p-4 min-h-[72px] transition-all ${
                          isDisabled
                            ? "border-slate-200 bg-slate-100/80 opacity-65 cursor-not-allowed"
                            : form.farmer_policy_id === p.id
                            ? "border-forest-700 bg-forest-50 ring-2 ring-forest-700/15"
                            : "border-slate-200 bg-white hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-mono text-slate-500">{p.policy_number}</p>
                          <StatusBadge status={p.status} />
                        </div>
                        <p className="text-sm font-bold text-slate-900 mt-0.5">{p.policy_name}</p>
                        <p className="text-xs text-forest-800 mt-0.5 tabular-nums">
                          {p.insurer_name} · Remaining {formatINR(remaining)} / {formatINR(p.sum_insured)}
                        </p>
                        {disabledReason && (
                          <p className="text-[11px] font-semibold text-rose-700 mt-1">{disabledReason}</p>
                        )}
                      </button>
                    );
                  })}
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
                <div className="flex items-center justify-between mb-1">
                  <label className="block text-xs font-semibold text-slate-700">Description *</label>
                  {SpeechRec && (
                    <button
                      type="button"
                      onClick={startVoiceInput}
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold border ${
                        listening
                          ? "bg-rose-50 border-rose-300 text-rose-700"
                          : "bg-forest-50 border-forest-200 text-forest-800"
                      }`}
                    >
                      {listening ? <MicOff className="h-3 w-3" /> : <Mic className="h-3 w-3" />}
                      {listening ? "Listening..." : "Speak"}
                    </button>
                  )}
                </div>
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
                  {gpsMeta.accuracy_m ? ` (±${gpsMeta.accuracy_m}m)` : ""}
                </span>
              </div>

              <div className="grid sm:grid-cols-2 gap-3">
                <label className="block border-2 border-dashed border-forest-500 bg-forest-50/40 rounded-2xl p-5 text-center cursor-pointer hover:border-forest-700">
                  <Camera className="h-8 w-8 text-forest-800 mx-auto mb-2" />
                  <p className="text-sm font-bold text-forest-900">
                    Take Live Field Photo (Camera)
                  </p>
                  <p className="text-xs text-slate-600 mt-1">
                    Recommended · Attaches live GPS & capture timestamp
                  </p>
                  <input
                    type="file"
                    accept="image/*"
                    capture="environment"
                    className="hidden"
                    onChange={(e) => attachFilesWithCapture(Array.from(e.target.files || []), "camera")}
                  />
                </label>

                <label className="block border-2 border-dashed border-slate-300 rounded-2xl p-5 text-center cursor-pointer hover:border-slate-400">
                  <ClipboardCheck className="h-8 w-8 text-slate-600 mx-auto mb-2" />
                  <p className="text-sm font-semibold text-slate-800">
                    Upload from Gallery / PDF
                  </p>
                  <p className="text-xs text-slate-500 mt-1">
                    Marked as unverified source · Checked for SHA-256, pHash & EXIF
                  </p>
                  <input
                    type="file"
                    multiple
                    accept="image/*,.pdf"
                    className="hidden"
                    onChange={(e) => attachFilesWithCapture(Array.from(e.target.files || []), "gallery")}
                  />
                </label>
              </div>

              {files.length > 0 && (
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between font-semibold text-slate-700">
                    <span>Attached Evidence ({files.length})</span>
                    <button
                      type="button"
                      onClick={() => {
                        setFiles([]);
                        setCaptureMeta([]);
                      }}
                      className="text-rose-700 hover:underline"
                    >
                      Clear all
                    </button>
                  </div>
                  {files.map((file, idx) => (
                    <div key={`${file.name}-${idx}`} className="flex items-center justify-between text-slate-600">
                      <span className="truncate">{file.name}</span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          captureMeta[idx]?.capture_method === "camera"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {captureMeta[idx]?.capture_method === "camera" ? "Live Camera" : "Gallery (Unverified Source)"}
                      </span>
                    </div>
                  ))}
                </div>
              )}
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
                disabled={(step === 0 && !form.farmer_policy_id) || (step === 1 && !form.description.trim())}
                onClick={() => setStep((s) => s + 1)}
                className="h-12 px-6 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800 disabled:opacity-40"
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
                        {c.status === "PAID" || c.status === "APPROVED" ? "Approved Payout" : "Indicative Range (Advisory)"}
                      </p>
                      <p className="text-lg font-extrabold text-forest-900 tabular-nums">
                        {c.status === "PAID" || c.status === "APPROVED"
                          ? formatINR(c.approved_payout ?? 0)
                          : c.damage_assessment_json?.payout_estimate?.indicative_min_payout != null
                          ? `${formatINR(c.damage_assessment_json.payout_estimate.indicative_min_payout)} – ${formatINR(c.damage_assessment_json.payout_estimate.indicative_max_payout)}`
                          : formatINR(c.recommended_payout ?? 0)}
                      </p>
                      {c.status === "PAID" && (
                        <p className="text-[11px] font-semibold text-emerald-800 tabular-nums">
                          Paid {formatINR(c.approved_payout ?? 0)}. Remaining cover {formatINR(c.remaining_sum_insured ?? 0)}.
                        </p>
                      )}
                    </div>
                    {canSpeak && (
                      <button
                        type="button"
                        onClick={() => readStatusAloud(c)}
                        className="h-10 px-3 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 hover:bg-slate-50"
                        title="Read status aloud"
                      >
                        <Volume2 className="h-3.5 w-3.5" /> Listen
                      </button>
                    )}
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
