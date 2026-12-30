"""Reads and validates the configuration from environment variables."""

import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

ENV_NAMES = (
    "AUTH_MODE",
    "API_KEYS",
    "RATE_LIMIT",
    "RATE_LIMIT_WINDOW",
    "ALLOWED_IPS",
    "TRUST_PROXY",
    "CORS_ORIGINS",
    "UPSTREAM_TIMEOUT",
)
MIN_KEY_LENGTH = 32
_KEY_NAME = re.compile(r"[A-Za-z0-9_-]+")
_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(:\d{1,5})?")

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


class ConfigError(ValueError):
    """Invalid configuration. The message must never contain an API key."""


@dataclass(frozen=True)
class Settings:
    auth_mode: str = "key"
    api_keys: Mapping[str, str] = field(default_factory=dict, repr=False)
    rate_limit: int = 30
    rate_limit_window: int = 60
    allowed_ips: tuple[IPNetwork, ...] = ()
    trust_proxy: bool = False
    cors_origins: tuple[str, ...] = ()
    upstream_timeout: int = 20


def _integer(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number.") from None
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}.")
    return value


def _boolean(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return default
    if raw not in ("true", "false"):
        raise ConfigError(f"{name} must be true or false.")
    return raw == "true"


def _api_keys(raw: str) -> dict[str, str]:
    keys: dict[str, str] = {}
    entries = [entry.strip() for entry in raw.split(",") if entry.strip()]
    for number, entry in enumerate(entries, start=1):
        name, separator, key = (part.strip() for part in entry.partition(":"))
        if not separator or not _KEY_NAME.fullmatch(name):
            raise ConfigError(
                f"Entry {number} of API_KEYS must look like name:key. "
                "A name may only contain letters, digits, _ and -."
            )
        if len(key) < MIN_KEY_LENGTH:
            raise ConfigError(
                f"Key '{name}' in API_KEYS is too short, "
                f"the minimum is {MIN_KEY_LENGTH} characters."
            )
        if not key.isascii() or not key.isprintable() or " " in key:
            raise ConfigError(f"Key '{name}' in API_KEYS contains unsupported characters.")
        if name in keys:
            raise ConfigError(f"Name '{name}' is used more than once in API_KEYS.")
        if key in keys.values():
            raise ConfigError(f"Key '{name}' in API_KEYS duplicates another key.")
        keys[name] = key
    return keys


def _networks(raw: str) -> tuple[IPNetwork, ...]:
    networks = []
    for entry in (part.strip() for part in raw.split(",")):
        if not entry:
            continue
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            raise ConfigError(f"ALLOWED_IPS contains an invalid value: {entry}") from None
    return tuple(networks)


def _origins(raw: str) -> tuple[str, ...]:
    origins = [part.strip().lower().rstrip("/") for part in raw.split(",") if part.strip()]
    if "*" in origins:
        if len(origins) > 1:
            raise ConfigError("CORS_ORIGINS with * cannot be combined with other origins.")
        return ("*",)
    for origin in origins:
        if not _ORIGIN.fullmatch(origin):
            raise ConfigError(
                f"CORS_ORIGINS contains an invalid value: {origin}. "
                "A valid example: https://example.com"
            )
    return tuple(origins)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env

    auth_mode = env.get("AUTH_MODE", "").strip().lower() or "key"
    if auth_mode not in ("key", "public"):
        raise ConfigError("AUTH_MODE must be key or public.")

    api_keys = _api_keys(env.get("API_KEYS", ""))
    if auth_mode == "key" and not api_keys:
        raise ConfigError("API_KEYS is empty. Set it to name:key, or use AUTH_MODE=public.")

    return Settings(
        auth_mode=auth_mode,
        api_keys=api_keys,
        rate_limit=_integer(env, "RATE_LIMIT", 30, 0, 1_000_000),
        rate_limit_window=_integer(env, "RATE_LIMIT_WINDOW", 60, 1, 86_400),
        allowed_ips=_networks(env.get("ALLOWED_IPS", "")),
        trust_proxy=_boolean(env, "TRUST_PROXY", default=os.environ.get("VERCEL") == "1"),
        cors_origins=_origins(env.get("CORS_ORIGINS", "")),
        upstream_timeout=_integer(env, "UPSTREAM_TIMEOUT", 20, 1, 120),
    )
