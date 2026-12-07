import React from "react";
import { ShieldAlert, Sprout, X } from "lucide-react";

export const formatINR = (amount) => {
  const num = Number(amount || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(num);
};

export function StatusBadge({ status }) {
  const styles = {
    ACTIVE: "bg-emerald-50 text-emerald-700 border-emerald-200",
    PUBLISHED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    APPROVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    PAID: "bg-emerald-100 text-emerald-800 border-emerald-300",
    RESOLVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    SUBMITTED: "bg-slate-100 text-slate-700 border-slate-200",
    UNDER_REVIEW: "bg-amber-50 text-amber-700 border-amber-200",
    IN_PROGRESS: "bg-amber-50 text-amber-700 border-amber-200",
    INFO_REQUESTED: "bg-amber-50 text-amber-800 border-amber-300",
    INVESTIGATION: "bg-orange-50 text-orange-800 border-orange-200",
    OPEN: "bg-amber-50 text-amber-700 border-amber-200",
    REJECTED: "bg-rose-50 text-rose-700 border-rose-200",
    SUSPENDED: "bg-rose-50 text-rose-700 border-rose-200",
    EXHAUSTED: "bg-orange-50 text-orange-800 border-orange-200",
    EXPIRED: "bg-slate-200 text-slate-600 border-slate-300",
    CANCELLED: "bg-rose-50 text-rose-700 border-rose-200",
    ARCHIVED: "bg-slate-100 text-slate-500 border-slate-200",
    DRAFT: "bg-slate-100 text-slate-600 border-slate-200",
  };
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
        styles[status] || "bg-slate-100 text-slate-700 border-slate-200"
      }`}
    >
      {status?.replace(/_/g, " ")}
    </span>
  );
}

export function RiskBadge({ level, score }) {
  const styles = {
    LOW: "bg-emerald-50 text-emerald-700 border-emerald-200",
    MEDIUM: "bg-amber-50 text-amber-700 border-amber-200",
    HIGH: "bg-orange-50 text-orange-800 border-orange-300",
    CRITICAL: "bg-rose-50 text-rose-800 border-rose-300",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border tabular-nums ${
        styles[level] || styles.LOW
      }`}
    >
      {level === "HIGH" || level === "CRITICAL" ? (
        <ShieldAlert className="h-3 w-3" />
      ) : null}
      {level} {score !== undefined ? `(${Number(score).toFixed(0)})` : ""}
    </span>
  );
}

export function KPICard({ title, value, subtitle, icon: Icon, accent = "forest", delta }) {
  const accentMap = {
    forest: "bg-forest-50 text-forest-800 border-forest-100",
    amber: "bg-amber-50 text-amber-700 border-amber-100",
    rose: "bg-rose-50 text-rose-700 border-rose-100",
    slate: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return (
    <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{title}</p>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">{value}</p>
          {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {Icon && (
          <div className={`p-2.5 rounded-xl border ${accentMap[accent] || accentMap.forest}`}>
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      {delta && (
        <div className="mt-3 pt-2.5 border-t border-slate-100 text-xs font-medium text-emerald-700">
          {delta}
        </div>
      )}
    </div>
  );
}

export function SkeletonCards({ count = 4 }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="rounded-2xl bg-white border border-slate-200 p-5 animate-pulse">
          <div className="h-3 w-24 bg-slate-200 rounded" />
          <div className="h-7 w-32 bg-slate-200 rounded mt-3" />
          <div className="h-3 w-20 bg-slate-100 rounded mt-3" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="rounded-2xl bg-white border border-dashed border-slate-300 p-10 text-center">
      <div className="mx-auto w-12 h-12 rounded-2xl bg-forest-50 text-forest-800 flex items-center justify-center mb-3">
        <Sprout className="h-6 w-6" />
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 text-sm text-slate-500 max-w-md mx-auto">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function StepProgressBar({ steps, currentStep }) {
  return (
    <div className="flex items-center gap-2 mb-6">
      {steps.map((label, idx) => {
        const active = idx === currentStep;
        const done = idx < currentStep;
        return (
          <div key={label} className="flex-1">
            <div
              className={`h-2 rounded-full transition-colors ${
                done ? "bg-forest-700" : active ? "bg-harvest-500" : "bg-slate-200"
              }`}
            />
            <p
              className={`mt-1.5 text-xs font-medium truncate ${
                active ? "text-slate-900 font-semibold" : done ? "text-forest-800" : "text-slate-400"
              }`}
            >
              {idx + 1}. {label}
            </p>
          </div>
        );
      })}
    </div>
  );
}

export function ModalDrawer({ open, onClose, title, children, wide = false }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
      <div
        className={`relative w-full ${
          wide ? "max-w-3xl" : "max-w-xl"
        } bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col`}
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <h2 className="text-lg font-bold text-slate-900">{title}</h2>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
}
