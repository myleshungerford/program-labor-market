"""BLS Employment Projections: ten-year national growth and annual openings by occupation."""

import logging
import re

import pandas as pd

from labor_market import config
from labor_market.acquire.downloader import download
from labor_market.codes import normalize_soc

log = logging.getLogger(__name__)

_PROJ_SHEET = "Table 1.2"  # "Occupational projections ... and worker characteristics"
# Table 1.2 reports employment and openings in THOUSANDS; these become actual counts.
_COUNT_COLS = ("emp_base", "emp_proj", "change_num", "annual_openings")
_EMPLOYMENT_YEAR = re.compile(r"^employment,?\s*(\d{4})\b", re.IGNORECASE)

# canonical name -> substrings to match (case-insensitive) in the real header
_COLMAP = {
    "soc": ["matrix code", "soc code", "occupation code"],
    "occ_type": ["occupation type"],
    "change_num": ["change, numeric", "numeric change"],
    "change_pct": ["change, percent", "percent change"],
    "annual_openings": ["openings"],
    "median_wage": ["median annual wage", "median wage"],
    "entry_education": [
        "education needed for entry",
        "entry-level education",
        "entry level education",
    ],
}


def _find(columns, needles):
    for col in columns:
        low = str(col).lower()
        if any(n in low for n in needles):
            return col
    return None


def _to_num(value):
    s = str(value).strip().replace(",", "").replace("$", "")
    if s in {"", "nan", "-"}:
        return pd.NA
    try:
        return float(s)
    except ValueError:
        return pd.NA


def _employment_columns(columns) -> dict[int, str]:
    """Map each year in an 'Employment, YYYY' header to its column."""
    found = {}
    for col in columns:
        m = _EMPLOYMENT_YEAR.match(str(col).strip())
        if m:
            found[int(m.group(1))] = col
    return found


def parse_projections(path) -> tuple[pd.DataFrame, tuple[int, int]]:
    """Return (occupations, (base_year, projection_year)). The years come from the
    file's own headers, so a new BLS release is read without code changes."""
    xl = pd.ExcelFile(path)
    if _PROJ_SHEET in xl.sheet_names:
        raw = pd.read_excel(path, sheet_name=_PROJ_SHEET, header=1, dtype=str)
    else:
        raw = pd.read_excel(path, dtype=str)

    years = _employment_columns(raw.columns)
    if len(years) != 2:
        raise ValueError(
            f"projections file: expected two employment years in the header "
            f"(base and projected), found {sorted(years)}; header was {list(raw.columns)}"
        )
    base_year, proj_year = sorted(years)

    resolved = {
        canon: _find(raw.columns, needles) for canon, needles in _COLMAP.items()
    }
    resolved["emp_base"] = years[base_year]
    resolved["emp_proj"] = years[proj_year]
    required = [k for k in resolved if k != "occ_type"]  # occ_type is optional
    missing = [k for k in required if resolved[k] is None]
    if missing:
        raise ValueError(
            f"projections file missing columns {missing}; header was {list(raw.columns)}"
        )

    out = pd.DataFrame()
    out["soc"] = raw[resolved["soc"]].map(normalize_soc)
    for num_col in (
        "emp_base",
        "emp_proj",
        "change_num",
        "change_pct",
        "annual_openings",
        "median_wage",
    ):
        out[num_col] = raw[resolved[num_col]].map(_to_num)
    out["entry_education"] = raw[resolved["entry_education"]].astype(str).str.strip()
    if resolved["occ_type"] is not None:
        out["_occ_type"] = raw[resolved["occ_type"]].astype(str).str.strip().str.lower()

    out = out.dropna(subset=["soc"])
    if "_occ_type" in out.columns:
        # "Line item" rows are detailed occupations; "Summary" rows are aggregates.
        out = out[out["_occ_type"] == "line item"].drop(columns="_occ_type")
    else:
        out = out[
            out["soc"].str.match(r"^\d{2}-\d{4}$") & ~out["soc"].str.endswith("0000")
        ]

    # Thousands -> actual counts, so openings read as real jobs.
    for col in _COUNT_COLS:
        out[col] = [v * 1000 if pd.notna(v) else pd.NA for v in out[col]]
    out = out.drop_duplicates(subset=["soc"]).reset_index(drop=True)
    return out, (base_year, proj_year)


def get_projections(
    settings, force: bool = False
) -> tuple[pd.DataFrame, tuple[int, int]]:
    dest = config.RAW_DIR / "ep_occupation.xlsx"
    download(config.PROJECTIONS_URL, dest, user_agent=settings.user_agent, force=force)
    return parse_projections(dest)
