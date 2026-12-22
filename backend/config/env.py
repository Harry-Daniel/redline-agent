"""Reads settings from the environment, and stops start-up on a bad value."""
import os

from django.core.exceptions import ImproperlyConfigured

SECRET_KEY_PLACEHOLDER = "replace-with-your-own-generated-key"


def env_bool(name, default):
    """Only "true" or "false". A typo must not quietly turn a safety setting off."""
    value = os.environ.get(name)
    if value is None:
        return default
    if value not in ("true", "false"):
        raise ImproperlyConfigured(f'{name} must be exactly "true" or "false", not "{value}".')
    return value == "true"


def env_list(name, default):
    """A comma-separated list. Unset or empty means `default`."""
    items = [item.strip() for item in os.environ.get(name, "").split(",")]
    return [item for item in items if item] or default


def secret_key():
    value = os.environ.get("SECRET_KEY", "").strip()
    if not value or value == SECRET_KEY_PLACEHOLDER:
        raise ImproperlyConfigured(
            "SECRET_KEY is not set. Generate one with\n"
            '  uv run python -c "import secrets; print(secrets.token_urlsafe(50))"\n'
            "and add it to backend/.env as SECRET_KEY=<the key>."
        )
    return value
