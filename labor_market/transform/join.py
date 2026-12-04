"""Attach national wages, projections, and (when available) metro wages and state growth."""

import logging

import pandas as pd

from labor_market import config

log = logging.getLogger(__name__)

_BASE_COLS = [
    "cip",
    "cip_title",
    "awards",
    "cip_in_ipeds_completions",
    "awards_source_note",
    "soc",
    "soc_title",
    "soc_match",
    "catch_all",
    "entry_education",
    "nat_tot_emp",
    "nat_median",
    "nat_growth_pct",
    "nat_annual_openings",
]
_METRO_COLS = [
    "metro_tot_emp",
    "metro_median",
    "loc_quotient",
    "metro_suppressed",
    "metro_top_coded",
]


def _is_catch_all(soc, soc_title) -> bool:
    if soc in config.CATCH_ALL_SOCS:
        return True
    return str(soc_title).strip().lower().endswith("all other")


def build_detail(
    mapping: pd.DataFrame,
    oews_nat: pd.DataFrame,
    proj: pd.DataFrame,
    *,
    oews_metro: pd.DataFrame | None,
    state: pd.DataFrame | None,
) -> pd.DataFrame:
    """One row per CIP and occupation. Metro columns appear only when metro data was
    supplied; state_growth_pct only when the state publishes projections."""
    d = mapping.copy()

    nat = oews_nat.rename(columns={"tot_emp": "nat_tot_emp", "a_median": "nat_median"})
    d = d.merge(nat[["soc", "nat_tot_emp", "nat_median"]], on="soc", how="left")

    p = proj.rename(columns={"change_pct": "nat_growth_pct", "annual_openings": "nat_annual_openings"})
    d = d.merge(p[["soc", "nat_growth_pct", "nat_annual_openings", "entry_education"]], on="soc", how="left")

    cols = list(_BASE_COLS)
    if oews_metro is not None:
        m = oews_metro.rename(columns={"tot_emp": "metro_tot_emp", "a_median": "metro_median"})
        d = d.merge(m[["soc", *_METRO_COLS]], on="soc", how="left")
        cols += _METRO_COLS
    if state is not None:
        d = d.merge(
            state[["soc", "state_change_pct"]].rename(columns={"state_change_pct": "state_growth_pct"}),
            on="soc",
            how="left",
        )
        cols.append("state_growth_pct")

    d["catch_all"] = [
        _is_catch_all(s, t) if pd.notna(s) else False for s, t in zip(d["soc"], d["soc_title"])
    ]
    return d[cols].reset_index(drop=True)
