import zipfile

import pandas as pd
import pytest
from labor_market import config
from labor_market.acquire import oews
from labor_market.acquire.oews import _resolve_group_col, _to_num, parse_oews
from labor_market.settings import SettingsError
from tests.conftest import make_settings


def test_extract_member_picks_msa_not_bos(tmp_path, monkeypatch):
    monkeypatch.setattr(oews.config, "RAW_DIR", tmp_path)
    members = ("BOS_M2025_dl.xlsx", "MSA_M2025_dl.xlsx", "file_descriptions.xlsx")
    for nm in members:
        pd.DataFrame({"AREA": ["x"]}).to_excel(tmp_path / nm, index=False)
    zpath = tmp_path / "oesm25ma.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        for nm in members:
            zf.write(tmp_path / nm, arcname=f"oesm25ma/{nm}")
    assert oews._extract_member(zpath, prefer="MSA").name == "MSA_M2025_dl.xlsx"


def test_extract_member_national_prefers_detailed_not_4digit(tmp_path, monkeypatch):
    # nat4d (4-digit SOC aggregates) is listed FIRST; prefer="national" must skip it.
    monkeypatch.setattr(oews.config, "RAW_DIR", tmp_path)
    members = (
        "nat4d_M2025_dl.xlsx",
        "national_M2025_dl.xlsx",
        "field_descriptions.xlsx",
    )
    for nm in members:
        pd.DataFrame({"AREA": ["x"]}).to_excel(tmp_path / nm, index=False)
    zpath = tmp_path / "oesm25nat.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        for nm in members:
            zf.write(tmp_path / nm, arcname=f"oesm25nat/{nm}")
    assert (
        oews._extract_member(zpath, prefer="national").name == "national_M2025_dl.xlsx"
    )


def test_to_num_handles_suppression():
    assert _to_num("48,500") == 48500.0
    assert pd.isna(_to_num("*"))
    assert pd.isna(_to_num("#"))
    assert pd.isna(_to_num(""))
    assert _to_num("123456") == 123456.0


def test_resolve_group_col_accepts_either_name():
    assert _resolve_group_col(["AREA", "O_GROUP", "TOT_EMP"]) == "O_GROUP"
    assert _resolve_group_col(["AREA", "OCC_GROUP", "TOT_EMP"]) == "OCC_GROUP"
    with pytest.raises(ValueError):
        _resolve_group_col(["AREA", "TOT_EMP"])


def _national_fixture(path):
    pd.DataFrame(
        [
            [
                "99",
                "15-1252",
                "Software Developers",
                "detailed",
                "1500000",
                "130000",
                "120000",
                "70000",
                "95000",
                "150000",
                "190000",
            ],
            [
                "99",
                "15-0000",
                "Computer Occupations",
                "major",
                "5000000",
                "100000",
                "95000",
                "",
                "",
                "",
                "",
            ],
            [
                "99",
                "19-3094",
                "Political Scientists",
                "detailed",
                "6000",
                "*",
                "*",
                "*",
                "*",
                "*",
                "*",
            ],
        ],
        columns=[
            "AREA",
            "OCC_CODE",
            "OCC_TITLE",
            "O_GROUP",
            "TOT_EMP",
            "A_MEAN",
            "A_MEDIAN",
            "A_PCT10",
            "A_PCT25",
            "A_PCT75",
            "A_PCT90",
        ],
    ).to_excel(path, index=False)


def test_parse_national_keeps_detailed_and_flags_suppression(tmp_path):
    f = tmp_path / "nat.xlsx"
    _national_fixture(f)
    df = parse_oews(f)
    assert set(df["soc"]) == {"15-1252", "19-3094"}  # major row dropped
    dev = df[df["soc"] == "15-1252"].iloc[0]
    assert dev["a_median"] == 120000.0
    assert dev["national_suppressed"] == False
    pol = df[df["soc"] == "19-3094"].iloc[0]
    assert pd.isna(pol["a_median"])
    assert pol["national_suppressed"] == True


