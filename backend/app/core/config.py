import os
from typing import Optional, List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from .errors import ConfigurationError

DEFAULT_INSECURE_SECRET = "mimic-default-secret-key-change-in-production"


class Settings(BaseSettings):
    """
    Centralized, validated environment configuration for Mimic.
    All keys are loaded from environment variables and sanitized when logged.
    Strictly enforces production database persistence and secret key security.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "Mimic Video Engine"
    APP_VERSION: str = "3.1.0"
    ENVIRONMENT: str = "development"  # development | test | production
    
    HOST: str = "0.0.0.0"
    PORT: int = 10000
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = DEFAULT_INSECURE_SECRET
    CORS_ORIGINS: List[str] = ["*"]
    
    # Database
    DATABASE_URL: Optional[str] = None
    
    # Storage
    STORAGE_PROVIDER: str = "local"  # local | s3 | r2
    STORAGE_LOCAL_DIR: str = "/app/outputs"
    STORAGE_BUCKET: Optional[str] = None
    STORAGE_ACCESS_KEY: Optional[str] = None
    STORAGE_SECRET_KEY: Optional[str] = None
    STORAGE_ENDPOINT_URL: Optional[str] = None
    STORAGE_REGION: str = "us-east-1"
    
    # Third-Party Provider Credentials (Backend only, never exposed to clients)
    ELEVENLABS_API_KEY: Optional[str] = None
    VIDEO_PROVIDER_API_KEY: Optional[str] = None
    AI_PROVIDER_API_KEY: Optional[str] = None
    
    # Video Intelligence & Analysis Configuration
    MAX_UPLOAD_SIZE_MB: int = Field(default=250, gt=0)
    MAX_VIDEO_DURATION_SECONDS: float = Field(default=600.0, gt=0)
    ANALYSIS_SUBPROCESS_TIMEOUT: int = Field(default=60, gt=0)
    MAX_SCENE_DETECTIONS: int = Field(default=50, ge=1)
    ENABLE_OCR: bool = True

    # Application Paths
    STATIC_DIR: str = "/app/static"
    TEMP_DIR: str = "/app/temp"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Optional[str]) -> Optional[str]:
        if v and v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql://", 1)
        return v

    def get_database_url(self) -> str:
        """
        Returns normalized database URL with SQLite fallback for development & test environments.
        Raises ConfigurationError in production if persistent PostgreSQL DATABASE_URL is not configured.
        """
        raw_url = self.DATABASE_URL or os.environ.get("DATABASE_URL")
        if raw_url:
            if raw_url.startswith("postgres://"):
                raw_url = raw_url.replace("postgres://", "postgresql://", 1)
            return raw_url
        
        # SQLite is permitted solely in development and test environments
        if self.ENVIRONMENT in ("development", "test"):
            db_path = os.path.join(self.STORAGE_LOCAL_DIR, "mimic_dev.db")
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            return f"sqlite:///{db_path}"
        
        # In production, ephemeral SQLite is forbidden to prevent silent data loss
        raise ConfigurationError(
            "Production requires a persistent PostgreSQL database. "
            "DATABASE_URL is not configured. Set DATABASE_URL in your Render environment variables "
            "(e.g., postgresql://user:password@host:5432/dbname). "
            "Ephemeral SQLite storage is strictly prohibited in production.",
            error_code="DATABASE_PERSISTENCE_REQUIRED"
        )

    def validate_startup(self) -> None:
        """Validates critical settings at boot time and fails safely on missing production requirements."""
        os.makedirs(self.STORAGE_LOCAL_DIR, exist_ok=True)
        os.makedirs(self.TEMP_DIR, exist_ok=True)

        # 1. Enforce secure SECRET_KEY in production
        if self.ENVIRONMENT == "production":
            if not self.SECRET_KEY or self.SECRET_KEY == DEFAULT_INSECURE_SECRET or len(self.SECRET_KEY) < 16:
                raise ConfigurationError(
                    "Production requires a securely configured SECRET_KEY (minimum 16 characters). "
                    "Set SECRET_KEY in your Render environment variables.",
                    error_code="INSECURE_SECRET_KEY"
                )

        # 2. Enforce persistent PostgreSQL database in production
        if self.ENVIRONMENT == "production":
            db_url = self.get_database_url()
            if not (db_url.startswith("postgresql://") or db_url.startswith("postgres://")):
                raise ConfigurationError(
                    "Production requires a PostgreSQL database connection string (postgresql://...). "
                    f"Received invalid scheme in DATABASE_URL.",
                    error_code="INVALID_PRODUCTION_DATABASE_URL"
                )

        # 3. Reject unconfigured/stubbed S3/R2 storage provider
        if self.STORAGE_PROVIDER.lower() in ("s3", "r2"):
            raise ConfigurationError(
                "S3/R2 remote object storage provider is not yet implemented with a live remote SDK. "
                "Set STORAGE_PROVIDER=local or implement the S3 adapter with boto3. "
                "Silently falling back to local disk under S3 configuration is prohibited.",
                error_code="STORAGE_PROVIDER_NOT_IMPLEMENTED"
            )

    def get_sanitized_config(self) -> dict:
        """Returns safe configuration dictionary without exposing secrets."""
        redacted = "******"
        try:
            db_url = self.get_database_url()
            db_display = "sqlite://..." if "sqlite" in db_url else "postgresql://..."
        except Exception:
            db_display = "NOT_CONFIGURED"

        return {
            "APP_NAME": self.APP_NAME,
            "APP_VERSION": self.APP_VERSION,
            "ENVIRONMENT": self.ENVIRONMENT,
            "HOST": self.HOST,
            "PORT": self.PORT,
            "DATABASE_URL": db_display,
            "STORAGE_PROVIDER": self.STORAGE_PROVIDER,
            "STORAGE_LOCAL_DIR": self.STORAGE_LOCAL_DIR,
            "MAX_UPLOAD_SIZE_MB": self.MAX_UPLOAD_SIZE_MB,
            "MAX_VIDEO_DURATION_SECONDS": self.MAX_VIDEO_DURATION_SECONDS,
            "ELEVENLABS_API_KEY": redacted if self.ELEVENLABS_API_KEY else None,
            "VIDEO_PROVIDER_API_KEY": redacted if self.VIDEO_PROVIDER_API_KEY else None,
            "AI_PROVIDER_API_KEY": redacted if self.AI_PROVIDER_API_KEY else None,
            "STORAGE_SECRET_KEY": redacted if self.STORAGE_SECRET_KEY else None,
            "ELEVENLABS_CONFIGURED": bool(self.ELEVENLABS_API_KEY),
            "VIDEO_PROVIDER_CONFIGURED": bool(self.VIDEO_PROVIDER_API_KEY),
            "AI_PROVIDER_CONFIGURED": bool(self.AI_PROVIDER_API_KEY),
            "SECRET_KEY": redacted
        }


settings = Settings()
try:
    settings.DATABASE_URL = settings.get_database_url()
except Exception:
    settings.DATABASE_URL = None
