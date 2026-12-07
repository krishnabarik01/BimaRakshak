import json
import re
from typing import Any, Dict, List
import httpx

from app.core.config import get_settings

FAQ_RESPONSES: Dict[str, Dict[str, str]] = {
    "en": {
        "micro": (
            "MicroShield AI plans are built for small and marginal farmers (0.25+ acres) with low premiums. "
            "Eligible partial crop damage yields an indicative range subject to policy terms, thresholds, deductibles, and officer assessment."
        ),
        "claim": (
            "To submit a claim: open ClaimSaathi AI -> Submit New Claim, select an active policy, enter damage details & date, "
            "capture a live field photo with GPS, and submit. Final decisions are made by an authorized Insurer Officer."
        ),
        "status": (
            "Claims progress through Submitted -> Under Review -> Investigation (if needed) -> Approved/Rejected -> Paid. "
            "Check your Claims & Tracking page for timestamped updates."
        ),
        "scam": (
            "Safety Alert: ClaimSaathi AI and registered insurers NEVER ask for your OTP, UPI PIN, or agent fee/commission. "
            "All approved payouts are credited via bank DBT."
        ),
        "compare": (
            "Use Browse & Compare Plans to evaluate premiums, sum insured, claim ratios, deductibles, and MicroShield AI eligibility across insurers."
        ),
        "default": (
            "Namaste! I am ClaimSaathi AI. Ask me about filing claims, checking your claim status, MicroShield AI plans, "
            "indicative damage rules, or paste a suspicious message into Scam Check."
        ),
    },
    "hi": {
        "micro": (
            "MicroShield AI योजनाएं छोटे किसानों (0.25+ एकड़) के लिए बनाई गई हैं। आंशिक नुकसान पर केवल अनुमानित सीमा (indicative range) दिखती है; "
            "अंतिम राशि पॉलिसी शर्तों और अधिकारी के मूल्यांकन पर निर्भर करती है।"
        ),
        "claim": (
            "दावा दर्ज करने के लिए ClaimSaathi AI -> Submit New Claim खोलें, सक्रिय पॉलिसी चुनें, नुकसान का विवरण व तारीख भरें, "
            "खेत की लाइव फोटो व GPS जोड़ें और सबमिट करें। अंतिम निर्णय बीमा अधिकारी लेते हैं।"
        ),
        "status": (
            "दावे की स्थिति इन चरणों में दिखती है: Submitted -> Under Review -> Investigation -> Approved/Rejected -> Paid। "
            "आप अपनी ताज़ा स्थिति Claims & Tracking पेज पर देख सकते हैं।"
        ),
        "scam": (
            "सावधान: BimaRakshak AI या कोई बीमा कंपनी कभी भी OTP, UPI PIN या कमीशन/शुल्क नहीं मांगती। स्वीकृत भुगतान सीधे बैंक DBT से आता है।"
        ),
        "compare": (
            "Browse & Compare Plans में आप विभिन्न कंपनियों के प्रीमियम, बीमित राशि और माइक्रो-इंश्योरेंस योजनाओं की तुलना कर सकते हैं।"
        ),
        "default": (
            "नमस्ते! मैं ClaimSaathi AI हूँ। आप मुझसे दावा दर्ज करने, दावे की स्थिति, MicroShield AI या संदिग्ध संदेश की जांच (Scam Check) के बारे में पूछ सकते हैं।"
        ),
    },
    "or": {
        "micro": (
            "MicroShield AI ଯୋଜନା କ୍ଷୁଦ୍ର ଚାଷୀଙ୍କ (0.25+ ଏକର) ପାଇଁ। ଆଂଶିକ କ୍ଷତିରେ କେବଳ ଆନୁମାନିକ ପରିସର ଦେଖାଯାଏ; "
            "ଚୂଡ଼ାନ୍ତ ରାଶି ପଲିସି ନିୟମ ଓ ଅଧିକାରୀଙ୍କ ଯାଞ୍ଚ ଉପରେ ନିର୍ଭର କରେ।"
        ),
        "claim": (
            "ଦାବି ଦାଖଲ କରିବାକୁ ClaimSaathi AI -> Submit New Claim ଖୋଲନ୍ତୁ, ସକ୍ରିୟ ପଲିସି ବାଛନ୍ତୁ, କ୍ଷତିର ତଥ୍ୟ ଦିଅନ୍ତୁ, "
            "ଲାଇଭ୍ ଫଟୋ ଓ GPS ସହ ଦାଖଲ କରନ୍ତୁ। ଚୂଡ଼ାନ୍ତ ନିଷ୍ପତ୍ତି ବୀମା ଅଧିକାରୀ ନିଅନ୍ତି।"
        ),
        "status": (
            "ଦାବି ସ୍ଥିତି: Submitted -> Under Review -> Investigation -> Approved/Rejected -> Paid। "
            "Claims & Tracking ପୃଷ୍ଠାରେ ଆପଣଙ୍କ ତାଜା ସ୍ଥିତି ଦେଖନ୍ତୁ।"
        ),
        "scam": (
            "ସତର୍କତା: BimaRakshak AI କିମ୍ବା ବୀମା କମ୍ପାନୀ କେବେ ବି OTP, UPI PIN କିମ୍ବା କମିଶନ ମାଗନ୍ତି ନାହିଁ। ଟଙ୍କା ସିଧାସଳଖ DBT ଦ୍ୱାରା ଆସେ।"
        ),
        "compare": (
            "Browse & Compare Plans ରେ ଆପଣ ବିଭିନ୍ନ ବୀମା ଯୋଜନାର ପ୍ରିମିୟମ ଓ ସୀମା ତୁଳନା କରିପାରିବେ।"
        ),
        "default": (
            "ନମସ୍କାର! ମୁଁ ClaimSaathi AI। ଦାବି ଦାଖଲ, ଦାବି ସ୍ଥିତି, MicroShield AI କିମ୍ବା Scam Check ବିଷୟରେ ପଚାରନ୍ତୁ।"
        ),
    },
}


