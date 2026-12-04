# Program labor-market analysis from free federal data

This pipeline takes every bachelor's field of study a US college awards and matches it to the occupations a federal crosswalk links it to. For each occupation it reports how many people work in it, what it pays nationally and in your metro area, and how fast it is expected to grow nationally and in your state. Every input is free public data from the U.S. Department of Education, the Bureau of Labor Statistics (BLS) and state labor-market agencies. You run it with one command and get one Excel workbook.

Colleges are regularly offered paid labor-market reports for their programs. This project shows how to do the core analysis yourself from free federal data, so you can see what the public data says before deciding whether you need to buy more.

## What you get

One workbook, `output/labor_market_<your IPEDS ID>_<date>.xlsx`, with these sheets:

- **Summary**: one row per field of study, with employment-weighted wages and growth (see the example below) and yearly openings.
- **Programs**: your own program names (only if you supply a programs file; see below).
- **Detail**: one row per field and occupation. Check this sheet when a summary number looks odd.
- **Crosswalk Reference**: which occupations each field maps to.
- **Methodology**: every source, data year, download date and limitation for that run.

Column headers carry their data years (for example `nat_growth_pct_2025_35`), so you can always see which cycle a growth figure comes from.

## Example: Economics, national figures

These figures come from a real run in December 2026. National figures are the same for every school, so this is what any college that offers Economics would see. The federal crosswalk links Economics (CIP 45.0601) to six occupations:

| Occupation | Jobs (May 2025) | Median wage | Growth 2025-35 |
|---|---:|---:|---:|
| Secondary School Teachers, Except Special and Career/Technical Education | 1,065,210 | $72,040 | -0.2% |
| Managers, All Other | 622,190 | $141,900 | 4.9% |
| Social Science Research Assistants | 30,640 | $61,990 | 5.0% |
| Economists | 17,790 | $124,720 | 4.7% |
| Economics Teachers, Postsecondary | 11,560 | $123,920 | 2.4% |
| Survey Researchers | 8,290 | $69,460 | -4.8% |

The Summary row for Economics shows an employment-weighted wage of $97,485. That is the average of the six occupations' median wages, with each occupation counted in proportion to how many people work in it. It describes the occupations, not what Economics graduates earn. "Managers, All Other" pulls that figure up. It is a catch-all, a BLS category for jobs that don't fit a more specific title, and it is both large and well paid. Without catch-alls the weighted wage is $73,105, most of it from secondary school teachers. The workbook gives you both numbers, because the right one depends on your question. Catch-alls are every occupation whose title ends in "All Other", plus General and Operations Managers.

Openings split the same way: 172,000 projected openings a year across all six occupations, or 71,100 without the catch-all. BLS openings include jobs left by workers who retire or change occupations, not only new jobs. These are openings in occupations Economics graduates *can* enter, and graduates from many other fields compete for the same jobs.

## Run it for your school

