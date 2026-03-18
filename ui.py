import re
import requests
import streamlit as st

# ─────────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────────

API_URL    = "http://127.0.0.1:8000/chat"
RESET_URL  = "http://127.0.0.1:8000/reset"
LANG_URL   = "http://127.0.0.1:8000/set-lang"
SESSION_ID = "user1"

LANGUAGES = {
    "English": "en",
    "অসমীয়া": "as",      # Assamese
    "বাংলা": "bn",        # Bengali
    "ગુજરાતી": "gu",      # Gujarati
    "हिन्दी": "hi",       # Hindi
    "ಕನ್ನಡ": "kn",        # Kannada
    "മലയാളം": "ml",      # Malayalam
    "मराठी": "mr",        # Marathi
    "ଓଡ଼ିଆ": "or",        # Odia
    "ਪੰਜਾਬੀ": "pa",       # Punjabi
    "தமிழ்": "ta",        # Tamil
    "తెలుగు": "te",       # Telugu
    "اردو": "ur"          # Urdu
}
# ── Pre-translated static UI strings for all supported languages ──
UI_STRINGS = {
    "en": {"title":"Find Your Eligible Schemes","subtitle":"Describe yourself and discover welfare programmes tailored to your profile — in your language.","pill":"🇮🇳 Government of India · Scheme Finder","new_search":"🔄 New Search","view_details":"📋  View Full Details","best_match":"Best Matching Schemes","other_schemes":"Other Relevant Schemes","eligibility":"✅ Eligibility Criteria","benefits":"🎁 Benefits","how_to_apply":"📝 How to Apply","visit":"🔗 Visit Official Page","input_hint":"e.g. I am a 28-year-old SC farmer in Tamil Nadu with ₹1.2L annual income"},
    "hi": {"title":"अपनी पात्र योजनाएं खोजें","subtitle":"अपने बारे में बताएं और अपनी प्रोफ़ाइल के अनुसार सरकारी योजनाएं खोजें।","pill":"🇮🇳 भारत सरकार · योजना खोज","new_search":"🔄 नई खोज","view_details":"📋  पूरी जानकारी देखें","best_match":"सबसे उपयुक्त योजनाएं","other_schemes":"अन्य प्रासंगिक योजनाएं","eligibility":"✅ पात्रता मानदंड","benefits":"🎁 लाभ","how_to_apply":"📝 आवेदन कैसे करें","visit":"🔗 आधिकारिक पेज देखें","input_hint":"जैसे: मैं तमिलनाडु में एक SC किसान हूं, वार्षिक आय ₹1.2 लाख"},
    "ta": {"title":"உங்கள் தகுதியான திட்டங்களை கண்டறியுங்கள்","subtitle":"உங்களைப் பற்றி விவரியுங்கள், உங்கள் சுயவிவரத்திற்கு ஏற்ற அரசு திட்டங்களை கண்டறியுங்கள்.","pill":"🇮🇳 இந்திய அரசு · திட்ட தேடல்","new_search":"🔄 புதிய தேடல்","view_details":"📋  முழு விவரங்கள் காண்க","best_match":"சிறந்த பொருந்தும் திட்டங்கள்","other_schemes":"மற்ற தொடர்புடைய திட்டங்கள்","eligibility":"✅ தகுதி நிபந்தனைகள்","benefits":"🎁 நலன்கள்","how_to_apply":"📝 விண்ணப்பிப்பது எப்படி","visit":"🔗 அதிகாரப்பூர்வ பக்கம்","input_hint":"எ.கா: நான் தமிழ்நாட்டில் SC விவசாயி, ஆண்டு வருமானம் ₹1.2 லட்சம்"},
    "te": {"title":"మీ అర్హత గల పథకాలు కనుగొనండి","subtitle":"మిమ్మల్ని వివరించండి మరియు మీ ప్రొఫైల్‌కు తగిన ప్రభుత్వ పథకాలు కనుగొనండి.","pill":"🇮🇳 భారత ప్రభుత్వం · పథకం అన్వేషణ","new_search":"🔄 కొత్త శోధన","view_details":"📋  పూర్తి వివరాలు చూడండి","best_match":"అత్యంత సరిపోలే పథకాలు","other_schemes":"ఇతర సంబంధిత పథకాలు","eligibility":"✅ అర్హత ప్రమాణాలు","benefits":"🎁 ప్రయోజనాలు","how_to_apply":"📝 దరఖాస్తు చేయడం ఎలా","visit":"🔗 అధికారిక పేజీ సందర్శించండి","input_hint":"ఉదా: నేను తమిళనాడులో SC రైతును, వార్షిక ఆదాయం ₹1.2 లక్షలు"},
    "kn": {"title":"ನಿಮ್ಮ ಅರ್ಹ ಯೋಜನೆಗಳನ್ನು ಹುಡುಕಿ","subtitle":"ನಿಮ್ಮ ಬಗ್ಗೆ ಹೇಳಿ ಮತ್ತು ಸರ್ಕಾರಿ ಯೋಜನೆಗಳನ್ನು ಕಂಡುಹಿಡಿಯಿರಿ.","pill":"🇮🇳 ಭಾರತ ಸರ್ಕಾರ · ಯೋಜನೆ ಹುಡುಕಾಟ","new_search":"🔄 ಹೊಸ ಹುಡುಕಾಟ","view_details":"📋  ಪೂರ್ಣ ವಿವರಗಳು ನೋಡಿ","best_match":"ಉತ್ತಮ ಹೊಂದಾಣಿಕೆಯ ಯೋಜನೆಗಳು","other_schemes":"ಇತರ ಸಂಬಂಧಿತ ಯೋಜನೆಗಳು","eligibility":"✅ ಅರ್ಹತಾ ಮಾನದಂಡಗಳು","benefits":"🎁 ಪ್ರಯೋಜನಗಳು","how_to_apply":"📝 ಅರ್ಜಿ ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು","visit":"🔗 ಅಧಿಕೃತ ಪುಟ ಭೇಟಿ ಮಾಡಿ","input_hint":"ಉದಾ: ನಾನು SC ರೈತ, ವಾರ್ಷಿಕ ಆದಾಯ ₹1.2 ಲಕ್ಷ"},
    "ml": {"title":"നിങ്ങളുടെ യോഗ്യമായ പദ്ധതികൾ കണ്ടെത്തൂ","subtitle":"നിങ്ങളെ കുറിച്ച് വിവരിക്കൂ, അനുയോജ്യമായ സർക്കാർ പദ്ധതികൾ കണ്ടെത്തൂ.","pill":"🇮🇳 ഭാരത സർക്കാർ · പദ്ധതി തിരയൽ","new_search":"🔄 പുതിയ തിരയൽ","view_details":"📋  പൂർണ്ണ വിവരങ്ങൾ കാണുക","best_match":"ഏറ്റവും അനുയോജ്യമായ പദ്ധതികൾ","other_schemes":"മറ്റ് പ്രസക്തമായ പദ്ധതികൾ","eligibility":"✅ യോഗ്യതാ മാനദണ്ഡങ്ങൾ","benefits":"🎁 ആനുകൂല്യങ്ങൾ","how_to_apply":"📝 അപേക്ഷിക്കുന്നത് എങ്ങനെ","visit":"🔗 ഔദ്യോഗിക പേജ് സന്ദർശിക്കൂ","input_hint":"ഉദാ: ഞാൻ SC കർഷകൻ, വാർഷിക വരുമാനം ₹1.2 ലക്ഷം"},
    "mr": {"title":"तुमच्या पात्र योजना शोधा","subtitle":"स्वतःबद्दल सांगा आणि योग्य सरकारी योजना शोधा.","pill":"🇮🇳 भारत सरकार · योजना शोध","new_search":"🔄 नवीन शोध","view_details":"📋  संपूर्ण माहिती पाहा","best_match":"सर्वात योग्य योजना","other_schemes":"इतर संबंधित योजना","eligibility":"✅ पात्रता निकष","benefits":"🎁 फायदे","how_to_apply":"📝 अर्ज कसा करावा","visit":"🔗 अधिकृत पृष्ठ भेट द्या","input_hint":"उदा: मी SC शेतकरी आहे, वार्षिक उत्पन्न ₹1.2 लाख"},
    "bn": {"title":"আপনার যোগ্য প্রকল্পগুলি খুঁজুন","subtitle":"নিজের সম্পর্কে বলুন এবং উপযুক্ত সরকারি প্রকল্প খুঁজুন।","pill":"🇮🇳 ভারত সরকার · প্রকল্প অনুসন্ধান","new_search":"🔄 নতুন অনুসন্ধান","view_details":"📋  সম্পূর্ণ বিবরণ দেখুন","best_match":"সবচেয়ে উপযুক্ত প্রকল্প","other_schemes":"অন্যান্য প্রাসঙ্গিক প্রকল্প","eligibility":"✅ যোগ্যতার মানদণ্ড","benefits":"🎁 সুবিধাসমূহ","how_to_apply":"📝 কীভাবে আবেদন করবেন","visit":"🔗 অফিসিয়াল পেজ দেখুন","input_hint":"যেমন: আমি SC কৃষক, বার্ষিক আয় ₹১.২ লাখ"},
    "gu": {"title":"તમારી પાત્ર યોજnaઓ શોધો","subtitle":"તમારા વિશે જણાવો અને યોગ્ય સરકારી yojnaઓ શોધો.","pill":"🇮🇳 ભારત સરકાર · yojna શોध","new_search":"🔄 નવી શોध","view_details":"📋  સંpूर्ण विगतो जुओ","best_match":"सौथी उचित yojnaઓ","other_schemes":"अन्य संबंधित yojnaઓ","eligibility":"✅ पात्रता मापदंड","benefits":"🎁 ફаयदो","how_to_apply":"📝 अरज कसे करवी","visit":"🔗 अधिकृत पेज जुओ","input_hint":"ઉ.દા.: હું SC ખेडूत छुं, वार्षिक आवक ₹1.2 लाख"},
    "pa": {"title":"ਆਪਣੀਆਂ ਯੋਗ ਯੋਜਨਾਵਾਂ ਲੱਭੋ","subtitle":"ਆਪਣੇ ਬਾਰੇ ਦੱਸੋ ਅਤੇ ਸਰਕਾਰੀ ਯੋਜਨਾਵਾਂ ਲੱਭੋ।","pill":"🇮🇳 ਭਾਰਤ ਸਰਕਾਰ · ਯੋਜਨਾ ਖੋਜ","new_search":"🔄 ਨਵੀਂ ਖੋਜ","view_details":"📋  ਪੂਰੀ ਜਾਣਕਾਰੀ ਦੇਖੋ","best_match":"ਸਭ ਤੋਂ ਉਚਿਤ ਯੋਜਨਾਵਾਂ","other_schemes":"ਹੋਰ ਸੰਬੰਧਿਤ ਯੋਜਨਾਵਾਂ","eligibility":"✅ ਯੋਗਤਾ ਮਾਪਦੰਡ","benefits":"🎁 ਲਾਭ","how_to_apply":"📝 ਅਰਜ਼ੀ ਕਿਵੇਂ ਦੇਣੀ ਹੈ","visit":"🔗 ਅਧਿਕਾਰਤ ਪੰਨਾ ਦੇਖੋ","input_hint":"ਜਿਵੇਂ: ਮੈਂ SC ਕਿਸਾਨ ਹਾਂ, ਸਾਲਾਨਾ ਆਮਦਨ ₹1.2 ਲੱਖ"},
    "or": {"title":"ଆପଣଙ୍କ ଯୋଗ୍ୟ ଯୋଜନା ଖୋଜନ୍ତୁ","subtitle":"ନିଜ ବିଷୟରେ ଜଣାନ୍ତୁ ଏବଂ ଯୋଗ୍ୟ ସରକାରୀ ଯୋଜନା ଖୋଜନ୍ତୁ।","pill":"🇮🇳 ଭାରତ ସରକାର · ଯୋଜନା ଖୋଜ","new_search":"🔄 ନୂତନ ଖୋଜ","view_details":"📋  ସମ୍ପୂର୍ଣ୍ଣ ବିବରଣ ଦେଖନ୍ତୁ","best_match":"ସର୍ବୋତ୍ତମ ଯୋଜନା","other_schemes":"ଅନ୍ୟ ସଂଶ୍ଳିଷ୍ଟ ଯୋଜନା","eligibility":"✅ ଯୋଗ୍ୟତା ମାନଦଣ୍ଡ","benefits":"🎁 ସୁବିଧା","how_to_apply":"📝 ଆବେଦନ ପ୍ରକ୍ରିୟା","visit":"🔗 ଅଧିକୃତ ପୃଷ୍ଠା ଦେଖନ୍ତୁ","input_hint":"ଯଥା: ମୁଁ SC ଚାଷୀ, ବାର୍ଷିକ ଆୟ ₹1.2 ଲକ୍ଷ"},
    "as": {"title":"আপোনাৰ যোগ্য আঁচনিসমূহ বিচাৰক","subtitle":"নিজৰ বিষয়ে কওক আৰু উপযুক্ত চৰকাৰী আঁচনি বিচাৰক।","pill":"🇮🇳 ভাৰত চৰকাৰ · আঁচনি সন্ধান","new_search":"🔄 নতুন সন্ধান","view_details":"📋  সম্পূৰ্ণ বিৱৰণ চাওক","best_match":"সৰ্বোত্তম উপযুক্ত আঁচনি","other_schemes":"অন্যান্য প্ৰাসংগিক আঁচনি","eligibility":"✅ যোগ্যতাৰ মানদণ্ড","benefits":"🎁 সুবিধাসমূহ","how_to_apply":"📝 আবেদন কেনেকৈ কৰিব","visit":"🔗 চৰকাৰী পৃষ্ঠা চাওক","input_hint":"যেনে: মই SC কৃষক, বাৰ্ষিক আয় ₹1.2 লাখ"},
    "ur": {"title":"اپنی اہل اسکیمیں تلاش کریں","subtitle":"اپنے بارے میں بتائیں اور سرکاری اسکیمیں تلاش کریں۔","pill":"🇮🇳 حکومت ہند · اسکیم تلاش","new_search":"🔄 نئی تلاش","view_details":"📋  مکمل تفصیلات دیکھیں","best_match":"بہترین مناسب اسکیمیں","other_schemes":"دیگر متعلقہ اسکیمیں","eligibility":"✅ اہلیت کے معیار","benefits":"🎁 فوائد","how_to_apply":"📝 درخواست کیسے دیں","visit":"🔗 سرکاری صفحہ دیکھیں","input_hint":"مثلاً: میں SC کسان ہوں، سالانہ آمدنی ₹1.2 لاکھ"},
}

