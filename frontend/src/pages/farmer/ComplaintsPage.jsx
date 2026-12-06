import React, { useEffect, useState } from "react";
import { MessageSquareWarning, Plus } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { EmptyState, StatusBadge } from "../../components/UI";

export default function ComplaintsPage() {
  const { showToast } = useToast();
  const [complaints, setComplaints] = useState([]);
  const [insurers, setInsurers] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    insurer_id: "",
    category: "CLAIM_DELAY",
    subject: "",
    description: "",
  });

  const load = () => {
    Promise.all([api.get("/complaints"), api.get("/insurers")]).then(([cRes, iRes]) => {
      setComplaints(cRes.data);
      setInsurers(iRes.data);
      if (iRes.data.length > 0 && !form.insurer_id) {
        setForm((prev) => ({ ...prev, insurer_id: iRes.data[0].id }));
      }
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      await api.post("/complaints", {
        ...form,
        insurer_id: form.insurer_id || null,
      });
      showToast("Grievance ticket raised!");
      setOpen(false);
      setForm({ ...form, subject: "", description: "" });
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not submit grievance", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">
            Grievance & Fraud Reporting
          </h1>
          <p className="text-sm text-slate-500">
            Report delayed settlements, payout disputes, or suspicious OTP scam calls.
          </p>
        </div>
        <button
          onClick={() => setOpen((v) => !v)}
          className="h-11 px-4 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2"
        >
          <Plus className="h-4 w-4" /> Raise Grievance
        </button>
      </div>

      {open && (
        <form onSubmit={handleSubmit} className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Category</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
              >
                <option value="CLAIM_DELAY">Claim Delay</option>
                <option value="PAYOUT_DISPUTE">Payout Dispute</option>
                <option value="POLICY_ISSUE">Policy Issue</option>
                <option value="FRAUD_REPORT">Report Scam / Fake Agent</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Insurer</label>
              <select
                value={form.insurer_id}
                onChange={(e) => setForm({ ...form, insurer_id: e.target.value })}
                className="w-full h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
              >
                {insurers.map((i) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Subject *</label>
            <input
              required
              minLength={4}
              value={form.subject}
              onChange={(e) => setForm({ ...form, subject: e.target.value })}
              className="w-full h-11 rounded-xl border border-slate-300 px-3.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Details *</label>
            <textarea
              required
              minLength={10}
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-xl border border-slate-300 p-3 text-sm"
            />
          </div>
          <button
            type="submit"
            className="h-11 px-5 rounded-xl bg-forest-900 text-white text-sm font-semibold"
          >
            Submit Ticket
          </button>
        </form>
      )}

      {complaints.length === 0 ? (
        <EmptyState title="No grievances raised" description="Need help with a claim or want to report a scam call? Raise a ticket." />
      ) : (
        <div className="space-y-3">
          {complaints.map((c) => (
            <div key={c.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <MessageSquareWarning className="h-4 w-4 text-harvest-600" />
                  <span className="font-mono text-xs text-slate-500">{c.ticket_number}</span>
                  <span className="text-xs font-semibold text-slate-600">{c.category}</span>
                </div>
                <StatusBadge status={c.status} />
              </div>
              <h3 className="text-sm font-bold text-slate-900 mt-2">{c.subject}</h3>
              <p className="text-xs text-slate-600 mt-1">{c.description}</p>
              {c.resolution_note && (
                <div className="mt-3 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900">
                  <strong>Resolution:</strong> {c.resolution_note}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
