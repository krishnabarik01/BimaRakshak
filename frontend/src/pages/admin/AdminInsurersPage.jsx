import React, { useEffect, useState } from "react";
import { Building2, Plus } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { StatusBadge } from "../../components/UI";

export default function AdminInsurersPage() {
  const { showToast } = useToast();
  const [insurers, setInsurers] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    name: "",
    code: "",
    registration_no: "",
    contact_email: "",
    contact_phone: "",
    headquarters: "",
  });

  const load = () => {
    api.get("/admin/insurers").then((res) => setInsurers(res.data));
  };

  useEffect(() => {
    load();
  }, []);

  const handleOnboard = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/insurers", form);
      showToast("Insurance company onboarded!");
      setOpen(false);
      setForm({ name: "", code: "", registration_no: "", contact_email: "", contact_phone: "", headquarters: "" });
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not onboard insurer", "error");
    }
  };

  const toggleStatus = async (ins) => {
    const next = ins.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    await api.patch(`/admin/insurers/${ins.id}/status`, { status: next });
    showToast(`${ins.name} marked ${next}`);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">Insurance Companies</h1>
          <p className="text-sm text-slate-500">Onboard, verify, and manage multi-tenant insurance partners.</p>
        </div>
        <button
          onClick={() => setOpen((v) => !v)}
          className="h-11 px-4 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2"
        >
          <Plus className="h-4 w-4" /> Onboard Insurer
        </button>
      </div>

      {open && (
        <form onSubmit={handleOnboard} className="rounded-2xl bg-white border border-slate-200 p-5 grid sm:grid-cols-3 gap-4">
          <input
            required
            placeholder="Company Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            required
            placeholder="Code (e.g. FASALCARE)"
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            required
            placeholder="IRDAI Registration No"
            value={form.registration_no}
            onChange={(e) => setForm({ ...form, registration_no: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            type="email"
            required
            placeholder="Contact Email"
            value={form.contact_email}
            onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            placeholder="Headquarters"
            value={form.headquarters}
            onChange={(e) => setForm({ ...form, headquarters: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <button type="submit" className="h-11 rounded-xl bg-forest-900 text-white text-sm font-semibold">
            Save & Activate
          </button>
        </form>
      )}

      <div className="grid md:grid-cols-3 gap-4">
        {insurers.map((ins) => (
          <div key={ins.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="h-10 w-10 rounded-xl bg-forest-50 text-forest-800 flex items-center justify-center">
                  <Building2 className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{ins.name}</h3>
                  <p className="text-xs font-mono text-slate-400">{ins.code}</p>
                </div>
              </div>
              <StatusBadge status={ins.status} />
            </div>
            <div className="text-xs text-slate-600 space-y-1">
              <p><strong>Reg:</strong> {ins.registration_no}</p>
              <p><strong>HQ:</strong> {ins.headquarters || "India"}</p>
              <p><strong>CSR:</strong> {ins.claim_settlement_ratio}% · ★ {ins.rating}</p>
            </div>
            <button
              onClick={() => toggleStatus(ins)}
              className="w-full h-9 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              {ins.status === "ACTIVE" ? "Suspend Insurer" : "Activate Insurer"}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
