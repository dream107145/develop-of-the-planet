-- Every deal between two players, with both sides. It is evidence for a review and is never changed.
CREATE TABLE deals (
    planet_id uuid REFERENCES planets,
    seq bigint,
    minute bigint NOT NULL,
    seller text NOT NULL,
    buyer text NOT NULL,
    res text NOT NULL,
    qty bigint NOT NULL,
    price bigint NOT NULL,
    contract bigint NOT NULL,  -- 0 for a deal on the market
    PRIMARY KEY (planet_id, seq)
);
CREATE INDEX deals_by_time ON deals (planet_id, minute);
-- Unusual trade that a person should look at (decision U5 of Stage 4).
CREATE TABLE reviews (
    planet_id uuid REFERENCES planets,
    id bigint,
    minute bigint NOT NULL,
    a text NOT NULL,
    b text NOT NULL,
    kind text NOT NULL,
    value bigint NOT NULL,
    status text NOT NULL CHECK (status IN ('open', 'fine', 'unfair')),
    decided bigint NOT NULL,
    PRIMARY KEY (planet_id, id),
    FOREIGN KEY (planet_id, a) REFERENCES countries DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (planet_id, b) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);
