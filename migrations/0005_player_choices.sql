-- Stage 2 rules: a tax change waits for the next day, and each country has a share of the planetary reserve.
ALTER TABLE countries
    ADD COLUMN tax_next integer NOT NULL DEFAULT -1 CHECK (tax_next BETWEEN -1 AND 1000000),
    ADD COLUMN reserve_bought jsonb NOT NULL DEFAULT '{}';
