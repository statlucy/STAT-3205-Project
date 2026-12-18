#!/usr/bin/env python3
"""Write figures/tables from SQLite queries."""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

sns.set_theme(style="whitegrid", context="notebook")


def save_table(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, default=Path("data/processed/storm_events.sqlite"))
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    figures = args.output_dir / "figures"
    tables = args.output_dir / "tables"
    figures.mkdir(parents=True, exist_ok=True)
    tables.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(args.database)

    # RQ1: Which event types account for the largest reported damage, and how did it change by year?
    damage_types = pd.read_sql_query("""
        SELECT event_type, COUNT(*) AS event_count,
               SUM(property_damage_dollars + crop_damage_dollars) AS total_damage_dollars
        FROM events GROUP BY event_type ORDER BY total_damage_dollars DESC LIMIT 10
    """, con)
    damage_types["total_damage_billions"] = damage_types["total_damage_dollars"] / 1e9
    save_table(damage_types, tables / "top_damage_event_types.csv")
    chart = damage_types.sort_values("total_damage_billions")
    fig, ax = plt.subplots(figsize=(9, 5.4))
    ax.barh(chart["event_type"], chart["total_damage_billions"], color="#2A6F97")
    ax.set(title="Largest reported storm-event damage totals, 2020-2024", xlabel="Reported property + crop damage (billions of dollars)", ylabel="Event type")
    for y, x in enumerate(chart["total_damage_billions"]):
        ax.text(x, y, f" {x:.1f}", va="center", fontsize=9)
    fig.tight_layout(); fig.savefig(figures / "top_damage_event_types.png", dpi=220); plt.close(fig)

    top_types = damage_types.head(6)["event_type"].tolist()
    annual_damage = pd.read_sql_query("""
        SELECT event_year, event_type,
               SUM(property_damage_dollars + crop_damage_dollars) / 1e9 AS damage_billions
        FROM events WHERE event_type IN ({})
        GROUP BY event_year, event_type
        ORDER BY event_year, event_type
    """.format(",".join("?" for _ in top_types)), con, params=top_types)
    fig, ax = plt.subplots(figsize=(9, 5.4))
    sns.lineplot(annual_damage, x="event_year", y="damage_billions", hue="event_type", marker="o", linewidth=2.2, ax=ax)
    ax.set(title="Annual reported damage for the six most damaging event types", xlabel="Year", ylabel="Reported damage (billions of dollars)")
    ax.set_xticks(range(2020, 2025)); ax.legend(title="Event type", bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout(); fig.savefig(figures / "annual_damage_top_types.png", dpi=220); plt.close(fig)

    # RQ2: How do event counts vary by month across Census regions?
    seasonality = pd.read_sql_query("""
        SELECT s.census_region, e.month_number, COUNT(*) AS event_count
        FROM events e JOIN states s ON s.state_name = e.state_name
        WHERE s.census_region IS NOT NULL
        GROUP BY s.census_region, e.month_number
        ORDER BY s.census_region, e.month_number
    """, con)
    save_table(seasonality, tables / "monthly_events_by_region.csv")
    fig, ax = plt.subplots(figsize=(9, 5.4))
    sns.lineplot(seasonality, x="month_number", y="event_count", hue="census_region", marker="o", linewidth=2.2, ax=ax)
    ax.set(title="Storm-event seasonality differs across Census regions", xlabel="Month", ylabel="Number of recorded events")
    ax.set_xticks(range(1, 13)); ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.legend(title="Region"); fig.tight_layout(); fig.savefig(figures / "monthly_events_by_region.png", dpi=220); plt.close(fig)

    # RQ3: In which settings were fatalities recorded, and which events dominated them?
    fatality_places = pd.read_sql_query("""
        SELECT f.fatality_location, e.event_type, COUNT(*) AS fatality_count
        FROM fatalities f JOIN events e ON e.event_id = f.event_id
        WHERE f.fatality_location IS NOT NULL
        GROUP BY f.fatality_location, e.event_type
        ORDER BY fatality_count DESC LIMIT 15
    """, con)
    save_table(fatality_places, tables / "fatality_location_by_event_type.csv")
    labels = fatality_places["fatality_location"] + " - " + fatality_places["event_type"]
    fig, ax = plt.subplots(figsize=(10, 6.3))
    ax.barh(labels.iloc[::-1], fatality_places["fatality_count"].iloc[::-1], color="#C8553D")
    ax.set(title="Most common fatality location and event-type combinations", xlabel="Fatality-file records", ylabel="Location - event type")
    fig.tight_layout(); fig.savefig(figures / "fatality_locations.png", dpi=220); plt.close(fig)

    annual_summary = pd.read_sql_query("""
        SELECT event_year, COUNT(*) AS event_count,
               SUM(property_damage_dollars + crop_damage_dollars) AS total_damage_dollars,
               SUM(deaths_direct + deaths_indirect) AS event_record_deaths
        FROM events GROUP BY event_year ORDER BY event_year
    """, con)
    annual_summary["total_damage_billions"] = annual_summary["total_damage_dollars"] / 1e9
    save_table(annual_summary, tables / "annual_storm_summary.csv")
    con.close()
    print(f"Wrote 4 figures and 4 tables to {args.output_dir}")


if __name__ == "__main__":
    main()
