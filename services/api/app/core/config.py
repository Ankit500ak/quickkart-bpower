from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, overridable via environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite by default so the API runs anywhere with zero setup.
    # In docker/production this is postgresql+psycopg://... (see .env.example).
    database_url: str = "sqlite:///./quickkart.db"
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120


settings = Settings()
