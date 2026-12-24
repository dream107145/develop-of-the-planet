-- Stage 5, J3: invitations, email check, password recovery and the administrator's second sign-in step.
ALTER TABLE users
    ADD role text NOT NULL DEFAULT 'player' CHECK (role IN ('player', 'admin')),
    ADD email_confirmed_at timestamptz,
    ADD deleted_at timestamptz,                         -- the row stays, without anything about the person
    ADD second_secret text,                             -- for the six digits of an authenticator app
    ADD second_used bigint NOT NULL DEFAULT 0,          -- so that no six digits work twice
    ADD CONSTRAINT users_admin_has_second_step CHECK (role <> 'admin' OR second_secret IS NOT NULL);

-- One code makes one account. Only a hash is stored, so the owner sees a code only once.
CREATE TABLE invitations (
    id integer PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    code_hash bytea NOT NULL UNIQUE,
    note text NOT NULL DEFAULT '',                      -- the owner's own words, for example for whom it is
    created_at timestamptz NOT NULL DEFAULT now(),
    used_by uuid UNIQUE REFERENCES users,
    used_at timestamptz,
    revoked_at timestamptz,
    CHECK (num_nulls(used_by, used_at) IN (0, 2)),
    CHECK (used_by IS NULL OR revoked_at IS NULL)
);

-- The newest code of each kind for a person. It works once and not for long.
CREATE TABLE email_codes (
    user_id uuid NOT NULL REFERENCES users,
    purpose text NOT NULL CHECK (purpose IN ('confirm', 'recover')),
    code_hash bytea NOT NULL,
    expires_at timestamptz NOT NULL,
    PRIMARY KEY (user_id, purpose)
);