def T(key: str, lang_code: str) -> str:
    """Return translated UI string, falling back to English."""
    return UI_STRINGS.get(lang_code, UI_STRINGS["en"]).get(key, UI_STRINGS["en"].get(key, key))

st.set_page_config(
    page_title="Scheme Finder",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────
#  CSS
# ─────────────────────────────────────────────

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap');

/* ── Base ── */
html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
    color: #1a1a2e;
}

.stApp {
    background: #f0f2f8;
    background-image:
        radial-gradient(ellipse at 20% 20%, rgba(99,102,241,.08) 0%, transparent 60%),
        radial-gradient(ellipse at 80% 80%, rgba(16,185,129,.06) 0%, transparent 60%);
}

/* ── Header banner ── */
.header-banner {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    border-radius: 20px;
    padding: 36px 44px 32px;
    margin-bottom: 28px;
    position: relative;
    overflow: hidden;
}
.header-banner::before {
    content: '';
    position: absolute;
    top: -40px; right: -40px;
    width: 220px; height: 220px;
    border-radius: 50%;
    background: rgba(99,102,241,.15);
}
.header-banner::after {
    content: '';
    position: absolute;
    bottom: -60px; left: 30%;
    width: 160px; height: 160px;
    border-radius: 50%;
    background: rgba(16,185,129,.10);
}
.header-title {
    font-family: 'Sora', sans-serif;
    font-size: 2.1rem;
    font-weight: 700;
    color: #ffffff;
    margin: 0 0 6px;
    letter-spacing: -0.5px;
}
.header-sub {
    font-size: 1rem;
    color: rgba(255,255,255,.65);
    margin: 0;
    font-weight: 300;
}
.flag-pill {
    display: inline-block;
    background: rgba(255,255,255,.12);
    border: 1px solid rgba(255,255,255,.18);
    border-radius: 999px;
    padding: 4px 14px;
    font-size: .78rem;
    color: rgba(255,255,255,.8);
    margin-bottom: 14px;
    letter-spacing: .5px;
}

