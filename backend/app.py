import os
import sys
import json
import logging
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
import csv
import joblib
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
from sqlalchemy import text
from sqlalchemy.orm import Session

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from database import Base, engine, get_db
from models import Prediction, PredictionType, User
from ml.auth import get_optional_user
from ml.profit_predictor import ProfitPredictor
from ml.risk_predictor import RiskPredictor
from user import router as auth_router
from disease import router as disease_router
from schemes import router as schemes_router
from chatbot import router as chatbot_router
from market import router as market_router
from weather import router as weather_router
from news import router as news_router
from schema import (
    ProfitPredictionRequest,
    ProfitPredictionResponse,
    CropRecommendationRequest,
    CropRecommendationResponse,
)

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Agro-Hub / Maharashtra Agriculture API", version="2.0.0")

# =========================================================
# Database Initialization & Light Schema Migration
# =========================================================
Base.metadata.create_all(bind=engine)
with engine.begin() as conn:
    cols = {row[1] for row in conn.execute(text("PRAGMA table_info(predictions)")).fetchall()}
    if "image_url" not in cols:
        conn.execute(text("ALTER TABLE predictions ADD COLUMN image_url VARCHAR(500)"))

# =========================================================
# CORS Configuration
# =========================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================================================
# ML Models (Load or Train Compatible Python 3.14 Models)
# =========================================================
IS_READONLY = bool(os.environ.get("VERCEL")) or not os.access(BASE_DIR, os.W_OK)
MODELS_DIR = os.path.join(BASE_DIR, "models")
WRITABLE_MODELS_DIR = "/tmp/agro_models" if IS_READONLY else MODELS_DIR
CSV_PATH = os.path.join(BASE_DIR, "training", "crop_data.csv")

CROP_MODEL_PATH = os.path.join(MODELS_DIR, "crop_model.pkl")
CROP_ENCODER_PATH = os.path.join(MODELS_DIR, "crop_encoder.pkl")
DISTRICT_ENCODER_PATH = os.path.join(MODELS_DIR, "district_encoder.pkl")

PROFIT_MODEL_PATH = os.path.join(BASE_DIR, "profit_model.pkl")
PROFIT_CROP_ENCODER_PATH = os.path.join(MODELS_DIR, "profit_crop_encoder.pkl")
PROFIT_DISTRICT_ENCODER_PATH = os.path.join(MODELS_DIR, "profit_district_encoder.pkl")

crop_model = None
crop_encoder = None
district_encoder = None
profit_model = None
profit_crop_encoder = None
profit_district_encoder = None

fallback_profit_predictor = ProfitPredictor()
risk_predictor = RiskPredictor()

DISTRICT_ALIASES = {
    "ahilyanagar": "Ahmednagar",
    "chhatrapati sambhajinagar": "Aurangabad",
    "ch. sambhajinagar": "Aurangabad",
    "dharashiv": "Solapur",
    "osmanabad": "Solapur",
    "sangli": "Kolhapur",
    "mumbai": "Pune",
    "beed": "Aurangabad",
    "wardha": "Nagpur",
    "yavatmal": "Amravati",
    "buldhana": "Akola",
    "dhule": "Jalgaon",
    "nandurbar": "Jalgaon",
    "parbhani": "Nanded",
    "ratnagiri": "Kolhapur",
    "sindhudurg": "Kolhapur",
}

CROP_ALIASES = {
    "pigeon pea": "Tur",
    "pigeon pea (tur)": "Tur",
    "chickpea": "Chana",
    "chickpea (chana)": "Chana",
    "pearl millet": "Bajra",
    "pearl millet (bajra)": "Bajra",
}

CROP_DISPLAY_NAMES = {
    "Tur": "Pigeon Pea (Tur)",
    "Chana": "Chickpea (Chana)",
    "Bajra": "Pearl Millet (Bajra)",
}


