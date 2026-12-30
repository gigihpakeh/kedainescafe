from pathlib import Path

import pytest

from app.config import ENV_NAMES, ConfigError, load_settings

ROOT = Path(__file__).parent.parent
KEY = "k" * 32


def test_defaults():
    settings = load_settings({"API_KEYS": f"web:{KEY}"})
    assert (settings.auth_mode, settings.rate_limit, settings.upstream_timeout) == ("key", 30, 20)


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"AUTH_MODE": "open"},
        {"API_KEYS": "web:short"},
        {"API_KEYS": KEY},
        {"API_KEYS": f"web:{KEY},web:{'x' * 32}"},
        {"AUTH_MODE": "public", "RATE_LIMIT": "many"},
        {"AUTH_MODE": "public", "ALLOWED_IPS": "nowhere"},
        {"AUTH_MODE": "public", "CORS_ORIGINS": "example.com"},
        {"AUTH_MODE": "public", "TRUST_PROXY": "yes"},
    ],
)
def test_invalid(env):
    with pytest.raises(ConfigError) as error:
        load_settings(env)
    assert KEY not in str(error.value)


def test_env_example():
    """The example must work as is under systemd, which keeps trailing comments."""
    env = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, _, value = line.partition("=")
            env[name] = value
    assert set(env) == set(ENV_NAMES)
    load_settings({**env, "API_KEYS": f"web:{KEY}"})
