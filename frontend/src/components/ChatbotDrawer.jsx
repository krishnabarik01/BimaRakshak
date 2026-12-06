import React, { useState } from "react";
import { Bot, MessageSquare, Send, Sparkles, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../services/api";

export default function ChatbotDrawer() {
  const { i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      sender: "bot",
      text: "Namaste! I am BimaRakshak Sahayak. Ask me about micro-insurance, partial damage payout, filing claims, or fraud safety.",
      suggestions: [
        "How does partial damage payout work?",
        "How do I submit a claim?",
        "Compare micro-insurance plans",
      ],
    },
  ]);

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
          text: "Unable to reach assistant right now. Please try again in a moment.",
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open BimaRakshak AI Assistant"
        className="fixed bottom-20 md:bottom-6 right-5 z-40 flex items-center gap-2 rounded-full bg-forest-900 text-white px-4 py-3.5 shadow-xl hover:bg-forest-800 transition-all border border-forest-700"
      >
        <MessageSquare className="h-5 w-5" />
        <span className="text-sm font-semibold hidden sm:inline">Sahayak AI</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-end bg-slate-900/35 backdrop-blur-xs">
          <div className="w-full sm:max-w-md h-[82vh] sm:h-[620px] sm:mr-6 bg-white rounded-t-3xl sm:rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 bg-forest-900 text-white">
              <div className="flex items-center gap-2.5">
                <div className="h-9 w-9 rounded-xl bg-white/15 flex items-center justify-center">
                  <Bot className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold">BimaRakshak Sahayak</h3>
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
                <div className="text-xs text-slate-500 italic">Thinking...</div>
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
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask in English, Hindi, or Odia..."
                className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-forest-700"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="p-2.5 rounded-xl bg-forest-900 text-white hover:bg-forest-800 disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