def _metro_fixture(path):
    pd.DataFrame(
        [
            [
                "11111",
                "15-1252",
                "Software Developers",
                "detailed",
                "60000",
                "140000",
                "135000",
                "80000",
                "105000",
                "160000",
                "200000",
                "1.8",
            ],
            [
                "22222",
                "15-1252",
                "Software Developers",
                "detailed",
                "2000",
                "120000",
                "118000",
                "70000",
                "90000",
                "140000",
                "180000",
                "1.1",
            ],
        ],
        columns=[
            "AREA",
            "OCC_CODE",
            "OCC_TITLE",
            "OCC_GROUP",
            "TOT_EMP",
            "A_MEAN",
            "A_MEDIAN",
            "A_PCT10",
            "A_PCT25",
            "A_PCT75",
            "A_PCT90",
            "LOC_QUOTIENT",
        ],
    ).to_excel(path, index=False)


def test_parse_metro_filters_to_one_metro(tmp_path):
    f = tmp_path / "ma.xlsx"
    _metro_fixture(f)
    df = parse_oews(f, metro_code="11111")
    assert list(df["soc"]) == ["15-1252"]  # only AREA 11111
    row = df.iloc[0]
    assert row["loc_quotient"] == 1.8
    assert row["metro_suppressed"] == False


def test_parse_metro_with_no_rows_raises(tmp_path):
    f = tmp_path / "ma.xlsx"
    _metro_fixture(f)
    with pytest.raises(ValueError, match="99999"):
        parse_oews(f, metro_code="99999")


def _metro_zip(raw_dir):
    """A metro zip in raw/ with four metros; AL appears in three titles or primary states."""
    rows = [
        # AREA, AREA_TITLE, PRIM_STATE
        ("11111", "Alpha, AL", "AL"),
        ("22222", "Beta, AL", "AL"),
        ("33333", "Gamma, GA", "GA"),
        ("44444", "Delta, GA-AL", "GA"),
    ]
    frame = pd.DataFrame(
        [
            [a, t, s, "15-1252", "Software Developers", "detailed", "100", "1", "1", "1", "1", "1", "1", "1.0"]
            for a, t, s in rows
        ],
        columns=["AREA", "AREA_TITLE", "PRIM_STATE", "OCC_CODE", "OCC_TITLE", "O_GROUP", "TOT_EMP",
                 "A_MEAN", "A_MEDIAN", "A_PCT10", "A_PCT25", "A_PCT75", "A_PCT90", "LOC_QUOTIENT"],
    )
    xlsx = raw_dir / "build" / "MSA_M2025_dl.xlsx"
    xlsx.parent.mkdir()
    frame.to_excel(xlsx, index=False)
    dest = raw_dir / config.OEWS_METRO_ZIP
    with zipfile.ZipFile(dest, "w") as zf:
        zf.write(xlsx, arcname="oesm25ma/MSA_M2025_dl.xlsx")
    return dest


def test_unknown_metro_lists_metros_in_state(raw_dir):
    _metro_zip(raw_dir)
    with pytest.raises(SettingsError) as e:
        oews.get_oews_metro(make_settings(state="AL", metro_code="99999"))
    msg = str(e.value)
    assert "11111" in msg and "22222" in msg and "44444" in msg  # Delta, GA-AL reaches into AL
    assert "33333" not in msg


def test_known_metro_returns_rows(raw_dir):
    _metro_zip(raw_dir)
    df = oews.get_oews_metro(make_settings(state="AL", metro_code="22222"))
    assert list(df["soc"]) == ["15-1252"]


def test_no_metro_code_downloads_nothing(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("downloaded")

    monkeypatch.setattr(oews, "download", boom)
    assert oews.get_oews_metro(make_settings(metro_code=None)) is None


def test_top_coded_metro_wage_flagged_not_suppressed(tmp_path):
    # OEWS writes "#" when a wage is above the top of its published range.
    f = tmp_path / "ma.xlsx"
    frame = pd.DataFrame(
        [["11111", "11-1011", "Chief Executives", "detailed", "500", "#", "#", "100000", "150000", "#", "#", "1.5"]],
        columns=["AREA", "OCC_CODE", "OCC_TITLE", "O_GROUP", "TOT_EMP", "A_MEAN", "A_MEDIAN",
                 "A_PCT10", "A_PCT25", "A_PCT75", "A_PCT90", "LOC_QUOTIENT"],
    )
    frame.to_excel(f, index=False)
    row = parse_oews(f, metro_code="11111").iloc[0]
    assert pd.isna(row["a_median"])
    assert row["metro_top_coded"] == True  # noqa: E712
    assert row["metro_suppressed"] == False  # noqa: E712
