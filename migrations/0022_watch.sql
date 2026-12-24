-- Stage 5, J5: what the watcher found in its last round. One row; the owner's page and the outside check read it.
CREATE TABLE watch (
    one boolean PRIMARY KEY DEFAULT true CHECK (one),
    at timestamptz NOT NULL,
    problems jsonb NOT NULL,                    -- {"kind": "text"}
    facts jsonb NOT NULL
);
