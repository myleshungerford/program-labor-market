import pandas as pd
import pytest

from labor_market.acquire.projections import parse_projections


def _fixture(path, base=2024, proj=2034, *, both_years=True):
    # Mirror the real BLS workbook: data on sheet "Table 1.2" with a title row above
    # the header, an "Occupation type" column (Line item = detailed, Summary = aggregate),
    # and employment and openings reported in thousands.
    span = f"{base}-{str(proj)[2:]}"
    columns = {
        f"{base} National Employment Matrix title": [
            "Total, all occupations",
            "Software Developers",
            "Political Scientists",
            "Computer Occupations",
        ],
        f"{base} National Employment Matrix code": [
            "00-0000",
            "15-1252",
            "19-3094",
            "15-1200",
        ],
        "Occupation type": ["Summary", "Line item", "Line item", "Summary"],
        f"Employment, {base}": ["169956.1", "1500.0", "6.0", "5000.0"],
        f"Employment, {proj}": ["175167.9", "1700.0", "6.3", "5200.0"],
        f"Employment change, numeric, {span}": ["5211.8", "200.0", "0.3", "200.0"],
        f"Employment change, percent, {span}": ["3.1", "13.3", "5.0", "4.0"],
        f"Occupational openings, {span} annual average": [
            "18863.3",
            "150.0",
            "0.6",
            "400.0",
        ],
        f"Median annual wage, dollars, {base}[1]": [
            "49500",
            "120000",
            "130000",
            "100000",
        ],
        "Typical education needed for entry": [
            "-",
            "Bachelor's degree",
            "Master's degree",
            "Bachelor's degree",
        ],
    }
    if not both_years:
        del columns[f"Employment, {proj}"]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        pd.DataFrame(columns).to_excel(
            xw, sheet_name="Table 1.2", startrow=1, index=False
        )
        xw.sheets["Table 1.2"].cell(
            row=1, column=1, value=f"Table 1.2 Occupational projections, {span}"
        )
    return path


def test_parse_maps_columns_drops_summaries_and_converts_thousands(tmp_path):
    df, _ = parse_projections(_fixture(tmp_path / "proj.xlsx"))
    assert set(df.columns) == {
        "soc",
        "emp_base",
        "emp_proj",
        "change_num",
        "change_pct",
        "annual_openings",
        "median_wage",
        "entry_education",
    }
    # Both Summary rows (00-0000 and 15-1200) dropped; only Line items remain.
    assert set(df["soc"]) == {"15-1252", "19-3094"}
    cs = df[df["soc"] == "15-1252"].iloc[0]
    assert cs["change_pct"] == 13.3  # percent, not converted
    assert cs["annual_openings"] == 150000.0  # 150.0 thousand -> actual count
    assert cs["emp_base"] == 1500000.0  # thousands -> actual
    assert cs["emp_proj"] == 1700000.0
    assert cs["median_wage"] == 120000.0  # dollars, not converted
    assert cs["entry_education"] == "Bachelor's degree"


@pytest.mark.parametrize("base,proj", [(2024, 2034), (2025, 2035)])
def test_years_detected_from_header(tmp_path, base, proj):
    df, years = parse_projections(_fixture(tmp_path / "p.xlsx", base, proj))
    assert years == (base, proj)
    assert df.loc[df["soc"] == "15-1252", "emp_base"].iloc[0] == 1500000.0


def test_header_without_two_employment_years_fails(tmp_path):
    with pytest.raises(ValueError, match="employment years"):
        parse_projections(_fixture(tmp_path / "p.xlsx", both_years=False))
