#!/usr/bin/env python3
"""Clean NOAA Storm Events CSV files, load SQLite, and run integrity checks."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd

YEARS = [2020, 2021, 2022, 2023, 2024]
KINDS = ("details", "fatalities", "locations")
WATER_NAMES = {
    "ATLANTIC NORTH", "ATLANTIC SOUTH", "E PACIFIC", "GUAM WATERS", "GULF OF ALASKA",
    "GULF OF MEXICO", "HAWAII WATERS", "LAKE ERIE", "LAKE HURON", "LAKE MICHIGAN",
    "LAKE ONTARIO", "LAKE ST CLAIR", "LAKE SUPERIOR", "ST LAWRENCE R",
}
TERRITORY_NAMES = {"AMERICAN SAMOA", "GUAM", "PUERTO RICO", "VIRGIN ISLANDS"}
REGIONS = {
    "Northeast": {"CONNECTICUT", "MAINE", "MASSACHUSETTS", "NEW HAMPSHIRE", "RHODE ISLAND", "VERMONT", "NEW JERSEY", "NEW YORK", "PENNSYLVANIA"},
    "Midwest": {"ILLINOIS", "INDIANA", "MICHIGAN", "OHIO", "WISCONSIN", "IOWA", "KANSAS", "MINNESOTA", "MISSOURI", "NEBRASKA", "NORTH DAKOTA", "SOUTH DAKOTA"},
    "South": {"DELAWARE", "DISTRICT OF COLUMBIA", "FLORIDA", "GEORGIA", "MARYLAND", "NORTH CAROLINA", "SOUTH CAROLINA", "VIRGINIA", "WEST VIRGINIA", "ALABAMA", "KENTUCKY", "MISSISSIPPI", "TENNESSEE", "ARKANSAS", "LOUISIANA", "OKLAHOMA", "TEXAS"},
    "West": {"ARIZONA", "COLORADO", "IDAHO", "MONTANA", "NEVADA", "NEW MEXICO", "UTAH", "WYOMING", "ALASKA", "CALIFORNIA", "HAWAII", "OREGON", "WASHINGTON"},
}
STATE_TO_REGION = {state: region for region, states in REGIONS.items() for state in states}


def assert_check(condition: bool, message: str) -> None:
    """Use explicit messages so failed data checks stop the build informatively."""
    assert condition, f"Data check failed: {message}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def count_csv_rows(path: Path) -> int:
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as stream:
        return max(sum(1 for _ in stream) - 1, 0)


def selected_files(raw_dir: Path, year: int, kind: str) -> Path:
    candidates = sorted(raw_dir.glob(f"StormEvents_{kind}-ftp_v1.0_d{year}_c*.csv.gz"))
    if not candidates:
        raise FileNotFoundError(f"Missing {kind} file for {year} under {raw_dir}")
    # Creation date is an eight-digit lexicographically sortable date.
    return max(candidates, key=lambda p: re.search(r"_c(\d{8})\.csv\.gz$", p.name).group(1))


def damage_to_dollars(value: object) -> float:
    """Convert NOAA's K/M/B suffixes. Blank values mean no dollar estimate was reported."""
    if pd.isna(value) or str(value).strip() == "":
        return 0.0
    text = str(value).strip().upper().replace(",", "")
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)([KMB]?)", text)
    if not match:
        raise ValueError(f"Unrecognized NOAA damage value: {value!r}")
    multiplier = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[match.group(2)]
    return float(match.group(1)) * multiplier


def timezone_offset(value: object) -> tuple[str | None, int | None]:
    if pd.isna(value) or str(value).strip() == "":
        return None, None
    text = str(value).strip().upper()
    match = re.fullmatch(r"([A-Z]+)([+-]?)(\d+)", text)
    if not match:
        raise ValueError(f"Unrecognized NOAA time zone: {value!r}")
    label, sign, hours = match.groups()
    # NOAA's GST10 omits a sign; it denotes the same UTC-minus convention as HST-10.
    return label, int(f"{sign or '-'}{hours}")


def iso_date(values: pd.Series, fmt: str) -> pd.Series:
    parsed = pd.to_datetime(values, format=fmt, errors="coerce")
    if parsed.isna().any():
        bad = values[parsed.isna()].head(3).tolist()
        raise ValueError(f"Could not parse date/time values: {bad}")
    return parsed.dt.strftime("%Y-%m-%d %H:%M:%S")


def nullable_text(values: pd.Series) -> pd.Series:
    return values.where(values.notna(), None).astype(object)


