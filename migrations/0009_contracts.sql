-- Supply contracts: one delivery a day, with a deposit from both sides. Offers have start = -1.
CREATE TABLE contracts (
    planet_id uuid REFERENCES planets,
    id bigint,
    seller text NOT NULL,
    buyer text NOT NULL CHECK (buyer <> seller),
    actor text NOT NULL CHECK (actor IN ('firm', 'gov')),
    res text NOT NULL,
    qty bigint NOT NULL CHECK (qty > 0),
    price bigint NOT NULL CHECK (price > 0),
    days integer NOT NULL CHECK (days > 0),
    offered_by text NOT NULL CHECK (offered_by IN (seller, buyer)),
    until bigint NOT NULL,
    start bigint NOT NULL,
    seller_deposit bigint NOT NULL CHECK (seller_deposit >= 0),
    buyer_deposit bigint NOT NULL CHECK (buyer_deposit >= 0),
    funded bigint NOT NULL CHECK (funded >= 0),
    delivered integer NOT NULL,
    missed integer NOT NULL,
    PRIMARY KEY (planet_id, id),
    CHECK (delivered + missed <= days),
    FOREIGN KEY (planet_id, seller) REFERENCES countries DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (planet_id, buyer) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);
ALTER TABLE countries
    ADD COLUMN contracts_due integer NOT NULL DEFAULT 0,
    ADD COLUMN contracts_met integer NOT NULL DEFAULT 0 CHECK (contracts_met <= contracts_due);
