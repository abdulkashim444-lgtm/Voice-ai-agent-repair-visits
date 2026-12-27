-- PostgreSQL schema for Shramii voice agent
-- Structured booking data lives here because it has fixed relations
-- and we need constraints (especially: one technician, one slot, one visit).

CREATE TABLE technicians (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    skill       TEXT
);

CREATE TABLE customers (
    id           SERIAL PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT UNIQUE NOT NULL,
    do_not_call  BOOLEAN DEFAULT FALSE
);

CREATE TABLE visits (
    visit_id       TEXT PRIMARY KEY,
    customer_name  TEXT NOT NULL,
    phone          TEXT NOT NULL,
    appliance      TEXT NOT NULL,
    technician_id  TEXT REFERENCES technicians(id),
    slot           TEXT NOT NULL,          -- 09:00 / 11:00 / 13:00 / 15:00
    visit_date     DATE NOT NULL,
    status         TEXT DEFAULT 'booked',  -- booked/confirmed/cancelled/rescheduled
    UNIQUE (technician_id, slot, visit_date)   -- same slot cannot be booked twice
);

CREATE TABLE waiting_list (
    id              SERIAL PRIMARY KEY,
    customer_name   TEXT NOT NULL,
    phone           TEXT NOT NULL,
    appliance       TEXT NOT NULL,
    technician_id   TEXT REFERENCES technicians(id),
    preferred_slot  TEXT,
    status          TEXT DEFAULT 'waiting',  -- waiting/given_slot/still_waiting
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE call_responses (
    id            SERIAL PRIMARY KEY,
    visit_id      TEXT REFERENCES visits(visit_id),
    key_pressed   TEXT,        -- 1 / 2 / 3 / 7 / NULL for no answer
    response      TEXT NOT NULL,  -- confirmed/cancelled/reschedule/no_answer/wrong_key/do_not_call
    agent_reply   TEXT,
    created_at    TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE final_schedule (
    id             SERIAL PRIMARY KEY,
    visit_id       TEXT NOT NULL,
    customer_name  TEXT NOT NULL,
    technician_id  TEXT REFERENCES technicians(id),
    slot           TEXT NOT NULL,
    visit_date     DATE NOT NULL,
    reason         TEXT NOT NULL,   -- one-line reason from decision agent
    UNIQUE (technician_id, slot, visit_date)
);
