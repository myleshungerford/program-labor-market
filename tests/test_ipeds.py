import zipfile

import pandas as pd
import pytest

from labor_market import config
from labor_market.acquire.ipeds import get_completions, parse_completions
from labor_market.settings import SettingsError
from tests.conftest import make_settings

_ROWS = [
    # unitid, cipcode, majornum, awlevel, ctotalt
    [123456, "11.0701", 1, 5, 42],  # keep: CS bachelor's first major
    [123456, "45.0601", 1, 5, 30],  # keep: Economics
    [123456, "11.0701", 2, 5, 5],  # drop: second major
    [123456, "45.1001", 1, 3, 10],  # drop: not bachelor's (awlevel 3)
    [123456, "99", 1, 5, 999],  # drop: grand total CIP
    [123456, "26.0101", 1, 5, 0],  # drop: zero awards
    [999999, "11.0701", 1, 5, 88],  # drop: other institution
]
_COLS = ["UNITID", "CIPCODE", "MAJORNUM", "AWLEVEL", "CTOTALT"]


def _fixture(path):
    pd.DataFrame(_ROWS, columns=_COLS).to_csv(path, index=False)


def _fixture_zip(raw_dir, *, revised_rows=None):
    """A completions zip in raw/, so get_completions finds it without downloading."""
    dest = raw_dir / f"{config.IPEDS_COMPLETIONS_FILE}.zip"
    with zipfile.ZipFile(dest, "w") as zf:
        zf.writestr(
            "c2023_a.csv", pd.DataFrame(_ROWS, columns=_COLS).to_csv(index=False)
        )
        if revised_rows is not None:
            zf.writestr(
                "c2023_a_rv.csv",
                pd.DataFrame(revised_rows, columns=_COLS).to_csv(index=False),
            )
    return dest


def test_parse_filters_to_school_bachelors_first_major(tmp_path):
    f = tmp_path / "c.csv"
    _fixture(f)
    df = parse_completions(f, 123456)
    assert set(df.columns) == {"cip", "awards"}
    assert sorted(df["cip"]) == ["11.0701", "45.0601"]
    assert int(df[df["cip"] == "11.0701"]["awards"].iloc[0]) == 42


def test_unknown_unitid_stops_with_plain_message(raw_dir):
    _fixture_zip(raw_dir)
    with pytest.raises(
        SettingsError, match="No first-major bachelor's awards for UnitID 555555"
    ):
        get_completions(make_settings(unitid=555555))


def test_revised_file_preferred(raw_dir):
    _fixture_zip(raw_dir, revised_rows=[[123456, "11.0701", 1, 5, 50]])
    df = get_completions(make_settings(unitid=123456))
    assert list(df["cip"]) == ["11.0701"]
    assert int(df["awards"].iloc[0]) == 50
