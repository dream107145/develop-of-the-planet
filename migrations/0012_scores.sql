-- Doc 16 section 3: what the daily score needs, and the score itself in millionths.
-- It stays empty for days before this migration and for a country's incomplete first day.
ALTER TABLE country_days
    ADD COLUMN tech integer NOT NULL DEFAULT 0,       -- different kinds of building upgraded so far
    ADD COLUMN partners integer NOT NULL DEFAULT 0,   -- different countries traded with so far
    ADD COLUMN contracts integer NOT NULL DEFAULT 0,  -- contract part of the score, in millionths
    ADD COLUMN score integer CHECK (score BETWEEN 0 AND 1000000);
-- Countries with whom a contract worth enough has been fulfilled.
ALTER TABLE countries ADD COLUMN pacts text[] NOT NULL DEFAULT '{}';
