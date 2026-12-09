from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, overridable via environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite by default so the API runs anywhere with zero setup.
    # In docker/production this is a Postgres URL (see .env.example);
    # managed-provider URLs are normalised by the validator below.
    database_url: str = "sqlite:///./quickkart.db"
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # Comma-separated browser origins allowed by CORS. "*" (the default)
    # keeps local dev friction-free; production sets the exact frontend
    # origin, e.g. CORS_ORIGINS=https://quickkart-web.vercel.app
    cors_origins: str = "*"

    @field_validator("database_url", mode="after")
    @classmethod
    def _normalise_database_url(cls, value: str) -> str:
        # Managed Postgres providers (Render, Neon, Heroku) hand out
        # "postgres://" or bare "postgresql://" connection strings.
        # SQLAlchemy 2.x rejects the former and would pick the psycopg2
        # driver for the latter — this app ships psycopg 3, so pin it.
        if value.startswith("postgres://"):
            value = "postgresql://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value[len("postgresql://"):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["*"]


settings = Settings()
