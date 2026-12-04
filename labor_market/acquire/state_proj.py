"""State long-term occupational projections from Projections Central.

Guardrail: the first run records the state's row count and projection years in
raw/state_projections_baseline.json. Every later run must match, or it stops. That
catches a changed or truncated file without knowing any state's count in advance.
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from labor_market import config
from labor_market.acquire.downloader import download
from labor_market.codes import normalize_soc

log = logging.getLogger(__name__)

STATE_FILE = "projections_central_longterm.csv"
BASELINE_FILE = "state_projections_baseline.json"


class DataChangedError(ValueError):
    """The state projections no longer match what the first run recorded."""


@dataclass
class StateProjections:
    data: pd.DataFrame  # columns: soc, state_change_pct
    years: tuple[str, str] | None
    published: bool
    row_count: int


def _find(columns, needles):
    for col in columns:
        if any(n in str(col).lower() for n in needles):
            return col
    return None


def _to_num(value):
    s = str(value).strip().replace("%", "").replace(",", "")
    if s in {"", "nan", "-"}:
        return pd.NA
    try:
        return float(s)
    except ValueError:
        return pd.NA


def _fips_int(value) -> int:
    s = str(value).strip()
    return int(s) if s.isdigit() else -1


def parse_state(raw: pd.DataFrame, fips: str) -> StateProjections:
    cols = {
        "fips": _find(raw.columns, ["stfips", "fips"]),
        "soc": _find(raw.columns, ["occupation code", "soc", "code"]),
        "base": _find(raw.columns, ["baseyear", "base year"]),
        "proj": _find(raw.columns, ["projyear", "proj year"]),
        "pct": _find(raw.columns, ["percent change", "percentchange", "percent"]),
    }
    missing = [k for k, v in cols.items() if v is None]
    if missing:
        raise ValueError(
            f"state projections file missing columns {missing}; header was {list(raw.columns)}"
        )

    # Compare as integers: the file writes Alabama as "1", the Census code is "01".
    sub = raw[raw[cols["fips"]].map(_fips_int) == int(fips)]
    if sub.empty:
        return StateProjections(
            data=pd.DataFrame(columns=["soc", "state_change_pct"]),
            years=None,
            published=False,
            row_count=0,
        )

    pairs = (
        sub[[cols["base"], cols["proj"]]]
        .astype(str)
        .apply(lambda s: s.str.strip())
        .drop_duplicates()
    )
    if len(pairs) != 1:
        raise ValueError(
            f"state projections for FIPS {fips} carry more than one projection year pair: "
            f"{pairs.values.tolist()}. Review the file before trusting it."
        )
    years = (pairs.iloc[0, 0], pairs.iloc[0, 1])

    soc = sub[cols["soc"]].map(normalize_soc)
    if not (soc == "00-0000").any():
        raise ValueError(
            f"state projections for FIPS {fips} have no 00-0000 total row; "
            "the file may be incomplete. Download it again with --force."
        )
    data = pd.DataFrame({"soc": soc, "state_change_pct": sub[cols["pct"]].map(_to_num)})
    data = data[data["soc"].notna() & (data["soc"] != "00-0000")]
    data = data.drop_duplicates(subset=["soc"]).reset_index(drop=True)
    return StateProjections(data=data, years=years, published=True, row_count=len(sub))


def check_baseline(path: Path, fips: str, row_count: int, years) -> None:
    path = Path(path)
    baseline = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    current = {"row_count": int(row_count), "years": list(years)}
    recorded = baseline.get(fips)
    if recorded is None:
        baseline[fips] = current
        path.write_text(json.dumps(baseline, indent=2), encoding="utf-8")
        log.info("recorded state projections baseline for FIPS %s: %s", fips, current)
        return
    changes = []
    if recorded["years"] != current["years"]:
        changes.append(f"projection years {recorded['years']} -> {current['years']}")
    if recorded["row_count"] != current["row_count"]:
        changes.append(f"row count {recorded['row_count']} -> {current['row_count']}")
    if changes:
        raise DataChangedError(
            f"State projections for FIPS {fips} changed since the first run: "
            f"{'; '.join(changes)}. Check https://projectionscentral.org/longterm for a new "
            f"release. If the change is expected, delete {path} and run again to accept it."
        )


def _resolve_csv_url(user_agent: str) -> str:
    """The bulk-file endpoint returns {"content": <short-lived CSV link>}."""
    r = requests.get(
        config.STATE_PROJECTIONS_CSV_ENDPOINT,
        headers={"User-Agent": user_agent},
        timeout=60,
    )
    r.raise_for_status()
    url = r.json().get("content")
    if not url:
        raise ValueError(f"Projections Central returned no file link: {r.text[:200]}")
    return url


def get_state_projections(settings, force: bool = False) -> StateProjections:
    dest = config.RAW_DIR / STATE_FILE
    if force or not dest.exists():
        try:
            url = _resolve_csv_url(config.PLAIN_USER_AGENT)
        except (requests.RequestException, ValueError) as exc:
            raise RuntimeError(
                f"Could not reach Projections Central ({exc}). Download the long-term "
                f"projections CSV from {config.STATE_PROJECTIONS_URL}, save it as {dest}, "
                "then run again."
            ) from exc
        download(url, dest, user_agent=config.PLAIN_USER_AGENT, force=True)
    raw = pd.read_csv(dest, dtype=str)
    sp = parse_state(raw, settings.state_fips)
    if sp.published:
        check_baseline(
            config.RAW_DIR / BASELINE_FILE, settings.state_fips, sp.row_count, sp.years
        )
    else:
        log.warning(
            "Projections Central publishes no long-term projections for %s",
            settings.state,
        )
    return sp
