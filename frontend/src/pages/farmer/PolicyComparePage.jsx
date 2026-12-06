import React, { useEffect, useState } from "react";
import { Check, CheckCircle2, Search, ShieldCheck, Sparkles, Star, X } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { formatINR, ModalDrawer } from "../../components/UI";

export default function PolicyComparePage() {
  const { showToast } = useToast();
  const [policies, setPolicies] = useState([]);
  const [farms, setFarms] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [filterMicro, setFilterMicro] = useState("ALL");
  const [seasonFilter, setSeasonFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [enrollTarget, setEnrollTarget] = useState(null);
  const [enrollForm, setEnrollForm] = useState({
    farm_id: "",
    area_insured_acres: "1.0",
    payment_method: "UPI",
  });
  const [enrolling, setEnrolling] = useState(false);

  const loadData = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (filterMicro === "MICRO") params.set("is_micro_insurance", "true");
    if (filterMicro === "COMP") params.set("is_micro_insurance", "false");
    if (seasonFilter !== "ALL") params.set("season", seasonFilter);
    if (search.trim()) params.set("search", search.trim());

    Promise.all([api.get(`/policies?${params.toString()}`), api.get("/farms")])
      .then(([pRes, fRes]) => {
        setPolicies(pRes.data);
        setFarms(fRes.data);
        if (selectedIds.length === 0 && pRes.data.length >= 2) {
          setSelectedIds(pRes.data.slice(0, 3).map((x) => x.id));
        }
        if (fRes.data.length > 0 && !enrollForm.farm_id) {
          setEnrollForm((prev) => ({
            ...prev,
            farm_id: fRes.data[0].id,
            area_insured_acres: String(fRes.data[0].land_area_acres),
          }));
        }
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, [filterMicro, seasonFilter]);

  const toggleCompare = (id) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 3) {
        showToast("Compare up to 3 plans side by side.", "warning");
        return prev;
      }
      return [...prev, id];
    });
  };

  const comparedPolicies = policies.filter((p) => selectedIds.includes(p.id));

  const handleEnroll = async (e) => {
    e.preventDefault();
    if (!enrollTarget) return;
    setEnrolling(true);
    try {
      const res = await api.post("/farmers/policies/enroll", {
        farm_id: enrollForm.farm_id,
        policy_id: enrollTarget.id,
        area_insured_acres: Number(enrollForm.area_insured_acres),
        payment_method: enrollForm.payment_method,
      });
      showToast(`Enrolled! Policy ${res.data.policy_number} is now ACTIVE.`);
      setEnrollTarget(null);
    } catch (err) {
      showToast(err.response?.data?.detail || "Enrollment failed", "error");
    } finally {
      setEnrolling(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">
          Browse & Compare Multi-Insurer Plans
        </h1>
        <p className="text-sm text-slate-500">
          Compare premiums, micro-insurance tiers, claim settlement ratios, and partial damage rules across insurers.
        </p>
      </div>

      {/* Filters */}
      <div className="rounded-2xl bg-white border border-slate-200 p-4 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="flex flex-wrap gap-2">
          {[
            { key: "ALL", label: "All Plans" },
            { key: "MICRO", label: "Micro-Insurance (0.25+ ac)" },
            { key: "COMP", label: "Comprehensive" },
          ].map((tab) => (
            <button
              key={tab.key}
              onClick={() => setFilterMicro(tab.key)}
              className={`h-10 px-4 rounded-xl text-xs font-semibold transition-colors ${
                filterMicro === tab.key
                  ? "bg-forest-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <select
            value={seasonFilter}
            onChange={(e) => setSeasonFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-300 px-3 text-xs font-medium bg-white"
          >
            <option value="ALL">All Seasons</option>
            <option value="KHARIF">Kharif</option>
            <option value="RABI">Rabi</option>
          </select>
          <div className="relative flex-1 sm:w-56">
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-3" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadData()}
              placeholder="Search crop or plan..."
              className="w-full h-10 rounded-xl border border-slate-300 pl-9 pr-3 text-xs"
            />
          </div>
        </div>
      </div>

      {/* Side-by-Side Comparison Matrix */}
      {comparedPolicies.length > 0 && (
        <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 bg-forest-50 border-b border-forest-100 flex items-center justify-between">
            <span className="text-sm font-bold text-forest-900 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-harvest-600" />
              Side-by-Side Comparison ({comparedPolicies.length} selected)
            </span>
            <button
              onClick={() => setSelectedIds([])}
              className="text-xs font-semibold text-slate-500 hover:text-slate-800"
            >
              Clear selection
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70">
                  <th className="text-left p-4 text-xs font-semibold uppercase tracking-wider text-slate-500 w-44">
                    Parameter
                  </th>
                  {comparedPolicies.map((p) => (
                    <th key={p.id} className="text-left p-4 min-w-[200px]">
                      <div className="flex items-center gap-1.5">
                        <span className="font-bold text-slate-900">{p.name}</span>
                      </div>
                      <span className="text-xs font-medium text-forest-800">{p.insurer_name}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs">
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Product Tier</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4">
                      {p.is_micro_insurance ? (
                        <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-800 font-bold">
                          Micro-Shield
                        </span>
                      ) : (
                        <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-semibold">
                          Comprehensive
                        </span>
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Premium / Acre</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4 font-bold text-slate-900 tabular-nums text-sm">
                      {formatINR(p.premium_per_acre)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Sum Insured / Acre</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4 font-bold text-forest-900 tabular-nums text-sm">
                      {formatINR(p.sum_insured_per_acre)}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Claim Ratio & Rating</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4 tabular-nums">
                      <span className="font-semibold text-emerald-700">{p.insurer_claim_ratio}%</span> ·{" "}
                      <span className="inline-flex items-center gap-0.5 text-amber-600 font-semibold">
                        <Star className="h-3 w-3 fill-amber-500" /> {p.insurer_rating}
                      </span>
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Partial Damage Cover</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4">
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                        <Check className="h-4 w-4" /> Min {p.min_damage_threshold_pct}% · Deductible {p.deductible_pct}%
                      </span>
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="p-4 font-semibold text-slate-600">Exclusions</td>
                  {comparedPolicies.map((p) => (
                    <td key={p.id} className="p-4 text-slate-600">
                      {(p.exclusions || []).map((ex) => (
                        <div key={ex} className="flex items-start gap-1">
                          <X className="h-3.5 w-3.5 text-rose-500 mt-0.5 shrink-0" />
                          <span>{ex}</span>
                        </div>
                      ))}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Policy Cards */}
      {loading ? (
        <p className="text-sm text-slate-500">Loading plans...</p>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {policies.map((p) => {
            const isSelected = selectedIds.includes(p.id);
            return (
              <div
                key={p.id}
                className={`rounded-2xl bg-white border p-5 flex flex-col justify-between shadow-xs transition-all ${
                  isSelected ? "border-forest-700 ring-2 ring-forest-700/15" : "border-slate-200"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold text-forest-800">{p.insurer_name}</p>
                      <h3 className="text-base font-bold text-slate-900 mt-0.5">{p.name}</h3>
                    </div>
                    {p.is_micro_insurance && (
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-100 text-amber-800 shrink-0">
                        Micro-Shield
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 mt-2 line-clamp-2">{p.description}</p>

                  <div className="mt-4 grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3 border border-slate-100">
                    <div>
                      <span className="text-[11px] text-slate-500 block">Premium / Acre</span>
                      <span className="text-base font-bold text-slate-900 tabular-nums">
                        {formatINR(p.premium_per_acre)}
                      </span>
                    </div>
                    <div>
                      <span className="text-[11px] text-slate-500 block">Sum Insured / Acre</span>
                      <span className="text-base font-bold text-forest-900 tabular-nums">
                        {formatINR(p.sum_insured_per_acre)}
                      </span>
                    </div>
                  </div>

                  <div className="mt-3 text-xs text-slate-600 space-y-1">
                    <p>
                      <strong>Crops:</strong> {p.crop_types?.join(", ")}
                    </p>
                    <p>
                      <strong>Area:</strong> {p.min_area_acres}–{p.max_area_acres} acres ·{" "}
                      <strong>Threshold:</strong> {p.min_damage_threshold_pct}%
                    </p>
                    <p>
                      <strong>Settlement Ratio:</strong>{" "}
                      <span className="font-semibold text-emerald-700">{p.insurer_claim_ratio}%</span> ·{" "}
                      ★ {p.insurer_rating}
                    </p>
                  </div>
                </div>

                <div className="mt-5 pt-4 border-t border-slate-100 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => toggleCompare(p.id)}
                    className={`h-11 px-3.5 rounded-xl text-xs font-semibold border transition-colors ${
                      isSelected
                        ? "bg-forest-50 border-forest-600 text-forest-900"
                        : "bg-white border-slate-300 text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    {isSelected ? "Comparing ✓" : "Compare"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEnrollTarget(p)}
                    className="flex-1 h-11 px-4 rounded-xl bg-forest-900 text-white text-xs font-semibold hover:bg-forest-800 inline-flex items-center justify-center gap-1.5"
                  >
                    <ShieldCheck className="h-4 w-4" />
                    <span>Buy / Enroll</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Enroll Modal Drawer */}
      <ModalDrawer
        open={Boolean(enrollTarget)}
        onClose={() => setEnrollTarget(null)}
        title={`Enroll in ${enrollTarget?.name || ""}`}
      >
        {enrollTarget && (
          <form onSubmit={handleEnroll} className="space-y-4">
            <div className="rounded-xl bg-forest-50 border border-forest-100 p-4 text-xs text-forest-900">
              <p className="font-bold text-sm">{enrollTarget.insurer_name}</p>
              <p className="mt-1">
                Premium: {formatINR(enrollTarget.premium_per_acre)}/acre · Sum Insured:{" "}
                {formatINR(enrollTarget.sum_insured_per_acre)}/acre
              </p>
            </div>

            {farms.length === 0 ? (
              <p className="text-sm text-rose-700">
                Please register a farm first before enrolling in a policy.
              </p>
            ) : (
              <>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Select Registered Farm
                  </label>
                  <select
                    required
                    value={enrollForm.farm_id}
                    onChange={(e) => {
                      const f = farms.find((x) => x.id === e.target.value);
                      setEnrollForm({
                        ...enrollForm,
                        farm_id: e.target.value,
                        area_insured_acres: f
                          ? String(Math.min(Number(f.land_area_acres), Number(enrollTarget.max_area_acres)))
                          : "1.0",
                      });
                    }}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3 text-sm bg-white"
                  >
                    {farms.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.farm_name} ({f.land_area_acres} ac · {f.crop_type})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Area to Insure (Acres)
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min={enrollTarget.min_area_acres}
                    max={enrollTarget.max_area_acres}
                    required
                    value={enrollForm.area_insured_acres}
                    onChange={(e) =>
                      setEnrollForm({ ...enrollForm, area_insured_acres: e.target.value })
                    }
                    className="w-full h-12 rounded-xl border border-slate-300 px-3.5 text-sm tabular-nums"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Payment Method
                  </label>
                  <select
                    value={enrollForm.payment_method}
                    onChange={(e) => setEnrollForm({ ...enrollForm, payment_method: e.target.value })}
                    className="w-full h-12 rounded-xl border border-slate-300 px-3 text-sm bg-white"
                  >
                    <option value="UPI">UPI / BHIM</option>
                    <option value="BANK_TRANSFER">Bank Transfer</option>
                    <option value="CSC_WALLET">CSC / Kisan Wallet</option>
                  </select>
                </div>

                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-1.5 text-sm">
                  <div className="flex justify-between">
                    <span className="text-slate-600">Total Sum Insured</span>
                    <span className="font-bold text-forest-900 tabular-nums">
                      {formatINR(
                        Number(enrollForm.area_insured_acres || 0) *
                          Number(enrollTarget.sum_insured_per_acre)
                      )}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-600">Payable Premium</span>
                    <span className="font-bold text-slate-900 tabular-nums">
                      {formatINR(
                        Number(enrollForm.area_insured_acres || 0) *
                          Number(enrollTarget.premium_per_acre)
                      )}
                    </span>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={enrolling}
                  className="w-full h-12 rounded-xl bg-forest-900 text-white font-semibold text-sm flex items-center justify-center gap-2 hover:bg-forest-800"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  <span>{enrolling ? "Processing..." : "Confirm & Activate Policy"}</span>
                </button>
              </>
            )}
          </form>
        )}
      </ModalDrawer>
    </div>
  );
}
