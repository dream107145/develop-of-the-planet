-- Old money records take most of the space. After some days, the hourly records of a planet day become one record
-- for each reason. The sums for every account stay the same, so balances can still be checked against their history.
CREATE TABLE ledger_days_summed (
    planet_id uuid,                             -- no reference: it would wait for players' decisions
    day bigint,                                 -- counted from 0
    PRIMARY KEY (planet_id, day)
);

CREATE OR REPLACE FUNCTION reject_change_of_real_planets() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' AND EXISTS (
        SELECT FROM planets WHERE id = OLD.planet_id AND practice_user IS NOT NULL
    ) THEN
        RETURN OLD;
    END IF;
    IF TG_OP = 'DELETE' AND TG_TABLE_NAME LIKE 'ledger_%' AND current_setting('planet.summing', true) = 'on' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION '% rows cannot be changed or deleted', TG_TABLE_NAME;
END
$$;

-- Sum up one planet day. Returns how many records of accounts are gone; a second call does nothing.
CREATE FUNCTION sum_ledger_day(planet uuid, which bigint) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE
    before bigint;
    after bigint;
BEGIN
    INSERT INTO ledger_days_summed VALUES (planet, which) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN
        RETURN 0;
    END IF;
    PERFORM set_config('planet.summing', 'on', true);
    CREATE TEMP TABLE old_records ON COMMIT DROP AS
        SELECT id, min(id) OVER (PARTITION BY memo) AS stays FROM ledger_transactions
        WHERE planet_id = planet AND minute > which * 1440 AND minute <= (which + 1) * 1440;
    CREATE TEMP TABLE new_postings ON COMMIT DROP AS
        SELECT o.stays, p.account, sum(p.amount)::bigint AS amount
        FROM ledger_postings p JOIN old_records o ON o.id = p.transaction_id
        WHERE p.planet_id = planet GROUP BY o.stays, p.account HAVING sum(p.amount) <> 0;
    DELETE FROM ledger_postings p USING old_records o WHERE p.planet_id = planet AND p.transaction_id = o.id;
    GET DIAGNOSTICS before = ROW_COUNT;
    DELETE FROM ledger_transactions t USING old_records o
        WHERE t.planet_id = planet AND t.id = o.id AND o.id <> o.stays;
    INSERT INTO ledger_postings SELECT planet, stays, account, amount FROM new_postings;
    GET DIAGNOSTICS after = ROW_COUNT;
    DROP TABLE old_records, new_postings;
    PERFORM set_config('planet.summing', 'off', true);
    RETURN before - after;
END
$$;
