-- Decision T1 of Stage 3: computer-run countries on planets with few players. They have no owner.
ALTER TABLE charters ADD COLUMN computer boolean NOT NULL DEFAULT false;
DO $$
DECLARE rule text;
BEGIN
    SELECT conname INTO STRICT rule FROM pg_constraint
    WHERE conrelid = 'charters'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%num_nulls%';
    EXECUTE format('ALTER TABLE charters DROP CONSTRAINT %I', rule);
END $$;
ALTER TABLE charters
    ADD CONSTRAINT charters_whole_claim
        CHECK (num_nulls(country_name, capital_name, flag, focus, claim_key, claimed_at) IN (0, 6)),
    ADD CONSTRAINT charters_one_leader
        CHECK ((owner_id IS NOT NULL)::int + computer::int = (country_name IS NOT NULL)::int);
-- The plan and the asking prices of a computer-run country; empty for a player's country.
ALTER TABLE countries ADD COLUMN computer jsonb NOT NULL DEFAULT '{}';
