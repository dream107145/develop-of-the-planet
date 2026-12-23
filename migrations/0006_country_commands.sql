-- Every decision a player confirmed. A repeated key finds its first answer here.
CREATE TABLE country_commands (
    charter_id uuid NOT NULL REFERENCES charters,
    key text NOT NULL,
    user_id uuid NOT NULL REFERENCES users,
    command text NOT NULL,
    args jsonb NOT NULL,
    result jsonb,
    minute integer NOT NULL,                    -- planet time when it took effect
    at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (charter_id, key)
);
CREATE TRIGGER country_commands_immutable BEFORE UPDATE OR DELETE ON country_commands
    FOR EACH ROW EXECUTE FUNCTION reject_change();
