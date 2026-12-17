PRAGMA foreign_keys = ON;

CREATE TABLE states (
    state_name TEXT PRIMARY KEY,
    state_fips INTEGER NOT NULL,
    jurisdiction_type TEXT NOT NULL CHECK (jurisdiction_type IN ('state', 'territory', 'water')),
    census_region TEXT,
    UNIQUE (state_fips)
);

CREATE TABLE event_types (
    event_type TEXT PRIMARY KEY
);

CREATE TABLE episodes (
    episode_id INTEGER PRIMARY KEY,
    episode_narrative TEXT
);

CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    episode_id INTEGER NOT NULL REFERENCES episodes(episode_id),
    state_name TEXT NOT NULL REFERENCES states(state_name),
    event_type TEXT NOT NULL REFERENCES event_types(event_type),
    event_year INTEGER NOT NULL CHECK (event_year BETWEEN 2000 AND 2100),
    month_number INTEGER NOT NULL CHECK (month_number BETWEEN 1 AND 12),
    cz_type TEXT,
    cz_fips INTEGER,
    cz_name TEXT,
    wfo TEXT,
    timezone_name TEXT,
    utc_offset_hours INTEGER,
    begin_datetime TEXT NOT NULL,
    end_datetime TEXT NOT NULL,
    injuries_direct INTEGER NOT NULL DEFAULT 0 CHECK (injuries_direct >= 0),
    injuries_indirect INTEGER NOT NULL DEFAULT 0 CHECK (injuries_indirect >= 0),
    deaths_direct INTEGER NOT NULL DEFAULT 0 CHECK (deaths_direct >= 0),
    deaths_indirect INTEGER NOT NULL DEFAULT 0 CHECK (deaths_indirect >= 0),
    property_damage_dollars REAL NOT NULL DEFAULT 0 CHECK (property_damage_dollars >= 0),
    crop_damage_dollars REAL NOT NULL DEFAULT 0 CHECK (crop_damage_dollars >= 0),
    magnitude REAL,
    magnitude_type TEXT,
    tor_f_scale TEXT,
    begin_lat REAL,
    begin_lon REAL,
    end_lat REAL,
    end_lon REAL,
    event_narrative TEXT,
    data_source TEXT,
    CHECK (end_datetime >= begin_datetime)
);

CREATE TABLE fatalities (
    fatality_id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    fatality_datetime TEXT,
    fatality_type TEXT,
    age INTEGER CHECK (age BETWEEN 0 AND 120),
    sex TEXT,
    fatality_location TEXT
);

CREATE TABLE event_locations (
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    location_index INTEGER NOT NULL,
    location_name TEXT,
    range_miles REAL,
    azimuth TEXT,
    latitude REAL,
    longitude REAL,
    PRIMARY KEY (event_id, location_index)
);