def _faq_fallback(message: str, language: str, context_summary: str) -> Dict[str, Any]:
    lang = language if language in FAQ_RESPONSES else "en"
    q = message.lower()

    if any(k in q for k in ("micro", "partial", "30%", "slider", "small", "marginal", "माइक्रो", "आंशिक", "ମାଇକ୍ରୋ", "ଆଂଶିକ")):
        topic = "micro"
    elif any(k in q for k in ("submit", "file", "upload", "photo", "दावा", "फोटो", "ଦାବି", "ଫଟୋ")):
        topic = "claim"
    elif any(k in q for k in ("status", "track", "timeline", "paid", "approved", "clm-", "claim", "स्थिति", "भुगतान", "ସ୍ଥିତି")):
        topic = "status"
    elif any(k in q for k in ("scam", "fraud", "otp", "pin", "agent", "धोखा", "ଠକେଇ")):
        topic = "scam"
    elif any(k in q for k in ("compare", "premium", "insurer", "buy", "plan", "तुलना", "पॉलिसी", "ତୁଳନା")):
        topic = "compare"
    else:
        topic = "default"

    reply = FAQ_RESPONSES[lang][topic]
    if context_summary:
        reply = f"{reply}\n\n{context_summary}"

    suggestions_by_lang: Dict[str, List[str]] = {
        "en": ["What is my latest claim status?", "How do I submit a claim?", "How does MicroShield AI work?"],
        "hi": ["मेरे दावे की ताज़ा स्थिति क्या है?", "दावा कैसे दर्ज करें?", "धोखाधड़ी से कैसे बचें?"],
        "or": ["ମୋ ଦାବିର ସ୍ଥିତି କଣ?", "ଦାବି କିପରି ଦାଖଲ କରିବି?", "ଠକେଇରୁ କିପରି ସତର୍କ ରହିବି?"],
    }
    return {
        "reply": reply,
        "language": lang,
        "topic": topic,
        "provider": "faq-fallback",
        "suggested_questions": suggestions_by_lang[lang],
    }


async def _call_llm(system_prompt: str, user_message: str) -> str:
    settings = get_settings()
    api_key = (settings.LLM_API_KEY or "").strip()
    if not api_key:
        raise RuntimeError("No LLM_API_KEY configured")

    provider = (settings.LLM_PROVIDER or "openai").strip().lower()
    model = (settings.LLM_MODEL or "gpt-4o-mini").strip()

    async with httpx.AsyncClient(timeout=8.0) as client:
        if provider == "anthropic":
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": model or "claude-3-5-haiku-latest",
                    "max_tokens": 350,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_message}],
                },
            )
            resp.raise_for_status()
            blocks = resp.json().get("content") or []
            return "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()

        if provider == "gemini":
            gem_model = model or "gemini-2.0-flash"
            resp = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent",
                params={"key": api_key},
                json={
                    "system_instruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_message}]}],
                },
            )
            resp.raise_for_status()
            cands = resp.json().get("candidates") or []
            parts = (cands[0].get("content") or {}).get("parts") or []
            return "\n".join(p.get("text", "") for p in parts).strip()

        # Default: OpenAI / OpenAI-compatible chat completions
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "temperature": 0.2,
                "max_tokens": 350,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            },
        )
        resp.raise_for_status()
        choices = resp.json().get("choices") or []
        return str((choices[0].get("message") or {}).get("content", "")).strip()


