"""Application configuration for local and deployed environments."""

import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent


def load_configuration():
    """Load local configuration without overriding runtime environment variables."""

    load_dotenv(PROJECT_ROOT / ".env", override=False)
    load_dotenv(BASE_DIR / ".env", override=False)
    load_dotenv(BASE_DIR / ".env.local", override=False)

    database_url = os.environ.get("DATABASE_URL")

    production = (
        os.environ.get("APP_ENV", "").lower() == "production"
    )

    if production:
        required = [
            "DATABASE_URL",
            "SUPABASE_URL",
            "SUPABASE_PUBLISHABLE_KEY",
            "USDA_API_KEY",
        ]

        missing = [
            key for key in required
            if not os.environ.get(key, "").strip()
        ]

        if missing:
            raise RuntimeError(
                "Missing production configuration: "
                + ", ".join(missing)
            )

        if not database_url.startswith((
            "postgres://",
            "postgresql://",
            "postgresql+psycopg://",
        )):
            raise RuntimeError(
                "Production requires a PostgreSQL database"
            )

    # Select psycopg 3 explicitly for PostgreSQL connections.
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace(
                "postgres://", "postgresql+psycopg://", 1
            )
        elif database_url.startswith("postgresql://"):
            database_url = database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )

    return {
        "SQLALCHEMY_DATABASE_URI": (
            database_url
            or f"sqlite:///{BASE_DIR / 'pantry.db'}"
        ),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SUPABASE_URL": os.environ.get("SUPABASE_URL"),
        "SUPABASE_PUBLISHABLE_KEY": os.environ.get(
            "SUPABASE_PUBLISHABLE_KEY"
        ),
        "USDA_API_KEY": os.environ.get("USDA_API_KEY"),
    }
