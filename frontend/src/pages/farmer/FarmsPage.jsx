import React, { useEffect, useState } from "react";
import { CheckCircle2, FileUp, MapPin, Plus, Tractor } from "lucide-react";
import { api, getBackendAssetUrl } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { EmptyState, StepProgressBar } from "../../components/UI";

const PRESET_PINS = [
  { label: "Cuttack, Odisha", lat: 20.4792, lon: 86.1108, village: "Salipur", district: "Cuttack", state: "Odisha" },
  { label: "Pune, Maharashtra", lat: 18.1516, lon: 74.5768, village: "Baramati", district: "Pune", state: "Maharashtra" },
  { label: "Ludhiana, Punjab", lat: 30.7885, lon: 75.4737, village: "Jagraon", district: "Ludhiana", state: "Punjab" },
];

export default function FarmsPage() {
  const { showToast } = useToast();
  const [farms, setFarms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [docFile, setDocFile] = useState(null);

  const [form, setForm] = useState({
    farm_name: "",
    land_area_acres: "1.5",
    survey_khasra_no: "",
    crop_type: "Paddy",
    season: "KHARIF",
    village: "Salipur",
    district: "Cuttack",
    state: "Odisha",
    latitude: 20.4792,
    longitude: 86.1108,
    irrigation_type: "Canal & Rainfed",
    soil_type: "Alluvial",
    landowner_ref: "",
  });

  const loadFarms = () => {
    setLoading(true);
    api
      .get("/farms")
      .then((res) => setFarms(res.data))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadFarms();
  }, []);

  const detectGps = () => {
    if (!navigator.geolocation) {
      showToast("Geolocation unavailable; using regional pin.", "warning");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((prev) => ({
          ...prev,
          latitude: Number(pos.coords.latitude.toFixed(6)),
          longitude: Number(pos.coords.longitude.toFixed(6)),
        }));
        showToast("GPS coordinates captured!");
      },
      () => showToast("GPS permission denied; adjust coordinates manually.", "warning")
    );
  };

  const handleCreateFarm = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await api.post("/farms", {
        ...form,
        land_area_acres: Number(form.land_area_acres),
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
      });
      if (docFile) {
        const fd = new FormData();
        fd.append("file", docFile);
        await api.post(`/farms/${res.data.id}/document`, fd);
      }
      showToast("Farm registered and verified!");
      setWizardOpen(false);
      setStep(0);
      setDocFile(null);
      loadFarms();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not register farm", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">My Registered Farms</h1>
          <p className="text-sm text-slate-500">
            Geo-tagged land plots with Khasra/Survey numbers for multi-insurer coverage.
          </p>
        </div>
        <button
          onClick={() => setWizardOpen((v) => !v)}
          className="h-12 px-5 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center justify-center gap-2 hover:bg-forest-800"
        >
          <Plus className="h-4 w-4" />
          <span>{wizardOpen ? "Close Wizard" : "Register New Farm"}</span>
        </button>
      </div>

      {/* Progressive 3-Step Farm Registration Wizard */}
      {wizardOpen && (
        <form
          onSubmit={handleCreateFarm}
          className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
        >
          <StepProgressBar
            steps={["Plot & Crop", "Location & GPS Pin", "Land Record Upload"]}
            currentStep={step}
          />

          {step === 0 && (
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Plot Name *</label>
                <input
                  required
                  value={form.farm_name}
                  onChange={(e) => setForm({ ...form, farm_name: e.target.value })}
                  placeholder="e.g. East Canal Paddy Plot"
                  className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Survey / Khasra No *</label>
                <input
                  required
                  value={form.survey_khasra_no}
                  onChange={(e) => setForm({ ...form, survey_khasra_no: e.target.value })}
                  placeholder="e.g. KH-402/3"
                  className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Landowner / RoR Ref (Optional)</label>
                <input
                  value={form.landowner_ref}
                  onChange={(e) => setForm({ ...form, landowner_ref: e.target.value })}
                  placeholder="e.g. RoR-2026-OD-918"
                  className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Land Area (Acres) *</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.1"
                  required
                  value={form.land_area_acres}
                  onChange={(e) => setForm({ ...form, land_area_acres: e.target.value })}
                  className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm tabular-nums"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Crop *</label>
                  <select
                    value={form.crop_type}
                    onChange={(e) => setForm({ ...form, crop_type: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3 text-sm bg-white"
                  >
                    {["Paddy", "Wheat", "Soybean", "Cotton", "Maize", "Groundnut", "Pulses", "Sugarcane", "Mustard"].map(
                      (c) => (
                        <option key={c} value={c}>{c}</option>
                      )
                    )}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Season *</label>
                  <select
                    value={form.season}
                    onChange={(e) => setForm({ ...form, season: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3 text-sm bg-white"
                  >
                    <option value="KHARIF">Kharif</option>
                    <option value="RABI">Rabi</option>
                    <option value="ZAID">Zaid</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {step === 1 && (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={detectGps}
                  className="h-11 px-4 rounded-xl bg-forest-50 text-forest-900 border border-forest-200 text-xs font-semibold inline-flex items-center gap-1.5"
                >
                  <MapPin className="h-4 w-4" /> Auto-Detect Current GPS
                </button>
                {PRESET_PINS.map((p) => (
                  <button
                    key={p.label}
                    type="button"
                    onClick={() =>
                      setForm({
                        ...form,
                        latitude: p.lat,
                        longitude: p.lon,
                        village: p.village,
                        district: p.district,
                        state: p.state,
                      })
                    }
                    className="h-11 px-3 rounded-xl bg-slate-100 text-slate-700 text-xs font-medium hover:bg-slate-200"
                  >
                    Pin: {p.label}
                  </button>
                ))}
              </div>
              <div className="grid sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Village *</label>
                  <input
                    required
                    value={form.village}
                    onChange={(e) => setForm({ ...form, village: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">District *</label>
                  <input
                    required
                    value={form.district}
                    onChange={(e) => setForm({ ...form, district: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">State *</label>
                  <input
                    required
                    value={form.state}
                    onChange={(e) => setForm({ ...form, state: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm"
                  />
                </div>
              </div>
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">GPS Latitude *</label>
                  <input
                    type="number"
                    step="0.000001"
                    required
                    value={form.latitude}
                    onChange={(e) => setForm({ ...form, latitude: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm tabular-nums"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">GPS Longitude *</label>
                  <input
                    type="number"
                    step="0.000001"
                    required
                    value={form.longitude}
                    onChange={(e) => setForm({ ...form, longitude: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm tabular-nums"
                  />
                </div>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <label className="block border-2 border-dashed border-slate-300 rounded-2xl p-6 text-center cursor-pointer hover:border-forest-600 transition-colors">
                <FileUp className="h-8 w-8 text-forest-800 mx-auto mb-2" />
                <p className="text-sm font-semibold text-slate-800">
                  {docFile ? docFile.name : "Upload 7/12 Extract, RoR, or Land Patta (PDF / Image)"}
                </p>
                <p className="text-xs text-slate-500 mt-1">Stored securely in Supabase farm-documents bucket</p>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  className="hidden"
                  onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                />
              </label>
              <div className="rounded-xl bg-forest-50 border border-forest-100 p-4 text-xs text-forest-900">
                Summary: <strong>{form.farm_name || "New Plot"}</strong> · {form.land_area_acres} acres ·{" "}
                {form.crop_type} ({form.season}) · Khasra {form.survey_khasra_no || "—"}
              </div>
            </div>
          )}

          <div className="mt-6 pt-4 border-t border-slate-100 flex items-center justify-between gap-3">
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
                disabled={submitting}
                className="h-12 px-6 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800 inline-flex items-center gap-2"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>{submitting ? "Saving..." : "Submit Farm Plot"}</span>
              </button>
            )}
          </div>
        </form>
      )}

      {/* Farms Grid */}
      {loading ? (
        <p className="text-sm text-slate-500">Loading farms...</p>
      ) : farms.length === 0 ? (
        <EmptyState
          title="No farms registered yet"
          description="Register your first farm plot with Khasra number and GPS coordinates to enroll in crop insurance."
        />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {farms.map((farm) => (
            <div key={farm.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="h-10 w-10 rounded-xl bg-forest-50 text-forest-800 flex items-center justify-center">
                    <Tractor className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{farm.farm_name}</h3>
                    <p className="text-xs text-slate-500">Khasra: {farm.survey_khasra_no}</p>
                  </div>
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Verified
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-slate-100">
                <div>
                  <span className="text-slate-400 block">Area</span>
                  <span className="font-semibold text-slate-800 tabular-nums">{farm.land_area_acres} acres</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Crop & Season</span>
                  <span className="font-semibold text-slate-800">{farm.crop_type} ({farm.season})</span>
                </div>
                <div className="col-span-2">
                  <span className="text-slate-400 block">Location & GPS</span>
                  <span className="font-medium text-slate-700">
                    {farm.village}, {farm.district}, {farm.state} ({Number(farm.latitude).toFixed(3)}, {Number(farm.longitude).toFixed(3)})
                  </span>
                </div>
              </div>
              {farm.land_document_url && (
                <a
                  href={getBackendAssetUrl(farm.land_document_url)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-block text-xs font-semibold text-forest-800 hover:underline"
                >
                  View Uploaded Land Record
                </a>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
