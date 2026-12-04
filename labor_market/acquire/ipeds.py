"""IPEDS Completions: how many first-major bachelor's degrees a school awarded, by CIP code."""

import io
import logging
import zipfile

import pandas as pd

from labor_market import config
from labor_market.acquire.downloader import download
from labor_market.codes import normalize_cip
from labor_market.settings import SettingsError

log = logging.getLogger(__name__)


def parse_completions(csv_path, unitid: int) -> pd.DataFrame:
    df = pd.read_csv(csv_path, dtype={"CIPCODE": str}, low_memory=False)
    df.columns = [c.upper() for c in df.columns]
    df = df[
        (df["UNITID"] == unitid)
        & (df["AWLEVEL"] == config.BACHELORS_AWLEVEL)
        & (df["MAJORNUM"] == config.FIRST_MAJOR)
        & (df["CTOTALT"] > 0)
    ].copy()
    # CIP 99 holds grand totals in CIP 2020, not a field of study.
    df = df[~df["CIPCODE"].astype(str).str.startswith("99")]
    df["cip"] = df["CIPCODE"].map(normalize_cip)
    df = df.dropna(subset=["cip"])
    out = (
        df.groupby("cip", as_index=False)["CTOTALT"]
        .sum()
        .rename(columns={"CTOTALT": "awards"})
    )
    return out.reset_index(drop=True)


def get_completions(settings, force: bool = False) -> pd.DataFrame:
    dest = config.RAW_DIR / f"{config.IPEDS_COMPLETIONS_FILE}.zip"
    download(
        config.IPEDS_COMPLETIONS_URL, dest, user_agent=config.PLAIN_USER_AGENT, force=force
    )
    with zipfile.ZipFile(dest) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not names:
            raise ValueError(f"no CSV inside {dest.name}: {zf.namelist()}")
        # NCES adds a revised file (name ends in _rv) to final releases; prefer it.
        name = sorted(names, key=lambda n: ("_rv" not in n.lower(), n))[0]
        log.info("reading %s from %s", name, dest.name)
        with zf.open(name) as fh:
            out = parse_completions(io.BytesIO(fh.read()), settings.unitid)
    if out.empty:
        raise SettingsError(
            f"No first-major bachelor's awards for UnitID {settings.unitid} in IPEDS "
            f"{config.IPEDS_COMPLETIONS_FILE}. Check the ID in College Navigator "
            "(https://nces.ed.gov/collegenavigator/), listed as 'IPEDS ID'."
        )
    return out
