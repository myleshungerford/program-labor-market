"""Optional: a school's own program names mapped to CIP codes (programs_file in settings.toml)."""

import re
from pathlib import Path

import pandas as pd

from labor_market.codes import normalize_cip
from labor_market.settings import SettingsError

_CIP_RE = re.compile(r"^\d{2}\.\d{4}$")


def load_programs(path: Path) -> pd.DataFrame:
    """Read program_name,cip rows. CIP codes that Excel shortened (5.0107, 45.1) are
    restored (05.0107, 45.1000); anything else that is not a CIP code stops the run."""
    try:
        df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except UnicodeDecodeError:  # "CSV (Comma delimited)" from Excel on Windows
        df = pd.read_csv(path, dtype=str, encoding="cp1252", keep_default_na=False)
    df.columns = [str(c).strip().lower() for c in df.columns]
    if not {"program_name", "cip"} <= set(df.columns):
        raise SettingsError(
            f"{Path(path).name} must have the columns program_name,cip; found {list(df.columns)}"
        )
    rows = []
    for i, (name, raw_cip) in enumerate(zip(df["program_name"], df["cip"]), start=2):
        name, raw_cip = str(name).strip(), str(raw_cip).strip()
        try:
            cip = normalize_cip(raw_cip)
        except ValueError:
            cip = None
        if not name or not isinstance(cip, str) or not _CIP_RE.match(cip):
            raise SettingsError(
                f"{Path(path).name} row {i}: need a program name and a CIP code like "
                f"45.0601; got {name!r}, {raw_cip!r}"
            )
        rows.append((name, cip))
    return (
        pd.DataFrame(rows, columns=["program_name", "cip"])
        .drop_duplicates()
        .reset_index(drop=True)
    )


def _is_false(value) -> bool:
    """True only for an actual False (numpy or Python), never for a missing value."""
    return value is not None and not pd.isna(value) and not bool(value)


def _note(row, unknown_cips) -> str:
    notes = []
    if row["cip"] in unknown_cips:
        notes.append("CIP code not in the CIP-SOC crosswalk; check it for a typo")
    elif _is_false(row.get("soc_match")):
        notes.append("No occupations matched in the CIP-SOC crosswalk")
    if _is_false(row.get("cip_in_ipeds_completions")):
        notes.append("No first-major bachelor's awards in IPEDS for this CIP")
    return "; ".join(notes)


def build_programs_sheet(
    programs: pd.DataFrame, summary: pd.DataFrame, unknown_cips=frozenset()
) -> pd.DataFrame:
    """One row per program and CIP, carrying that CIP's summary figures. unknown_cips are
    codes absent from the crosswalk: usually a typo, though a few valid codes are absent."""
    out = programs.merge(summary, on="cip", how="left")
    out["note"] = [_note(r, set(unknown_cips)) for r in out.to_dict("records")]
    first = ["program_name", "cip", "cip_title", "awards"]
    rest = [c for c in out.columns if c not in first]
    return out[first + rest].reset_index(drop=True)
