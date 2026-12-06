import React from "react";
import { Globe } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/AuthContext";

const LANGS = [
  { code: "en", label: "EN" },
  { code: "hi", label: "हिं" },
  { code: "or", label: "ଓଡ଼ି" },
];

export default function LanguageSwitcher() {
  const { i18n } = useTranslation();
  const { updateLanguage } = useAuth();

  return (
    <div className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1">
      <Globe className="h-3.5 w-3.5 text-slate-400 ml-1.5 mr-0.5 hidden sm:block" />
      {LANGS.map((l) => {
        const active = i18n.language === l.code;
        return (
          <button
            key={l.code}
            type="button"
            onClick={() => updateLanguage(l.code)}
            className={`px-2 py-1 rounded-lg text-xs font-semibold transition-colors ${
              active
                ? "bg-forest-900 text-white"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {l.label}
          </button>
        );
      })}
    </div>
  );
}
