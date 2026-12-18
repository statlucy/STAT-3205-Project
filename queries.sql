-- Q1. Which event types had the largest reported combined property and crop damage from 2020-2024?
SELECT event_type,
       COUNT(*) AS events,
       ROUND(SUM(property_damage_dollars + crop_damage_dollars), 2) AS total_damage_dollars
FROM events
GROUP BY event_type
ORDER BY total_damage_dollars DESC
LIMIT 10;

-- Q2. How many events, reported damage dollars, and event-recorded deaths occurred each year?
SELECT event_year,
       COUNT(*) AS event_count,
       SUM(property_damage_dollars + crop_damage_dollars) AS total_damage_dollars,
       SUM(deaths_direct + deaths_indirect) AS reported_deaths
FROM events
GROUP BY event_year
ORDER BY event_year;

-- Q3. Which states had the most tornado events? (JOIN with the state lookup table.)
SELECT s.state_name, s.census_region, COUNT(*) AS tornado_events
FROM events AS e
JOIN states AS s ON s.state_name = e.state_name
WHERE e.event_type = 'Tornado' AND s.jurisdiction_type = 'state'
GROUP BY s.state_name, s.census_region
ORDER BY tornado_events DESC
LIMIT 15;

-- Q4. Where did fatal incidents occur, and which event type was involved? (JOIN events and fatalities.)
SELECT f.fatality_location, e.event_type, COUNT(*) AS fatalities
FROM fatalities AS f
JOIN events AS e ON e.event_id = f.event_id
GROUP BY f.fatality_location, e.event_type
ORDER BY fatalities DESC
LIMIT 15;

-- Q5. In which month did each census region have its largest event count? (Subquery plus JOIN.)
SELECT monthly.census_region, monthly.month_number, monthly.event_count
FROM (
    SELECT s.census_region, e.month_number, COUNT(*) AS event_count
    FROM events AS e
    JOIN states AS s ON s.state_name = e.state_name
    WHERE s.census_region IS NOT NULL
    GROUP BY s.census_region, e.month_number
) AS monthly
WHERE monthly.event_count = (
    SELECT MAX(other_month.event_count)
    FROM (
        SELECT s2.census_region, e2.month_number, COUNT(*) AS event_count
        FROM events AS e2
        JOIN states AS s2 ON s2.state_name = e2.state_name
        WHERE s2.census_region IS NOT NULL
        GROUP BY s2.census_region, e2.month_number
    ) AS other_month
    WHERE other_month.census_region = monthly.census_region
)
ORDER BY monthly.census_region;

-- Q6. Which event types have more fatality-file records than the average event type?
SELECT event_type, fatality_records
FROM (
    SELECT e.event_type, COUNT(f.fatality_id) AS fatality_records
    FROM events AS e
    LEFT JOIN fatalities AS f ON f.event_id = e.event_id
    GROUP BY e.event_type
) AS type_fatalities
WHERE fatality_records > (
    SELECT AVG(fatality_records)
    FROM (
        SELECT COUNT(f2.fatality_id) AS fatality_records
        FROM events AS e2
        LEFT JOIN fatalities AS f2 ON f2.event_id = e2.event_id
        GROUP BY e2.event_type
    )
)
ORDER BY fatality_records DESC;
