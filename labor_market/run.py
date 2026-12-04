"""Run the whole pipeline: python -m labor_market [--settings PATH] [--force]."""

import argparse
import datetime as dt
import logging
from pathlib import Path

from labor_market import config
from labor_market.acquire import crosswalk, ipeds, oews, projections, state_proj
from labor_market.excel_writer import display_rename, write_workbook
from labor_market.programs import build_programs_sheet, load_programs
from labor_market.settings import load_settings
from labor_market.transform import aggregate, join, mapping

log = logging.getLogger("labor_market")


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                config.LOG_DIR / f"run_{dt.date.today()}.log", encoding="utf-8"
            ),
        ],
        force=True,
    )


def _file_date(path: Path) -> str:
    if not path.exists():
        return "not downloaded"
    return dt.datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()


def _limitations(settings, nat_years, sp, has_metro, has_programs) -> list[str]:
    ny = f"{nat_years[0]}-{str(nat_years[1])[2:]}"
    items = [
        "The CIP-SOC crosswalk is expert judgment about which occupations a field of study "
        "prepares people for. It is not based on where graduates actually work.",
    ]
    if sp.published:
        sy = f"{sp.years[0]}-{sp.years[1][2:]}"
        items.append(
            f"Metro projections are not published; state projections ({sy}) are shown instead, "
            f"on a different cycle from national projections ({ny})."
        )
    else:
        items.append(
            f"Metro projections are not published, and Projections Central has no long-term "
            f"projections for {settings.state}; only national projections ({ny}) are shown."
        )
    items.append(
        "Some wages are blank, not zero, and drop out of the weighted figures. BLS withholds "
        "some estimates (flagged metro_suppressed for metro wages) and gives no exact figure "
        "for wages above the top of its published range (flagged metro_top_coded)."
    )
    if has_metro:
        items.append(
            "Top-coded metro wages are the highest ones, so a field linked to them shows a "
            "lower weighted metro wage than it should; metro_data_partial marks those fields."
        )
    else:
        items.append(
            "No metro area was requested, so there are no local wages. OEWS metro estimates "
            "cover metropolitan areas only."
        )
    items += [
        "The crosswalk is many-to-many, so summaries hide the spread across occupations. "
        "The Detail sheet is the source of truth.",
        "Employment weighting can pull summaries toward large catch-all occupations; see the "
        "catch_all flag and the wage that leaves them out.",
    ]
    if has_programs:
        items.append(
            "CIPs from your programs file with no IPEDS awards show 0 awards, which is not the "
            "same as no enrollment."
        )
    items += [
        "BLS projects long-run trends for an economy at full employment in the target year; "
        "the projections do not try to anticipate recessions or other business-cycle swings.",
        "OEWS covers wage-and-salary workers only; self-employed people are not included.",
        "IPEDS, crosswalk and OEWS releases are set in labor_market/config.py. National "
        "projections are whatever release BLS currently posts; their years are read from the "
        "file and shown in the column headers.",
        "Summed annual openings span every occupation a field maps to; that is addressable "
        "opportunity, not openings for the field's graduates alone.",
    ]
    return items


