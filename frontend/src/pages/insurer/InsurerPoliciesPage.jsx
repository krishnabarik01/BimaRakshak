import React, { useEffect, useState } from "react";
import { Archive, CheckCircle2, Plus } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { formatINR, StatusBadge } from "../../components/UI";

export default function InsurerPoliciesPage() {
  const { showToast } = useToast();
  const [policies, setPolicies] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    code: "",
    description: "",
    is_micro_insurance: true,
    crop_types: "Paddy, Maize, Pulses",
    season: "KHARIF",
    min_area_acres: "0.25",
    max_area_acres: "5.0",
    premium_per_acre: "190",
    sum_insured_per_acre: "24000",
    min_damage_threshold_pct: "10",
    deductible_pct: "0",
    deductible_scope: "PER_POLICY",
  });

  const load = () => {
    api.get("/policies/insurer/manage").then((res) => setPolicies(res.data));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post("/policies", {
        ...form,
        crop_types: form.crop_types.split(",").map((s) => s.trim()).filter(Boolean),
        min_area_acres: Number(form.min_area_acres),
        max_area_acres: Number(form.max_area_acres),
        premium_per_acre: Number(form.premium_per_acre),
        sum_insured_per_acre: Number(form.sum_insured_per_acre),
        min_damage_threshold_pct: Number(form.min_damage_threshold_pct),
        deductible_pct: Number(form.deductible_pct),
        coverage_details: { partial_damage: true },
        exclusions: ["Intentional damage"],
        status: "PUBLISHED",
      });
      showToast("Policy product published!");
      setOpen(false);
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not create policy", "error");
    }
  };

  const toggleStatus = async (p) => {
    const next = p.status === "PUBLISHED" ? "ARCHIVED" : "PUBLISHED";
    await api.patch(`/policies/${p.id}`, { status: next });
    showToast(`Policy ${next.toLowerCase()}`);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            Policy & Micro-Insurance Products
          </h1>
          <p className="text-sm text-slate-500">
            Create, publish, and configure partial damage thresholds for your insurer catalog.
          </p>
        </div>
        <button
          onClick={() => setOpen((v) => !v)}
          className="h-11 px-4 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2"
        >
          <Plus className="h-4 w-4" /> New Policy Product
        </button>
      </div>

      {open && (
        <form onSubmit={handleCreate} className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
          <div className="grid sm:grid-cols-3 gap-4">
            <input
              required
              placeholder="Product Name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <input
              required
              placeholder="Code (e.g. AGRI-NEW-01)"
              value={form.code}
              onChange={(e) => setForm({ ...form, code: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <select
              value={form.season}
              onChange={(e) => setForm({ ...form, season: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
            >
              <option value="KHARIF">Kharif</option>
              <option value="RABI">Rabi</option>
              <option value="ALL">All Seasons</option>
            </select>
          </div>
          <div className="grid sm:grid-cols-4 gap-4">
            <input
              type="number"
              required
              placeholder="Premium / acre"
              value={form.premium_per_acre}
              onChange={(e) => setForm({ ...form, premium_per_acre: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <input
              type="number"
              required
              placeholder="Sum Insured / acre"
              value={form.sum_insured_per_acre}
              onChange={(e) => setForm({ ...form, sum_insured_per_acre: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <input
              type="number"
              required
              placeholder="Min Threshold %"
              value={form.min_damage_threshold_pct}
              onChange={(e) => setForm({ ...form, min_damage_threshold_pct: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 px-2">
              <input
                type="checkbox"
                checked={form.is_micro_insurance}
                onChange={(e) => setForm({ ...form, is_micro_insurance: e.target.checked })}
              />
              Micro-Insurance Product
            </label>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <select
              value={form.deductible_scope}
              onChange={(e) => setForm({ ...form, deductible_scope: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
            >
              <option value="PER_POLICY">Deductible Scope: Once Per Policy (PER_POLICY)</option>
              <option value="PER_CLAIM">Deductible Scope: Per Claim (PER_CLAIM)</option>
            </select>
            <input
              type="number"
              min="0"
              max="50"
              placeholder="Deductible %"
              value={form.deductible_pct}
              onChange={(e) => setForm({ ...form, deductible_pct: e.target.value })}
              className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
          </div>
          <input
            required
            placeholder="Crops (comma separated)"
            value={form.crop_types}
            onChange={(e) => setForm({ ...form, crop_types: e.target.value })}
            className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <textarea
            required
            minLength={10}
            placeholder="Coverage description..."
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="w-full rounded-xl border border-slate-300 p-3 text-sm"
          />
          <button type="submit" className="h-11 px-5 rounded-xl bg-forest-900 text-white text-sm font-semibold">
            Publish Product
          </button>
        </form>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        {policies.map((p) => (
          <div key={p.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="font-mono text-xs text-slate-400">{p.code}</span>
                <h3 className="text-base font-bold text-slate-900">{p.name}</h3>
              </div>
              <div className="flex items-center gap-1.5">
                {p.is_micro_insurance && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                    MICRO
                  </span>
                )}
                <StatusBadge status={p.status} />
              </div>
            </div>
            <p className="text-xs text-slate-600">{p.description}</p>
            <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-100 tabular-nums">
              <span>Premium: <strong>{formatINR(p.premium_per_acre)}/ac</strong></span>
              <span>Sum Insured: <strong>{formatINR(p.sum_insured_per_acre)}/ac</strong></span>
              <button
                onClick={() => toggleStatus(p)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1"
              >
                {p.status === "PUBLISHED" ? <Archive className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                {p.status === "PUBLISHED" ? "Archive" : "Publish"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