def clean_details(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frame = raw.copy()
    frame.columns = frame.columns.str.upper()
    frame["STATE"] = frame["STATE"].str.strip().str.upper()
    frame["EVENT_TYPE"] = frame["EVENT_TYPE"].str.strip()
    frame["BEGIN_DATETIME"] = iso_date(frame["BEGIN_DATE_TIME"], "%d-%b-%y %H:%M:%S")
    frame["END_DATETIME"] = iso_date(frame["END_DATE_TIME"], "%d-%b-%y %H:%M:%S")
    zones = frame["CZ_TIMEZONE"].map(timezone_offset)
    frame["TIMEZONE_NAME"] = zones.map(lambda pair: pair[0])
    frame["UTC_OFFSET_HOURS"] = zones.map(lambda pair: pair[1])
    frame["PROPERTY_DAMAGE_DOLLARS"] = frame["DAMAGE_PROPERTY"].map(damage_to_dollars)
    frame["CROP_DAMAGE_DOLLARS"] = frame["DAMAGE_CROPS"].map(damage_to_dollars)
    for col in ["INJURIES_DIRECT", "INJURIES_INDIRECT", "DEATHS_DIRECT", "DEATHS_INDIRECT"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce").fillna(0).astype("int64")
    frame["MONTH_NUMBER"] = pd.to_numeric(frame["BEGIN_YEARMONTH"], errors="raise").astype("int64") % 100

    states = frame[["STATE", "STATE_FIPS"]].drop_duplicates().rename(columns={"STATE": "state_name", "STATE_FIPS": "state_fips"})
    states["state_fips"] = states["state_fips"].astype("int64")
    states["jurisdiction_type"] = states["state_name"].map(lambda x: "water" if x in WATER_NAMES else "territory" if x in TERRITORY_NAMES else "state")
    states["census_region"] = states["state_name"].map(STATE_TO_REGION)

    types = frame[["EVENT_TYPE"]].drop_duplicates().rename(columns={"EVENT_TYPE": "event_type"})
    episodes = (frame.sort_values("EPISODE_ID").groupby("EPISODE_ID", as_index=False)["EPISODE_NARRATIVE"].first()
                .rename(columns={"EPISODE_ID": "episode_id", "EPISODE_NARRATIVE": "episode_narrative"}))

    event_columns = {
        "EVENT_ID": "event_id", "EPISODE_ID": "episode_id", "STATE": "state_name", "EVENT_TYPE": "event_type",
        "YEAR": "event_year", "MONTH_NUMBER": "month_number", "CZ_TYPE": "cz_type", "CZ_FIPS": "cz_fips",
        "CZ_NAME": "cz_name", "WFO": "wfo", "TIMEZONE_NAME": "timezone_name", "UTC_OFFSET_HOURS": "utc_offset_hours",
        "BEGIN_DATETIME": "begin_datetime", "END_DATETIME": "end_datetime", "INJURIES_DIRECT": "injuries_direct",
        "INJURIES_INDIRECT": "injuries_indirect", "DEATHS_DIRECT": "deaths_direct", "DEATHS_INDIRECT": "deaths_indirect",
        "PROPERTY_DAMAGE_DOLLARS": "property_damage_dollars", "CROP_DAMAGE_DOLLARS": "crop_damage_dollars",
        "MAGNITUDE": "magnitude", "MAGNITUDE_TYPE": "magnitude_type", "TOR_F_SCALE": "tor_f_scale",
        "BEGIN_LAT": "begin_lat", "BEGIN_LON": "begin_lon", "END_LAT": "end_lat", "END_LON": "end_lon",
        "EVENT_NARRATIVE": "event_narrative", "DATA_SOURCE": "data_source",
    }
    events = frame[list(event_columns)].rename(columns=event_columns)
    events["event_id"] = events["event_id"].astype("int64")
    events["episode_id"] = events["episode_id"].astype("int64")
    events["event_year"] = events["event_year"].astype("int64")
    for col in ["cz_fips", "utc_offset_hours", "magnitude", "begin_lat", "begin_lon", "end_lat", "end_lon"]:
        events[col] = pd.to_numeric(events[col], errors="coerce")
    for col in events.select_dtypes(include="object"):
        events[col] = nullable_text(events[col])
    return states, types, episodes, events


def clean_fatalities(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw.copy()
    frame.columns = frame.columns.str.upper()
    frame["FATALITY_DATETIME"] = pd.to_datetime(frame["FATALITY_DATE"], format="%m/%d/%Y %H:%M:%S", errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    result = frame[["FATALITY_ID", "EVENT_ID", "FATALITY_DATETIME", "FATALITY_TYPE", "FATALITY_AGE", "FATALITY_SEX", "FATALITY_LOCATION"]].rename(columns={
        "FATALITY_ID": "fatality_id", "EVENT_ID": "event_id", "FATALITY_DATETIME": "fatality_datetime",
        "FATALITY_TYPE": "fatality_type", "FATALITY_AGE": "age", "FATALITY_SEX": "sex", "FATALITY_LOCATION": "fatality_location"})
    result["fatality_id"] = result["fatality_id"].astype("int64")
    result["event_id"] = result["event_id"].astype("int64")
    result["age"] = pd.to_numeric(result["age"], errors="coerce")
    for col in result.select_dtypes(include="object"):
        result[col] = nullable_text(result[col])
    return result


def clean_locations(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw.copy()
    frame.columns = frame.columns.str.upper()
    result = frame[["EVENT_ID", "LOCATION_INDEX", "LOCATION", "RANGE", "AZIMUTH", "LATITUDE", "LONGITUDE"]].rename(columns={
        "EVENT_ID": "event_id", "LOCATION_INDEX": "location_index", "LOCATION": "location_name", "RANGE": "range_miles", "AZIMUTH": "azimuth",
        "LATITUDE": "latitude", "LONGITUDE": "longitude"})
    result["event_id"] = result["event_id"].astype("int64")
    result["location_index"] = result["location_index"].astype("int64")
    for col in ["range_miles", "latitude", "longitude"]:
        result[col] = pd.to_numeric(result[col], errors="coerce")
    for col in result.select_dtypes(include="object"):
        result[col] = nullable_text(result[col])
    return result


def check_data(events: pd.DataFrame, fatalities: pd.DataFrame, locations: pd.DataFrame, expected_events: int) -> None:
    assert_check(len(events) == expected_events, "loaded event count does not match raw detail-file row count")
    assert_check(events["event_id"].is_unique, "EVENT_ID is not unique in the selected detail files")
    assert_check(fatalities["fatality_id"].is_unique, "FATALITY_ID is not unique in the selected fatality files")
    assert_check(set(fatalities["event_id"]).issubset(set(events["event_id"])), "a fatality refers to an absent event")
    assert_check((events[["property_damage_dollars", "crop_damage_dollars"]] >= 0).all().all(), "negative damage dollars found")
    assert_check((events["end_datetime"] >= events["begin_datetime"]).all(), "an event ends before it begins")
    assert_check(set(locations["event_id"]).issubset(set(events["event_id"])), "a location refers to an absent event")
    assert_check(not locations.duplicated(["event_id", "location_index"]).any(), "duplicate event-location index pairs found")


def explain_plans(connection: sqlite3.Connection, output: Path) -> None:
    sql = "SELECT event_id, begin_datetime FROM events WHERE state_name = 'TEXAS' AND event_type = 'Tornado'"
    before = connection.execute("EXPLAIN QUERY PLAN " + sql).fetchall()
    connection.executescript("CREATE INDEX idx_events_state_type ON events(state_name, event_type);\nCREATE INDEX idx_fatalities_event_id ON fatalities(event_id);")
    after = connection.execute("EXPLAIN QUERY PLAN " + sql).fetchall()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as stream:
        stream.write("Query: " + sql + "\n\nBefore index:\n")
        stream.writelines(f"{row}\n" for row in before)
        stream.write("\nAfter idx_events_state_type:\n")
        stream.writelines(f"{row}\n" for row in after)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--database", type=Path, default=Path("data/processed/storm_events.sqlite"))
    parser.add_argument("--schema", type=Path, default=Path("schema.sql"))
    parser.add_argument("--years", nargs="+", type=int, default=YEARS)
    args = parser.parse_args()
    files = {(year, kind): selected_files(args.raw_dir, year, kind) for year in args.years for kind in KINDS}
    manifest = [{"year": y, "kind": k, "filename": path.name, "sha256": sha256(path), "raw_rows": count_csv_rows(path)} for (y, k), path in files.items()]
    details_raw = pd.concat([pd.read_csv(files[(year, "details")], low_memory=False) for year in args.years], ignore_index=True)
    fatalities_raw = pd.concat([pd.read_csv(files[(year, "fatalities")], low_memory=False) for year in args.years], ignore_index=True)
    locations_raw = pd.concat([pd.read_csv(files[(year, "locations")], low_memory=False) for year in args.years], ignore_index=True)
    states, types, episodes, events = clean_details(details_raw)
    fatalities = clean_fatalities(fatalities_raw)
    locations = clean_locations(locations_raw)
    # NOAA's location release can contain event IDs absent from the matching annual
    # detail release.  They cannot satisfy the foreign key, so retain their count
    # in the cleaning manifest and load only locations linked to a selected event.
    orphan_location_count = int((~locations["event_id"].isin(events["event_id"])).sum())
    locations = locations.loc[locations["event_id"].isin(events["event_id"])].copy()
    check_data(events, fatalities, locations, sum(item["raw_rows"] for item in manifest if item["kind"] == "details"))
    args.database.parent.mkdir(parents=True, exist_ok=True)
    if args.database.exists():
        args.database.unlink()
    with sqlite3.connect(args.database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(args.schema.read_text(encoding="utf-8"))
        states.to_sql("states", connection, if_exists="append", index=False)
        types.to_sql("event_types", connection, if_exists="append", index=False)
        episodes.to_sql("episodes", connection, if_exists="append", index=False)
        events.to_sql("events", connection, if_exists="append", index=False)
        fatalities.to_sql("fatalities", connection, if_exists="append", index=False)
        locations.to_sql("event_locations", connection, if_exists="append", index=False)
        assert_check(connection.execute("PRAGMA foreign_key_check").fetchone() is None, "SQLite foreign-key validation failed")
        explain_plans(connection, Path("output/tables/query_plan.txt"))
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    with (args.raw_dir / "download_manifest.json").open("w", encoding="utf-8") as stream:
        json.dump({"selected_files": manifest, "orphan_locations_excluded": orphan_location_count}, stream, indent=2)
    print(f"Built {args.database} with {len(events):,} events, {len(fatalities):,} fatalities, and {len(locations):,} locations.")


if __name__ == "__main__":
    main()
