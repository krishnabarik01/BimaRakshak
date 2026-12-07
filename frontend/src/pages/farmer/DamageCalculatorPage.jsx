import React, { useEffect, useState } from "react";
import { Calculator, Camera, CloudRain, Download, Satellite, Sparkles, Sprout } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { formatINR } from "../../components/UI";

export default function DamageCalculatorPage() {
  const { showToast } = useToast();
  const [sumInsured, setSumInsured] = useState(22000);
  const [damagePct, setDamagePct] = useState(30);
  const [minThreshold, setMinThreshold] = useState(10);
  const [deductiblePct, setDeductiblePct] = useState(0);
  const [policyFactor, setPolicyFactor] = useState(1.0);

  const [cropType, setCropType] = useState("Paddy");
  const [damageCause, setDamageCause] = useState("FLOOD");
  const [images, setImages] = useState([]);
  const [assessment, setAssessment] = useState(null);
  const [assessing, setAssessing] = useState(false);

  // Indicative payout range calculation (advisory only)
  const eligible = damagePct >= minThreshold;
  const grossPayout = eligible ? Math.round(sumInsured * (damagePct / 100) * policyFactor) : 0;
  const deductibleAmt = eligible ? Math.round(sumInsured * (deductiblePct / 100)) : 0;
  const baseNet = eligible ? Math.max(0, Math.min(sumInsured, grossPayout - deductibleAmt)) : 0;
  const confidence = assessment?.confidence ?? 0.80;
  const spread = Math.max(0.10, Math.min(0.35, 1.0 - confidence));
  const indicativeMin = eligible ? Math.round(Math.max(0, baseNet * (1 - spread))) : 0;
  const indicativeMax = eligible ? Math.round(Math.min(sumInsured, baseNet * (1 + spread))) : 0;

  useEffect(() => {
    api.get("/farmers/policies").then((res) => {
      if (res.data.length > 0) {
        const fp = res.data[0];
        setSumInsured(Number(fp.sum_insured));
        setMinThreshold(Number(fp.min_damage_threshold_pct ?? 10));
        setDeductiblePct(Number(fp.deductible_pct ?? 0));
        setPolicyFactor(Number(fp.policy_factor ?? 1.0));
        if (fp.crop_type) setCropType(fp.crop_type);
      }
    }).catch(() => {});
  }, []);

  const buildFormData = () => {
    const fd = new FormData();
    fd.append("latitude", "20.4792");
    fd.append("longitude", "86.1108");
    fd.append("crop_type", cropType);
    fd.append("damage_cause", damageCause);
    fd.append("sum_insured", String(sumInsured));
    fd.append("min_damage_threshold_pct", String(minThreshold));
    fd.append("deductible_pct", String(deductiblePct));
    fd.append("policy_factor", String(policyFactor));
    images.forEach((file) => fd.append("images", file));
    return fd;
  };

  const runAiAssessment = async (e) => {
    e.preventDefault();
    setAssessing(true);
    try {
      const res = await api.post("/damage/assess", buildFormData());
      setAssessment(res.data);
      setDamagePct(Math.round(res.data.estimated_damage_pct));
      showToast(`AI assessed ${res.data.estimated_damage_pct}% crop damage`);
    } catch {
      showToast("Could not run AI assessment", "error");
    } finally {
      setAssessing(false);
    }
  };

  const downloadPdfReport = async () => {
    try {
      const res = await api.post("/damage/assess/pdf", buildFormData(), {
        responseType: "blob",
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = "BimaRakshak-Damage-Assessment.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("Failed to generate PDF report", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">
          Claim Estimator (Indicative) — CropLoss Intelligence
        </h1>
        <p className="text-sm text-slate-500">
          Estimate an indicative payout range for partial crop damage and inspect image + weather signals.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Live Tactile Payout Slider */}
        <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Calculator className="h-5 w-5 text-forest-800" />
              MicroShield AI Indicative Range Simulator
            </h2>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-800">
              Advisory Range
            </span>
          </div>

          <div className="rounded-2xl bg-forest-900 text-white p-5 space-y-2">
            <p className="text-xs text-emerald-200 uppercase tracking-wider font-semibold">
              Indicative Payout Range
            </p>
            <div className="flex items-baseline justify-between gap-2 flex-wrap mt-1">
              <p className="text-2xl sm:text-3xl font-extrabold tabular-nums">
                {eligible ? `${formatINR(indicativeMin)} – ${formatINR(indicativeMax)}` : formatINR(0)}
              </p>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                  eligible ? "bg-emerald-500/25 text-emerald-100" : "bg-rose-500/30 text-rose-100"
                }`}
              >
                {eligible ? "Eligible" : `Below ${minThreshold}% Threshold`}
              </span>
            </div>
            <p className="text-xs text-emerald-100 tabular-nums">
              Policy rules used: Threshold {minThreshold}% · Deductible {deductiblePct}% · Policy Factor {policyFactor} · Cover {formatINR(sumInsured)}
            </p>
            <p className="text-[11px] text-amber-200 font-medium pt-1 border-t border-white/15">
              Indicative only. Final amount depends on policy terms and official assessment guidelines.
            </p>
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-sm font-semibold text-slate-800">Assessed Crop Damage %</label>
              <span className="text-lg font-extrabold text-forest-900 tabular-nums">{damagePct}%</span>
            </div>
            <input
              type="range"
              min="0"
              max="100"
              value={damagePct}
              onChange={(e) => setDamagePct(Number(e.target.value))}
              className="w-full h-3 rounded-lg cursor-pointer range-forest"
            />
            <div className="flex justify-between text-[11px] text-slate-400 mt-1 tabular-nums">
              <span>0%</span>
              <span>Threshold ({minThreshold}%)</span>
              <span>30%</span>
              <span>60%</span>
              <span>100%</span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Sum Insured (₹)</label>
              <input
                type="number"
                value={sumInsured}
                onChange={(e) => setSumInsured(Number(e.target.value))}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Min Threshold (%)</label>
              <input
                type="number"
                value={minThreshold}
                onChange={(e) => setMinThreshold(Number(e.target.value))}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Deductible (%)</label>
              <input
                type="number"
                step="0.5"
                value={deductiblePct}
                onChange={(e) => setDeductiblePct(Number(e.target.value))}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Policy Factor</label>
              <input
                type="number"
                step="0.05"
                value={policyFactor}
                onChange={(e) => setPolicyFactor(Number(e.target.value))}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm tabular-nums"
              />
            </div>
          </div>
        </div>

        {/* AI Multimodal Crop Damage Estimator */}
        <form
          onSubmit={runAiAssessment}
          className="rounded-2xl bg-white border border-slate-200 p-6 shadow-xs space-y-4"
        >
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-harvest-600" />
            AI Multimodal Damage Assessment
          </h2>
          <p className="text-xs text-slate-500">
            Upload field photos to fuse RGB canopy health (Green Pixel Ratio + ExG), Sentinel-2 NDVI, and Open-Meteo weather severity.
          </p>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Crop Type</label>
              <select
                value={cropType}
                onChange={(e) => setCropType(e.target.value)}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
              >
                {["Paddy", "Wheat", "Soybean", "Cotton", "Maize", "Groundnut", "Pulses"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Peril / Cause</label>
              <select
                value={damageCause}
                onChange={(e) => setDamageCause(e.target.value)}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
              >
                {["FLOOD", "DROUGHT", "HAILSTORM", "CYCLONE", "PEST", "UNSEASONAL_RAIN"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <label className="block border-2 border-dashed border-slate-300 rounded-2xl p-5 text-center cursor-pointer hover:border-forest-600">
            <Camera className="h-7 w-7 text-forest-800 mx-auto mb-1.5" />
            <p className="text-sm font-semibold text-slate-800">
              {images.length > 0 ? `${images.length} photo(s) selected` : "Select Field Photos (Optional)"}
            </p>
            <p className="text-xs text-slate-500">JPEG/PNG analyzed locally via Pillow/NumPy vegetation index</p>
            <input
              type="file"
              multiple
              accept="image/*"
              className="hidden"
              onChange={(e) => setImages(Array.from(e.target.files || []))}
            />
          </label>

          <div className="flex gap-2">
            <button
              type="submit"
              disabled={assessing}
              className="flex-1 h-12 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800"
            >
              {assessing ? "Analyzing Field Signals..." : "Run AI Damage Assessment"}
            </button>
            <button
              type="button"
              onClick={downloadPdfReport}
              className="h-12 px-4 rounded-xl border border-slate-300 text-slate-700 text-sm font-semibold inline-flex items-center gap-1.5 hover:bg-slate-50"
            >
              <Download className="h-4 w-4" /> PDF
            </button>
          </div>

          {assessment && (
            <div className="rounded-2xl bg-slate-50 border border-slate-200 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono text-slate-500">{assessment.assessment_id}</span>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-forest-100 text-forest-900 tabular-nums">
                  {assessment.estimated_damage_pct}% Damage ({assessment.severity_band})
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <div className="flex items-center gap-1 text-slate-500 mb-1">
                    <Sprout className="h-3.5 w-3.5 text-forest-700" /> Image CV
                  </div>
                  <p className="font-bold text-slate-900 tabular-nums">
                    {assessment.breakdown.image_damage_pct}%
                  </p>
                  <p className="text-[10px] text-slate-400 tabular-nums">
                    Green: {(assessment.breakdown.green_pixel_ratio * 100).toFixed(0)}%
                  </p>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <div className="flex items-center gap-1 text-slate-500 mb-1">
                    <Satellite className="h-3.5 w-3.5 text-amber-600" />
                    <span>{assessment.ndvi_is_simulated ? "NDVI (SIMULATED)" : "NDVI Score"}</span>
                  </div>
                  <p className="font-bold text-slate-900 tabular-nums">
                    {assessment.breakdown.ndvi_score ?? "—"}
                  </p>
                  <p className="text-[10px] text-amber-700 font-medium">
                    {assessment.ndvi_is_simulated
                      ? "Demo panel (excluded from calc)"
                      : `Loss: ${assessment.breakdown.ndvi_damage_pct}%`}
                  </p>
                </div>
                <div className="rounded-xl bg-white border border-slate-200 p-2.5">
                  <div className="flex items-center gap-1 text-slate-500 mb-1">
                    <CloudRain className="h-3.5 w-3.5 text-sky-600" /> Weather
                  </div>
                  <p className="font-bold text-slate-900 tabular-nums">
                    {assessment.weather_verified
                      ? `${assessment.breakdown.weather_damage_pct}%`
                      : "Unverified"}
                  </p>
                  <p className="text-[10px] text-slate-400 tabular-nums">
                    {assessment.weather_verified
                      ? `Severity: ${assessment.breakdown.weather_severity_score}`
                      : "Weather telemetry unavailable"}
                  </p>
                </div>
              </div>
              <p className="text-[11px] text-slate-600">{assessment.recommendation_note}</p>
            </div>
          )}
        </form>
      </div>
    </div>
  );
}
