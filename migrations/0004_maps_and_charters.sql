CREATE EXTENSION IF NOT EXISTS postgis;

ALTER TABLE planets
    ADD COLUMN name text NOT NULL DEFAULT 'Unnamed',
    ADD COLUMN started_at timestamptz NOT NULL DEFAULT now();  -- simulated minute 0

-- Map units are abstract; the map is a flat rectangle. Rows never change after creation.
CREATE TABLE planet_maps (
    planet_id uuid PRIMARY KEY REFERENCES planets,
    width integer NOT NULL,
    height integer NOT NULL,
    columns integer NOT NULL,
    rows integer NOT NULL,
    terrain text NOT NULL,                      -- one letter per cell, row by row
    elevation smallint[] NOT NULL,
    CHECK (length(terrain) = columns * rows AND cardinality(elevation) = columns * rows)
);
CREATE TRIGGER planet_maps_immutable BEFORE UPDATE OR DELETE ON planet_maps
    FOR EACH ROW EXECUTE FUNCTION reject_change();

-- One claimable country. The upper part is geography; the lower part is filled in once, by the claim.
CREATE TABLE charters (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    planet_id uuid NOT NULL REFERENCES planets,
    slot integer NOT NULL,
    land_name text NOT NULL,
    profile text NOT NULL,
    position integer NOT NULL,
    quality jsonb NOT NULL,
    deposits text[] NOT NULL,
    deposit_places jsonb NOT NULL,
    neighbors integer[] NOT NULL,
    coastal boolean NOT NULL,
    border geometry(Polygon, 0) NOT NULL CHECK (ST_IsValid(border)),
    center geometry(Point, 0) NOT NULL,

    owner_id uuid REFERENCES users,
    country_name text,
    capital_name text,
    flag jsonb,
    focus text,
    claim_key text,
    claimed_at timestamptz,

    UNIQUE (planet_id, slot),
    CHECK (ST_Contains(border, center)),
    CHECK (num_nulls(owner_id, country_name, capital_name, flag, focus, claim_key, claimed_at) IN (0, 7))
);
CREATE INDEX charters_border ON charters USING gist (border);
-- Doc 05: one active charter per user and planet, and no two countries with the same name.
CREATE UNIQUE INDEX charters_one_per_user ON charters (planet_id, owner_id) WHERE owner_id IS NOT NULL;
CREATE UNIQUE INDEX charters_country_name ON charters (planet_id, lower(country_name));
