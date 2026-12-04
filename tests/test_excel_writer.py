import pandas as pd
from openpyxl import load_workbook

from labor_market.excel_writer import display_rename, write_workbook


def _rename(state_years=("2022", "2032")):
    return display_rename(
        award_year="2022-23",
        nat_years=(2025, 2035),
        state="VA",
        state_years=state_years,
    )


def test_display_rename_labels_vintages():
    r = _rename()
    assert r["awards"] == "awards_2022_23"
    assert r["nat_growth_pct"] == "nat_growth_pct_2025_35"
    assert r["wtd_growth_pct_national"] == "wtd_growth_pct_national_2025_35"
    assert r["state_growth_pct"] == "va_growth_pct_2022_32"
    assert r["total_annual_openings"] == "total_annual_openings_addressable"
    assert "state_growth_pct" not in _rename(state_years=None)


def test_workbook_sheets_headers_and_caveat(tmp_path):
    summary = pd.DataFrame(
        {
            "cip": ["11.0701"],
            "awards": [42],
            "wtd_growth_pct_national": [13.0],
            "total_annual_openings": [550.0],
            "wtd_median_wage_national": [105000.0],
        }
    )
    detail = pd.DataFrame(
        {
            "cip": ["11.0701"],
            "awards": [42],
            "soc": ["15-1252"],
            "nat_growth_pct": [13.3],
            "state_growth_pct": [10.0],
        }
    )
    out = write_workbook(
        {
            "Summary": summary,
            "Detail": detail,
            "Crosswalk Reference": pd.DataFrame({"cip": ["11.0701"]}),
        },
        [("OEWS", "May 2025")],
        _rename(),
        tmp_path / "wb.xlsx",
    )
    wb = load_workbook(out)
    assert wb.sheetnames == ["Summary", "Detail", "Crosswalk Reference", "Methodology"]
    summ_headers = [c.value for c in wb["Summary"][1]]
    assert {
        "awards_2022_23",
        "wtd_growth_pct_national_2025_35",
        "total_annual_openings_addressable",
    } <= set(summ_headers)
    det_headers = [c.value for c in wb["Detail"][1]]
    assert {"nat_growth_pct_2025_35", "va_growth_pct_2022_32"} <= set(det_headers)
    summ_cells = [c.value for row in wb["Summary"].iter_rows() for c in row if c.value]
    assert any("addressable" in str(v) and "not openings" in str(v) for v in summ_cells)
    meth = [c.value for row in wb["Methodology"].iter_rows() for c in row]
    assert "OEWS" in meth


def test_text_that_looks_like_a_formula_stays_text(tmp_path):
    # A program name or downloaded title starting with "=" must not run in Excel.
    bad = '=HYPERLINK("https://example.invalid","click")'
    out = write_workbook(
        {"Programs": pd.DataFrame({"program_name": [bad], "cip": ["45.0601"]})},
        [("Generated", "today")],
        {},
        tmp_path / "w.xlsx",
    )
    cell = load_workbook(out)["Programs"]["A2"]
    assert cell.data_type == "s" and cell.value == bad
