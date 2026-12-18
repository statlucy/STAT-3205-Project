#!/usr/bin/env python3
"""Reusable parameterized event lookup for the project database."""
from __future__ import annotations

import sqlite3
from pathlib import Path


def events_in_state(database: Path | str, state_name: str, limit: int = 20) -> list[tuple]:
    """Return recent events in one state without constructing SQL from user text."""
    sql = """
        SELECT event_id, event_year, event_type, begin_datetime, property_damage_dollars
        FROM events
        WHERE state_name = ?
        ORDER BY begin_datetime DESC
        LIMIT ?
    """
    with sqlite3.connect(database) as connection:
        return connection.execute(sql, (state_name.upper(), limit)).fetchall()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("state")
    parser.add_argument("--database", default="data/processed/storm_events.sqlite")
    args = parser.parse_args()
    for row in events_in_state(args.database, args.state):
        print(row)
