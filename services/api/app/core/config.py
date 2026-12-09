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

    # Auth throttling (app/core/rate_limit.py): failed-login lockout
    # per (email, IP) pair, and a light per-IP ceiling on registration
    # attempts. In-process counters — sized for the single-process
    # demo deployment.
    login_max_failures: int = 5
    login_window_seconds: int = 900
    register_max_attempts: int = 60
    register_window_seconds: int = 3600

    # Comma-separated browser origins allowed by CORS. "*" (the default)
    # keeps local dev friction-free; production sets the exact frontend
    # origin, e.g. CORS_ORIGINS=https://quickkart-web.vercel.app
    cors_origins: str = "*"

    # Hyperswitch payment layer (see app/payments/ and docs/PAYMENTS.md).
    # Hyperswitch is an open-source payment ORCHESTRATOR: our API calls
    # its unified payments API and it routes to an underlying connector
    # (Razorpay, Stripe, ...) configured in its dashboard. When
    # HYPERSWITCH_API_KEY is unset, the built-in local test provider
    # implements the same flow with deterministic test instruments and
    # every response is labelled test_mode — no real money ever moves
    # without a real key + connector.
    hyperswitch_api_key: str | None = None
    hyperswitch_merchant_id: str | None = None
    hyperswitch_base_url: str = "https://sandbox.hyperswitch.io"
    # The business profile's payment_response_hash_key in Hyperswitch;
    # used to verify the X-Webhook-Signature-512 HMAC on webhooks.
    hyperswitch_webhook_secret: str | None = None
    # Where Hyperswitch would redirect a payer who needs an external
    # action (3-D Secure etc.). The demo has no page for it; it is sent
    # for API completeness and points back at the storefront.
    hyperswitch_return_url: str = "https://quickkart-bpower.vercel.app/orders"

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
