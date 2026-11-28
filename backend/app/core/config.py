from pydantic import Field, field_validator
from pydantic_settings import BaseSettings
from typing import List, Optional


class Settings(BaseSettings):
    # Application settings
    DEBUG: bool = False
    SECRET_KEY: str = Field(repr=False)
    LOG_LEVEL: str = "INFO"

    # Broadcastify
    BROADCASTIFY_USERNAME: Optional[str] = Field(default=None, repr=False)
    BROADCASTIFY_PASSWORD: Optional[str] = Field(default=None, repr=False)

    # Database settings
    DATABASE_URL: str = Field(repr=False)

    # Redis settings
    REDIS_URL: str = "redis://localhost:6380"

    # External API keys
    GOOGLE_MAPS_API_KEY: Optional[str] = None
    # FR24_USERNAME and FR24_PASSWORD removed - using API access instead

    # FlightRadar24 API Configuration
    FR24_API_KEY_SANDBOX: Optional[str] = None
    FR24_API_KEY_PRODUCTION: Optional[str] = None
    FR24_API_ENVIRONMENT: str = "production"  # Options: 'sandbox', 'production'
    FR24_MONTHLY_CREDIT_LIMIT: int = 666000

    # CORS settings
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3001", "http://localhost:3000"]

    # Phoenix PD specific settings
    PHOENIX_PD_AIRCRAFT: Optional[List[str]] = Field(
        default=[
            "N621FB",
            "N622FB",
            "N623FB",
            "N624FB",
            "N625FB",
        ]
    )

    # Phoenix area bounds for filtering
    PHOENIX_LAT_MIN: float = 33.2
    PHOENIX_LAT_MAX: float = 33.8
    PHOENIX_LON_MIN: float = -112.4
    PHOENIX_LON_MAX: float = -111.6

    # Default search address for frontend
    MAIN_SEARCH_ADDRESS: Optional[str] = None

    # Tracking settings
    TRACKING_INTERVAL_SECONDS: int = 30
    DATA_RETENTION_DAYS: int = 365

    # Alert settings
    ENABLE_REAL_TIME_ALERTS: bool = True
    ALERT_EMAIL: Optional[str] = None

    # Flight cost analysis (per hour)
    HELICOPTER_COST_PER_HOUR: float = 2160.0

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value) < 32 or any(
            marker in value.lower()
            for marker in (
                "change_this",
                "change_me",
                "change_in_production",
                "your_secret",
                "dev_secret",
                "test-secret",
            )
        ):
            raise ValueError(
                "SECRET_KEY must be a randomly generated value of at least 32 characters"
            )
        return value

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("DATABASE_URL must be configured explicitly")
        return value

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v):
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    @field_validator("PHOENIX_PD_AIRCRAFT", mode="before")
    @classmethod
    def assemble_aircraft_list(cls, v):
        if isinstance(v, str):
            return [i.strip() for i in v.split(",")]
        return v

    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "hide_input_in_errors": True,
    }


# BaseSettings supplies required values from the environment at runtime.
settings = Settings()  # pyright: ignore[reportCallIssue]
