-- Stage 5, J4 (V3-033): players report names, the owner decides, players appeal. Nothing happens by itself.
ALTER TABLE users ADD suspended_until timestamptz;      -- 'infinity' until the owner lifts it

-- What a person decided. It is never changed or deleted; undoing is a new record.
CREATE TABLE decisions (
    id integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    at timestamptz NOT NULL DEFAULT now(),
    decided_by text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('rename', 'suspend', 'dismiss', 'undo')),
    about uuid NOT NULL REFERENCES users,
    charter_id uuid REFERENCES charters,
    what text CHECK (what IN ('country', 'capital', 'player')),
    before text,                                        -- a name, or the end of an earlier suspension
    after text,
    reason text NOT NULL CHECK (reason <> ''),
    undoes integer UNIQUE REFERENCES decisions          -- so nothing is undone twice
);
CREATE INDEX decisions_about ON decisions (about);

CREATE TABLE reports (
    id integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    at timestamptz NOT NULL DEFAULT now(),
    reporter uuid NOT NULL REFERENCES users,
    about uuid NOT NULL REFERENCES users,
    charter_id uuid NOT NULL REFERENCES charters,
    what text NOT NULL CHECK (what IN ('country', 'capital', 'player')),
    name text,                                          -- as it was when it was reported
    reason text NOT NULL CHECK (reason IN ('offensive', 'impersonation', 'personal', 'other')),
    note text NOT NULL DEFAULT '',
    decision integer REFERENCES decisions               -- NULL while it waits
);
CREATE UNIQUE INDEX reports_once ON reports (reporter, charter_id, what) WHERE decision IS NULL;

CREATE TABLE appeals (
    decision integer PRIMARY KEY REFERENCES decisions,  -- one for each decision
    at timestamptz NOT NULL DEFAULT now(),
    text text NOT NULL,
    accepted boolean,                                   -- NULL while it waits
    answer text,
    answered_at timestamptz,
    CHECK (num_nulls(accepted, answer, answered_at) IN (0, 3))
);

-- When a person deletes their account, their old names go too. Nothing else may ever change.
CREATE FUNCTION keep_decision() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.before IS NULL AND NEW.after IS NULL
        AND to_jsonb(NEW) - 'before' - 'after' = to_jsonb(OLD) - 'before' - 'after' THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'decisions are never changed';
END $$;
CREATE TRIGGER decisions_immutable BEFORE UPDATE OR DELETE ON decisions
    FOR EACH ROW EXECUTE FUNCTION keep_decision();
