-- How many planet minutes pass in one real minute. started_at is the moment at which minute 0 would have been
-- at the present speed, so it moves when the speed changes.
ALTER TABLE planets ADD speed smallint NOT NULL DEFAULT 1 CHECK (speed BETWEEN 1 AND 240);
