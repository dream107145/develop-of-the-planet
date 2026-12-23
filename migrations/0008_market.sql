-- Stage 3 market: what happened to a country lately, and quick access to the latest trades.
ALTER TABLE countries ADD COLUMN events jsonb NOT NULL DEFAULT '[]';
CREATE INDEX trades_by_time ON trades (planet_id, minute);
CREATE INDEX trades_by_good ON trades (planet_id, res, minute);