def _methodology(settings, nat_years, sp, comp, programs) -> list[tuple[str, str]]:
    raw = config.RAW_DIR
    ny = f"{nat_years[0]}-{str(nat_years[1])[2:]}"
    extra = 0 if programs is None else len(set(programs["cip"]) - set(comp["cip"]))
    rows = [
        ("Generated", dt.date.today().isoformat()),
        ("School", f"IPEDS UnitID {settings.unitid}"),
        (
            "IPEDS Completions",
            f"{config.IPEDS_COMPLETIONS_FILE}: first-major bachelor's degrees conferred in the "
            f"{config.IPEDS_AWARD_YEAR} award year (July 1 to June 30).",
        ),
        ("IPEDS Completions URL", config.IPEDS_COMPLETIONS_URL),
        (
            "IPEDS Completions downloaded",
            _file_date(raw / f"{config.IPEDS_COMPLETIONS_FILE}.zip"),
        ),
        (
            "CIP coverage",
            f"{comp['cip'].nunique()} CIP codes with first-major bachelor's awards"
            + (
                f", plus {extra} CIP codes from your programs file with no awards."
                if extra
                else "."
            ),
        ),
        ("CIP-SOC crosswalk", "CIP 2020 to SOC 2018 (NCES and BLS)"),
        ("CIP-SOC crosswalk URL", config.CROSSWALK_URL),
        (
            "CIP-SOC crosswalk downloaded",
            _file_date(raw / "CIP2020_SOC2018_Crosswalk.xlsx"),
        ),
        (
            "OEWS wages",
            f"{config.OEWS_REFERENCE} estimates; national"
            + (f" and metro area {settings.metro_code}" if settings.metro_code else ""),
        ),
        ("OEWS national URL", config.OEWS_NATIONAL_URL),
        ("OEWS national downloaded", _file_date(raw / config.OEWS_NATIONAL_ZIP)),
    ]
    if settings.metro_code:
        rows += [
            ("OEWS metro URL", config.OEWS_METRO_URL),
            ("OEWS metro downloaded", _file_date(raw / config.OEWS_METRO_ZIP)),
        ]
    rows += [
        ("National projections", f"BLS Employment Projections {ny}"),
        ("National projections URL", config.PROJECTIONS_URL),
        ("National projections downloaded", _file_date(raw / "ep_occupation.xlsx")),
        (
            "State projections",
            f"Projections Central long-term {sp.years[0]}-{sp.years[1][2:]} for {settings.state}"
            if sp.published
            else f"Long-term projections are not published for {settings.state} in Projections "
            "Central's file, so this workbook has no state column.",
        ),
        ("State projections page", config.STATE_PROJECTIONS_URL),
        ("State projections downloaded", _file_date(raw / state_proj.STATE_FILE)),
        (
            "Catch-all occupations",
            "Occupations whose title ends in 'All Other', plus 11-1021 General and Operations "
            "Managers, are flagged catch_all. They stay in every sheet; the summary also gives "
            "a wage that leaves them out.",
        ),
        (
            "Weighted columns",
            "Columns starting wtd_ are averages of each occupation's median wage (or growth "
            "rate), weighted by its national employment; the metro wage is weighted by metro "
            "employment. They are not true medians. Occupations with a blank value drop out. "
            "bachelors_entry keeps occupations whose typical entry education is a bachelor's "
            "degree or higher.",
        ),
        (
            "Data privacy",
            "All sources are public, aggregate government data. No student records.",
        ),
    ]
    rows += [
        (f"Limitation {i + 1}", text)
        for i, text in enumerate(
            _limitations(
                settings,
                nat_years,
                sp,
                settings.metro_code is not None,
                programs is not None,
            )
        )
    ]
    return rows


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(
        prog="python -m labor_market",
        description="Map a school's bachelor's fields of study to labor-market data.",
    )
    ap.add_argument(
        "--settings",
        type=Path,
        default=None,
        help="settings file (default: settings.toml)",
    )
    ap.add_argument("--force", action="store_true", help="download every source again")
    args = ap.parse_args(argv)

    settings = load_settings(args.settings)  # checked before any download
    programs = load_programs(settings.programs_file) if settings.programs_file else None
    config.ensure_dirs()
    _setup_logging()
    force = args.force

    cw = crosswalk.get_crosswalk(settings, force)
    comp = ipeds.get_completions(settings, force)
    nat = oews.get_oews_national(settings, force)
    metro = oews.get_oews_metro(settings, force)
    proj, nat_years = projections.get_projections(settings, force)
    sp = state_proj.get_state_projections(settings, force)

    unknown_cips = set() if programs is None else set(programs["cip"]) - set(cw["cip"])
    if unknown_cips:
        log.warning(
            "CIP codes in your programs file that are not in the CIP-SOC crosswalk "
            "(check for typos): %s",
            ", ".join(sorted(unknown_cips)),
        )

    m = mapping.build_mapping(
        comp, cw, additional_cips=None if programs is None else programs["cip"]
    )
    detail = join.build_detail(
        m, nat, proj, oews_metro=metro, state=sp.data if sp.published else None
    )
    summary = aggregate.build_summary(detail)

    expected = set(comp["cip"]) | (set() if programs is None else set(programs["cip"]))
    got = set(summary["cip"])
    assert expected == got, (
        f"CIP coverage changed between sources and summary: missing={sorted(expected - got)} "
        f"unexpected={sorted(got - expected)}"
    )

    sheets = {"Summary": summary}
    if programs is not None:
        sheets["Programs"] = build_programs_sheet(programs, summary, unknown_cips)
    sheets["Detail"] = detail
    sheets["Crosswalk Reference"] = m[
        ["cip", "cip_title", "soc", "soc_title"]
    ].drop_duplicates()

    out_path = (
        config.OUTPUT_DIR
        / f"labor_market_{settings.unitid}_{dt.date.today().isoformat()}.xlsx"
    )
    try:
        out = write_workbook(
            sheets,
            _methodology(settings, nat_years, sp, comp, programs),
            display_rename(
                award_year=config.IPEDS_AWARD_YEAR,
                nat_years=nat_years,
                state=settings.state,
                state_years=sp.years if sp.published else None,
            ),
            out_path,
        )
    except PermissionError as exc:
        raise RuntimeError(
            f"Could not save {out_path}. If that workbook is open in Excel, close it "
            "and run again."
        ) from exc
    print(
        "\nDone.\n"
        f"  Fields of study (CIP codes): {summary.shape[0]}\n"
        f"  Field-occupation rows:       {detail.shape[0]}\n"
        f"  National projections:        {nat_years[0]}-{nat_years[1]}\n"
        f"  Metro wages:                 {settings.metro_code or 'not requested'}\n"
        f"  State projections:           "
        f"{f'{sp.years[0]}-{sp.years[1]} for {settings.state}' if sp.published else f'not published for {settings.state}'}\n"
        f"  Workbook:                    {out}\n"
    )
    return out
