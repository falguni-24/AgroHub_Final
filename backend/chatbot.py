import os
import logging
from datetime import datetime
from typing import Optional
import csv
import aiohttp
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import ChatMessage, GovernmentScheme, MarketData, User
from ml.auth import get_optional_user
from ml.disease_detector import DISEASE_CATALOG, DISEASE_TRANSLATIONS, CROP_DISEASE_NAMES
from schema import ChatRequest, ChatResponse

router = APIRouter()
logger = logging.getLogger(__name__)

_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
_CSV_PATH = os.path.join(_BACKEND_DIR, "training", "crop_data.csv")

DISTRICT_COORDS = {
    "pune": (18.5204, 73.8567),
    "nashik": (19.9975, 73.7898),
    "nagpur": (21.1458, 79.0882),
    "kolhapur": (16.7050, 73.7421),
    "sangli": (16.8500, 73.9167),
    "satara": (17.6773, 73.9868),
    "solapur": (17.6726, 75.9064),
    "aurangabad": (19.8762, 75.3433),
    "chhatrapati sambhajinagar": (19.8762, 75.3433),
    "ahmednagar": (19.1136, 74.7480),
    "ahilyanagar": (19.1136, 74.7480),
    "jalgaon": (21.0077, 75.5626),
    "amravati": (20.9374, 77.7796),
    "akola": (20.7076, 77.0028),
    "latur": (18.4088, 76.5604),
    "nanded": (19.1383, 77.3210),
}