/* ── Chat bubbles ── */
.bubble-user {
    display: flex;
    justify-content: flex-end;
    margin: 12px 0;
}
.bubble-user-inner {
    background: linear-gradient(135deg, #6366f1, #8b5cf6);
    color: #fff;
    padding: 12px 18px;
    border-radius: 18px 18px 4px 18px;
    max-width: 70%;
    font-size: .95rem;
    line-height: 1.5;
    box-shadow: 0 4px 14px rgba(99,102,241,.3);
}
.bubble-bot {
    display: flex;
    justify-content: flex-start;
    margin: 12px 0;
}
.bubble-bot-inner {
    background: #fff;
    color: #1a1a2e;
    padding: 12px 18px;
    border-radius: 18px 18px 18px 4px;
    max-width: 70%;
    font-size: .95rem;
    line-height: 1.5;
    box-shadow: 0 2px 12px rgba(0,0,0,.08);
    border: 1px solid rgba(0,0,0,.06);
}

/* ── Primary badge ── */
.badge-primary {
    display: inline-block;
    background: linear-gradient(90deg,#6366f1,#8b5cf6);
    color: #fff;
    font-size: .7rem;
    font-weight: 600;
    letter-spacing: .8px;
    text-transform: uppercase;
    padding: 3px 10px;
    border-radius: 999px;
    margin-bottom: 16px;
}
.badge-secondary {
    display: inline-block;
    background: linear-gradient(90deg,#0ea5e9,#10b981);
    color: #fff;
    font-size: .7rem;
    font-weight: 600;
    letter-spacing: .8px;
    text-transform: uppercase;
    padding: 3px 10px;
    border-radius: 999px;
    margin-bottom: 16px;
}

/* ── Scheme card ── */
.scheme-card {
    background: #ffffff;
    border-radius: 16px;
    padding: 24px 28px;
    margin-bottom: 16px;
    border: 1px solid rgba(99,102,241,.12);
    box-shadow: 0 2px 16px rgba(0,0,0,.06), 0 1px 3px rgba(0,0,0,.04);
    transition: box-shadow .2s ease, transform .2s ease;
    position: relative;
    overflow: hidden;
}
.scheme-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0;
    width: 4px; height: 100%;
    background: linear-gradient(180deg,#6366f1,#10b981);
    border-radius: 4px 0 0 4px;
}
.scheme-card:hover {
    box-shadow: 0 8px 30px rgba(99,102,241,.15), 0 2px 8px rgba(0,0,0,.06);
    transform: translateY(-2px);
}
.scheme-title {
    font-family: 'Sora', sans-serif;
    font-size: 1.08rem;
    font-weight: 600;
    color: #1a1a2e;
    margin: 0 0 8px;
    line-height: 1.4;
}
.scheme-about {
    font-size: .88rem;
    color: #4b5563;
    line-height: 1.6;
    margin: 0;
}

/* ── Detail sections ── */
.detail-section {
    margin-top: 14px;
    padding-top: 14px;
    border-top: 1px solid #f1f5f9;
}
.detail-label {
    font-family: 'Sora', sans-serif;
    font-size: .72rem;
    font-weight: 600;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: #6366f1;
    margin-bottom: 8px;
}
.detail-content {
    font-size: .87rem;
    color: #374151;
    line-height: 1.7;
}
.step-line {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 7px;
    font-size: .87rem;
    color: #374151;
    line-height: 1.5;
}
.step-num {
    min-width: 24px; height: 24px;
    background: linear-gradient(135deg,#6366f1,#8b5cf6);
    color: #fff;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: .7rem; font-weight: 700;
    flex-shrink: 0;
    margin-top: 1px;
}
.bullet-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 5px;
    font-size: .87rem;
    color: #374151;
    line-height: 1.5;
}
.bullet-dot {
    width: 6px; height: 6px;
    background: #10b981;
    border-radius: 50%;
    flex-shrink: 0;
    margin-top: 7px;
}
.dash-item {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 5px;
    font-size: .87rem;
    color: #374151;
    line-height: 1.5;
}
.dash-sym {
    color: #6366f1;
    font-weight: 700;
    flex-shrink: 0;
    margin-top: 1px;
    font-size: 1rem;
    line-height: 1.3;
}
.link-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    margin-top: 4px;
    background: linear-gradient(135deg,#f0f9ff,#e0f2fe);
    border: 1px solid #bae6fd;
    color: #0369a1;
    padding: 7px 16px;
    border-radius: 8px;
    font-size: .84rem;
    font-weight: 500;
    text-decoration: none;
    transition: background .2s;
}
.link-btn:hover { background: #e0f2fe; }

/* ── Input area ── */
.stChatInput > div {
    border-radius: 14px !important;
    border: 1.5px solid rgba(99,102,241,.3) !important;
    box-shadow: 0 2px 12px rgba(99,102,241,.08) !important;
}
.stChatInput textarea {
    font-family: 'DM Sans', sans-serif !important;
}

/* ── Reset button ── */
div[data-testid="stButton"] > button {
    background: transparent;
    border: 1.5px solid rgba(99,102,241,.4);
    color: #6366f1;
    border-radius: 10px;
    font-family: 'DM Sans', sans-serif;
    font-size: .85rem;
    font-weight: 500;
    padding: 6px 18px;
    transition: all .2s;
}
div[data-testid="stButton"] > button:hover {
    background: #6366f1;
    color: #fff;
    border-color: #6366f1;
}

/* ── Streamlit chrome overrides ── */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding-top: 1.5rem; padding-bottom: 4rem; max-width: 860px; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def clean_html(text: str) -> str:
    """Remove HTML tags, markdown syntax, and normalise whitespace."""
    if not text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    # Strip markdown bold/italic markers
    text = re.sub(r"\*{1,3}", "", text)
    text = re.sub(r"_{1,3}", "", text)
    # Clean up leftover dash-space at line start
    text = re.sub(r"(?m)^-\s+", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_steps(text: str) -> list[str]:
    """
    Split 'How to Apply' text into individual step strings.
    Handles 'Step 1:', '1.', '1)', newline-separated, and sentence-delimited formats.
    """
    text = clean_html(text)

    # Try 'Step N:' pattern
    parts = re.split(r"(?=\bStep\s+\d+\b)", text, flags=re.IGNORECASE)
    if len(parts) > 1:
        return [p.strip() for p in parts if p.strip()]

    # Try numbered list '1. ' or '1) '
    parts = re.split(r"(?=\b\d+[.)]\s)", text)
    if len(parts) > 1:
        return [p.strip() for p in parts if p.strip()]

    # Fall back to newline separation
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) > 1:
        return lines

    # Last resort: split on '. ' boundaries (sentence-level)
    sentences = re.split(r"\.\s+", text)
    return [s.strip() + "." for s in sentences if s.strip()]


def split_bullets(text: str) -> list[str]:
    """Split eligibility/benefits text into bullet points."""
    text = clean_html(text)
    # Try explicit bullet characters
    parts = re.split(r"\n|(?<=\.)\s+(?=[A-Z])|•|-\s+", text)
    bullets = [p.strip().rstrip(".").strip() for p in parts if len(p.strip()) > 10]
    return bullets if bullets else [text]


def render_scheme_card(scheme: dict, index: int, badge: str) -> None:
    """Render one scheme as a styled card with expandable details."""

    name     = clean_html(scheme.get("scheme_name", "Scheme"))
    about    = clean_html(scheme.get("about_scheme", ""))
    elig     = clean_html(scheme.get("eligibility_criteria", ""))
    benefits = clean_html(scheme.get("benefits_of_scheme", ""))
    apply    = clean_html(scheme.get("steps_to_avail", ""))
    url      = scheme.get("source_url", "")

    card_id = f"card_{badge}_{index}"

    # ── Card wrapper ──
    st.markdown(f"""
    <div class="scheme-card" id="{card_id}">
        <p class="scheme-title">🏛 {name}</p>
        <p class="scheme-about">{about}</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Expander for full details ──
    with st.expander("📋  View Full Details", expanded=False):

        # Eligibility
        if elig:
            st.markdown('<div class="detail-label">✅ Eligibility Criteria</div>', unsafe_allow_html=True)
            bullets = split_bullets(elig)
            bullet_html = "".join(
                f'<div class="bullet-item"><span class="bullet-dot"></span><span>{b}</span></div>'
                for b in bullets
            )
            st.markdown(f'<div class="detail-content">{bullet_html}</div>', unsafe_allow_html=True)

        # Benefits
        if benefits:
            st.markdown('<div class="detail-section"><div class="detail-label">🎁 Benefits</div>', unsafe_allow_html=True)
            benefit_bullets = split_bullets(benefits)
            benefit_html = "".join(
                f'<div class="dash-item"><span class="dash-sym">—</span><span>{b}</span></div>'
                for b in benefit_bullets
            )
            st.markdown(f'<div class="detail-content">{benefit_html}</div></div>', unsafe_allow_html=True)

        # How to Apply
        if apply:
            st.markdown('<div class="detail-section"><div class="detail-label">📝 How to Apply</div>', unsafe_allow_html=True)
            steps = split_steps(apply)
            steps_html = ""
            for i, step in enumerate(steps, 1):
                steps_html += f"""
                <div class="step-line">
                    <span class="step-num">{i}</span>
                    <span>{step}</span>
                </div>"""
            st.markdown(f'<div class="detail-content">{steps_html}</div></div>', unsafe_allow_html=True)

        # Official link
        if url:
            st.markdown(
                f'<div class="detail-section">'
                f'<a class="link-btn" href="{url}" target="_blank">🔗 Visit Official Page</a>'
                f'</div>',
                unsafe_allow_html=True
            )


def render_schemes_section(schemes: list[dict], badge_type: str, heading: str, emoji: str) -> None:
    if not schemes:
        return
    st.markdown(f'<div class="badge-{badge_type}">{emoji} {heading}</div>', unsafe_allow_html=True)
    for i, scheme in enumerate(schemes):
        render_scheme_card(scheme, i, badge_type)


# ─────────────────────────────────────────────
#  SESSION STATE
# ─────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []
if "selected_lang" not in st.session_state:
    st.session_state.selected_lang = "English"

# Compute current UI language once — used everywhere in the script
_ui_lang = LANGUAGES.get(st.session_state.get("selected_lang", "English"), "en")


# ─────────────────────────────────────────────
#  HEADER
# ─────────────────────────────────────────────

st.markdown(f"""
<div class="header-banner">
    <span class="flag-pill">{T("pill", _ui_lang)}</span>
    <h1 class="header-title">{T("title", _ui_lang)}</h1>
    <p class="header-sub">{T("subtitle", _ui_lang)}</p>
</div>
""", unsafe_allow_html=True)

col_spacer, col_lang, col_btn = st.columns([4, 2, 1])

with col_lang:
    lang_choice = st.selectbox(
        "language",
        options=list(LANGUAGES.keys()),
        index=list(LANGUAGES.keys()).index(st.session_state.selected_lang),
        label_visibility="collapsed",
        key="lang_selector",
    )
    if lang_choice != st.session_state.selected_lang:
        st.session_state.selected_lang = lang_choice
        try:
            requests.post(
                LANG_URL,
                json={"session_id": SESSION_ID, "lang": LANGUAGES[lang_choice]},
                timeout=3,
            )
        except Exception:
            pass

with col_btn:
    if st.button(T("new_search", _ui_lang)):
        st.session_state.messages = []
        st.session_state.selected_lang = "English"
        try:
            requests.post(RESET_URL, json={"session_id": SESSION_ID}, timeout=3)
        except Exception:
            pass
        st.rerun()


# ─────────────────────────────────────────────
#  CHAT HISTORY
# ─────────────────────────────────────────────

for msg in st.session_state.messages:

    if msg["role"] == "user":
        st.markdown(
            f'<div class="bubble-user"><div class="bubble-user-inner">{msg["text"]}</div></div>',
            unsafe_allow_html=True
        )

    elif msg["role"] == "assistant_text":
        st.markdown(
            f'<div class="bubble-bot"><div class="bubble-bot-inner">{msg["text"]}</div></div>',
            unsafe_allow_html=True
        )

    elif msg["role"] == "assistant_schemes":
        render_schemes_section(msg["primary"],   "primary",   "Best Matching Schemes",  "🎯")
        render_schemes_section(msg["secondary"], "secondary", "Other Relevant Schemes", "📌")


# ─────────────────────────────────────────────
#  INPUT
# ─────────────────────────────────────────────

user_input = st.chat_input(T("input_hint", _ui_lang))

if user_input:

    # Add user bubble
    st.session_state.messages.append({"role": "user", "text": user_input})

    # Call API
    try:
        resp = requests.post(
            API_URL,
            json={"message": user_input, "session_id": SESSION_ID},
            timeout=30
        ).json()
    except Exception as e:
        st.session_state.messages.append({
            "role": "assistant_text",
            "text": f"⚠️ Could not reach the API: {e}"
        })
        st.rerun()

    # Handle response types
    if resp.get("type") in ("clarification", "no_result"):
        st.session_state.messages.append({
            "role": "assistant_text",
            "text": resp.get("message", "")
        })

    elif resp.get("type") == "result":
        st.session_state.messages.append({
            "role": "assistant_schemes",
            "primary":   resp.get("primary", []),
            "secondary": resp.get("secondary", [])
        })

    else:
        st.session_state.messages.append({
            "role": "assistant_text",
            "text": "⚠️ Unexpected response from server."
        })

    st.rerun()