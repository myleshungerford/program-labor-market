"""Write the results workbook, with data years in the column headers."""

import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

OPENINGS_CAVEAT = (
    "total_annual_openings_addressable adds up annual openings across every occupation a "
    "field of study maps to. Those occupations also hire people from other fields, so this "
    "is addressable opportunity, not openings for this field's graduates alone."
)


def _span(start, end) -> str:
    """('2022', '2032') -> '2022_32'."""
    return f"{start}_{str(end)[2:]}"


def display_rename(
    *,
    award_year: str,
    nat_years: tuple[int, int],
    state: str,
    state_years: tuple[str, str] | None,
) -> dict[str, str]:
    """Header labels that carry each figure's data years, so national (for example
    2025-35) and state (for example 2022-32) growth are never compared unlabeled."""
    rename = {
        "awards": f"awards_{award_year.replace('-', '_')}",
        "nat_growth_pct": f"nat_growth_pct_{_span(*nat_years)}",
        "wtd_growth_pct_national": f"wtd_growth_pct_national_{_span(*nat_years)}",
        "total_annual_openings": "total_annual_openings_addressable",
    }
    if state_years is not None:
        rename["state_growth_pct"] = f"{state.lower()}_growth_pct_{_span(*state_years)}"
    return rename


def write_workbook(
    sheets: dict[str, pd.DataFrame],
    methodology: list[tuple[str, str]],
    rename: dict[str, str],
    out_path,
) -> Path:
    """Sheets are written in the order given, then a Methodology sheet."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames = {name: frame.rename(columns=rename) for name, frame in sheets.items()}
    # Text from downloads or your programs file is never written as a formula.
    with pd.ExcelWriter(
        out_path,
        engine="xlsxwriter",
        engine_kwargs={"options": {"strings_to_formulas": False}},
    ) as xw:
        for name, frame in frames.items():
            frame.to_excel(xw, sheet_name=name, index=False)
        pd.DataFrame(methodology, columns=["Item", "Detail"]).to_excel(
            xw, sheet_name="Methodology", index=False
        )

        wb = xw.book
        wrap = wb.add_format({"text_wrap": True, "valign": "top"})
        italic = wb.add_format({"italic": True, "valign": "top"})
        money = wb.add_format({"num_format": "$#,##0"})
        for name, frame in frames.items():
            ws = xw.sheets[name]
            ws.freeze_panes(1, 0)
            for i, col in enumerate(frame.columns):
                width = min(max(len(str(col)) + 2, 12), 40)
                fmt = money if ("wage" in col or "median" in col) else None
                ws.set_column(i, i, width, fmt)
        if "Summary" in frames:
            xw.sheets["Summary"].write(
                len(frames["Summary"]) + 2, 0, OPENINGS_CAVEAT, italic
            )
        xw.sheets["Methodology"].set_column(0, 0, 28)
        xw.sheets["Methodology"].set_column(1, 1, 90, wrap)
    log.info("wrote workbook %s", out_path)
    return out_path