CROP_GUIDES = {
    "soybean": {
        "english": "Soybean",
        "season": "Kharif (June–October)",
        "soil": "Well-drained medium to deep black cotton soil, pH 6.0–7.5",
        "fertilizer": "Basal 20:60:40 kg NPK/ha + Rhizobium seed treatment",
        "irrigation": "Critical at flowering and pod-filling stages",
        "avg_price": "Rs 4,400–4,900 / quintal",
    },
    "cotton": {
        "english": "Cotton",
        "season": "Kharif (May–November)",
        "soil": "Deep black Vertisols with good drainage, pH 6.5–8.0",
        "fertilizer": "100:50:50 kg NPK/ha in split doses; watch for bollworm and whitefly",
        "irrigation": "Drip irrigation improves yield by 25–35%",
        "avg_price": "Rs 6,800–7,500 / quintal",
    },
    "onion": {
        "english": "Onion",
        "season": "Kharif, Late Kharif & Rabi (best storage in Rabi)",
        "soil": "Sandy loam to silty loam, pH 6.0–7.0",
        "fertilizer": "100:50:50 kg NPK/ha + Sulfur (30 kg/ha) for bulb quality",
        "irrigation": "Light frequent irrigation; stop 10–15 days before harvest",
        "avg_price": "Rs 1,600–2,600 / quintal",
    },
    "tomato": {
        "english": "Tomato",
        "season": "Kharif, Rabi & Summer",
        "soil": "Fertile well-drained loam, pH 6.0–7.0",
        "fertilizer": "120:60:60 kg NPK/ha + Calcium nitrate to prevent blossom-end rot",
        "irrigation": "Drip with plastic mulching reduces Early/Late Blight",
        "avg_price": "Rs 1,200–2,400 / quintal",
    },
    "sugarcane": {
        "english": "Sugarcane",
        "season": "Adsali (July–Aug), Pre-seasonal (Oct–Nov), Suru (Jan–Feb)",
        "soil": "Deep rich loamy to heavy black soil, pH 6.5–7.5",
        "fertilizer": "250:115:115 kg NPK/ha in 4 splits",
        "irrigation": "Sub-surface or drip fertigation saves up to 45% water",
        "avg_price": "Rs 3,150–3,600 / tonne (FRP)",
    },
    "wheat": {
        "english": "Wheat",
        "season": "Rabi (November–March)",
        "soil": "Clay loam to black soil, pH 6.5–7.5",
        "fertilizer": "120:60:40 kg NPK/ha",
        "irrigation": "CRI (21 days), tillering, flowering, and grain-filling stages",
        "avg_price": "Rs 2,275–2,650 / quintal",
    },
    "rice": {
        "english": "Rice",
        "season": "Kharif (June–October)",
        "soil": "Clayey to silty loam with good water retention, pH 5.5–7.0",
        "fertilizer": "100:50:50 kg NPK/ha; apply nitrogen in 3 splits",
        "irrigation": "Maintain 2–5 cm standing water during active tillering; drain before harvest",
        "avg_price": "Rs 2,300–3,000 / quintal",
    },
    "grapes": {
        "english": "Grapes",
        "season": "October pruning for harvest in Feb–April",
        "soil": "Well-drained sandy loam to medium black soil, pH 6.5–7.5",
        "fertilizer": "Balanced NPK with Boron, Zinc & Magnesium via drip fertigation",
        "irrigation": "Controlled deficit drip irrigation; watch downy mildew after unseasonal rain",
        "avg_price": "Rs 4,500–8,000 / quintal",
    },
    "pomegranate": {
        "english": "Pomegranate",
        "season": "Ambia, Mrig, and Hasta bahar",
        "soil": "Light to medium well-drained soil, pH 6.5–7.5",
        "fertilizer": "FYM + NPK + micronutrients; disinfect pruning tools to prevent Bacterial Blight",
        "irrigation": "Drip irrigation avoiding canopy wetting",
        "avg_price": "Rs 6,000–11,000 / quintal",
    },
    "tur": {
        "english": "Pigeon Pea (Tur)",
        "season": "Kharif (June–December)",
        "soil": "Well-drained loam/black soil; avoid waterlogging",
        "fertilizer": "25:50:25 kg NPK/ha + Rhizobium & PSB seed treatment",
        "irrigation": "Protective irrigation at flowering and pod formation",
        "avg_price": "Rs 7,500–8,600 / quintal",
    },
    "chana": {
        "english": "Chickpea (Chana)",
        "season": "Rabi (October–February)",
        "soil": "Medium to heavy black soil with residual moisture",
        "fertilizer": "25:50:25 kg NPK/ha; watch for pod borer (Helicoverpa)",
        "irrigation": "1–2 light irrigations (pre-flowering and pod filling)",
        "avg_price": "Rs 5,400–6,200 / quintal",
    },
    "potato": {
        "english": "Potato",
        "season": "Rabi (October–January)",
        "soil": "Loose sandy loam rich in organic matter, pH 5.5–6.8",
        "fertilizer": "150:80:100 kg NPK/ha + earthing up at 30 days",
        "irrigation": "Light, regular irrigation; avoid waterlogging to prevent Late Blight",
        "avg_price": "Rs 1,400–2,200 / quintal",
    },
    "brinjal": {
        "english": "Brinjal (Eggplant)",
        "season": "Year-round (Kharif & Rabi)",
        "soil": "Fertile loam, pH 6.0–7.0",
        "fertilizer": "100:50:50 kg NPK/ha; use pheromone traps for shoot & fruit borer",
        "irrigation": "Regular drip or furrow every 5–7 days",
        "avg_price": "Rs 1,500–2,800 / quintal",
    },
    "okra": {
        "english": "Okra (Lady Finger)",
        "season": "Kharif & Summer",
        "soil": "Well-drained sandy loam to clay loam, pH 6.0–7.0",
        "fertilizer": "100:50:50 kg NPK/ha; spray neem oil for whitefly (Yellow Vein Mosaic)",
        "irrigation": "Every 4–6 days in summer",
        "avg_price": "Rs 2,000–3,500 / quintal",
    },
}

CROP_ALIASES = {
    "pigeon pea": "tur",
    "red gram": "tur",
    "chickpea": "chana",
    "gram": "chana",
    "eggplant": "brinjal",
    "lady finger": "okra",
    "bhindi": "okra",
    "kanda": "onion",
    "कांदा": "onion",
    "प्याज": "onion",
    "टोमॅटो": "tomato",
    "टमाटर": "tomato",
    "सोयाबीन": "soybean",
    "कापूस": "cotton",
    "कपास": "cotton",
    "गहू": "wheat",
    "गेहूं": "wheat",
    "ऊस": "sugarcane",
    "गन्ना": "sugarcane",
    "बटाटा": "potato",
    "आलू": "potato",
}

_DF_CACHE = None


def _load_crop_dataset():
    global _DF_CACHE
    if _DF_CACHE is None and os.path.exists(_CSV_PATH):
        try:
            with open(_CSV_PATH, encoding="utf-8-sig", newline="") as f:
                _DF_CACHE = list(csv.DictReader(f))
        except Exception as e:
            logger.warning(f"Failed to load crop_data.csv for AgriBot: {e}")
    return _DF_CACHE


