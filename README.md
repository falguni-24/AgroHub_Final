# AgroHub — A Responsive Digital Agriculture Platform

AgroHub is a responsive, multilingual (**English, Marathi (`मराठी`), Hindi (`हिंदी`)**) full-stack agriculture platform designed to empower farmers—especially across Maharashtra—with real-time weather intelligence, mandi market prices, AI crop & profit predictions, soil health cards, ML-powered plant disease detection, agricultural equipment discovery, government schemes, and the AgriBot farming assistant.

---

## Key Features

1. **Registration-First Onboarding & Secure Authentication**
   - Required registration gate (`frontend/js/auth.js`) launches first when opening the website without an active session, allowing farmers to create an account (**Full Name**, **Username**, **Email**, optional **Maharashtra District**, and **Password**) or switch to the **Login** tab.
   - Built-in inline **English / मराठी / हिंदी** language switcher right on the registration screen.
   - JWT authentication (`python-jose`) and salted PBKDF2-HMAC-SHA256 password hashing (`backend/ml/auth.py`, `backend/user.py`) persisted in SQLite (`backend/agriculture.db`).

2. **Smart Farming Dashboard (`frontend/index.html`)**
   - District selector & geolocation support for live weather, moisture/humidity, wind speed, rainfall risk, and farm advisories.
   - **Soil Health Assessment** (`GET /api/soil/{district}`) showing soil type, Nitrogen (N), Phosphorus (P), Potassium (K), pH, organic carbon, health status, and localized fertilizer guidance.
   - **AI Crop Recommendation** (`POST /api/crop_recommendation`) powered by a trained Random Forest Classifier (`backend/app.py`) with confidence score, season, demand, and localized recommendations.
   - **Market Price Overview Chart**, **Agriculture News**, and **Government Schemes** (`PM-KISAN`, `PMFBY`, `Namo Shetkari`, `Soil Health Card`, `KCC`).

3. **Plant Disease Detection (`frontend/disease.html`)**
   - Supports both **image file upload** (PNG/JPG/WEBP) and **live camera leaf scanning**.
   - Powered by a Python ML classifier (`backend/ml/disease_detector.py` using `Pillow`, `NumPy`, and `scikit-learn` `RandomForestClassifier`).
   - Returns disease classification, confidence score, severity, affected leaf percentage, symptoms, causes, and localized treatment plans (`POST /api/disease/detect-detailed`).

4. **Crop Profit & Risk Prediction (`prediction.html`)**
   - Predicts expected profit, yield estimate, risk score, confidence, and localized recommendations (`POST /api/predict`) using live district weather pre-fill and ML/rule-based predictors.
   - Includes **Voice Assistant** (`frontend/js/voice_assistent.js`) read-aloud and voice-input support plus saved local history.

5. **Maharashtra Mandi Rates (`frontend/market.html`)**
   - Fetches district- and crop-wise Agmarknet / `data.gov.in` mandi prices with interactive **Chart.js** price graphs, geolocation filtering, and built-in Maharashtra benchmark mandi data fallback (`getManualMandiData`).

6. **Smart Weather Forecast (`frontend/weather.html`)**
   - Current temperature, feels-like, humidity, wind speed, rainfall, and 5-day forecast across Maharashtra districts.

7. **Agricultural Equipment Finder (`frontend/equipment.html`)**
   - Responsive equipment card catalog with search, crop filtering, estimated price ranges, nearest dealer distance, multilingual descriptions, and voice-command search.

8. **AgriBot AI Assistant (`frontend/js/agribot.js` & `backend/chatbot.py`)**
   - Context-aware floating chatbot connected to `POST /api/chat` answering crop, disease, weather, mandi price, and scheme questions in English, Marathi, and Hindi.

9. **Centralized Multilingual System (`frontend/js/i18n.js`)**
   - Instant client-side language switching (`en`, `mr`, `hi`) persisted across all pages and synchronized with backend ML/API response localization.

---

## Technology Stack

- **Frontend:** HTML5, CSS3 (`frontend/css/theme.css`, `frontend/css/style.css`), Vanilla JavaScript (`frontend/js/i18n.js`, `auth.js`, `api.js`, `agribot.js`, `nav.js`, `voice_assistent.js`), Chart.js
- **Backend:** Python, FastAPI (`backend/app.py`), Uvicorn, Pydantic v2, SQLAlchemy 2.0, SQLite (`backend/agriculture.db`; `/tmp/agriculture.db` on Vercel)
- **ML & Image Processing:** `scikit-learn` (Random Forest Classifier & Regressor), `joblib`, `numpy`, `Pillow`
- **Auth & HTTP:** `python-jose` (HS256 JWT), `PBKDF2-HMAC-SHA256`, `aiohttp`, `email-validator`
- **Deployment:** Vercel Serverless Python + Static Hosting (`vercel.json`)

---

## Project Structure

