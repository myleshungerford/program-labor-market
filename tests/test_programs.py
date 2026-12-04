import pandas as pd
import pytest

from labor_market import config
from labor_market.programs import build_programs_sheet, load_programs
from labor_market.settings import SettingsError


def _csv(tmp_path, rows, header="program_name,cip"):
    path = tmp_path / "programs.csv"
    body = "\n".join(f"{name},{cip}" for name, cip in rows)
    path.write_text(f"{header}\n{body}\n", encoding="utf-8")
    return path


def test_excel_mangled_cips_normalized(tmp_path):
    df = load_programs(
        _csv(tmp_path, [("Ethnic Studies", "5.0107"), ("Pol Sci", "45.1")])
    )
    assert list(df["cip"]) == ["05.0107", "45.1000"]
    assert list(df["program_name"]) == ["Ethnic Studies", "Pol Sci"]


def test_unparseable_cip_names_the_row(tmp_path):
    with pytest.raises(SettingsError, match="row 3"):
        load_programs(_csv(tmp_path, [("Economics", "45.0601"), ("X", "abc")]))


def test_three_digit_family_rejected(tmp_path):
    with pytest.raises(SettingsError, match="row 2"):
        load_programs(_csv(tmp_path, [("X", "123.4")]))


def test_missing_columns_fail(tmp_path):
    with pytest.raises(SettingsError, match="program_name,cip"):
        load_programs(_csv(tmp_path, [("Economics", "45.0601")], header="name,code"))


def test_excel_bom_and_header_case_accepted(tmp_path):
    path = tmp_path / "p.csv"
    path.write_text("﻿Program_Name,CIP\nEconomics,45.0601\n", encoding="utf-8")
    assert list(load_programs(path)["cip"]) == ["45.0601"]


def test_shipped_example_loads():
    df = load_programs(config.PROJECT_ROOT / "programs.example.csv")
    assert len(df) == 3


def test_programs_sheet_joins_summary_and_flags_unmatched():
    programs = pd.DataFrame(
        {
            "program_name": ["Economics", "Liberal Studies"],
            "cip": ["45.0601", "24.0101"],
        }
    )
    summary = pd.DataFrame(
        {
            "cip": ["45.0601", "24.0101"],
            "cip_title": [
                "Economics, General",
                "Liberal Arts and Sciences/Liberal Studies",
            ],
            "awards": [30, 0],
            "cip_in_ipeds_completions": [True, False],
            "soc_match": [True, False],
            "wtd_median_wage_national": [110000.0, pd.NA],
        }
    )
    out = build_programs_sheet(programs, summary)
    assert list(out.columns[:4]) == ["program_name", "cip", "cip_title", "awards"]
    econ = out[out["program_name"] == "Economics"].iloc[0]
    assert econ["wtd_median_wage_national"] == 110000.0 and econ["note"] == ""
    lib = out[out["program_name"] == "Liberal Studies"].iloc[0]
    assert "No occupations matched" in lib["note"]
    assert "No first-major bachelor's awards" in lib["note"]


def test_windows_excel_encoding_accepted(tmp_path):
    path = tmp_path / "p.csv"
    path.write_bytes("program_name,cip\nWomen\u2019s Studies,05.0207\n".encode("cp1252"))
    assert list(load_programs(path)["program_name"]) == ["Women\u2019s Studies"]
