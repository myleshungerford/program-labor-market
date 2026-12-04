"""Fixed settings: where files go and which public data releases the pipeline uses.

Your school's own values (IPEDS ID, state, metro area, contact email) live in
settings.toml, not here. To move to newer data releases, change the constants in
this file (see the README section "Updating when new data comes out").
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "raw"
OUTPUT_DIR = PROJECT_ROOT / "output"
LOG_DIR = PROJECT_ROOT / "logs"


def ensure_dirs() -> None:
    for d in (RAW_DIR, OUTPUT_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)


# Sent to NCES and Projections Central, which need no contact address. Only BLS
# downloads carry the contact email from settings.toml, because BLS asks for one.
PLAIN_USER_AGENT = "program-labor-market"

# --- IPEDS Completions (NCES) ---
# C2023_A is the final (revised) file: degrees conferred July 2022 to June 2023.
# The next file, C2024_A, was still provisional when this was written.
IPEDS_COMPLETIONS_FILE = "C2023_A"
IPEDS_AWARD_YEAR = "2022-23"
IPEDS_COMPLETIONS_URL = (
    f"https://nces.ed.gov/ipeds/datacenter/data/{IPEDS_COMPLETIONS_FILE}.zip"
)
BACHELORS_AWLEVEL = 5  # IPEDS award level 5 = bachelor's degree
FIRST_MAJOR = 1  # count each degree once, under its first major

# --- CIP-SOC crosswalk (NCES and BLS) ---
CROSSWALK_URL = "https://nces.ed.gov/ipeds/cipcode/Files/CIP2020_SOC2018_Crosswalk.xlsx"

# --- OEWS wages (BLS) ---
OEWS_REFERENCE = "May 2025"
OEWS_NATIONAL_ZIP = "oesm25nat.zip"
OEWS_METRO_ZIP = "oesm25ma.zip"
OEWS_NATIONAL_URL = f"https://www.bls.gov/oes/special-requests/{OEWS_NATIONAL_ZIP}"
OEWS_METRO_URL = f"https://www.bls.gov/oes/special-requests/{OEWS_METRO_ZIP}"

# --- National employment projections (BLS) ---
# BLS replaces this file with each new release; the projection years are read from it.
PROJECTIONS_URL = "https://www.bls.gov/emp/ind-occ-matrix/occupation.xlsx"

# --- State employment projections (Projections Central) ---
STATE_PROJECTIONS_URL = "https://projectionscentral.org/longterm"  # page for people
# The bulk-file endpoint returns {"content": <short-lived CSV link>}. Use only this
# bulk file: the per-state paginated endpoint silently drops rows.
STATE_PROJECTIONS_CSV_ENDPOINT = (
    "https://public.projectionscentral.org/projections/file/longterm/csv"
)

# --- Method ---
# Catch-all occupations distort employment-weighted summaries. Any occupation whose
# title ends in "All Other" is also treated as catch-all (see transform/join.py).
CATCH_ALL_SOCS = {"11-1021"}  # General and Operations Managers
BACHELORS_PLUS_EDUCATION = {
    "Bachelor's degree",
    "Master's degree",
    "Doctoral or professional degree",
}

# USPS code -> Census FIPS state code: 50 states, DC, Puerto Rico, Guam, Virgin Islands.
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08",
    "CT": "09", "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15",
    "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33",
    "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56", "GU": "66", "PR": "72", "VI": "78",
}  # fmt: skip
