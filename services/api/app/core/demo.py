"""Demo/test account identification.

The seeded demo accounts are the ONLY accounts allowed to use the
instant 'test' payment method (see docs/PAYMENTS.md). They are
identified by their exact email addresses — the set below must match
the accounts created in app/seed/seed_data.py.

Why an exact set and not the whole @demo.in domain: registration is
open, so a domain rule would let anyone mint a "demo" account by
registering a fresh @demo.in address. The five seeded addresses are
created at boot (seed runs before the server serves traffic) and the
email column is unique, so they can never be re-registered by someone
else.
"""

DEMO_USER_EMAILS = frozenset(
    {
        "admin@demo.in",
        "customer@demo.in",
        "vendor@demo.in",
        "vendor2@demo.in",
        "vendor3@demo.in",
        "rider@demo.in",
        "rider2@demo.in",
    }
)


def is_demo_email(email: str | None) -> bool:
    return bool(email) and email.strip().lower() in DEMO_USER_EMAILS


def is_demo_user(user) -> bool:
    """True for the seeded demo/test accounts (any role)."""
    return is_demo_email(getattr(user, "email", None))
