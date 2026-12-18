from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Annam AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"

    JWT_SECRET_KEY: str = "dev-annam-ai-change-me-in-production-64chars-secret-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Supabase Configuration (Primary Cloud Database & Storage)
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SECRET_KEY: str = ""
    SUPABASE_JWKS_URL: str = ""
    SUPABASE_DB_URL: str = ""
    SUPABASE_STORAGE_BUCKET: str = "annam-uploads"

    # Legacy / Alternative MongoDB Configuration
    MONGODB_URI: str = ""
    MONGODB_DB_NAME: str = "annam_ai"
    USE_LOCAL_DB_FALLBACK: bool = True

    YOLO_MODEL_PATH: str = str(BASE_DIR.parent / "ml_models" / "food_classification" / "yolov8n.pt")
    CV_CLASSIFIER_PATH: str = str(
        BASE_DIR.parent / "ml_models" / "food_classification" / "food_cv_classifier.joblib"
    )
    DEMAND_MODEL_PATH: str = str(
        BASE_DIR.parent / "ml_models" / "demand_prediction" / "demand_rf_model.joblib"
    )

    GOOGLE_MAPS_API_KEY: str = ""

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@annamai.org"

    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    DATA_DIR: str = str(BASE_DIR / "data")
    MAX_UPLOAD_MB: int = 5


settings = Settings()
