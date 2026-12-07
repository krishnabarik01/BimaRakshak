import React, { useState } from "react";
import { Bot, MessageSquare, Send, ShieldAlert, ShieldCheck, Sparkles, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../services/api";

export default function ChatbotDrawer() {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("chat");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      sender: "bot",
      text: "Namaste! I am ClaimSaathi AI. Ask me about filing claims, checking your claim status, MicroShield AI plans, or switch to Scam Check to verify suspicious messages.",
      suggestions: [
        "What is my latest claim status?",
        "How do I submit a claim?",
        "How does MicroShield AI work?",
      ],
    },
  ]);

  const [scamText, setScamText] = useState("");
  const [scamResult, setScamResult] = useState(null);
  const [checkingScam, setCheckingScam] = useState(false);

  const sendMessage = async (textOverride) => {
    const query = (textOverride ?? input).trim();
    if (!query || sending) return;

    setMessages((prev) => [...prev, { sender: "user", text: query }]);
    if (!textOverride) setInput("");
    setSending(true);

    try {
      const res = await api.post("/chatbot/ask", {
        message: query,
        language: i18n.language || "en",
      });
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: res.data.reply,
          suggestions: res.data.suggested_questions || [],
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          sender: "bot",
          text: "Unable to reach ClaimSaathi AI right now. Your offline claim drafts still save locally.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const handleScamCheck = async (e) => {
    e.preventDefault();
    if (!scamText.trim() || checkingScam) return;
    setCheckingScam(true);
    try {
      const res = await api.post("/chatbot/scam-check", {
        message: scamText.trim(),
        language: i18n.language || "en",
      });
      setScamResult(res.data);
    } catch {
      setScamResult({
        verdict: "likely_scam",
        reasons: ["Could not verify online; never share OTP, UPI PIN, or pay agent fees."],
        advice: "Verify strictly inside the BimaRakshak AI portal.",
      });
    } finally {
      setCheckingScam(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open ClaimSaathi AI Assistant"
        className="fixed bottom-20 md:bottom-6 right-5 z-40 flex items-center gap-2 rounded-full bg-forest-900 text-white px-4 py-3.5 shadow-xl hover:bg-forest-800 transition-all border border-forest-700"
      >
        <MessageSquare className="h-5 w-5" />
        <span className="text-sm font-semibold hidden sm:inline">ClaimSaathi AI</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-end bg-slate-900/35 backdrop-blur-xs">
          <div className="w-full sm:max-w-md h-[84vh] sm:h-[640px] sm:mr-6 bg-white rounded-t-3xl sm:rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
            <div className="px-5 py-3.5 bg-forest-900 text-white space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="h-9 w-9 rounded-xl bg-white/15 flex items-center justify-center">
                    <Bot className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold">ClaimSaathi AI</h3>
                    <p className="text-[11px] text-emerald-100 flex items-center gap-1">
                      <Sparkles className="h-3 w-3" /> EN / हिंदी / ଓଡ଼ିଆ Assistant
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setOpen(false)}
                  className="p-1.5 rounded-lg hover:bg-white/10"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <div className="flex gap-1.5 bg-white/10 p-1 rounded-xl text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setTab("chat")}
                  className={`flex-1 py-1.5 rounded-lg transition-colors ${
                    tab === "chat" ? "bg-white text-forest-900" : "text-emerald-100 hover:bg-white/10"
                  }`}
                >
                  Assistant Chat
                </button>
                <button
                  type="button"
                  onClick={() => setTab("scam")}
                  className={`flex-1 py-1.5 rounded-lg transition-colors inline-flex items-center justify-center gap-1 ${
                    tab === "scam" ? "bg-white text-forest-900" : "text-emerald-100 hover:bg-white/10"
                  }`}
                >
                  <ShieldAlert className="h-3.5 w-3.5" /> Scam Check
                </button>
              </div>
            </div>

            {tab === "chat" ? (
              <>
                <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50">
                  {messages.map((m, idx) => (
                    <div key={idx} className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}>
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-line ${
                          m.sender === "user"
                            ? "bg-forest-900 text-white rounded-br-sm"
                            : "bg-white border border-slate-200 text-slate-800 rounded-bl-sm shadow-xs"
                        }`}
                      >
                        {m.text}
                      </div>
                      {m.sender === "bot" && m.suggestions?.length > 0 && idx === messages.length - 1 && (
                        <div className="flex flex-wrap gap-1.5 mt-2">
                          {m.suggestions.map((s) => (
                            <button
                              key={s}
                              type="button"
                              onClick={() => sendMessage(s)}
                              className="text-xs px-2.5 py-1 rounded-full bg-forest-50 text-forest-800 border border-forest-100 hover:bg-forest-100"
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                  {sending && (
                    <div className="text-xs text-slate-400 italic">ClaimSaathi AI is thinking...</div>
                  )}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    sendMessage();
                  }}
                  className="p-3 border-t border-slate-200 bg-white flex items-center gap-2"
                >
                  <input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Ask ClaimSaathi AI..."
                    className="flex-1 h-11 rounded-xl border border-slate-300 px-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-forest-700"
                  />
                  <button
                    type="submit"
                    disabled={sending || !input.trim()}
                    className="h-11 w-11 rounded-xl bg-forest-900 text-white flex items-center justify-center hover:bg-forest-800 disabled:opacity-50"
                  >
                    <Send className="h-4 w-4" />
                  </button>
                </form>
              </>
            ) : (
              <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50">
                <form onSubmit={handleScamCheck} className="space-y-3">
                  <p className="text-xs text-slate-600">
                    Paste any suspicious SMS, WhatsApp text, or agent call message to verify whether it is a scam.
                  </p>
                  <textarea
                    rows={4}
                    required
                    value={scamText}
                    onChange={(e) => setScamText(e.target.value)}
                    placeholder="e.g. Pay Rs 500 processing fee & share OTP to release your crop claim..."
                    className="w-full rounded-xl border border-slate-300 bg-white p-3 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={checkingScam}
                    className="w-full h-11 rounded-xl bg-forest-900 text-white text-sm font-semibold hover:bg-forest-800"
                  >
                    {checkingScam ? "Checking Message..." : "Verify Message Safety"}
                  </button>
                </form>

                {scamResult && (
                  <div
                    className={`rounded-2xl border p-4 space-y-2 text-xs ${
                      scamResult.verdict === "scam"
                        ? "bg-rose-50 border-rose-300 text-rose-900"
                        : scamResult.verdict === "likely_scam"
                        ? "bg-amber-50 border-amber-300 text-amber-900"
                        : "bg-emerald-50 border-emerald-300 text-emerald-900"
                    }`}
                  >
                    <div className="flex items-center gap-2 font-bold text-sm uppercase">
                      {scamResult.verdict === "looks_safe" ? (
                        <ShieldCheck className="h-4 w-4" />
                      ) : (
                        <ShieldAlert className="h-4 w-4" />
                      )}
                      <span>Verdict: {scamResult.verdict.replace(/_/g, " ")}</span>
                    </div>
                    <ul className="list-disc pl-4 space-y-1">
                      {(scamResult.reasons || []).map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                    <p className="pt-2 border-t border-black/10 font-semibold">{scamResult.advice}</p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
