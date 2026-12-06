import React, { useEffect, useState } from "react";
import { ArrowDownLeft, ArrowUpRight, Download } from "lucide-react";
import { api } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { EmptyState, formatINR, StatusBadge } from "../../components/UI";

export default function PaymentsPage() {
  const { showToast } = useToast();
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/farmers/payments")
      .then((res) => setPayments(res.data))
      .finally(() => setLoading(false));
  }, []);

  const downloadReceipt = async (payment) => {
    try {
      const res = await api.get(`/farmers/payments/${payment.id}/receipt.pdf`, {
        responseType: "blob",
      });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `receipt-${payment.transaction_ref}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("Unable to download receipt", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-display font-bold text-slate-900">
          Premium & Payout History
        </h1>
        <p className="text-sm text-slate-500">
          Download official PDF receipts for every policy premium paid and DBT claim payout credited.
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading ledger...</p>
      ) : payments.length === 0 ? (
        <EmptyState
          title="No transactions yet"
          description="Your policy premium payments and claim payouts will appear here."
        />
      ) : (
        <div className="rounded-2xl bg-white border border-slate-200 overflow-hidden shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="text-left px-5 py-3.5">Transaction Ref</th>
                  <th className="text-left px-5 py-3.5">Type</th>
                  <th className="text-left px-5 py-3.5">Insurer</th>
                  <th className="text-left px-5 py-3.5">Method</th>
                  <th className="text-right px-5 py-3.5">Amount</th>
                  <th className="text-right px-5 py-3.5">Receipt</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payments.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{p.transaction_ref}</td>
                    <td className="px-5 py-3.5">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                          p.payment_type === "PAYOUT"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {p.payment_type === "PAYOUT" ? (
                          <ArrowDownLeft className="h-3.5 w-3.5" />
                        ) : (
                          <ArrowUpRight className="h-3.5 w-3.5" />
                        )}
                        {p.payment_type}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-slate-700">{p.insurer_name}</td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">{p.payment_method}</td>
                    <td className="px-5 py-3.5 text-right font-bold text-slate-900 tabular-nums">
                      {formatINR(p.amount)}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        onClick={() => downloadReceipt(p)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3.5 w-3.5" /> PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
