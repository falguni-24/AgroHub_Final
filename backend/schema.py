from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# =========================================================
# Authentication Schemas
# =========================================================

class UserRegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=2, max_length=80)
    full_name: str = Field("", max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    preferred_district: Optional[str] = None


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    full_name: str
    is_active: bool
    preferred_district: Optional[str] = None
    created_at: Optional[datetime] = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    message: str
    user: UserProfileResponse


# =========================================================
# Disease Detection Schemas
# =========================================================

class DiseaseDetectionRequest(BaseModel):
    image_base64: str
    crop: Optional[str] = None
    district: Optional[str] = None
    language: Optional[str] = "en"


class DiseaseDetectionResponse(BaseModel):
    disease: str
    confidence: float
    treatment: str
    severity: str
    symptoms: List[str] = []
    causes: List[str] = []
    affected_percentage: float = 0.0
    crop: Optional[str] = None
    district: Optional[str] = None


class DiseaseDetectionDetailedResponse(DiseaseDetectionResponse):
    recommendations: Optional[List[str]] = None
    model_name: Optional[str] = None


# =========================================================
# Government Schemes Schemas
# =========================================================

class GovernmentSchemeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    name: str
    description: str
    ministry: str
    eligibility: str
    benefits: str
    application_link: Optional[str] = None


# =========================================================
# Profit Prediction & Crop Recommendation Schemas
# =========================================================

class ProfitPredictionRequest(BaseModel):
    crop: str
    district: str
    rainfall: float = 800.0
    temperature: float = 28.0
    area: float = 1.0
    market_price: float = 4200.0
    language: Optional[str] = "en"


class ProfitPredictionResponse(BaseModel):
    profit: float
    estimated_yield: Optional[float] = None
    risk_level: Optional[str] = None
    risk_score: Optional[float] = None
    confidence: Optional[float] = None
    recommendations: Optional[List[str]] = None


class CropRecommendationRequest(BaseModel):
    district: str
    rainfall: float
    temperature: float
    area: float
    market_price: float
    language: Optional[str] = "en"


class CropRecommendationResponse(BaseModel):
    recommended_crop: str
    confidence: Optional[float] = None
    season: Optional[str] = None
    expected_profit: Optional[float] = None
    demand: Optional[str] = None
    suggestions: Optional[List[str]] = None


# =========================================================
# AgriBot Chatbot Schemas
# =========================================================

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    district: Optional[str] = None
    crop: Optional[str] = None
    language: Optional[str] = "en"
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    topic: str
    suggestions: List[str] = []
    timestamp: str


# =========================================================
# Prediction History Schemas
# =========================================================

class PredictionHistoryItem(BaseModel):
    id: int
    crop: Optional[str] = None
    district: Optional[str] = None
    result: Dict[str, Any]
    confidence: Optional[float] = None
    analyzed_at: str


class PredictionHistoryResponse(BaseModel):
    user_id: int
    total_analyses: int
    analyses: List[PredictionHistoryItem]
