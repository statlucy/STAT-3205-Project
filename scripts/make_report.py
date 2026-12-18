#!/usr/bin/env python3
"""Create the final project PDF from generated tables and figures."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "report" / "report.pdf"
FIG = ROOT / "output" / "figures"


def paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def image(name: str, width: float, height: float) -> Image:
    item = Image(str(FIG / name), width=width, height=height)
    item.hAlign = "CENTER"
    return item


def caption(text: str, style: ParagraphStyle) -> Paragraph:
    return paragraph(f"<i>{text}</i>", style)


def add_page_number(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Times-Roman", 9)
    canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawCentredString(letter[0] / 2, 0.46 * inch, str(doc.page))
    canvas.restoreState()


def table(data, widths) -> Table:
    item = Table(data, colWidths=widths, repeatRows=1, hAlign="CENTER")
    item.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("ALIGN", (0, 1), (0, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B8C2CC")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return item


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], fontName="Times-Bold", fontSize=17, leading=21, alignment=TA_CENTER, spaceAfter=5)
    byline = ParagraphStyle("byline", parent=styles["Normal"], fontName="Times-Roman", fontSize=11, leading=14, alignment=TA_CENTER, spaceAfter=12)
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName="Times-Bold", fontSize=14, leading=17, spaceBefore=5, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName="Times-Bold", fontSize=11.5, leading=14, spaceBefore=7, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName="Times-Roman", fontSize=10.2, leading=13.2, spaceAfter=6)
    small = ParagraphStyle("small", parent=body, fontSize=8.6, leading=10.5, alignment=TA_CENTER, spaceAfter=7)
    doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.72*inch, rightMargin=0.72*inch, topMargin=0.65*inch, bottomMargin=0.68*inch, title="NOAA Storm Events: Damage, Seasonality, and Fatalities")
    story = []

    # Page 1: executive summary, max one figure.
    story += [paragraph("NOAA Storm Events: Damage, Seasonality, and Fatalities, 2020-2024", title),
              paragraph("Lucy Liu, STAT 3205 Final Project<br/>December 2026", byline),
              paragraph("I declare that no generative AI tools were used in any part of this project, including the code, the analysis, and the report. Signed, Lucy Liu", body),
              paragraph("Executive summary", h1), 
              paragraph("<b>Abstract.</b> This project converts five years of National Oceanic and Atmospheric Administration (NOAA) Storm Events bulk data into a normalized SQLite database. The analysis covers 337,952 event records and 6,002 fatality-file records from 2020-2024. It asks which hazards produced the most reported dollar damage, how event timing differs across U.S. Census regions, and which location-event combinations account for the most fatality records.", body),
              paragraph("Reported property plus crop damage totaled $104.8 billion. Hurricane (Typhoon) events accounted for $50.8 billion, nearly half of the total, followed by wildfire and flash flood events. The seasonal pattern varies sharply by region: the West has its highest event count in January, the Midwest and Northeast in July, and the South in August. Fatality-file records were concentrated in heat-related events with an unknown location and in rip-current incidents occurring in water. These patterns describe NOAA reports, not a complete census of all weather impacts.", body),
              image("top_damage_event_types.png", 6.35*inch, 3.55*inch),
              caption("Figure 1. The ten event types with the largest combined reported property and crop damage. Amounts are nominal dollars.", small), PageBreak()]

    # Detailed report: design / cleaning.
    story += [paragraph("Detailed report", h1), paragraph("Data and database design", h2),
              paragraph("The data are the annual details, fatalities, and locations files in NOAA's Storm Events Database. Details has one row per event, fatalities has one row per person killed, and locations has zero or more points per event. The selected files are the November 19, 2026 revisions for 2020-2024. NOAA's field documentation defines the raw fields and the links through <font name='Courier'>EVENT_ID</font> (National Centers for Environmental Information, <i>Storm Data Bulk Data Format</i>; <i>Storm Events Database</i>).", body),
              paragraph("The relational design separates repeated entities. <font name='Courier'>episodes</font> stores one narrative per <font name='Courier'>EPISODE_ID</font>, avoiding repetition of the same system description on every event. <font name='Courier'>states</font> and <font name='Courier'>event_types</font> are lookup tables. <font name='Courier'>events</font> holds event-level timing, geography, effects, damage, and narratives. <font name='Courier'>fatalities</font> and <font name='Courier'>event_locations</font> are child tables because an event can have multiple associated people or locations. The resulting design keeps non-key attributes dependent on their table's key and removes repeated lookup values.", body),
              Image(str(ROOT / "docs" / "erd.png"), width=6.75*inch, height=3.55*inch),
              caption("Figure 2. Crow's-foot entity-relationship diagram. A crow's foot marks the many side and the bar marks the one side.", small),
              paragraph("Cleaning, loading, and validation", h2),
              paragraph("Damage strings ending in K, M, or B were converted to dollars. Blank damage fields were loaded as $0 because they contain no reported numeric estimate. This is not evidence that an event caused no loss. Begin and end times were converted to sortable ISO timestamps. Time-zone labels were split into abbreviation and UTC offset. Signless GST10 was standardized to UTC-10. Territories and water areas were retained and labelled, but omitted from the Census-region chart because the region classification does not apply to them.", body),
              paragraph("The latest location files included 3,777 points whose event IDs were absent from the corresponding detail files. Those orphan points were excluded to maintain the foreign key, and their count is retained in the manifest. The load stops if row counts, key uniqueness, parent links, nonnegative damages, event chronology, location indexes, or SQLite foreign keys fail. An <font name='Courier'>EXPLAIN QUERY PLAN</font> comparison changes from a scan of <font name='Courier'>events</font> to a search using the composite state-event-type index.", body), PageBreak()]

    # Detailed report: results RQ1 and RQ2.
    story += [paragraph("Results", h1), paragraph("Which event types generated the most reported damage?", h2),
              paragraph("Hurricane (Typhoon) was the dominant damage category across the period ($50.8 billion), roughly five times wildfire's $10.3 billion. Hurricane damage was especially high in 2020 ($15.9 billion) and 2022 ($15.2 billion). Wildfire reported damage peaked in 2023 at $5.9 billion. Flash floods and tornadoes also appear among the highest total-damage types, but their annual totals were much smaller than the hurricane total in the two hurricane-heavy years.", body),
              table([["Year", "Events", "Damage ($B)", "Event-record deaths"], ["2020", "61,281", "27.31", "897"], ["2021", "61,389", "19.96", "1,260"], ["2022", "69,887", "21.82", "1,220"], ["2023", "75,593", "17.72", "1,463"], ["2024", "69,802", "18.00", "1,141"]], [0.9*inch, 1.2*inch, 1.25*inch, 1.55*inch]),
              caption("Table 1. Annual NOAA Storm Events summary.", small),
              image("annual_damage_top_types.png", 6.25*inch, 3.45*inch),
              caption("Figure 3. Year-to-year reported damage for the six event types with the highest five-year totals.", small),
              paragraph("How does seasonality differ by Census region?", h2),
              paragraph("The regional monthly profiles have different peaks. The Midwest's highest count was 15,038 events in July and the Northeast's was 6,985 in July. The South peaked later, with 17,546 events in August. The West's high point was 6,984 in January. Aggregating five years illustrates recurring seasonal concentration rather than the timing of an individual disaster.", body), PageBreak(),
              paragraph("Regional seasonality", h2), image("monthly_events_by_region.png", 6.25*inch, 3.45*inch),
              caption("Figure 4. Recorded event counts by month across the four U.S. Census regions, aggregated over 2020-2024.", small),
              paragraph("Where were fatalities recorded?", h2),
              paragraph("The person-level file records setting as well as an event link. The leading combinations were unknown location with Excessive Heat (1,277 records), unknown location with Heat (742), and in water with Rip Current (376). Unknown settings dominate the first two results, which limits a fine-grained interpretation of where heat-related deaths occurred. These are fatality-file records, not the separate event-level death fields.", body),
              table([["Fatality location", "Event type", "Records"], ["Unknown", "Excessive Heat", "1,277"], ["Unknown", "Heat", "742"], ["In Water", "Rip Current", "376"], ["Outside/Open Areas", "Heat", "235"], ["Outside/Open Areas", "Excessive Heat", "229"]], [1.75*inch, 2.35*inch, 0.75*inch]),
              caption("Table 2. Most frequent fatality-location and event-type combinations.", small), PageBreak(),
              paragraph("Fatality contexts", h2), image("fatality_locations.png", 6.35*inch, 4.0*inch),
              caption("Figure 5. Fifteen leading combinations in the person-level fatalities file.", small),
              paragraph("Limitations and ethics", h2),
              paragraph("Storm Events is a reporting database, not a complete and error-free measure of every weather impact. More populous or better-monitored places may have more reports. Damage fields are estimates, and treating blank damage as zero reported dollars can understate actual loss. Nominal dollars are not adjusted for inflation, so they do not have equal purchasing power across years. Reporting practices may also vary by jurisdiction and event type.", body),
              paragraph("Fatality records concern real people. This report uses only aggregates and does not attempt to identify individuals. Results involving unknown settings indicate incomplete context rather than a physical place. The database supports descriptive analysis and transparency about data quality, not causal claims about a region, population, or agency.", body), PageBreak()]

    # Appendix.
    story += [paragraph("Appendix: reproducibility", h1),
              paragraph("The repository contains a downloader that discovers the latest filename for each annual file rather than hard-coding revision suffixes. It writes a manifest with the selected filenames and SHA-256 hashes. <font name='Courier'>schema.sql</font> defines the SQLite tables and constraints; <font name='Courier'>queries.sql</font> contains six commented queries, including joins, aggregations, and subqueries; and <font name='Courier'>scripts/lookup.py</font> uses a parameterized state lookup. The build script creates two indexes and saves its query-plan comparison. All report figures and tables are generated from SQLite by <font name='Courier'>scripts/analyze.py</font>. The README gives exact commands for a clean rebuild.", body),
              paragraph("References", h2),
              paragraph("National Centers for Environmental Information. <i>Storm Data Bulk Data Format</i>. Supplied with NOAA Storm Events bulk CSV files.", body),
              paragraph("National Centers for Environmental Information. <i>Storm Events Database</i>. https://www.ncei.noaa.gov/access/storm-events-database/", body)]
    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