```text
AGRITECH_TR/
├── index.html                  # AgroHub root landing page (with registration gate)
├── prediction.html             # Live crop profit & risk prediction page
├── vercel.json                 # Vercel static + FastAPI rewrite configuration
├── README.md                   # Project documentation
├── frontend/
│   ├── index.html              # Main Farmer Dashboard & Crop AI / Soil Health page
│   ├── disease.html            # Plant Disease Upload & Camera Scanner
│   ├── market.html             # Maharashtra Mandi Rates & Price Charts
│   ├── weather.html            # District Weather & 5-Day Forecast Dashboard
│   ├── equipment.html          # Farm Equipment Finder & Voice Helper
│   ├── css/
│   │   ├── style.css
│   │   └── theme.css           # Shared responsive green-and-white theme styles
│   └── js/
│       ├── i18n.js             # Centralized EN/MR/HI translations
│       ├── auth.js             # Registration-first onboarding gate & JWT session handler
│       ├── api.js              # Centralized REST API client (local/LAN/Vercel routing)
│       ├── agribot.js          # AgriBot floating chat widget
│       ├── nav.js              # Responsive mobile navigation toggle
│       └── voice_assistent.js  # Multilingual Web Speech voice helper
└── backend/
    ├── app.py                  # Main FastAPI app entry point & ML/Soil/Predict routes
    ├── requirements.txt        # Lightweight Python dependencies (<500 MB Vercel limit)
    ├── database.py             # SQLAlchemy engine (local SQLite / Vercel /tmp SQLite)
    ├── models.py               # ORM models (User, Prediction, MarketData, WeatherData, etc.)
    ├── schema.py               # Pydantic request/response schemas
    ├── user.py                 # Auth routes (/api/auth/register, /login, /logout, /me)
    ├── disease.py              # Disease detection routes (/api/disease/detect, /detect-detailed)
    ├── chatbot.py              # AgriBot route (/api/chat)
    ├── market.py               # Market routes (/api/market/*)
    ├── weather.py              # Weather routes (/api/weather/*)
    ├── news.py                 # Agriculture news routes (/api/news/*)
    ├── schemes.py              # Government schemes routes (/api/schemes/*)
    ├── prediction.py           # Additional prediction routes
    ├── training/
    │   ├── crop_data.csv       # Crop & profit training dataset
    │   └── train_crop.py
    └── ml/
        ├── auth.py             # PBKDF2 hashing & JWT verification
        ├── config.py           # Environment/settings loader
        ├── disease_detector.py # Pillow + NumPy + RandomForest disease classifier
        ├── profit_predictor.py # Profit estimation fallback logic
        └── risk_predictor.py   # Multi-factor agricultural risk analyzer
```

---

## Local Setup & Run Instructions (Windows PowerShell)

1. **Create / Activate Virtual Environment & Install Dependencies**
   ```powershell
   cd "C:\Users\falgu\OneDrive\ドキュメント\AGRITECH_TR\AGRITECH_TR"
   python -m venv .venv314
   .\.venv314\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

2. **Start the FastAPI Backend Server (Port `8000`)**
   ```powershell
   .\.venv314\Scripts\python.exe -m uvicorn app:app --app-dir backend --host 0.0.0.0 --port 8000
   ```
   - Health check: `http://127.0.0.1:8000/health`
   - Swagger API Docs: `http://127.0.0.1:8000/docs`

3. **Start the Frontend Static Server (Port `5501`, in a second terminal)**
   ```powershell
   cd "C:\Users\falgu\OneDrive\ドキュメント\AGRITECH_TR\AGRITECH_TR"
   python -m http.server 5501 --bind 0.0.0.0
   ```

4. **Open AgroHub**
   - **Landing Page (Registration Gate first):** `http://127.0.0.1:5501/index.html`
   - **Farmer Dashboard:** `http://127.0.0.1:5501/frontend/index.html`
   - **Mobile (Same Wi-Fi):** `http://<YOUR_PC_LAN_IP>:5501/index.html`

---

## Key Backend API Endpoints

- `GET /health` — Backend health check
- `POST /api/auth/register` — Register farmer account (`email`, `username`, `full_name`, `password`, optional `preferred_district`)
- `POST /api/auth/login` — Authenticate and receive Bearer JWT token
- `GET /api/auth/me` — Fetch current authenticated farmer profile
- `POST /api/auth/logout` — Client logout acknowledgement
- `POST /api/disease/detect-detailed` — ML leaf disease diagnosis from Base64 image
- `POST /api/crop_recommendation` — ML crop recommendation by district, rainfall, temperature, area & price
- `POST /api/predict` — Crop profit & agricultural risk prediction
- `GET /api/soil/{district}` — Soil health nutrient card & advice (`?language=en|mr|hi`)
- `POST /api/chat` — AgriBot conversational Q&A
- `GET /api/schemes/popular` — Government agricultural schemes

---

## Deployment on Vercel

- [vercel.json](vercel.json) maps `/api/(.*)`, `/health`, `/docs`, and `/openapi.json` to `backend/app.py` and serves static assets from root & `frontend/`.
- On Vercel, [backend/database.py](backend/database.py) automatically copies/uses SQLite in `/tmp/agriculture.db` because the deployment filesystem is read-only. For persistent production user storage across serverless cold starts, set `DATABASE_URL` to a managed Postgres database.

---

© 2026 **Falguni Jamadar**
