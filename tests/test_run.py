"""End-to-end runs with every download replaced by small fixture tables (no network)."""

import datetime as dt

import pandas as pd
import pytest
from openpyxl import load_workbook

from labor_market import config, run
from labor_market.acquire import (
    crosswalk,
    downloader,
    ipeds,
    oews,
    projections,
    state_proj,
)
from labor_market.acquire.state_proj import StateProjections
from labor_market.settings import PLACEHOLDER_EMAIL, SettingsError


def _settings_file(
    tmp_path, *, email="ir@example.edu", state="VA", metro="11111", programs=""
):
    path = tmp_path / "settings.toml"
    path.write_text(
        f'contact_email = "{email}"\nunitid = 123456\nstate = "{state}"\n'
        f'metro_code = "{metro}"\nprograms_file = "{programs}"\n',
        encoding="utf-8",
    )
    return path


@pytest.fixture
def offline(tmp_path, monkeypatch):
    for name in ("RAW_DIR", "OUTPUT_DIR", "LOG_DIR"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    cw = pd.DataFrame(
        {
            "cip": ["45.0601", "45.0601", "50.0301"],
            "cip_title": ["Economics, General", "Economics, General", "Dance, General"],
            "soc": ["19-3011", "11-1021", "27-2032"],
            "soc_title": [
                "Economists",
                "General and Operations Managers",
                "Choreographers",
            ],
        }
    )
    nat = pd.DataFrame(
        {
            "soc": ["19-3011", "11-1021", "27-2032"],
            "tot_emp": [20000.0, 3000000.0, 5000.0],
            "a_median": [120000.0, 100000.0, 50000.0],
        }
    )
    metro = pd.DataFrame(
        {
            "soc": ["19-3011"],
            "tot_emp": [900.0],
            "a_median": [140000.0],
            "loc_quotient": [3.0],
            "metro_suppressed": [False],
            "metro_top_coded": [False],
        }
    )
    proj = pd.DataFrame(
        {
            "soc": ["19-3011", "11-1021", "27-2032"],
            "change_pct": [5.0, 3.0, 1.0],
            "annual_openings": [1200.0, 300000.0, 500.0],
            "entry_education": [
                "Master's degree",
                "Bachelor's degree",
                "High school diploma or equivalent",
            ],
        }
    )
    state = StateProjections(
        data=pd.DataFrame({"soc": ["19-3011"], "state_change_pct": [7.5]}),
        years=("2022", "2032"),
        published=True,
        row_count=2,
    )
    monkeypatch.setattr(crosswalk, "get_crosswalk", lambda s, force=False: cw)
    monkeypatch.setattr(
        ipeds,
        "get_completions",
        lambda s, force=False: pd.DataFrame({"cip": ["45.0601"], "awards": [30]}),
    )
    monkeypatch.setattr(oews, "get_oews_national", lambda s, force=False: nat)
    monkeypatch.setattr(
        oews, "get_oews_metro", lambda s, force=False: metro if s.metro_code else None
    )
    monkeypatch.setattr(
        projections, "get_projections", lambda s, force=False: (proj, (2025, 2035))
    )
    monkeypatch.setattr(
        state_proj, "get_state_projections", lambda s, force=False: state
    )
    return tmp_path


def _headers(ws):
    return [c.value for c in ws[1]]


def test_end_to_end_offline(offline):
    (offline / "programs.csv").write_text(
        "program_name,cip\nEconomics,45.0601\nDance,50.0301\n", encoding="utf-8"
    )
    out = run.main(
        ["--settings", str(_settings_file(offline, programs="programs.csv"))]
    )
    assert out.name == f"labor_market_123456_{dt.date.today().isoformat()}.xlsx"
    wb = load_workbook(out)
    assert wb.sheetnames == [
        "Summary",
        "Programs",
        "Detail",
        "Crosswalk Reference",
        "Methodology",
    ]
    assert {
        "awards_2022_23",
        "wtd_growth_pct_national_2025_35",
        "wtd_metro_median_wage",
    } <= set(_headers(wb["Summary"]))
    assert {"nat_growth_pct_2025_35", "va_growth_pct_2022_32", "metro_median"} <= set(
        _headers(wb["Detail"])
    )
    programs = pd.read_excel(out, sheet_name="Programs")
    dance = programs[programs["program_name"] == "Dance"].iloc[0]
    assert dance["awards_2022_23"] == 0  # programs-file CIP kept with zero awards
    assert "No first-major bachelor's awards" in dance["note"]
    summary = pd.read_excel(out, sheet_name="Summary")
    cips = summary["cip"].astype(str)
    assert set(cips[cips.str.match(r"^\d{2}\.\d{4}$")]) == {
        "45.0601",
        "50.0301",
    }  # caveat row sits below


def test_placeholder_email_makes_no_request(offline, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a download was attempted")

    for module, fn in (
        (crosswalk, "get_crosswalk"),
        (ipeds, "get_completions"),
        (oews, "get_oews_national"),
        (oews, "get_oews_metro"),
        (projections, "get_projections"),
        (state_proj, "get_state_projections"),
    ):
        monkeypatch.setattr(module, fn, boom)
    monkeypatch.setattr(downloader.requests, "get", boom)
    with pytest.raises(SettingsError, match="contact email"):
        run.main(["--settings", str(_settings_file(offline, email=PLACEHOLDER_EMAIL))])


def test_hawaii_run_has_no_state_column_and_says_why(offline, monkeypatch):
    unpublished = StateProjections(
        data=pd.DataFrame(columns=["soc", "state_change_pct"]),
        years=None,
        published=False,
        row_count=0,
    )
    monkeypatch.setattr(
        state_proj, "get_state_projections", lambda s, force=False: unpublished
    )
    out = run.main(["--settings", str(_settings_file(offline, state="HI", metro=""))])
    wb = load_workbook(out)
    assert wb.sheetnames == ["Summary", "Detail", "Crosswalk Reference", "Methodology"]
    detail_headers = _headers(wb["Detail"])
    assert not any(h.startswith("hi_growth") for h in detail_headers)
    assert "metro_median" not in detail_headers
    meth = " ".join(str(c.value) for row in wb["Methodology"].iter_rows() for c in row)
    assert "not published for HI" in meth


def test_program_cip_missing_from_crosswalk_is_flagged(offline):
    # Not a stop: some valid CIP codes (49.0109 in C2023_A) are absent from the crosswalk.
    (offline / "programs.csv").write_text(
        "program_name,cip\nEconomics,45.0699\n", encoding="utf-8"
    )
    out = run.main(
        ["--settings", str(_settings_file(offline, programs="programs.csv"))]
    )
    note = pd.read_excel(out, sheet_name="Programs")["note"].iloc[0]
    assert "not in the CIP-SOC crosswalk" in note and "typo" in note


def test_bad_programs_file_stops_before_any_download(offline, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a download was attempted")

    monkeypatch.setattr(crosswalk, "get_crosswalk", boom)
    (offline / "programs.csv").write_text("program_name,cip\nX,abc\n", encoding="utf-8")
    with pytest.raises(SettingsError, match="row 2"):
        run.main(["--settings", str(_settings_file(offline, programs="programs.csv"))])


def test_workbook_open_in_excel_gives_plain_message(offline, monkeypatch):
    def locked(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(run, "write_workbook", locked)
    with pytest.raises(RuntimeError, match="open in Excel"):
        run.main(["--settings", str(_settings_file(offline))])
