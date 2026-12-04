"""Read and check your school's settings.toml before anything is downloaded."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from labor_market import config

PLACEHOLDER_EMAIL = "your.email@your-school.edu"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_METRO_RE = re.compile(r"^\d{5}$")


class SettingsError(ValueError):
    """A setting is missing or wrong. The message says how to fix it."""


@dataclass(frozen=True)
class Settings:
    contact_email: str
    unitid: int
    state: str
    metro_code: str | None
    programs_file: Path | None

    @property
    def user_agent(self) -> str:
        """Sent to BLS only (see config.PLAIN_USER_AGENT for the other sources)."""
        return f"program-labor-market (contact: {self.contact_email})"

    @property
    def state_fips(self) -> str:
        return config.STATE_FIPS[self.state]


def _text(raw: dict, key: str) -> str:
    value = raw.get(key, "")
    return "" if value is None else str(value).strip()


def load_settings(path: Path | None = None) -> Settings:
    path = Path(path) if path else config.PROJECT_ROOT / "settings.toml"
    if not path.exists():
        raise SettingsError(
            f"{path} not found. Copy settings.example.toml to settings.toml "
            "and fill in your school's values."
        )
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8-sig"))  # tolerate a BOM
    except tomllib.TOMLDecodeError as exc:
        raise SettingsError(f"{path.name} could not be read: {exc}") from exc

    email = _text(raw, "contact_email")
    if email == PLACEHOLDER_EMAIL or not _EMAIL_RE.match(email):
        raise SettingsError(
            "Put your contact email in settings.toml (contact_email). "
            "BLS refuses some downloads without one."
        )

    unitid_text = _text(raw, "unitid")
    if not unitid_text.isdigit() or int(unitid_text) == 0:
        raise SettingsError(
            "Put your school's IPEDS UnitID in settings.toml (unitid). Find it in "
            "College Navigator (https://nces.ed.gov/collegenavigator/), listed as 'IPEDS ID'."
        )

    state = _text(raw, "state").upper()
    if state not in config.STATE_FIPS:
        raise SettingsError(
            f"settings.toml state {state!r} is not a US state or territory postal "
            "code. Use two letters, for example 'OH'."
        )

    metro = _text(raw, "metro_code")
    if metro and not _METRO_RE.match(metro):
        raise SettingsError(
            f'settings.toml metro_code {metro!r} must be five digits, or "" to skip '
            "metro wages."
        )

    programs_text = _text(raw, "programs_file")
    programs = None
    if programs_text:
        programs = Path(programs_text)
        if not programs.is_absolute():
            programs = path.parent / programs
        if not programs.exists():
            raise SettingsError(f"settings.toml programs_file not found: {programs}")

    return Settings(
        contact_email=email,
        unitid=int(unitid_text),
        state=state,
        metro_code=metro or None,
        programs_file=programs,
    )
