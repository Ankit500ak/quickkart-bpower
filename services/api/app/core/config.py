import sys
from decimal import Decimal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The placeholder that used to ship as the default JWT secret
# (red-team D-3). It is now treated as "no secret": any settings load
# that still carries it — or no secret at all — refuses to boot unless
# the explicit local-dev escape hatch below is set.
LEGACY_DEFAULT_JWT_SECRET = "dev-secret-change-me"

# CORS default (red-team F-07/D-8): the production storefront origin
# plus the local dev frontends. Deliberately NOT "*": if the env var
# is ever lost, the API fails closed instead of opening to every
# origin with credentials allowed.
DEFAULT_CORS_ORIGINS = (
    "https://quickkart-bpower.vercel.app,"
    "http://localhost:3000,http://localhost:3100"
)


class Settings(BaseSettings):
    """Application settings, overridable via environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite by default so the API runs anywhere with zero setup.
    # In docker/production this is a Postgres URL (see .env.example);
    # managed-provider URLs are normalised by the validator below.
    database_url: str = "sqlite:///./quickkart.db"
    # No usable default: empty means "not set" and the validator below
    # refuses to boot (D-3). Production gets a generated secret from
    # the host (render.yaml: generateValue); local dev either sets a
    # real JWT_SECRET or opts into ALLOW_DEV_SECRET=1.
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120
    # Explicit local-development escape hatch for the JWT-secret check.
    # NEVER set this on a deployed service.
    allow_dev_secret: bool = False
    # Demo-data seeding is opt-in (red-team F-01/D-2): the seed entry
    # point creates the demo accounts (incl. a full admin with a
    # published password) only when this is explicitly true. The
    # evaluation deployment sets it in render.yaml; it must be turned
    # off once evaluation ends, and new deployments default to off.
    seed_demo_accounts: bool = False

    # Auth throttling (app/core/rate_limit.py): failed-login lockout
    # per (email, IP) pair, and a light per-IP ceiling on registration
    # attempts. In-process counters — sized for the single-process
    # demo deployment.
    login_max_failures: int = 5
    login_window_seconds: int = 900
    register_max_attempts: int = 60
    register_window_seconds: int = 3600

    # Delivery fee (real-world gap #6): a flat fee on every order,
    # waived once the ITEMS total reaches the free-delivery threshold.
    # The fee is part of the order total (and of what the customer
    # pays / a COD rider collects) but never of commission math —
    # commissions are computed on item subtotals only (see
    # app/services/pricing.py). Env: DELIVERY_FEE_FLAT,
    # FREE_DELIVERY_THRESHOLD.
    delivery_fee_flat: Decimal = Decimal("25.00")
    free_delivery_threshold: Decimal = Decimal("149.00")

    # Comma-separated browser origins allowed by CORS. The default is
    # the production frontend + local dev origins (see
    # DEFAULT_CORS_ORIGINS above); a deployment can override with the
    # CORS_ORIGINS env var.
    cors_origins: str = DEFAULT_CORS_ORIGINS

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

    @model_validator(mode="after")
    def _require_real_jwt_secret(self) -> "Settings":
        if self.jwt_secret in ("", LEGACY_DEFAULT_JWT_SECRET):
            if not self.allow_dev_secret:
                raise ValueError(
                    "JWT_SECRET is unset (or still the old placeholder). "
                    "Set JWT_SECRET to a long random value, or set "
                    "ALLOW_DEV_SECRET=1 for local development only."
                )
            print(
                "WARNING: running with a missing/placeholder JWT_SECRET "
                "because ALLOW_DEV_SECRET=1 — local development only, "
                "never deploy like this.",
                file=sys.stderr,
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if origins:
            return origins
        return [o.strip() for o in DEFAULT_CORS_ORIGINS.split(",")]


settings = Settings()
