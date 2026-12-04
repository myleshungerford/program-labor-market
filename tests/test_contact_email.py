"""The contact email goes only to BLS, which asks for it. NCES and Projections Central
get a plain User-Agent."""

import pytest
import requests

from labor_market.acquire import crosswalk, ipeds, oews, projections, state_proj
from tests.conftest import make_settings


class _Stop(Exception):
    pass


@pytest.mark.parametrize(
    "get",
    [
        crosswalk.get_crosswalk,
        ipeds.get_completions,
        oews.get_oews_national,
        oews.get_oews_metro,
        projections.get_projections,
        state_proj.get_state_projections,
    ],
)
def test_email_sent_only_to_bls(get, raw_dir, monkeypatch):
    seen = []

    def fake_get(url, headers=None, **kwargs):
        seen.append((url, headers["User-Agent"]))
        raise _Stop

    monkeypatch.setattr(requests, "get", fake_get)
    with pytest.raises(Exception):
        get(make_settings(metro_code="11111"), force=True)
    assert seen
    for url, ua in seen:
        assert ("ir@example.edu" in ua) == ("bls.gov" in url), (url, ua)