You need Python 3.11 or newer, free from [python.org](https://www.python.org/downloads/), and an internet connection. This was tested on Windows 11 with Python 3.14. The first run downloads about 55 MB of public data, and in testing it took about a minute.

1. **Get the code.** On this repository's GitHub page, choose Code > Download ZIP and unzip it. If you use git, you can clone it instead.

2. **Install the packages.** Open a terminal in the project folder (on Windows, right-click the folder and choose Open in Terminal). Create a virtual environment, a folder named `.venv` that holds this project's packages, and install the packages into it. On Windows:

   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   On Mac or Linux:

   ```
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. **Fill in your settings.** Copy `settings.example.toml` to `settings.toml`, open it in a text editor such as Notepad, and fill in these values, keeping any quotation marks:
   - `contact_email`: your email address. BLS refuses some downloads unless the request includes a contact email. The pipeline sends the address to BLS only, with each BLS download. If you publish your copy on GitHub, git leaves `settings.toml` out.
   - `unitid`: your school's IPEDS UnitID. Look your school up in [College Navigator](https://nces.ed.gov/collegenavigator/), where it is listed as "IPEDS ID".
   - `state`: the two-letter code of the state whose projections you want.
   - `metro_code` (optional): your metro area's five-digit OEWS area code. To see the codes for your state, enter `"00000"`. The run stops and lists them, so you can copy yours in and run again. Leave it as `""` to skip metro wages.
   - `programs_file` (optional): see "Using your own program names" below.

4. **Run it.** On Windows:

   ```
   .venv\Scripts\python -m labor_market
   ```

   On Mac or Linux, type `.venv/bin/python -m labor_market` instead.

   The workbook appears in `output/`. Later runs reuse the downloaded files in `raw/`. Add `--force` to download everything again.

If a setting is missing or in the wrong format, the run stops before it downloads anything and tells you what to fix. A wrong IPEDS ID or metro code is caught once the data is downloaded, with the same kind of message.

### Using your own program names

By default, results are by CIP code, the federal code for a field of study. To see your own program names, make a CSV with two columns, `program_name` and `cip`, with one row per program (see `programs.example.csv`). Put its file name in `programs_file`. A program that maps to two CIP codes gets two rows. If Excel has shortened your codes (`5.0107` for `05.0107`, or `45.1` for `45.1000`), the pipeline restores them. A program whose CIP code had no graduates in the IPEDS file still appears, with 0 awards. A CIP code that is not in the crosswalk is flagged in the Programs sheet as a possible typo.

## How it works

The pipeline uses six free sources:

| Source | Publisher | What it adds | Data year in this version |
|---|---|---|---|
| [IPEDS Completions](https://nces.ed.gov/ipeds/) | NCES | Which fields your school awards bachelor's degrees in, and how many | 2022-23 award year (final release) |
| [CIP-SOC crosswalk](https://nces.ed.gov/ipeds/cipcode/Files/CIP2020_SOC2018_Crosswalk.xlsx) | NCES and BLS | Which occupations (SOC codes) each field of study is linked to | CIP 2020 to SOC 2018 |
| [OEWS](https://www.bls.gov/oes/) (Occupational Employment and Wage Statistics), national | BLS | Jobs and wages for each occupation, nationally | May 2025 |
| [OEWS](https://www.bls.gov/oes/), metro | BLS | Jobs, wages and local concentration in your metro area | May 2025 |
| [Employment Projections](https://www.bls.gov/emp/) | BLS | Ten-year growth and yearly openings for each occupation, nationally | 2025-35 |
| [Long-term projections](https://projectionscentral.org/longterm) | Projections Central (state labor-market agencies) | Ten-year growth for each occupation in your state | 2022-32 |

It works in four steps:

1. From IPEDS, the pipeline takes every CIP code where your school awarded bachelor's degrees. Each degree counts once, under its first major.
2. The CIP-SOC crosswalk links each CIP code to the occupations (SOC codes) it prepares people for. One field can map to many occupations, and one occupation to many fields.
3. Each occupation gets its national and metro jobs and wages (OEWS), its national ten-year growth and yearly openings (BLS projections), and its state growth (Projections Central).
4. For each field, the pipeline averages the occupations' median wages and growth rates, weighting each occupation by its employment, and sums the openings. It then repeats the wage and openings without catch-all occupations.

Some problems stop the run instead of producing a quietly wrong number: a wrong IPEDS ID, a metro code that doesn't exist, a projections file whose layout changed, or state projections that changed since your first run (see "Updating when new data comes out").

## What this can't tell you

- The crosswalk is expert judgment about which occupations a field prepares people for. It does not show where your graduates actually work.
- Summed openings cover every occupation a field maps to, and those occupations hire from many fields. None of the openings are reserved for your graduates.
- BLS publishes no projections for metro areas. Local growth comes from your state, on a different cycle (2022-32) from the national projections (2025-35).
- Projections Central has no long-term projections for Hawaii. Schools there get national projections only, and the workbook says so.
- OEWS counts wage-and-salary workers only, so self-employed people are missing.
- Some wages are blank, not zero. BLS withholds some estimates, most of them metro wages. For the best-paid jobs it publishes only that the wage is above a cap, not the figure itself. That affected 208 of the 141,015 metro median wages in the May 2025 file. Blank wages drop out of the weighted figures, so a field linked to very high-paid occupations can show a lower weighted metro wage than it should. The Detail sheet marks both cases for metro wages (`metro_suppressed` and `metro_top_coded`).
- Metro wages cover metropolitan areas only. A school outside one can leave `metro_code` blank and still get national and state figures.
- BLS projects long-run trends. It does not try to predict recessions.

## What paid tools add

Paid labor-market products can add data that isn't free. The biggest is job-postings data: what employers are advertising right now, which skills they ask for, and where. Some also track where graduates end up working. Those can be worth buying. This pipeline covers the federal statistics underneath, so you can judge what a paid product would add for your school.

## Updating when new data comes out

The data releases are set in `labor_market/config.py`. Open it in a text editor; new file names follow the pattern of the current ones.

- **IPEDS Completions:** when NCES posts the next final completions file, change `IPEDS_COMPLETIONS_FILE` and `IPEDS_AWARD_YEAR`. Final releases include a revised file whose name ends in `_rv`.
- **OEWS:** BLS releases new wage estimates each spring. Change the two zip file names and `OEWS_REFERENCE`.
- **National projections:** nothing to change. BLS replaces the file each year, and the pipeline reads the years from it. Run with `--force` to fetch the new one.
- **State projections:** the pipeline keeps the state file it first downloaded. When Projections Central posts a new cycle, a run with `--force` downloads it, stops and says what changed. Check the new release, then delete `raw/state_projections_baseline.json` and run again to accept it.

## Tests (for developers)

```
.venv\Scripts\python -m pytest
```

On Mac or Linux, use `.venv/bin/python -m pytest`.

The tests use small made-up tables and never touch the network.

## Why this exists

I built the first version of this pipeline for one university's undergraduate program reviews, then rewrote it so any college can run it with its own settings. [BUILDING.md](BUILDING.md) describes how it was built.

## License

MIT. See [LICENSE](LICENSE).
