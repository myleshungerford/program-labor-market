import pandas as pd

from labor_market.transform.mapping import build_mapping

_COLUMNS = [
    "cip",
    "cip_title",
    "awards",
    "cip_in_ipeds_completions",
    "awards_source_note",
    "soc",
    "soc_title",
    "soc_match",
]


def test_mapping_expands_and_flags_no_match():
    completions = pd.DataFrame({"cip": ["11.0701", "30.9999"], "awards": [42, 7]})
    crosswalk = pd.DataFrame(
        {
            "cip": ["11.0701", "11.0701", "30.9999"],
            "cip_title": ["Computer Science", "Computer Science", "Multi/Interdisciplinary"],
            "soc": ["15-1252", "15-1211", pd.NA],
            "soc_title": ["Software Developers", "Computer Systems Analysts", pd.NA],
        }
    )
    m = build_mapping(completions, crosswalk)
    assert list(m.columns) == _COLUMNS
    cs = m[m["cip"] == "11.0701"]
    assert sorted(cs["soc"]) == ["15-1211", "15-1252"]
    assert cs["soc_match"].all()
    assert (cs["cip_title"] == "Computer Science").all()
    assert cs["cip_in_ipeds_completions"].all()
    assert (cs["awards_source_note"].str.contains("2022-23")).all()
    nomatch = m[m["cip"] == "30.9999"]
    assert len(nomatch) == 1
    assert nomatch.iloc[0]["cip_title"] == "Multi/Interdisciplinary"
    assert nomatch.iloc[0]["soc_match"] == False  # noqa: E712
    assert pd.isna(nomatch.iloc[0]["soc"])


def test_no_school_cip_is_dropped():
    completions = pd.DataFrame({"cip": ["11.0701", "99.9999"], "awards": [42, 1]})
    crosswalk = pd.DataFrame(
        {"cip": ["11.0701"], "cip_title": ["CS"], "soc": ["15-1252"], "soc_title": ["Dev"]}
    )
    m = build_mapping(completions, crosswalk)
    assert set(m["cip"]) == {"11.0701", "99.9999"}  # CIP absent from crosswalk still kept


def test_programs_file_cip_retained_with_zero_awards():
    completions = pd.DataFrame({"cip": ["11.0701"], "awards": [42]})
    crosswalk = pd.DataFrame(
        {
            "cip": ["11.0701", "50.0301"],
            "cip_title": ["CS", "Dance"],
            "soc": ["15-1252", "27-2032"],
            "soc_title": ["Dev", "Choreographers"],
        }
    )
    m = build_mapping(completions, crosswalk, additional_cips=["50.0301"])
    added = m[m["cip"] == "50.0301"].iloc[0]
    assert added["awards"] == 0
    assert added["cip_in_ipeds_completions"] == False  # noqa: E712
    assert "programs file" in added["awards_source_note"]
    assert added["cip_title"] == "Dance"
