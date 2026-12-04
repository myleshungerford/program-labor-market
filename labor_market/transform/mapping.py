"""Expand each CIP code to every occupation (SOC) the CIP-SOC crosswalk links it to."""

import logging

import pandas as pd

from labor_market import config
from labor_market.codes import normalize_cip

log = logging.getLogger(__name__)


def _additional_cip_frame(additional_cips) -> pd.DataFrame:
    if additional_cips is None:
        return pd.DataFrame(columns=["cip"])
    if isinstance(additional_cips, pd.DataFrame):
        if "cip" not in additional_cips.columns:
            raise ValueError("additional_cips DataFrame must include a cip column")
        values = additional_cips["cip"]
    else:
        values = pd.Series(additional_cips)
    cips = values.map(normalize_cip).dropna().drop_duplicates()
    return pd.DataFrame({"cip": sorted(cips)})


def _completion_universe(completions: pd.DataFrame, additional_cips=None) -> pd.DataFrame:
    rows = completions.copy()
    rows["cip"] = rows["cip"].map(normalize_cip)
    rows = rows.dropna(subset=["cip"])
    rows["awards_source_note"] = (
        f"IPEDS {config.IPEDS_COMPLETIONS_FILE} first-major bachelor's awards, "
        f"{config.IPEDS_AWARD_YEAR}."
    )
    rows["cip_in_ipeds_completions"] = True

    extra = _additional_cip_frame(additional_cips)
    missing = extra[~extra["cip"].isin(rows["cip"])]
    if not missing.empty:
        missing = missing.assign(
            awards=0,
            awards_source_note=(
                "CIP from your programs file; no first-major bachelor's awards in "
                f"IPEDS {config.IPEDS_COMPLETIONS_FILE}."
            ),
            cip_in_ipeds_completions=False,
        )
        rows = pd.concat([rows, missing[rows.columns]], ignore_index=True)
    return rows.sort_values("cip").reset_index(drop=True)


def build_mapping(completions: pd.DataFrame, crosswalk: pd.DataFrame, additional_cips=None) -> pd.DataFrame:
    completions = _completion_universe(completions, additional_cips)
    cw = crosswalk.copy()
    titles = cw.dropna(subset=["cip_title"]).groupby("cip")["cip_title"].first()

    matched = cw.dropna(subset=["soc"])[["cip", "soc", "soc_title"]]
    rows = completions.merge(matched, on="cip", how="left")
    rows["soc_match"] = rows["soc"].notna()
    rows["cip_title"] = rows["cip"].map(titles).fillna(rows["cip"])
    cols = [
        "cip",
        "cip_title",
        "awards",
        "cip_in_ipeds_completions",
        "awards_source_note",
        "soc",
        "soc_title",
        "soc_match",
    ]
    out = rows[cols].reset_index(drop=True)

    n_in = completions["cip"].nunique()
    n_out = out["cip"].nunique()
    assert n_in == n_out, f"CIP count changed in mapping: {n_in} -> {n_out}"
    return out
