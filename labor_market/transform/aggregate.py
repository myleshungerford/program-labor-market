"""Roll occupation-level detail up to one summary row per CIP code."""

import logging

import pandas as pd

from labor_market import config

log = logging.getLogger(__name__)


def employment_weighted_mean(values, weights):
    total_w = 0.0
    acc = 0.0
    for v, w in zip(values, weights):
        if v is None or w is None or pd.isna(v) or pd.isna(w):
            continue
        acc += float(v) * float(w)
        total_w += float(w)
    return acc / total_w if total_w > 0 else pd.NA


def _summarize_group(g: pd.DataFrame, with_metro: bool) -> dict:
    matched = g[g["soc_match"] == True]  # noqa: E712
    excl = matched[matched["catch_all"] == False]  # noqa: E712
    bach = matched[matched["entry_education"].isin(config.BACHELORS_PLUS_EDUCATION)]
    row = {
        "cip_title": g["cip_title"].iloc[0],
        "awards": int(g["awards"].iloc[0]),
        "cip_in_ipeds_completions": bool(g["cip_in_ipeds_completions"].iloc[0]),
        "awards_source_note": g["awards_source_note"].iloc[0],
        "occupation_count": int(matched["soc"].nunique()),
        "soc_match": bool(matched.shape[0] > 0),
        "catch_all_present": bool((matched["catch_all"] == True).any()),  # noqa: E712
        "wtd_median_wage_national": employment_weighted_mean(matched["nat_median"], matched["nat_tot_emp"]),
        "wtd_median_wage_national_excl_catchall": employment_weighted_mean(excl["nat_median"], excl["nat_tot_emp"]),
        "wtd_median_wage_bachelors_entry": employment_weighted_mean(bach["nat_median"], bach["nat_tot_emp"]),
        "occ_median_min": matched["nat_median"].min(),
        "occ_median_max": matched["nat_median"].max(),
        "wtd_growth_pct_national": employment_weighted_mean(matched["nat_growth_pct"], matched["nat_tot_emp"]),
        "total_annual_openings": matched["nat_annual_openings"].sum(min_count=1),
        "total_annual_openings_excl_catchall": excl["nat_annual_openings"].sum(min_count=1),
    }
    if with_metro:
        # A blank metro wage (suppressed, top-coded or absent) drops out of the weighting.
        flags = [matched[c] for c in ("metro_suppressed", "metro_top_coded") if c in matched]
        row["metro_data_partial"] = bool(
            matched.shape[0]
            and any(f.isna().any() or (f == True).any() for f in flags)  # noqa: E712
        )
        row["wtd_metro_median_wage"] = employment_weighted_mean(matched["metro_median"], matched["metro_tot_emp"])
    return row


def build_summary(detail: pd.DataFrame) -> pd.DataFrame:
    with_metro = "metro_median" in detail.columns
    rows = []
    for cip, group in detail.groupby("cip", sort=True):
        rows.append({"cip": cip, **_summarize_group(group, with_metro)})
    return pd.DataFrame(rows)
