"""OEWS (BLS Occupational Employment and Wage Statistics): employment and wages by occupation."""

import logging
import zipfile
from pathlib import Path

import pandas as pd

from labor_market import config
from labor_market.acquire.downloader import download
from labor_market.codes import normalize_soc
from labor_market.settings import SettingsError

log = logging.getLogger(__name__)

_GROUP_NAMES = ("O_GROUP", "OCC_GROUP")
_LQ_NAMES = ("LOC_QUOTIENT", "LOC Q", "LOC_Q")
_PCTS = {
    "a_pct10": "A_PCT10",
    "a_pct25": "A_PCT25",
    "a_pct75": "A_PCT75",
    "a_pct90": "A_PCT90",
}


def _to_num(value):
    """OEWS marks suppressed or unavailable values with * ** # ##; those become NA, not 0."""
    if value is None:
        return pd.NA
    s = str(value).strip().replace(",", "")
    if s == "" or s in {"*", "**", "#", "##"}:
        return pd.NA
    try:
        return float(s)
    except ValueError:
        return pd.NA


def _resolve_group_col(columns) -> str:
    for name in _GROUP_NAMES:
        if name in columns:
            return name
    raise ValueError(f"no OEWS group column ({_GROUP_NAMES}) in {list(columns)}")


def _resolve_lq_col(columns):
    for name in _LQ_NAMES:
        if name in columns:
            return name
    return None


def parse_oews(xlsx_path, *, metro_code: str | None = None) -> pd.DataFrame:
    """National figures when metro_code is None; one metro area's figures otherwise."""
    df = pd.read_excel(xlsx_path, dtype=str)
    df.columns = [c.upper().strip() for c in df.columns]
    group_col = _resolve_group_col(df.columns)
    required = ["AREA", "OCC_CODE", "TOT_EMP", "A_MEAN", "A_MEDIAN", *_PCTS.values()]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"OEWS file missing columns {missing}; header was {list(df.columns)}"
        )

    df = df[df[group_col].astype(str).str.lower() == "detailed"].copy()
    if metro_code is not None:
        df = df[df["AREA"].astype(str).str.strip() == metro_code].copy()
        if df.empty:
            raise ValueError(
                f"metro code {metro_code} not found in {Path(xlsx_path).name}"
            )

    out = pd.DataFrame()
    out["soc"] = df["OCC_CODE"].map(normalize_soc)
    out["tot_emp"] = df["TOT_EMP"].map(_to_num)
    out["a_median"] = df["A_MEDIAN"].map(_to_num)
    out["a_mean"] = df["A_MEAN"].map(_to_num)
    for dst, src in _PCTS.items():
        out[dst] = df[src].map(_to_num)

    prefix = "metro" if metro_code is not None else "national"
    # "#" means the wage is above the top of the published range, not hidden.
    top_coded = df["A_MEDIAN"].astype(str).str.strip().eq("#").to_numpy()
    out[f"{prefix}_top_coded"] = top_coded
    out[f"{prefix}_suppressed"] = out["a_median"].isna().to_numpy() & ~top_coded
    if metro_code is not None:
        lq = _resolve_lq_col(df.columns)
        out["loc_quotient"] = df[lq].map(_to_num) if lq else pd.NA
    return (
        out.dropna(subset=["soc"])
        .drop_duplicates(subset=["soc"])
        .reset_index(drop=True)
    )


def list_metros(xlsx_path, state: str) -> pd.DataFrame:
    """Metro areas that reach into `state`: its primary state, or any state in its title
    (titles end in state codes, for example 'Columbus, GA-AL')."""
    df = pd.read_excel(
        xlsx_path, dtype=str, usecols=["AREA", "AREA_TITLE", "PRIM_STATE"]
    )
    df = df.drop_duplicates("AREA")
    title_states = df["AREA_TITLE"].astype(str).str.rsplit(",", n=1).str[-1].str.strip()
    in_state = (df["PRIM_STATE"] == state) | title_states.str.split("-").map(
        lambda codes: state in codes
    )
    out = df[in_state].rename(columns={"AREA": "area", "AREA_TITLE": "area_title"})
    return out[["area", "area_title"]].sort_values("area_title").reset_index(drop=True)


def _extract_member(zip_path, *, prefer: str) -> Path:
    """Extract the OEWS data spreadsheet whose member name contains `prefer`
    (case-insensitive), skipping the file descriptions workbook. The metro zip bundles
    several files (BOS = non-metro areas, MSA = metro areas, file_descriptions), so the
    right one is chosen explicitly, not taken first."""
    with zipfile.ZipFile(zip_path) as zf:
        sheets = [n for n in zf.namelist() if n.lower().endswith((".xlsx", ".xls"))]
        data = [n for n in sheets if "description" not in n.lower()]
        if not data:
            raise ValueError(f"no data spreadsheet in {zip_path}: {zf.namelist()}")
        chosen = next((n for n in data if prefer.lower() in Path(n).name.lower()), None)
        if chosen is None:
            if len(data) == 1:
                chosen = data[0]
            else:
                raise ValueError(
                    f"no OEWS member matching {prefer!r} in {zip_path}; candidates: {data}"
                )
        target = config.RAW_DIR / Path(chosen).name
        with zf.open(chosen) as fh, open(target, "wb") as out:
            out.write(fh.read())
    return target


def get_oews_national(settings, force: bool = False) -> pd.DataFrame:
    z = config.RAW_DIR / config.OEWS_NATIONAL_ZIP
    download(config.OEWS_NATIONAL_URL, z, user_agent=settings.user_agent, force=force)
    # "national" (not "nat") so the 4-digit aggregate file nat4d_* is never picked.
    return parse_oews(_extract_member(z, prefer="national"))


def get_oews_metro(settings, force: bool = False) -> pd.DataFrame | None:
    """None when settings.metro_code is blank: nothing is downloaded."""
    if settings.metro_code is None:
        return None
    z = config.RAW_DIR / config.OEWS_METRO_ZIP
    download(config.OEWS_METRO_URL, z, user_agent=settings.user_agent, force=force)
    xlsx = _extract_member(z, prefer="MSA")
    try:
        return parse_oews(xlsx, metro_code=settings.metro_code)
    except ValueError as exc:
        if "not found" not in str(exc):
            raise
        metros = list_metros(xlsx, settings.state)
        listing = "\n".join(
            f"  {a}  {t}" for a, t in zip(metros["area"], metros["area_title"])
        )
        raise SettingsError(
            f"settings.toml metro_code {settings.metro_code} is not an OEWS metro area. "
            f"Metro areas that include {settings.state}:\n{listing or '  (none found)'}\n"
            'Put one of these codes in metro_code, or "" to skip metro wages.'
        ) from exc
