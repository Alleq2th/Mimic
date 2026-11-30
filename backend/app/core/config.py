import os
from typing import Optional, List
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralized, validated environment configuration for Mimic.
    All keys are loaded from environment variables and sanitized when logged.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "Mimic Video Engine"
    APP_VERSION: str = "3.0.0"
    ENVIRONMENT: str = "production"  # development | test | production
    
    HOST: str = "0.0.0.0"
    PORT: int = 10000
    LOG_LEVEL: str = "INFO"
    SECRET_KEY: str = "mimic-default-secret-key-change-in-production"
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
    
    # Third-Party Provider Credentials (Optional backend placeholders)
    ELEVENLABS_API_KEY: Optional[str] = None
    VIDEO_PROVIDER_API_KEY: Optional[str] = None
    AI_PROVIDER_API_KEY: Optional[str] = None
    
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
        Returns normalized database URL with SQLite fallback.
        Fixes postgres:// to postgresql:// for SQLAlchemy compatibility.
        """
        raw_url = self.DATABASE_URL or os.environ.get("DATABASE_URL")
        if not raw_url:
            db_path = os.path.join(self.STORAGE_LOCAL_DIR, "mimic.db")
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            return f"sqlite:///{db_path}"
        
        if raw_url.startswith("postgres://"):
            raw_url = raw_url.replace("postgres://", "postgresql://", 1)
        return raw_url

    def validate_startup(self) -> None:
        """Ensures directories exist and validates settings at boot time."""
        os.makedirs(self.STORAGE_LOCAL_DIR, exist_ok=True)
        os.makedirs(self.TEMP_DIR, exist_ok=True)
        
        if self.ENVIRONMENT == "production" and self.SECRET_KEY == "mimic-default-secret-key-change-in-production":
            import logging
            logging.getLogger("mimic.config").warning(
                "SECURITY WARNING: Running in production with default SECRET_KEY. Configure SECRET_KEY in Render."
            )

    def get_sanitized_config(self) -> dict:
        """Returns safe configuration dictionary without exposing secrets."""
        redacted = "******"
        return {
            "APP_NAME": self.APP_NAME,
            "APP_VERSION": self.APP_VERSION,
            "ENVIRONMENT": self.ENVIRONMENT,
            "HOST": self.HOST,
            "PORT": self.PORT,
            "DATABASE_URL": "sqlite://..." if "sqlite" in self.get_database_url() else "postgresql://...",
            "STORAGE_PROVIDER": self.STORAGE_PROVIDER,
            "STORAGE_LOCAL_DIR": self.STORAGE_LOCAL_DIR,
            "ELEVENLABS_API_KEY": "******" if self.ELEVENLABS_API_KEY else None,
            "VIDEO_PROVIDER_API_KEY": "******" if self.VIDEO_PROVIDER_API_KEY else None,
            "AI_PROVIDER_API_KEY": "******" if self.AI_PROVIDER_API_KEY else None,
            "STORAGE_SECRET_KEY": "******" if self.STORAGE_SECRET_KEY else None,
            "ELEVENLABS_CONFIGURED": bool(self.ELEVENLABS_API_KEY),
            "VIDEO_PROVIDER_CONFIGURED": bool(self.VIDEO_PROVIDER_API_KEY),
            "AI_PROVIDER_CONFIGURED": bool(self.AI_PROVIDER_API_KEY),
            "SECRET_KEY": redacted
        }


settings = Settings()
settings.DATABASE_URL = settings.get_database_url()
