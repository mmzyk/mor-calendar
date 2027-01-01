"""Resolve individual settings from the environment, TOML and Python defaults."""
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


DEFAULT_FILE = Path(__file__).resolve().parent.parent / "config.toml"


@dataclass(frozen=True)
class Config:
    tables: dict

    def value(self, key: str, env: str, default):
        if env in os.environ:
            return os.environ[env]
        section, field = key.split(".")
        table = self.tables.get(section, {})
        if not isinstance(table, dict):
            raise ValueError(f"Expected a [{section}] table in the configuration")
        return table.get(field, default)

    def text(self, key: str, env: str, default: str, *, allow_empty=False) -> str:
        value = self.value(key, env, default)
        if not isinstance(value, str) or (not allow_empty and not value.strip()):
            raise ValueError(f"{key} ({env}) must be a string" + ("" if allow_empty else " with content"))
        return value

    def boolean(self, key: str, env: str, default: bool) -> bool:
        # The original SAVE_CSV variable treats all other strings as disabled.
        if env == "SAVE_CSV" and env in os.environ:
            return os.environ[env].lower() in ("1", "true", "yes")
        value = self.value(key, env, default)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            word = value.strip().lower()
            if word in ("1", "yes", "true"):
                return True
            if word in ("0", "no", "false", ""):
                return False
        raise ValueError(f"{key} ({env}) expects true/false, yes/no or 1/0")

    def integer(self, key: str, env: str, default: int, *, maximum=None) -> int:
        value = self.value(key, env, default)
        if isinstance(value, str) and value.strip().isdecimal():
            value = int(value)
        if type(value) is not int or value < 0 or (maximum is not None and value > maximum):
            limit = f" up to {maximum}" if maximum is not None else ""
            raise ValueError(f"{key} ({env}) expects a non-negative integer{limit}")
        return value

    def groups(self, default: list[str]) -> list[str]:
        value = self.value("groups.core", "CORE_GROUPS", default)
        if isinstance(value, str) and "CORE_GROUPS" in os.environ:
            value = value.split(",") if value.strip() else []
        if not isinstance(value, list) or any(not isinstance(g, str) or not g.strip() for g in value):
            raise ValueError("groups.core (CORE_GROUPS) expects a list of non-empty group names")
        return [g.strip() for g in value]

    def timezone(self) -> str:
        name = self.text("team.timezone", "TEAM_TIMEZONE", "America/New_York")
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Unknown team.timezone (TEAM_TIMEZONE): {name}") from exc
        return name

    def navigation_url(self, field: str, default: str) -> str:
        url = self.text(f"navigation.{field}", field.upper(), default)
        parsed = urlsplit(url)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ValueError(f"navigation.{field} ({field.upper()}) expects an HTTP or HTTPS URL")
        return url

    def display_date(self) -> str:
        value = self.value("display.date", "DISPLAY_DATE", "")
        if type(value) is date:
            return value.isoformat()
        if not isinstance(value, str):
            raise ValueError("display.date (DISPLAY_DATE) expects a date or string")
        return value.strip()


def load_config() -> Config:
    selected = os.environ.get("CONFIG_FILE")
    path = Path(selected) if selected else DEFAULT_FILE
    if not selected and not path.exists():
        return Config({})
    try:
        with path.open("rb") as file:
            return Config(tomllib.load(file))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Cannot load configuration from {path}: {exc}") from exc
