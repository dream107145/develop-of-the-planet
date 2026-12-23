-- What the autopilot may do for a country, and until when. An empty value means that it was never used.
ALTER TABLE countries ADD COLUMN autopilot jsonb NOT NULL DEFAULT '{}';
