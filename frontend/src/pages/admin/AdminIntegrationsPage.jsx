import React, { useEffect, useState } from "react";
import { Settings } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";

export default function AdminIntegrationsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState([]);

  const load = () => {
    api.get("/admin/integrations").then((res) => setItems(res.data));
  };

  useEffect(() => {
    load();
  }, []);

  const toggle = async (item) => {
    await api.patch(`/admin/integrations/${item.id}`, { is_enabled: !item.is_enabled });
    showToast(`${item.provider_name} ${item.is_enabled ? "disabled" : "enabled"}`);
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">Provider Integrations</h1>
        <p className="text-sm text-slate-500">
          Manage pluggable weather, Sentinel-2 NDVI satellite, DBT payment, and AI engine providers.
        </p>
      </div>

      <div className="grid md:grid-cols-2 gap-4">
        {items.map((item) => (
          <div key={item.id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="h-10 w-10 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center">
                  <Settings className="h-5 w-5" />
                </div>
                <div>
                  <span className="text-[11px] font-bold uppercase text-forest-800">{item.category}</span>
                  <h3 className="text-sm font-bold text-slate-900">{item.provider_name}</h3>
                </div>
              </div>
              <button
                onClick={() => toggle(item)}
                className={`px-3 py-1 rounded-full text-xs font-semibold border ${
                  item.is_enabled
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-slate-100 text-slate-500 border-slate-200"
                }`}
              >
                {item.is_enabled ? "Enabled" : "Disabled"}
              </button>
            </div>
            <pre className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-700 overflow-x-auto">
              {JSON.stringify(item.config, null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </div>
  );
}
