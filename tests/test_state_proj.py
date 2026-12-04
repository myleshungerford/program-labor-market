import json

import pandas as pd
import pytest

from labor_market.acquire import state_proj
from labor_market.acquire.state_proj import (
    DataChangedError,
    check_baseline,
    parse_state,
)
from tests.conftest import make_settings


def _bulk(rows=None):
    """Projections Central bulk-CSV layout: unpadded stfips, SOC under 'code',
    a 00-0000 total row per state, and a United States block under stfips 0."""
    rows = rows or [
        ("1", "Alabama", "00-0000", "2022", "2032", "4.0"),
        ("1", "Alabama", "15-1252", "2022", "2032", "19.6"),
        ("11", "District of Columbia", "00-0000", "2022", "2032", "3.1"),
        ("11", "District of Columbia", "15-1252", "2022", "2032", "21.0"),
        ("51", "Virginia", "00-0000", "2022", "2032", "5.0"),
        ("51", "Virginia", "15-1252", "2022", "2032", "21.4"),
        ("0", " United States", "00-0000", "2022", "2032", "3.0"),
    ]
    return pd.DataFrame(
        rows,
        columns=["stfips", "areaname", "code", "baseyear", "projyear", "percentchange"],
    )


def test_leading_zero_fips_matches():
    sp = parse_state(_bulk(), "01")
    assert sp.published
    assert sp.data.loc[sp.data["soc"] == "15-1252", "state_change_pct"].iloc[0] == 19.6


def test_missing_state_is_not_published():
    sp = parse_state(_bulk(), "15")  # Hawaii
    assert not sp.published
    assert sp.data.empty and list(sp.data.columns) == ["soc", "state_change_pct"]
    assert sp.years is None


def test_total_row_dropped_and_values_parsed():
    sp = parse_state(_bulk(), "51")
    assert list(sp.data["soc"]) == ["15-1252"]
    assert sp.data["state_change_pct"].iloc[0] == 21.4
    assert sp.years == ("2022", "2032")
    assert sp.row_count == 2  # counts the 00-0000 total row, like the file


def test_two_vintages_for_one_state_fails():
    rows = [
        ("51", "Virginia", "00-0000", "2022", "2032", "5.0"),
        ("51", "Virginia", "15-1252", "2024", "2034", "21.4"),
    ]
    with pytest.raises(ValueError, match="year"):
        parse_state(_bulk(rows), "51")


def test_missing_total_row_fails():
    rows = [("51", "Virginia", "15-1252", "2022", "2032", "21.4")]
    with pytest.raises(ValueError, match="00-0000"):
        parse_state(_bulk(rows), "51")


def test_baseline_written_then_enforced(tmp_path):
    p = tmp_path / "b.json"
    check_baseline(p, "51", 741, ("2022", "2032"))  # first run writes
    assert json.loads(p.read_text())["51"] == {
        "row_count": 741,
        "years": ["2022", "2032"],
    }
    check_baseline(p, "51", 741, ("2022", "2032"))  # same data passes
    with pytest.raises(DataChangedError, match="row count"):
        check_baseline(p, "51", 640, ("2022", "2032"))
    with pytest.raises(DataChangedError, match="years"):
        check_baseline(p, "51", 741, ("2024", "2034"))


def test_baseline_keeps_each_state_separately(tmp_path):
    p = tmp_path / "b.json"
    check_baseline(p, "51", 741, ("2022", "2032"))
    check_baseline(p, "11", 442, ("2022", "2032"))  # a different state is a first run
    assert set(json.loads(p.read_text())) == {"51", "11"}


def test_get_state_projections_skips_baseline_when_unpublished(raw_dir):
    _bulk().to_csv(raw_dir / "projections_central_longterm.csv", index=False)
    sp = state_proj.get_state_projections(make_settings(state="HI"))
    assert not sp.published
    assert not (raw_dir / "state_projections_baseline.json").exists()


def test_get_state_projections_enforces_baseline(raw_dir):
    _bulk().to_csv(raw_dir / "projections_central_longterm.csv", index=False)
    (raw_dir / "state_projections_baseline.json").write_text(
        json.dumps({"51": {"row_count": 999, "years": ["2022", "2032"]}})
    )
    with pytest.raises(DataChangedError):
        state_proj.get_state_projections(make_settings(state="VA"))
