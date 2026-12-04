import pytest

from labor_market import config
from labor_market.settings import Settings


def make_settings(**overrides) -> Settings:
    values = {
        "contact_email": "ir@example.edu",
        "unitid": 123456,
        "state": "VA",
        "metro_code": None,
        "programs_file": None,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def settings():
    return make_settings()


@pytest.fixture
def raw_dir(tmp_path, monkeypatch):
    """Point every download at a temporary raw/ folder."""
    d = tmp_path / "raw"
    d.mkdir()
    monkeypatch.setattr(config, "RAW_DIR", d)
    return d