def _find_mentioned_crop(text: str, explicit_crop: Optional[str] = None) -> Optional[str]:
    combined = f"{explicit_crop or ''} {text}".lower()
    for alias, key in CROP_ALIASES.items():
        if alias in combined:
            return key
    for key in CROP_GUIDES:
        if key in combined:
            return key
    return None


def _find_mentioned_district(text: str, explicit_district: Optional[str] = None) -> Optional[str]:
    combined = f"{explicit_district or ''} {text}".lower()
    for dist in DISTRICT_COORDS:
        if dist in combined:
            return dist.title()
    return None


async def _fetch_live_weather(district: str) -> Optional[dict]:
    coords = DISTRICT_COORDS.get(district.lower())
    if not coords:
        return None
    lat, lon = coords
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m&timezone=Asia%2FKolkata"
    )
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("current", {})
    except Exception:
        return None
    return None


def _localized_suggestions(lang: str) -> list[str]:
    if lang == "mr":
        return [
            "पुणे जिल्ह्यासाठी सर्वोत्तम पीक कोणते?",
            "टोमॅटो करपा रोगावर उपाय सांगा",
            "पीएम-किसान आणि नमो शेतकरी योजना",
        ]
    if lang == "hi":
        return [
            "पुणे जिले के लिए सबसे अच्छी फसल कौन सी है?",
            "टमाटर के झुलसा रोग का इलाज बताएं",
            "पीएम-किसान और फसल बीमा योजना",
        ]
    return [
        "Which crop is best for Pune?",
        "How to treat Tomato Late Blight?",
        "Tell me about PM-KISAN and Namo Shetkari",
    ]


@router.get("/suggestions")
async def get_chat_suggestions(language: str = "en"):
    return {"suggestions": _localized_suggestions((language or "en").lower())}