def _train_and_save_models():
    """Train RandomForest crop & profit models from crop_data.csv so pickle versions always match."""
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    d_enc = LabelEncoder()
    c_enc = LabelEncoder()
    districts = [str(r["district"]) for r in rows]
    crops = [str(r["crop"]) for r in rows]
    d_vals = d_enc.fit_transform(districts)
    c_vals = c_enc.fit_transform(crops)

    X_crop = [[int(d_vals[i]), float(r["rainfall"]), float(r["temperature"]), float(r["area"]), float(r["market_price"])] for i, r in enumerate(rows)]
    y_crop = c_vals
    c_model = RandomForestClassifier(n_estimators=150, random_state=42)
    c_model.fit(X_crop, y_crop)

    X_profit = [[int(c_vals[i]), int(d_vals[i]), float(r["rainfall"]), float(r["temperature"]), float(r["area"]), float(r["market_price"])] for i, r in enumerate(rows)]
    y_profit = [float(r["profit"]) for r in rows]
    p_model = RandomForestRegressor(n_estimators=120, random_state=42)
    p_model.fit(X_profit, y_profit)

    save_targets = (
        (c_model, os.path.join(WRITABLE_MODELS_DIR, "crop_model.pkl")),
        (c_enc, os.path.join(WRITABLE_MODELS_DIR, "crop_encoder.pkl")),
        (d_enc, os.path.join(WRITABLE_MODELS_DIR, "district_encoder.pkl")),
        (p_model, os.path.join(WRITABLE_MODELS_DIR, "profit_model.pkl") if IS_READONLY else PROFIT_MODEL_PATH),
        (c_enc, os.path.join(WRITABLE_MODELS_DIR, "profit_crop_encoder.pkl")),
        (d_enc, os.path.join(WRITABLE_MODELS_DIR, "profit_district_encoder.pkl")),
    )
    try:
        os.makedirs(WRITABLE_MODELS_DIR, exist_ok=True)
        for obj, out_path in save_targets:
            joblib.dump(obj, out_path)
    except Exception as dump_err:
        logger.warning(f"Skipping model pickle persistence ({dump_err}); keeping trained models in memory.")

    return c_model, c_enc, d_enc, p_model, c_enc, d_enc


def _load_models():
    global crop_model, crop_encoder, district_encoder
    global profit_model, profit_crop_encoder, profit_district_encoder
    tmp_paths = [
        os.path.join(WRITABLE_MODELS_DIR, "crop_model.pkl"),
        os.path.join(WRITABLE_MODELS_DIR, "crop_encoder.pkl"),
        os.path.join(WRITABLE_MODELS_DIR, "district_encoder.pkl"),
        os.path.join(WRITABLE_MODELS_DIR, "profit_model.pkl") if IS_READONLY else PROFIT_MODEL_PATH,
        os.path.join(WRITABLE_MODELS_DIR, "profit_crop_encoder.pkl"),
        os.path.join(WRITABLE_MODELS_DIR, "profit_district_encoder.pkl"),
    ]
    bundled_paths = [
        CROP_MODEL_PATH,
        CROP_ENCODER_PATH,
        DISTRICT_ENCODER_PATH,
        PROFIT_MODEL_PATH,
        PROFIT_CROP_ENCODER_PATH,
        PROFIT_DISTRICT_ENCODER_PATH,
    ]
    for paths in (tmp_paths, bundled_paths):
        try:
            if all(os.path.exists(p) for p in paths):
                crop_model = joblib.load(paths[0])
                crop_encoder = joblib.load(paths[1])
                district_encoder = joblib.load(paths[2])
                profit_model = joblib.load(paths[3])
                profit_crop_encoder = joblib.load(paths[4])
                profit_district_encoder = joblib.load(paths[5])
                logger.info("ML crop & profit models loaded successfully.")
                return
        except Exception as e:
            logger.warning(f"Existing model pickle load failed ({e}); retraining from CSV...")

    if os.path.exists(CSV_PATH):
        (
            crop_model,
            crop_encoder,
            district_encoder,
            profit_model,
            profit_crop_encoder,
            profit_district_encoder,
        ) = _train_and_save_models()
        logger.info("ML crop & profit models trained and saved cleanly.")


_load_models()


def _resolve_district(name: str, encoder: LabelEncoder) -> str:
    cleaned = (name or "").strip()
    known = {c.lower(): c for c in encoder.classes_}
    if cleaned.lower() in known:
        return known[cleaned.lower()]
    alias = DISTRICT_ALIASES.get(cleaned.lower())
    if alias and alias.lower() in known:
        return known[alias.lower()]
    return encoder.classes_[0]


