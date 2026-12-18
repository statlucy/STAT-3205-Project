#!/usr/bin/env python3
"""Download the newest NOAA Storm Events files for a requested set of years.

The NOAA filenames include a revision date, so this script discovers filenames from
the directory listing rather than hard-coding a creation-date suffix.  It records
the exact downloaded source URLs, filenames, timestamps, and SHA-256 hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
KINDS = ("details", "fatalities", "locations")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def newest_names(index_html: str, year: int, kind: str) -> str:
    pattern = rf"StormEvents_{kind}-ftp_v1\.0_d{year}_c(\d{{8}})\.csv\.gz"
    choices = re.findall(pattern, index_html)
    if not choices:
        raise RuntimeError(f"No {kind} file was listed for {year}.")
    date = max(choices)
    return f"StormEvents_{kind}-ftp_v1.0_d{year}_c{date}.csv.gz"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", nargs="+", type=int, default=[2020, 2021, 2022, 2023, 2024])
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    with urllib.request.urlopen(BASE_URL) as response:
        index_html = response.read().decode("utf-8", errors="replace")

    manifest = {"retrieved_utc": datetime.now(timezone.utc).isoformat(), "base_url": BASE_URL, "files": []}
    for year in args.years:
        for kind in KINDS:
            name = newest_names(index_html, year, kind)
            destination = args.output_dir / name
            url = BASE_URL + name
            print(f"Downloading {name}")
            urllib.request.urlretrieve(url, destination)
            manifest["files"].append({"year": year, "kind": kind, "filename": name,
                                      "url": url, "sha256": sha256(destination),
                                      "bytes": destination.stat().st_size})

    with (args.output_dir / "download_manifest.json").open("w", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)


if __name__ == "__main__":
    main()
