import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { StatusBadge } from "../../components/UI";

export default function AdminUsersPage() {
  const { showToast } = useToast();
  const [users, setUsers] = useState([]);
  const [insurers, setInsurers] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "Demo@123",
    role: "INSURER_OFFICER",
    insurer_id: "",
  });

  const load = () => {
    Promise.all([api.get("/admin/users"), api.get("/admin/insurers")]).then(([uRes, iRes]) => {
      setUsers(uRes.data);
      setInsurers(iRes.data);
      if (iRes.data.length > 0 && !form.insurer_id) {
        setForm((prev) => ({ ...prev, insurer_id: iRes.data[0].id }));
      }
    });
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      await api.post("/admin/users", {
        ...form,
        insurer_id: form.role === "PLATFORM_ADMIN" ? null : form.insurer_id,
      });
      showToast("Staff account created!");
      setOpen(false);
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not create user", "error");
    }
  };

  const toggleActive = async (u) => {
    await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active });
    showToast(`User ${u.is_active ? "suspended" : "activated"}`);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">Users & Role Management</h1>
          <p className="text-sm text-slate-500">Provision insurer admins, officers, and field investigators.</p>
        </div>
        <button
          onClick={() => setOpen((v) => !v)}
          className="h-11 px-4 rounded-xl bg-forest-900 text-white text-sm font-semibold inline-flex items-center gap-2"
        >
          <Plus className="h-4 w-4" /> Create Staff Account
        </button>
      </div>

      {open && (
        <form onSubmit={handleCreate} className="rounded-2xl bg-white border border-slate-200 p-5 grid sm:grid-cols-3 gap-4">
          <input
            required
            placeholder="Full Name"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            type="email"
            required
            placeholder="Work Email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            required
            placeholder="Password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm"
          />
          <select
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white"
          >
            <option value="INSURER_ADMIN">Insurer Admin</option>
            <option value="INSURER_OFFICER">Insurer Officer</option>
            <option value="INVESTIGATOR">Field Investigator</option>
            <option value="PLATFORM_ADMIN">Platform Admin</option>
          </select>
          <select
            value={form.insurer_id}
            disabled={form.role === "PLATFORM_ADMIN"}
            onChange={(e) => setForm({ ...form, insurer_id: e.target.value })}
            className="h-11 rounded-xl border border-slate-300 px-3 text-sm bg-white disabled:opacity-50"
          >
            {insurers.map((i) => (
              <option key={i.id} value={i.id}>{i.name}</option>
            ))}
          </select>
          <button type="submit" className="h-11 rounded-xl bg-forest-900 text-white text-sm font-semibold">
            Create Account
          </button>
        </form>
      )}

      <div className="rounded-2xl bg-white border border-slate-200 overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 uppercase text-slate-500">
              <tr>
                <th className="text-left px-4 py-3">Name</th>
                <th className="text-left px-4 py-3">Contact</th>
                <th className="text-left px-4 py-3">Role</th>
                <th className="text-left px-4 py-3">Tenant / Insurer</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-right px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-semibold text-slate-900">{u.full_name}</td>
                  <td className="px-4 py-3 text-slate-600">{u.email || u.phone}</td>
                  <td className="px-4 py-3 font-mono">{u.role}</td>
                  <td className="px-4 py-3 text-slate-600">{u.insurer_name || "Platform / Farmer"}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={u.is_active ? "ACTIVE" : "SUSPENDED"} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => toggleActive(u)}
                      className="px-2.5 py-1 rounded-lg border border-slate-300 font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      {u.is_active ? "Suspend" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