@router.post("", response_model=ChatResponse)
@router.post("/", response_model=ChatResponse)
async def chat_with_agribot(
    payload: ChatRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    text = payload.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Please enter a question for AgriBot.")

    lang = (payload.language or "en").lower()
    if lang not in {"en", "mr", "hi"}:
        lang = "en"

    lower = text.lower()
    crop_key = _find_mentioned_crop(lower, payload.crop)
    district = _find_mentioned_district(lower, payload.district)
    topic = "general"
    reply_parts = []
    suggestions = _localized_suggestions(lang)

    if lower in {"hi", "hello", "hey", "namaste", "namaskar", "नमस्कार", "नमस्ते"}:
        topic = "greeting"
        if lang == "mr":
            reply_parts.append(
                "नमस्कार! मी **अॅग्रीबॉट (AgriBot)** आहे. पिकांची निवड, रोग निदान व उपचार, बाजारभाव, हवामान सल्ला, खत व्यवस्थापन किंवा सरकारी योजनांबद्दल कोणताही प्रश्न विचारा."
            )
        elif lang == "hi":
            reply_parts.append(
                "नमस्ते! मैं **एग्रीबॉट (AgriBot)** हूँ। फसल चयन, रोग पहचान व उपचार, मंडी भाव, मौसम सलाह, खाद प्रबंधन या सरकारी योजनाओं के बारे में पूछें।"
            )
        else:
            reply_parts.append(
                "Hello! I am **AgriBot**, your smart farming assistant. Ask me about crop selection, plant diseases and treatments, market prices, weather advisories, soil/fertilizers, or government schemes."
            )

    elif any(w in lower for w in ["disease", "blight", "rust", "mildew", "spot", "mosaic", "virus", "curl", "rot", "pest", "yellow", "fungus", "रोग", "करपा", "तांबेरा", "भुरी", "कीड", "बीमारी", "झुलसा"]):
        topic = "disease"
        matched_type = "leaf_spot"
        if "blight" in lower or "rot" in lower or "करपा" in lower or "झुलसा" in lower:
            matched_type = "blight"
        elif "rust" in lower or "तांबेरा" in lower or "रतुआ" in lower:
            matched_type = "rust"
        elif "mildew" in lower or "भुरी" in lower or "भभूतिया" in lower:
            matched_type = "powdery_mildew"
        elif "mosaic" in lower or "virus" in lower or "curl" in lower or "yellow" in lower or "पिवळ" in lower or "पीला" in lower:
            matched_type = "mosaic_virus"

        if lang in DISEASE_TRANSLATIONS:
            tr = DISEASE_TRANSLATIONS[lang]
            d_tr = tr[matched_type]
            d_name = tr["names"][matched_type]
            if lang == "mr":
                reply_parts.append(f"**{d_name}**")
                reply_parts.append("• **लक्षणे:** " + "; ".join(d_tr["symptoms"][:2]))
                reply_parts.append("• **कारणे:** " + "; ".join(d_tr["causes"][:2]))
                reply_parts.append(f"• **उपाय:** {d_tr['treatment']}")
            else:
                reply_parts.append(f"**{d_name}**")
                reply_parts.append("• **लक्षण:** " + "; ".join(d_tr["symptoms"][:2]))
                reply_parts.append("• **कारण:** " + "; ".join(d_tr["causes"][:2]))
                reply_parts.append(f"• **उपचार:** {d_tr['treatment']}")
        else:
            cat = DISEASE_CATALOG[matched_type]
            d_name = cat["default_name"]
            if crop_key and crop_key in CROP_DISEASE_NAMES:
                d_name = CROP_DISEASE_NAMES[crop_key].get(matched_type, d_name)
            reply_parts.append(f"**{d_name}**")
            reply_parts.append("• **Symptoms:** " + "; ".join(cat["symptoms"][:2]))
            reply_parts.append("• **Causes:** " + "; ".join(cat["causes"][:2]))
            reply_parts.append(f"• **Treatment:** {cat['treatment']}")

    elif any(w in lower for w in ["scheme", "yojana", "subsidy", "pm-kisan", "pmkisan", "bima", "insurance", "loan", "kcc", "namo", "योजना", "अनुदान", "विमा", "बीमा", "किसान"]):
        topic = "schemes"
        db_schemes = db.query(GovernmentScheme).limit(3).all()
        if lang == "mr":
            reply_parts.append("**शेतकऱ्यांसाठी प्रमुख सरकारी योजना:**")
            reply_parts.append("• **पीएम-किसान (PM-KISAN):** वर्षाला ₹६,००० थेट मदत (३ हप्त्यांत).")
            reply_parts.append("• **नमो शेतकरी महासन्मान निधी:** महाराष्ट्र शेतकऱ्यांसाठी अतिरिक्त ₹६,०००/वर्ष.")
            reply_parts.append("• **पीएम फसल विमा योजना:** नैसर्गिक आपत्ती व कीड-रोगांपासून पीक संरक्षण.")
            reply_parts.append("• **पीएम कृषी सिंचन योजना:** ठिबक व तुषार सिंचनावर ५५–९०% अनुदान.")
        elif lang == "hi":
            reply_parts.append("**किसानों के लिए प्रमुख सरकारी योजनाएं:**")
            reply_parts.append("• **पीएम-किसान (PM-KISAN):** प्रति वर्ष ₹6,000 की सीधी आर्थिक सहायता।")
            reply_parts.append("• **नमो शेतकारी महासम्मान निधि:** महाराष्ट्र किसानों को अतिरिक्त ₹6,000/वर्ष।")
            reply_parts.append("• **पीएम फसल बीमा योजना:** प्राकृतिक आपदा, कीट व रोगों से फसल सुरक्षा।")
            reply_parts.append("• **पीएम कृषि सिंचाई योजना:** ड्रिप और स्प्रिंकलर सिंचाई पर 55–90% सब्सिडी।")
        else:
            reply_parts.append("**Key Agricultural Schemes for Farmers:**")
            reply_parts.append("• **PM-KISAN:** Rs 6,000/year direct income support in 3 installments.")
            reply_parts.append("• **Namo Shetkari Maha Samman Nidhi:** Additional Rs 6,000/year for Maharashtra farmers.")
            reply_parts.append("• **PM Fasal Bima Yojana (PMFBY):** Crop insurance against calamities, pests, and disease.")
            reply_parts.append("• **PM Krishi Sinchai Yojana:** 55–90% subsidy on drip and sprinkler irrigation.")
            if db_schemes:
                reply_parts.append("• **Database records:** " + ", ".join(s.name for s in db_schemes))

    elif any(w in lower for w in ["weather", "rain", "temperature", "forecast", "humidity", "spray", "climate", "हवामान", "पाऊस", "मौसम", "बारिश"]):
        topic = "weather"
        target_district = district or "Pune"
        cur = await _fetch_live_weather(target_district)
        if lang == "mr":
            if cur:
                reply_parts.append(
                    f"**{target_district} मधील थेट हवामान:** तापमान {cur.get('temperature_2m')}°C, आर्द्रता {cur.get('relative_humidity_2m')}%, वारा {cur.get('wind_speed_10m')} km/h, पाऊस {cur.get('precipitation', 0)} mm."
                )
            reply_parts.append("• **फवारणी सल्ला:** वारा १५ km/h पेक्षा कमी असताना आणि ६ तास पावसाची शक्यता नसताना सकाळी किंवा संध्याकाळी फवारणी करा.")
        elif lang == "hi":
            if cur:
                reply_parts.append(
                    f"**{target_district} का लाइव मौसम:** तापमान {cur.get('temperature_2m')}°C, नमी {cur.get('relative_humidity_2m')}%, हवा {cur.get('wind_speed_10m')} km/h, बारिश {cur.get('precipitation', 0)} mm."
                )
            reply_parts.append("• **छिड़काव सलाह:** हवा 15 km/h से कम हो और 6 घंटे बारिश की संभावना न हो तब सुबह या शाम छिड़काव करें।")
        else:
            if cur:
                reply_parts.append(
                    f"**Live weather in {target_district}:** {cur.get('temperature_2m')}°C, humidity {cur.get('relative_humidity_2m')}%, wind {cur.get('wind_speed_10m')} km/h, precipitation {cur.get('precipitation', 0)} mm."
                )
            else:
                reply_parts.append(f"**Weather Advisory for {target_district}:**")
            reply_parts.append("• **Spraying Tip:** Spray early morning or evening when wind is below 15 km/h and no rain is expected for 6 hours.")

    elif any(w in lower for w in ["price", "market", "mandi", "rate", "profit", "income", "sell", "बाजार", "भाव", "नफा", "मंडी", "लाभ"]):
        topic = "market"
        if crop_key and crop_key in CROP_GUIDES:
            guide = CROP_GUIDES[crop_key]
            df = _load_crop_dataset()
            stat_line = ""
            if df is not None:
                csv_name = "Tur" if crop_key == "tur" else "Chana" if crop_key == "chana" else guide["english"]
                sub = [r for r in df if r["crop"].lower() == csv_name.lower()]
                if district:
                    sub_d = [r for r in sub if r["district"].lower() == district.lower()]
                    if sub_d:
                        sub = sub_d
                if sub:
                    avg_p = sum(float(r["market_price"]) for r in sub) / len(sub)
                    avg_prof = sum(float(r["profit"]) for r in sub) / len(sub)
                    stat_line = f"Avg Rs {avg_p:,.0f}/qtl, est. profit Rs {avg_prof:,.0f}"
            if lang == "mr":
                reply_parts.append(f"**{guide['english']} बाजारभाव व नफा:** सामान्य दर {guide['avg_price']}." + (f" ({stat_line})" if stat_line else ""))
            elif lang == "hi":
                reply_parts.append(f"**{guide['english']} मंडी भाव और लाभ:** सामान्य दर {guide['avg_price']}." + (f" ({stat_line})" if stat_line else ""))
            else:
                reply_parts.append(f"**{guide['english']} Market & Profit Insight:** Typical rate {guide['avg_price']}." + (f" ({stat_line})" if stat_line else ""))
        else:
            db_market = db.query(MarketData).order_by(MarketData.last_updated.desc()).limit(4).all()
            if db_market:
                lines = [f"{m.crop} ({m.district}): Rs {m.modal_price:.0f}/qtl" for m in db_market]
                reply_parts.append(" | ".join(lines))
            elif lang == "mr":
                reply_parts.append("महाराष्ट्र मंडई दर अंदाज: गहू ₹२,२००–२,६५०, सोयाबीन ₹४,४००–४,९००, कापूस ₹६,८००–७,५००, कांदा ₹१,६००–२,६०० प्रति क्विंटल.")
            elif lang == "hi":
                reply_parts.append("महाराष्ट्र मंडी भाव अनुमान: गेहूं ₹2,200–2,650, सोयाबीन ₹4,400–4,900, कपास ₹6,800–7,500, प्याज ₹1,600–2,600 प्रति क्विंटल.")
            else:
                reply_parts.append("Maharashtra mandi benchmarks: Wheat Rs 2,200–2,650/qtl, Soybean Rs 4,400–4,900/qtl, Cotton Rs 6,800–7,500/qtl, Onion Rs 1,600–2,600/qtl.")

    elif crop_key and crop_key in CROP_GUIDES:
        topic = "crop_guide"
        guide = CROP_GUIDES[crop_key]
        if lang == "mr":
            reply_parts.append(f"**{guide['english']} लागवड माहिती:**")
            reply_parts.append(f"• हंगाम: {guide['season']}")
            reply_parts.append(f"• जमीन: {guide['soil']}")
            reply_parts.append(f"• खत: {guide['fertilizer']}")
            reply_parts.append(f"• बाजारभाव: {guide['avg_price']}")
        elif lang == "hi":
            reply_parts.append(f"**{guide['english']} खेती मार्गदर्शन:**")
            reply_parts.append(f"• मौसम: {guide['season']}")
            reply_parts.append(f"• मिट्टी: {guide['soil']}")
            reply_parts.append(f"• उर्वरक: {guide['fertilizer']}")
            reply_parts.append(f"• बाजार भाव: {guide['avg_price']}")
        else:
            reply_parts.append(f"**{guide['english']} Cultivation Guide:**")
            reply_parts.append(f"• **Best Season:** {guide['season']}")
            reply_parts.append(f"• **Soil:** {guide['soil']}")
            reply_parts.append(f"• **Fertilizer:** {guide['fertilizer']}")
            reply_parts.append(f"• **Irrigation:** {guide['irrigation']}")
            reply_parts.append(f"• **Market Benchmark:** {guide['avg_price']}")

    elif any(w in lower for w in ["recommend", "best crop", "which crop", "grow", "sow", "kharif", "rabi", "soil", "fertilizer", "npk", "पीक", "फसल", "माती", "मिट्टी", "खत"]):
        topic = "recommendation"
        df = _load_crop_dataset()
        top_str = ""
        if df is not None and district:
            sub = [r for r in df if r["district"].lower() == district.lower()]
            if sub:
                totals = {}
                counts = {}
                for r in sub:
                    c = r["crop"]
                    totals[c] = totals.get(c, 0.0) + float(r["profit"])
                    counts[c] = counts.get(c, 0) + 1
                avgs = sorted(((c, totals[c] / counts[c]) for c in totals), key=lambda x: x[1], reverse=True)[:3]
                top_str = ", ".join(f"{c} (Rs {v:,.0f})" for c, v in avgs)
        if lang == "mr":
            if top_str:
                reply_parts.append(f"**{district} साठी फायदेशीर पिके:** {top_str}.")
            reply_parts.append("• **खरीप:** सोयाबीन, कापूस, तूर, भात. **रब्बी:** गहू, हरभरा, कांदा. अधिक अचूक अंदाजासाठी **AI Crop Recommendation** वापरा.")
        elif lang == "hi":
            if top_str:
                reply_parts.append(f"**{district} के लिए लाभदायक फसलें:** {top_str}.")
            reply_parts.append("• **खरीफ:** सोयाबीन, कपास, अरहर (तूर), धान। **रबी:** गेहूं, चना, प्याज। सटीक अनुमान के लिए **AI Crop Recommendation** का उपयोग करें।")
        else:
            if top_str:
                reply_parts.append(f"**Top Profitable Crops in {district}:** {top_str}.")
            reply_parts.append("• **Kharif:** Soybean, Cotton, Pigeon Pea (Tur), Rice. **Rabi:** Wheat, Chickpea (Chana), Onion.")
            reply_parts.append("• Use the **AI Crop Recommendation** form on the Dashboard for a Random Forest prediction.")
    else:
        if lang == "mr":
            reply_parts.append("मी तुम्हाला **पीक निवड**, **रोग निदान व उपचार**, **बाजारभाव**, **हवामान**, **माती आरोग्य** आणि **सरकारी योजना** याबाबत मदत करू शकतो.")
        elif lang == "hi":
            reply_parts.append("मैं **फसल चयन**, **रोग पहचान व उपचार**, **मंडी भाव**, **मौसम**, **मिट्टी स्वास्थ्य** और **सरकारी योजनाओं** में मदद कर सकता हूँ।")
        else:
            reply_parts.append("I can help with **crop recommendations**, **plant disease diagnosis & treatment**, **soil health**, **weather**, **mandi prices**, and **government schemes**.")

    reply = "\n".join(reply_parts)

    try:
        db.add(
            ChatMessage(
                user_id=current_user.id if current_user else None,
                session_id=payload.session_id,
                user_message=text,
                bot_reply=reply,
                topic=topic,
            )
        )
        db.commit()
    except Exception as db_err:
        db.rollback()
        logger.warning(f"Chat DB log skipped: {db_err}")

    return {
        "reply": reply,
        "topic": topic,
        "suggestions": suggestions,
        "timestamp": datetime.utcnow().isoformat(),
    }
