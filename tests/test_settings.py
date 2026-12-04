import shutil

import pytest

from labor_market import config
from labor_market.settings import (
    PLACEHOLDER_EMAIL,
    SettingsError,
    load_settings,
)

_VALID = {
    "contact_email": "ir@example.edu",
    "unitid": 123456,
    "state": "VA",
    "metro_code": "",
    "programs_file": "",
}


def _write(tmp_path, **overrides):
    values = {**_VALID, **overrides}
    lines = []
    for key, value in values.items():
        lines.append(
            f"{key} = {value}" if isinstance(value, int) else f'{key} = "{value}"'
        )
    path = tmp_path / "settings.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_missing_file_says_copy_the_example(tmp_path):
    with pytest.raises(SettingsError, match="settings.example.toml"):
        load_settings(tmp_path / "settings.toml")


def test_shipped_example_stops_on_placeholder_email(tmp_path):
    # The example file exactly as shipped must never reach a download.
    copy = tmp_path / "settings.toml"
    shutil.copy(config.PROJECT_ROOT / "settings.example.toml", copy)
    with pytest.raises(SettingsError, match="contact email"):
        load_settings(copy)


def test_placeholder_email_stops(tmp_path):
    with pytest.raises(SettingsError, match="contact email"):
        load_settings(_write(tmp_path, contact_email=PLACEHOLDER_EMAIL))


def test_malformed_email_stops(tmp_path):
    with pytest.raises(SettingsError, match="contact email"):
        load_settings(_write(tmp_path, contact_email="not-an-email"))


def test_missing_unitid_stops(tmp_path):
    with pytest.raises(SettingsError, match="unitid"):
        load_settings(_write(tmp_path, unitid=0))


def test_bad_state_rejected(tmp_path):
    with pytest.raises(SettingsError, match="state"):
        load_settings(_write(tmp_path, state="XX"))


def test_metro_code_must_be_five_digits(tmp_path):
    with pytest.raises(SettingsError, match="metro_code"):
        load_settings(_write(tmp_path, metro_code="4790"))


def test_blank_metro_means_none(tmp_path):
    assert load_settings(_write(tmp_path, metro_code="")).metro_code is None


def test_valid_settings(tmp_path):
    s = load_settings(
        _write(
            tmp_path,
            contact_email="ir@example.edu",
            unitid=123456,
            state="al",
            metro_code="11111",
        )
    )
    assert s.unitid == 123456
    assert s.state == "AL" and s.state_fips == "01"
    assert s.metro_code == "11111"
    assert s.programs_file is None
    assert s.user_agent == "program-labor-market (contact: ir@example.edu)"


def test_unitid_as_quoted_digits_accepted(tmp_path):
    assert load_settings(_write(tmp_path, unitid="123456")).unitid == 123456


def test_programs_file_must_exist(tmp_path):
    with pytest.raises(SettingsError, match="programs_file"):
        load_settings(_write(tmp_path, programs_file="nope.csv"))


def test_programs_file_resolves_next_to_settings(tmp_path):
    (tmp_path / "programs.csv").write_text("program_name,cip\n", encoding="utf-8")
    s = load_settings(_write(tmp_path, programs_file="programs.csv"))
    assert s.programs_file == tmp_path / "programs.csv"


def test_every_state_code_has_two_digit_fips():
    assert len(config.STATE_FIPS) == 54  # 50 states + DC + PR + GU + VI
    assert all(len(f) == 2 and f.isdigit() for f in config.STATE_FIPS.values())
    assert config.STATE_FIPS["HI"] == "15" and config.STATE_FIPS["VA"] == "51"


def test_byte_order_mark_from_windows_tools_accepted(tmp_path):
    path = _write(tmp_path)
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())  # PowerShell 5.1 Set-Content -Encoding utf8
    assert load_settings(path).unitid == 123456
