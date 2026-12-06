import React, { useEffect, useState } from "react";
import { Search, Users } from "lucide-react";
import { api } from "../../services/api";
import { formatINR } from "../../components/UI";

export default function InsurerFarmersPage() {
  const [farmers, setFarmers] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
    api
      .get(`/claims/insurer/farmers${qs}`)
      .then((res) => setFarmers(res.data))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-display font-bold text-slate-900">Insured Farmers Directory</h1>
          <p className="text-sm text-slate-500">
            View farmers and geo-tagged farms covered by your organization.
          </p>
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search name, phone, district..."
            className="w-full h-10 rounded-xl border border-slate-300 pl-9 pr-3 text-xs bg-white"
          />
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading directory...</p>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {farmers.map((f) => (
            <div key={f.farmer_id} className="rounded-2xl bg-white border border-slate-200 p-5 shadow-xs space-y-3">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="h-10 w-10 rounded-xl bg-forest-50 text-forest-800 flex items-center justify-center">
                    <Users className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{f.full_name}</h3>
                    <p className="text-xs text-slate-500">{f.phone} · {f.village}, {f.district}, {f.state}</p>
                  </div>
                </div>
                <span className="text-xs font-bold text-forest-900 tabular-nums">
                  {formatINR(f.total_sum_insured)}
                </span>
              </div>
              <div className="space-y-1.5 pt-2 border-t border-slate-100">
                {f.farms?.map((fm) => (
                  <div key={fm.id} className="text-xs flex justify-between text-slate-600">
                    <span>{fm.farm_name} ({fm.crop_type} · Khasra {fm.khasra_no})</span>
                    <span className="font-semibold tabular-nums">{fm.land_area_acres} ac</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