async def generate_assistant_reply(
    message: str,
    language: str = "en",
    context_summary: str = "",
) -> Dict[str, Any]:
    lang = language if language in ("en", "hi", "or") else "en"
    lang_name = {"en": "English", "hi": "Hindi", "or": "Odia"}[lang]

    system_prompt = (
        "You are ClaimSaathi AI, a helpful crop insurance assistant on BimaRakshak AI. "
        f"Always reply in {lang_name}. "
        "STRICT RULES: "
        "1) Never promise or guarantee any payout amount — say payouts are indicative and subject to official officer review and policy terms. "
        "2) Never ask for OTP, UPI PIN, Aadhaar OTP, bank password, or any agent fee/commission. "
        "3) Explain claim steps clearly and reference the farmer's live account context below when answering status questions.\n\n"
        f"FARMER ACCOUNT CONTEXT:\n{context_summary or 'No active claims/policies found.'}"
    )

    try:
        llm_text = await _call_llm(system_prompt, message)
        if llm_text:
            return {
                "reply": llm_text,
                "language": lang,
                "topic": "llm",
                "provider": get_settings().LLM_PROVIDER,
                "suggested_questions": FAQ_RESPONSES[lang] and [
                    "What is my latest claim status?",
                    "How do I submit a claim?",
                    "How does MicroShield AI work?",
                ],
            }
    except Exception:
        pass

    return _faq_fallback(message, lang, context_summary)


async def analyze_scam_message(message: str, language: str = "en") -> Dict[str, Any]:
    """Classify a pasted SMS/WhatsApp/call script as scam, likely_scam, or looks_safe with reasons."""
    text_low = message.lower()
    reasons: List[str] = []

    if re.search(r"\b(otp|upi\s*pin|cvv|mpin|password|aadhaar\s*otp)\b", text_low):
        reasons.append("Requests sensitive OTP, UPI PIN, or password (official insurers never ask for this).")
    if re.search(r"\b(fee|commission|processing\s*charge|registration\s*charge|deposit|pay\s*rs|pay\s*₹|₹\s*\d+|rs\.?\s*\d+)\b", text_low):
        reasons.append("Demands an upfront fee, agent commission, or deposit to release insurance payout.")
    if re.search(r"(bit\.ly|tinyurl|t\.co|http://|https://|\.apk|click\s+here|verify\s+link|kyc\s+update)", text_low):
        reasons.append("Contains suspicious external link, APK, or urgent KYC/verification lure.")
    if re.search(r"\b(urgent|immediately|blocked|suspended|last\s*chance|2\s*hours|today\s*only)\b", text_low):
        reasons.append("Uses high-pressure urgency tactics to rush payment or credential sharing.")

    if len(reasons) >= 2 or (len(reasons) == 1 and ("otp" in text_low or "pin" in text_low or "fee" in text_low or "commission" in text_low)):
        verdict = "scam"
    elif len(reasons) == 1:
        verdict = "likely_scam"
    else:
        verdict = "looks_safe"
        reasons.append("No OTP/PIN requests, upfront fee demands, or suspicious links detected.")

    # Optionally enrich with LLM reasoning while preserving strict deterministic safety verdict
    settings = get_settings()
    if (settings.LLM_API_KEY or "").strip():
        try:
            prompt = (
                f"Analyze this message sent to an Indian crop insurance farmer for fraud in {language}. "
                "Return JSON ONLY with keys: verdict ('scam'|'likely_scam'|'looks_safe'), reasons (list of short strings)."
            )
            raw = await _call_llm(prompt, message)
            parsed = json.loads(raw[raw.find("{") : raw.rfind("}") + 1])
            llm_verdict = parsed.get("verdict")
            llm_reasons = parsed.get("reasons")
            if llm_verdict in ("scam", "likely_scam", "looks_safe") and isinstance(llm_reasons, list) and llm_reasons:
                # Never downgrade deterministic high-confidence scam flags
                if verdict == "looks_safe" or llm_verdict == "scam":
                    verdict = llm_verdict
                reasons = [str(r) for r in llm_reasons[:4]]
        except Exception:
            pass

    advice_map = {
        "scam": "Do NOT reply, click links, share OTP/UPI PIN, or send any money. Official payouts only arrive via bank DBT.",
        "likely_scam": "Treat with caution. Verify only inside the BimaRakshak AI portal — never share OTP or pay fees.",
        "looks_safe": "Looks safe on surface checks, but still never share your OTP, UPI PIN, or pay middlemen.",
    }
    return {
        "verdict": verdict,
        "reasons": reasons,
        "advice": advice_map[verdict],
    }
