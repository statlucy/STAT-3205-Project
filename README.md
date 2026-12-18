# NOAA Storm Events, 2020-2024

This project builds a normalized SQLite database from five years of NOAA Storm Events bulk files and answers three questions:

1. Which event types generated the largest reported property and crop damage, and how did the leading types change by year?
2. How does the monthly timing of recorded events differ across the four U.S. Census regions?
3. Which combinations of fatality setting and event type appear most often in the fatality file?

The selected period contains 337,952 event records, 6,002 fatality-file records, and 241,565 linked event-location records after cleaning.

## Rebuild from a fresh clone

The following commands are run from the repository root on Linux or macOS. Windows users can run them in WSL or adapt `python3` to `python`.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_data.py --years 2020 2021 2022 2023 2024 --output-dir data/raw
python scripts/build_database.py --raw-dir data/raw
python scripts/analyze.py
python scripts/make_report.py
```

The download script discovers each newest file from NOAA's directory listing rather than assuming a revision suffix. It writes `data/raw/download_manifest.json`, which records the exact file versions and SHA-256 hashes. Raw files, the SQLite database, and the virtual environment are intentionally ignored by Git.

## Repository guide

- `scripts/download_data.py` discovers and downloads the three annual NOAA file types.
- `schema.sql` creates normalized lookup, episode, event, fatality, and location tables.
- `docs/erd.svg` is the crow's-foot ERD and it is generated from `docs/erd.dot`.
- `scripts/build_database.py` cleans, loads, checks, and indexes the SQLite database.
- `queries.sql` contains six documented analytical queries.
- `scripts/lookup.py` demonstrates a parameterized lookup by state.
- `scripts/analyze.py` writes the four figures and four CSV tables in `output/`.
- `scripts/make_report.py` creates `output/report/report.pdf`, the submitted report.

## Cleaning choices

NOAA's `K`, `M`, and `B` suffixes are converted to dollar amounts. Missing damage entries are stored as zero because no numeric loss was reported. This is an assumption about reported loss, not evidence that no loss occurred. Dates are stored as sortable ISO timestamps. Time-zone labels are split into the abbreviation and offset from UTC. The signless `GST10` is interpreted as UTC-10 under NOAA's standard-time convention. Territorial and marine/water records are retained in the database and labelled in the `states` lookup table, but the four-region seasonal chart excludes them because Census regions do not apply. The latest location release contains 3,777 points whose event IDs have no matching detail event. They are excluded to preserve the foreign key and their count is recorded in the manifest.

## Automated checks

The build stops if: loaded event count differs from raw detail rows; event or fatality keys duplicate; a fatality or location lacks a parent event; a damage value is negative; an event ends before it begins; a location index duplicates within an event; or a SQLite foreign key fails. The build also writes `output/tables/query_plan.txt`, showing the selected query before and after its composite index.

## Sources

NOAA National Centers for Environmental Information, *Storm Events Database*, bulk CSV files and field documentation, accessed December 2026. https://www.ncei.noaa.gov/access/storm-events-database/
