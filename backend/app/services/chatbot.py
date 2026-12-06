from typing import Dict, List


FAQ_RESPONSES: Dict[str, Dict[str, str]] = {
    "en": {
        "micro": (
            "Micro-insurance plans on BimaRakshak AI are built for small and marginal farmers (starting at 0.25 acres) "
            "with premiums as low as ₹140–₹290/acre. Even partial crop damage (e.g., 30% damage) is paid proportionally "
            "once it crosses the plan's minimum threshold (typically 10–15%)."
        ),
        "claim": (
            "To submit a claim: open 'Submit Claim', choose your active policy, pick the damage cause & date, upload clear "
            "photos of your affected field, and verify your farm GPS pin. Our AI computes an initial damage estimate, and "
            "an authorized insurer officer reviews and approves your payout."
        ),
        "status": (
            "Claim stages follow 5 transparent steps: Submitted -> Under Review -> Investigation (if needed) -> Approved/Rejected -> Paid. "
            "You can track every timestamped step and download receipts directly from your Claims page."
        ),
        "scam": (
            "Safety Alert: BimaRakshak AI and registered insurers NEVER ask for your OTP, UPI PIN, or agent commission to release "
            "claim payouts. All approved compensations are sent directly to your verified bank account (DBT)."
        ),
        "compare": (
            "You can compare policies side-by-side in 'Browse & Compare Plans' by premium/acre, sum insured, claim settlement ratio, "
            "deductible, and micro-insurance eligibility across AgriSure, KisanShield, and BharatCrop Insurance."
        ),
        "default": (
            "Namaste! I am BimaRakshak Sahayak. Ask me about micro-insurance, partial damage payout calculation, "
            "how to file a claim, claim tracking, comparing insurers, or fraud safety tips."
        ),
    },
    "hi": {
        "micro": (
            "बीमारक्षक AI के माइक्रो-इंश्योरेंस प्लान छोटे और सीमांत किसानों (0.25 एकड़ से शुरू) के लिए बनाए गए हैं, "
            "जिनका प्रीमियम ₹140–₹290 प्रति एकड़ तक कम है। यदि फसल को आंशिक नुकसान (जैसे 30% क्षति) होता है और वह न्यूनतम "
            "सीमा (10–15%) पार करता है, तो आपको आनुपातिक मुआवजा मिलता है।"
        ),
        "claim": (
            "दावा (Claim) दर्ज करने के लिए: 'Submit Claim' खोलें, अपनी सक्रिय पॉलिसी चुनें, नुकसान का कारण व तारीख भरें, "
            "खेत की फोटो अपलोड करें और GPS लोकेशन जांचें। AI प्रारंभिक क्षति का आकलन करेगा और बीमा अधिकारी अंतिम स्वीकृति देंगे।"
        ),
        "status": (
            "आपके दावे की स्थिति 5 चरणों में दिखती है: सबमिट -> समीक्षाधीन -> जांच -> स्वीकृत/अस्वीकृत -> भुगतान। "
            "आप हर चरण का समय और भुगतान रसीद अपने डैशबोर्ड से देख व डाउनलोड कर सकते हैं।"
        ),
        "scam": (
            "धोखाधड़ी से सावधान: बीमारक्षक AI या कोई भी बीमा कंपनी भुगतान जारी करने के लिए कभी भी OTP, UPI पिन या एजेंट कमीशन "
            "नहीं मांगती। स्वीकृत राशि सीधे आपके बैंक खाते (DBT) में भेजी जाती है।"
        ),
        "compare": (
            "'Browse & Compare Plans' में आप AgriSure, KisanShield और BharatCrop की पॉलिसियों का प्रीमियम, बीमा राशि, "
            "क्लेम सेटलमेंट रेशियो और कटौती की तुलना साथ-साथ कर सकते हैं।"
        ),
        "default": (
            "नमस्ते! मैं बीमारक्षक सहायक हूँ। आप मुझसे माइक्रो-इंश्योरेंस, आंशिक नुकसान मुआवजा, दावा दर्ज करने, "
            "पॉलिसी तुलना या धोखाधड़ी सुरक्षा के बारे में पूछ सकते हैं।"
        ),
    },
    "or": {
        "micro": (
            "ବିମାରକ୍ଷକ AI ର ମାଇକ୍ରୋ-ଇନସ୍ୟୁରାନ୍ସ ଯୋଜନା କ୍ଷୁଦ୍ର ଓ ନାମମାତ୍ର ଚାଷୀଙ୍କ (0.25 ଏକରରୁ ଆରମ୍ଭ) ପାଇଁ ତିଆରି, "
            "ଯାହାର ପ୍ରିମିୟମ ଏକର ପିଛା ₹140–₹290। ଆଂଶିକ ଫସଲ କ୍ଷତି (ଯେପରି 30% କ୍ଷତି) ସର୍ବନିମ୍ନ ସୀମା (10–15%) ଅତିକ୍ରମ କଲେ "
            "ଆନୁପାତିକ କ୍ଷତିପୂରଣ ମିଳିଥାଏ।"
        ),
        "claim": (
            "ଦାବି (Claim) ଦାଖଲ କରିବାକୁ: 'Submit Claim' ଖୋଲନ୍ତୁ, ସକ୍ରିୟ ପଲିସି ବାଛନ୍ତୁ, କ୍ଷତିର କାରଣ ଓ ତାରିଖ ଦିଅନ୍ତୁ, "
            "କ୍ଷତିଗ୍ରସ୍ତ ଜମିର ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ ଏବଂ GPS ଲୋକେସନ୍ ଯାଞ୍ଚ କରନ୍ତୁ। AI କ୍ଷତି ଆକଳନ କରିବ ଓ ବୀମା ଅଧିକାରୀ ଅନୁମୋଦନ ଦେବେ।"
        ),
        "status": (
            "ଆପଣଙ୍କ ଦାବି 5ଟି ସ୍ତରରେ ଦେଖାଯାଏ: ଦାଖଲ -> ସମୀକ୍ଷାଧୀନ -> ତଦନ୍ତ -> ଅନୁମୋଦିତ/ଅସ୍ୱୀକୃତ -> ପୈଠ। "
            "ଆପଣ ଡ୍ୟାସବୋର୍ଡରୁ ପ୍ରତି ସ୍ତର ଦେଖିପାରିବେ ଏବଂ ରସିଦ୍ ଡାଉନଲୋଡ୍ କରିପାରିବେ।"
        ),
        "scam": (
            "ସତର୍କତା: ବିମାରକ୍ଷକ AI କିମ୍ବା କୌଣସି ବୀମା କମ୍ପାନୀ ଟଙ୍କା ପଠାଇବା ପାଇଁ କେବେ ବି OTP, UPI PIN କିମ୍ବା ଦଲାଲ କମିଶନ ମାଗନ୍ତି ନାହିଁ। "
            "ସମସ୍ତ କ୍ଷତିପୂରଣ ସିଧାସଳଖ ଆପଣଙ୍କ ବ୍ୟାଙ୍କ ଖାତା (DBT) କୁ ଯାଏ।"
        ),
        "compare": (
            "'Browse & Compare Plans' ରେ ଆପଣ AgriSure, KisanShield ଏବଂ BharatCrop ର ପଲିସିଗୁଡ଼ିକର ପ୍ରିମିୟମ, "
            "ବୀମା ରାଶି ଏବଂ କ୍ଲେମ୍ ସେଟେଲମେଣ୍ଟ ଅନୁପାତ ତୁଳନା କରିପାରିବେ।"
        ),
        "default": (
            "ନମସ୍କାର! ମୁଁ ବିମାରକ୍ଷକ ସହାୟକ। ମାଇକ୍ରୋ-ଇନସ୍ୟୁରାନ୍ସ, ଆଂଶିକ କ୍ଷତିପୂରଣ, ଦାବି ଦାଖଲ, "
            "ପଲିସି ତୁଳନା କିମ୍ବା ଠକେଇ ସୁରକ୍ଷା ବିଷୟରେ ପଚାରନ୍ତୁ।"
        ),
    },
}


