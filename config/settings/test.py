import os

# Set before base.py is imported so environ.Env.read_env() does not overwrite these.
os.environ.setdefault("SECRET_KEY", "django-insecure-test-key-not-for-production")
os.environ.setdefault("DATABASE_URL", "sqlite:///test_banking.db")

from .base import *  # noqa: F401, F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Suppress logging noise during tests
LOGGING["root"]["level"] = "CRITICAL"  # noqa: F405