def _resolve_crop(name: str, encoder: LabelEncoder) -> Optional[str]:
    cleaned = (name or "").strip()
    known = {c.lower(): c for c in encoder.classes_}
    if cleaned.lower() in known:
        return known[cleaned.lower()]
    alias = CROP_ALIASES.get(cleaned.lower())
    if alias and alias.lower() in known:
        return known[alias.lower()]
    return None


# =========================================================
# Routers
# =========================================================
app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(disease_router, prefix="/api/disease", tags=["Disease"])
app.include_router(schemes_router, prefix="/api/schemes", tags=["Schemes"])
app.include_router(chatbot_router, prefix="/api/chat", tags=["AgriBot"])
app.include_router(market_router, prefix="/api/market", tags=["Market"])
app.include_router(weather_router, prefix="/api/weather", tags=["Weather"])
app.include_router(news_router, prefix="/api/news", tags=["News"])


@app.get("/")
def home():
    return {
        "message": "Agro-Hub / Maharashtra Agriculture ML API is running!",
        "docs": "/docs",
        "endpoints": [
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/logout",
            "/api/auth/me",
            "/api/disease/detect-detailed",
            "/api/predict",
            "/api/crop_recommendation",
            "/api/chat",
            "/api/schemes/popular",
        ],
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# =========================================================
# Soil Health Assessment Route
# =========================================================
SOIL_PROFILES = {
    "pune": {"type": "Medium Black (Vertisol)", "n": 248, "p": 21, "k": 310, "ph": 7.2, "oc": 0.62, "status": "Optimal"},
    "nashik": {"type": "Red & Basaltic Loam", "n": 225, "p": 19, "k": 285, "ph": 6.8, "oc": 0.58, "status": "Good"},
    "nagpur": {"type": "Deep Black Cotton Soil", "n": 210, "p": 17, "k": 340, "ph": 7.6, "oc": 0.54, "status": "Moderate"},
    "kolhapur": {"type": "Lateritic & Alluvial", "n": 275, "p": 24, "k": 295, "ph": 6.4, "oc": 0.74, "status": "Optimal"},
    "sangli": {"type": "Medium Black Loam", "n": 240, "p": 20, "k": 315, "ph": 7.3, "oc": 0.60, "status": "Good"},
    "satara": {"type": "Red-Brown Loamy Soil", "n": 260, "p": 22, "k": 290, "ph": 6.7, "oc": 0.68, "status": "Optimal"},
    "solapur": {"type": "Shallow Calcareous Black", "n": 185, "p": 15, "k": 260, "ph": 7.9, "oc": 0.44, "status": "Needs Care"},
}


@app.get("/api/soil/{district}")
def get_soil_health(district: str, language: str = "en"):
    key = (district or "pune").strip().lower()
    profile = SOIL_PROFILES.get(key, SOIL_PROFILES["pune"])
    lang = (language or "en").lower()

    if lang == "mr":
        status_map = {"Optimal": "उत्तम", "Good": "चांगली", "Moderate": "मध्यम", "Needs Care": "सुधारणा आवश्यक"}
        advice = (
            f"{district} जिल्ह्याच्या मातीत सेंद्रिय कर्ब {profile['oc']}% व सामू (pH) {profile['ph']} आहे. "
            "शेणखत किंवा गांडूळ खत वापरून संतुलित NPK व्यवस्थापन करा."
        )
        status_label = status_map.get(profile["status"], profile["status"])
    elif lang == "hi":
        status_map = {"Optimal": "उत्तम", "Good": "अच्छी", "Moderate": "मध्यम", "Needs Care": "सुधार आवश्यक"}
        advice = (
            f"{district} जिले की मिट्टी में जैविक कार्बन {profile['oc']}% और pH {profile['ph']} है। "
            "गोबर खाद या वर्मीकम्पोस्ट के साथ संतुलित NPK प्रबंधन करें।"
        )
        status_label = status_map.get(profile["status"], profile["status"])
    else:
        advice = (
            f"{district} soil shows {profile['oc']}% organic carbon and pH {profile['ph']}. "
            "Maintain balanced NPK with FYM/compost and micronutrient zinc/boron supplementation."
        )
        status_label = profile["status"]

    return {
        "district": district,
        "soil_type": profile["type"],
        "nitrogen": profile["n"],
        "phosphorus": profile["p"],
        "potassium": profile["k"],
        "ph": profile["ph"],
        "organic_carbon": profile["oc"],
        "status": status_label,
        "advice": advice,
    }


# =========================================================
# Profit & Risk Prediction Route
# =========================================================
@app.post("/api/predict", response_model=ProfitPredictionResponse)
def predict_profit(
    data: ProfitPredictionRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        canonical_crop = CROP_ALIASES.get(data.crop.strip().lower(), data.crop.strip())
        area = max(float(data.area), 0.1)
        rainfall = float(data.rainfall)
        temperature = float(data.temperature)
        market_price = max(float(data.market_price), 1.0)

        yield_per_ha = {
            "sugarcane": 350.0,
            "tomato": 180.0,
            "onion": 120.0,
            "potato": 140.0,
            "brinjal": 160.0,
            "okra": 85.0,
            "cotton": 18.0,
            "soybean": 14.0,
            "wheat": 24.0,
            "rice": 28.0,
            "grapes": 100.0,
            "pomegranate": 80.0,
            "tur": 12.0,
            "chana": 15.0,
            "bajra": 16.0,
            "maize": 30.0,
            "groundnut": 18.0,
        }
        estimated_yield = round(area * yield_per_ha.get(canonical_crop.lower(), 20.0), 2)

        predicted_profit = None
        if profit_model is not None and profit_crop_encoder is not None and profit_district_encoder is not None:
            matched_crop = _resolve_crop(canonical_crop, profit_crop_encoder)
            if matched_crop is not None:
                matched_dist = _resolve_district(data.district, profit_district_encoder)
                c_idx = int(profit_crop_encoder.transform([matched_crop])[0])
                d_idx = int(profit_district_encoder.transform([matched_dist])[0])
                predicted_profit = float(
                    profit_model.predict([[c_idx, d_idx, rainfall, temperature, area, market_price]])[0]
                )

        if predicted_profit is None:
            try:
                fb = fallback_profit_predictor.predict_profit(
                    crop=canonical_crop,
                    rainfall=rainfall,
                    temperature=temperature,
                    market_price=market_price,
                    area_hectares=area,
                )
                predicted_profit = float(fb["predicted_profit"])
            except ValueError:
                gross = estimated_yield * market_price
                est_cost = area * 28000.0
                predicted_profit = round(gross - est_cost, 2)

        risk_info = risk_predictor.predict_risk(
            crop=canonical_crop,
            rainfall=rainfall,
            temperature=temperature,
            humidity=70.0,
            market_volatility=0.15,
        )

        lang = (data.language or "en").lower()
        risk_raw = risk_info["risk_level"].title()
        recs = list(risk_info["recommendations"])
        if lang == "mr":
            risk_map = {"Low": "कमी", "Medium": "मध्यम", "High": "जास्त"}
            risk_display = risk_map.get(risk_raw, risk_raw)
            recs = [
                "बाजारभाव मजबूत असताना विक्रीचे नियोजन करा." if predicted_profit > 0 else "उत्पादन खर्च कमी करा किंवा चांगल्या दराची प्रतीक्षा करा.",
                "पाऊस, कीड व हवामानावर नियमित लक्ष ठेवा.",
                "भविष्यातील तुलनेसाठी हा अंदाज इतिहासात जतन करा.",
            ]
        elif lang == "hi":
            risk_map = {"Low": "कम", "Medium": "मध्यम", "High": "अधिक"}
            risk_display = risk_map.get(risk_raw, risk_raw)
            recs = [
                "मंडी भाव मजबूत होने पर बिक्री की योजना बनाएं।" if predicted_profit > 0 else "लागत कम करें या बेहतर बाजार भाव की प्रतीक्षा करें।",
                "बारिश, कीट और मौसम की नियमित निगरानी करें।",
                "भविष्य की तुलना के लिए इस अनुमान को इतिहास में सहेजें।",
            ]
        else:
            risk_display = risk_raw

        result_payload = {
            "profit": round(predicted_profit, 2),
            "estimated_yield": estimated_yield,
            "risk_level": risk_display,
            "risk_score": round(risk_info["overall_risk_score"], 3),
            "confidence": round(max(0.72, 1.0 - risk_info["overall_risk_score"] / 2.2), 2),
            "recommendations": recs,
        }

        try:
            db.add(
                Prediction(
                    user_id=current_user.id if current_user else None,
                    prediction_type=PredictionType.profit.value,
                    crop=canonical_crop,
                    district=data.district,
                    input_data=json.dumps(data.model_dump()),
                    result=json.dumps(result_payload),
                    confidence=result_payload["confidence"],
                )
            )
            db.commit()
        except Exception as db_err:
            db.rollback()
            logger.warning(f"Profit prediction DB log skipped: {db_err}")

        return result_payload
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


# =========================================================
# Crop Recommendation Route
# =========================================================
@app.post("/api/crop_recommendation", response_model=CropRecommendationResponse)
def crop_recommendation(
    data: CropRecommendationRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        if crop_model is None or crop_encoder is None or district_encoder is None:
            raise HTTPException(status_code=500, detail="Crop recommendation model not loaded")

        resolved_dist = _resolve_district(data.district, district_encoder)
        d_idx = int(district_encoder.transform([resolved_dist])[0])
        features = [[
            d_idx,
            float(data.rainfall),
            float(data.temperature),
            float(data.area),
            float(data.market_price),
        ]]

        pred_idx = crop_model.predict(features)
        probs = crop_model.predict_proba(features)[0]
        raw_crop = str(crop_encoder.inverse_transform(pred_idx)[0])
        confidence = round(float(max(probs)), 4)

        display_crop = CROP_DISPLAY_NAMES.get(raw_crop, raw_crop)
        rabi_crops = {"Wheat", "Chana", "Onion"}
        season = "Rabi" if raw_crop in rabi_crops else "Kharif"

        est_profit = None
        if profit_model is not None and profit_crop_encoder is not None and profit_district_encoder is not None:
            c_idx = int(profit_crop_encoder.transform([raw_crop])[0])
            pd_idx = int(profit_district_encoder.transform([resolved_dist])[0])
            est_profit = round(
                float(
                    profit_model.predict([[
                        c_idx,
                        pd_idx,
                        float(data.rainfall),
                        float(data.temperature),
                        float(data.area),
                        float(data.market_price),
                    ]])[0]
                ),
                2,
            )

        lang = (data.language or "en").lower()
        demand_en = "High" if confidence >= 0.35 else "Moderate"
        if lang == "mr":
            season_disp = "रब्बी" if season == "Rabi" else "खरीप"
            demand_disp = "जास्त" if demand_en == "High" else "मध्यम"
            suggestions = [
                f"{data.district} जिल्ह्यासाठी प्रमाणित {display_crop} बियाणे वापरा.",
                f"{data.rainfall} मिमी पाऊस व {data.temperature}°C तापमानासाठी {season_disp} हंगाम योग्य आहे.",
                "बाजारभाव आणि जमिनीतील ओलाव्याची नियमित तपासणी करा.",
            ]
        elif lang == "hi":
            season_disp = "रबी" if season == "Rabi" else "खरीफ"
            demand_disp = "अधिक" if demand_en == "High" else "मध्यम"
            suggestions = [
                f"{data.district} जिले के लिए प्रमाणित {display_crop} बीज का उपयोग करें।",
                f"{data.rainfall} मिमी बारिश और {data.temperature}°C तापमान के लिए {season_disp} मौसम उपयुक्त है।",
                "मंडी भाव और मिट्टी की नमी की नियमित जांच करें।",
            ]
        else:
            season_disp = season
            demand_disp = demand_en
            suggestions = [
                f"Use certified {display_crop} seeds suitable for {data.district} district.",
                f"Recommended for {season} season with {data.rainfall} mm rainfall and {data.temperature}°C temperature.",
                "Monitor local mandi prices and soil moisture regularly.",
            ]

        try:
            db.add(
                Prediction(
                    user_id=current_user.id if current_user else None,
                    prediction_type=PredictionType.crop.value,
                    crop=display_crop,
                    district=data.district,
                    input_data=json.dumps(data.model_dump()),
                    result=json.dumps({"recommended_crop": display_crop, "confidence": confidence}),
                    confidence=confidence,
                )
            )
            db.commit()
        except Exception as db_err:
            db.rollback()
            logger.warning(f"Crop recommendation DB log skipped: {db_err}")

        return {
            "recommended_crop": display_crop,
            "confidence": confidence,
            "season": season_disp,
            "expected_profit": est_profit,
            "demand": demand_disp,
            "suggestions": suggestions,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Crop recommendation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