def generate_assistant_reply(
    message: str,
    language: str = "en",
    context_summary: str = "",
) -> Dict[str, object]:
    lang = language if language in FAQ_RESPONSES else "en"
    q = message.lower()

    if any(k in q for k in ("micro", "partial", "30%", "slider", "small", "marginal", "माइक्रो", "आंशिक", "ମାଇକ୍ରୋ", "ଆଂଶିକ")):
        topic = "micro"
    elif any(k in q for k in ("submit", "file", "upload", "photo", "claim", "दावा", "फोटो", "ଦାବି", "ଫଟୋ")):
        topic = "claim"
    elif any(k in q for k in ("status", "track", "timeline", "paid", "approved", "स्थिति", "भुगतान", "ସ୍ଥିତି")):
        topic = "status"
    elif any(k in q for k in ("scam", "fraud", "otp", "pin", "agent", "धोखा", "ଠକେଇ")):
        topic = "scam"
    elif any(k in q for k in ("compare", "premium", "insurer", "buy", "plan", "तुलना", "पॉलिसी", "ତୁଳନା")):
        topic = "compare"
    else:
        topic = "default"

    reply = FAQ_RESPONSES[lang][topic]
    if context_summary:
        reply = f"{reply}\n\n[{context_summary}]"

    suggestions_by_lang: Dict[str, List[str]] = {
        "en": ["How does partial damage payout work?", "How do I submit a claim?", "Compare micro-insurance plans"],
        "hi": ["आंशिक नुकसान मुआवजा कैसे मिलता है?", "दावा कैसे दर्ज करें?", "धोखाधड़ी से कैसे बचें?"],
        "or": ["ଆଂଶିକ କ୍ଷତିପୂରଣ କିପରି ମିଳେ?", "ଦାବି କିପରି ଦାଖଲ କରିବି?", "ଠକେଇରୁ କିପରି ସତର୍କ ରହିବି?"],
    }

    return {
        "reply": reply,
        "language": lang,
        "topic": topic,
        "suggested_questions": suggestions_by_lang[lang],
    }
