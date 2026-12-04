import pandas as pd

from labor_market.transform.join import _is_catch_all, build_detail


def _mapping():
    return pd.DataFrame(
        {
            "cip": ["11.0701", "30.9999"],
            "cip_title": ["CS", "Multi"],
            "awards": [42, 7],
            "cip_in_ipeds_completions": [True, True],
            "awards_source_note": ["n", "n"],
            "soc": ["15-1252", pd.NA],
            "soc_title": ["Software Developers", pd.NA],
            "soc_match": [True, False],
        }
    )


def _nat():
    return pd.DataFrame({"soc": ["15-1252"], "tot_emp": [1500000.0], "a_median": [120000.0]})


def _metro():
    return pd.DataFrame(
        {
            "soc": ["15-1252"],
            "tot_emp": [60000.0],
            "a_median": [135000.0],
            "loc_quotient": [1.8],
            "metro_suppressed": [False],
            "metro_top_coded": [False],
        }
    )


def _proj():
    return pd.DataFrame(
        {
            "soc": ["15-1252"],
            "change_pct": [13.3],
            "annual_openings": [150.0],
            "entry_education": ["Bachelor's degree"],
        }
    )


def _state():
    return pd.DataFrame({"soc": ["15-1252"], "state_change_pct": [9.0]})


def test_is_catch_all_rule():
    assert _is_catch_all("11-1021", "General and Operations Managers") is True  # config list
    assert _is_catch_all("13-1199", "Business Specialists, All Other") is True  # title rule
    assert _is_catch_all("15-1252", "Software Developers") is False


def test_build_detail_attaches_metrics_and_flags():
    d = build_detail(_mapping(), _nat(), _proj(), oews_metro=_metro(), state=_state())
    cs = d[d["cip"] == "11.0701"].iloc[0]
    assert cs["nat_median"] == 120000.0
    assert cs["nat_growth_pct"] == 13.3
    assert cs["nat_annual_openings"] == 150.0
    assert cs["metro_median"] == 135000.0
    assert cs["loc_quotient"] == 1.8
    assert cs["state_growth_pct"] == 9.0
    assert cs["entry_education"] == "Bachelor's degree"
    assert cs["catch_all"] == False  # noqa: E712
    nm = d[d["cip"] == "30.9999"].iloc[0]
    assert pd.isna(nm["nat_median"])
    assert nm["soc_match"] == False  # noqa: E712
    assert not {"do_not_display_on_one_pager", "one_pager_display_note", "program_name"} & set(d.columns)


def test_no_metro_no_metro_columns():
    d = build_detail(_mapping(), _nat(), _proj(), oews_metro=None, state=_state())
    assert not {"metro_tot_emp", "metro_median", "loc_quotient", "metro_suppressed"} & set(d.columns)
    assert "state_growth_pct" in d.columns


def test_unpublished_state_no_state_column():
    d = build_detail(_mapping(), _nat(), _proj(), oews_metro=_metro(), state=None)
    assert "state_growth_pct" not in d.columns
    assert "metro_median" in d.columns


def test_catch_all_flagged():
    mapping = _mapping().assign(
        soc=["11-9199", "11-1021"],
        soc_title=["Managers, All Other", "General and Operations Managers"],
        soc_match=[True, True],
    )
    d = build_detail(mapping, _nat(), _proj(), oews_metro=None, state=None)
    assert d["catch_all"].all()
