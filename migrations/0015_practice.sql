-- The tutorial: a small private planet for one player, deleted afterwards (decision U1 of Stage 4).
ALTER TABLE planets
    ADD COLUMN practice_user uuid REFERENCES users,
    ADD COLUMN practice_step integer NOT NULL DEFAULT 0;
CREATE UNIQUE INDEX planets_one_practice ON planets (practice_user) WHERE practice_user IS NOT NULL;
ALTER TABLE users ADD COLUMN practiced_at timestamptz;

-- History stays unchangeable, except that a practice planet can be deleted as a whole.
CREATE FUNCTION reject_change_of_real_planets() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' AND EXISTS (
        SELECT FROM planets WHERE id = OLD.planet_id AND practice_user IS NOT NULL
    ) THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION '% rows cannot be changed or deleted', TG_TABLE_NAME;
END
$$;
CREATE FUNCTION reject_change_of_real_commands() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' AND EXISTS (
        SELECT FROM charters c JOIN planets p ON p.id = c.planet_id
        WHERE c.id = OLD.charter_id AND p.practice_user IS NOT NULL
    ) THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION '% rows cannot be changed or deleted', TG_TABLE_NAME;
END
$$;
DROP TRIGGER ledger_transactions_immutable ON ledger_transactions;
DROP TRIGGER ledger_postings_immutable ON ledger_postings;
DROP TRIGGER planet_maps_immutable ON planet_maps;
DROP TRIGGER country_commands_immutable ON country_commands;
CREATE TRIGGER ledger_transactions_immutable BEFORE UPDATE OR DELETE ON ledger_transactions
    FOR EACH ROW EXECUTE FUNCTION reject_change_of_real_planets();
CREATE TRIGGER ledger_postings_immutable BEFORE UPDATE OR DELETE ON ledger_postings
    FOR EACH ROW EXECUTE FUNCTION reject_change_of_real_planets();
CREATE TRIGGER planet_maps_immutable BEFORE UPDATE OR DELETE ON planet_maps
    FOR EACH ROW EXECUTE FUNCTION reject_change_of_real_planets();
CREATE TRIGGER country_commands_immutable BEFORE UPDATE OR DELETE ON country_commands
    FOR EACH ROW EXECUTE FUNCTION reject_change_of_real_commands();
