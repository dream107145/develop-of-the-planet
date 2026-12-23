-- The economy of a planet. Money is in minor units (100 = 1 C), goods in milli-lots, time in simulated minutes.
-- JSON holds only short-lived counters such as rounding remainders and today's tallies.

-- json keeps the text as written; jsonb reorders keys, and players list goods in the order of the rules.
ALTER TABLE rule_sets ALTER COLUMN config TYPE json;

CREATE TABLE planets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seed bigint NOT NULL,
    slots integer NOT NULL CHECK (slots >= 0),
    rules_hash text NOT NULL REFERENCES rule_sets,
    catalog_hash text NOT NULL,
    version bigint NOT NULL DEFAULT 0,          -- rises by one with every save
    minute bigint NOT NULL CHECK (minute >= 0),
    last_id bigint NOT NULL,
    reserve_handling bigint NOT NULL CHECK (reserve_handling >= 0),
    loss_ppm integer NOT NULL,
    stats jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- One row per simulated hour. The primary key stops an hour from being processed twice.
CREATE TABLE planet_hours (
    planet_id uuid REFERENCES planets,
    minute bigint CHECK (minute % 60 = 0),
    version bigint NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (planet_id, minute)
);

CREATE TABLE countries (
    planet_id uuid REFERENCES planets,
    id text,
    slot integer NOT NULL CHECK (slot >= 0),
    activated bigint NOT NULL,
    minute bigint NOT NULL,
    position integer NOT NULL,
    population bigint NOT NULL CHECK (population >= 0),
    income_tax integer NOT NULL CHECK (income_tax BETWEEN 0 AND 1000000),
    stage integer NOT NULL CHECK (stage BETWEEN 1 AND 6),
    streak integer NOT NULL,
    debt bigint NOT NULL CHECK (debt >= 0),
    defaults integer NOT NULL,
    loss_carry bigint NOT NULL,
    pollution integer NOT NULL,
    income_factor integer NOT NULL,
    productivity integer NOT NULL,
    short_days integer NOT NULL,
    handled bigint NOT NULL,
    incoming bigint NOT NULL CHECK (incoming >= 0),
    completed integer NOT NULL,
    upgrades integer NOT NULL,
    trades integer NOT NULL,
    receipts bigint[] NOT NULL,                 -- last seven days
    partners text[] NOT NULL,
    carry jsonb NOT NULL,
    hour jsonb,
    day jsonb NOT NULL,
    PRIMARY KEY (planet_id, id),
    UNIQUE (planet_id, slot)                    -- a slot is released once
);

CREATE TABLE country_buildings (
    planet_id uuid,
    country_id text,
    type text,
    levels integer[] CHECK (cardinality(levels) = 3 AND 0 <= ALL (levels)),
    upgrading integer[] CHECK (cardinality(upgrading) = 3 AND 0 <= ALL (upgrading)),
    starter integer CHECK (starter >= 0),
    quality integer,                            -- per mille
    target integer CHECK (target BETWEEN 0 AND 1000000),
    condition integer CHECK (condition BETWEEN 0 AND 1000000),
    PRIMARY KEY (planet_id, country_id, type),
    FOREIGN KEY (planet_id, country_id) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE country_prices (
    planet_id uuid,
    country_id text,
    resource text,
    price bigint NOT NULL CHECK (price > 0),
    PRIMARY KEY (planet_id, country_id, resource),
    FOREIGN KEY (planet_id, country_id) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE country_deposits (
    planet_id uuid,
    country_id text,
    type text,
    stock bigint NOT NULL CHECK (stock >= 0),
    PRIMARY KEY (planet_id, country_id, type),
    FOREIGN KEY (planet_id, country_id) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);

-- "genesis" is the only account below zero: it shows how much money was ever created.
CREATE TABLE accounts (
    planet_id uuid REFERENCES planets,
    name text,
    balance bigint NOT NULL CHECK (balance >= 0 OR name = 'genesis'),
    PRIMARY KEY (planet_id, name)
);

-- Postings with the same reason are added up between saves, normally one simulated hour.
CREATE TABLE ledger_transactions (
    planet_id uuid REFERENCES planets,
    id bigint,
    minute bigint NOT NULL,
    memo text NOT NULL,
    PRIMARY KEY (planet_id, id)
);

CREATE TABLE ledger_postings (
    planet_id uuid,
    transaction_id bigint,
    account text,
    amount bigint NOT NULL CHECK (amount <> 0),
    PRIMARY KEY (planet_id, transaction_id, account),
    FOREIGN KEY (planet_id, transaction_id) REFERENCES ledger_transactions,
    FOREIGN KEY (planet_id, account) REFERENCES accounts (planet_id, name) DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX ledger_postings_by_account ON ledger_postings (planet_id, account, transaction_id);

CREATE FUNCTION require_balanced_postings() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT FROM added GROUP BY planet_id, transaction_id HAVING sum(amount) <> 0) THEN
        RAISE EXCEPTION 'ledger postings do not sum to zero';
    END IF;
    RETURN NULL;
END
$$;
CREATE TRIGGER ledger_postings_balanced AFTER INSERT ON ledger_postings
    REFERENCING NEW TABLE AS added FOR EACH STATEMENT EXECUTE FUNCTION require_balanced_postings();
CREATE TRIGGER ledger_transactions_immutable BEFORE UPDATE OR DELETE ON ledger_transactions
    FOR EACH ROW EXECUTE FUNCTION reject_change();
CREATE TRIGGER ledger_postings_immutable BEFORE UPDATE OR DELETE ON ledger_postings
    FOR EACH ROW EXECUTE FUNCTION reject_change();

CREATE TABLE inventories (
    planet_id uuid REFERENCES planets,
    actor text,
    resource text,
    available bigint NOT NULL CHECK (available >= 0),
    reserved bigint NOT NULL CHECK (reserved >= 0),
    in_transit bigint NOT NULL CHECK (in_transit >= 0),  -- only on the actor "transit"
    PRIMARY KEY (planet_id, actor, resource)
);

-- Everything ever created or used up, by reason. Sources minus sinks equals the goods that exist.
CREATE TABLE goods_flows (
    planet_id uuid REFERENCES planets,
    kind text CHECK (kind IN ('source', 'sink')),
    resource text,
    reason text,
    qty bigint NOT NULL CHECK (qty >= 0),
    PRIMARY KEY (planet_id, kind, resource, reason)
);

CREATE TABLE projects (
    planet_id uuid,
    id bigint,
    country_id text NOT NULL,
    type text NOT NULL,
    from_level integer NOT NULL,
    payer text NOT NULL CHECK (payer IN ('firm', 'gov')),
    cost bigint NOT NULL CHECK (cost >= 0),
    minutes integer NOT NULL CHECK (minutes > 0),
    done integer NOT NULL CHECK (done BETWEEN 0 AND minutes),
    material_value bigint NOT NULL,
    paid_home bigint NOT NULL,
    paid_firm bigint NOT NULL,
    materials jsonb NOT NULL,
    used jsonb NOT NULL,
    PRIMARY KEY (planet_id, id),
    FOREIGN KEY (planet_id, country_id) REFERENCES countries DEFERRABLE INITIALLY DEFERRED,
    CHECK (paid_home + paid_firm <= cost)
);

CREATE TABLE orders (
    planet_id uuid REFERENCES planets,
    id bigint,
    cid text NOT NULL,                          -- a country, or "reserve"
    actor text NOT NULL,
    res text NOT NULL,
    side text NOT NULL CHECK (side IN ('buy', 'sell')),
    price bigint NOT NULL CHECK (price > 0),
    qty bigint NOT NULL CHECK (qty > 0),
    "left" bigint NOT NULL CHECK ("left" > 0 AND "left" <= qty),
    escrow bigint NOT NULL CHECK (escrow >= 0),
    expires bigint NOT NULL,
    credit boolean NOT NULL,
    essential boolean NOT NULL,
    PRIMARY KEY (planet_id, id)
);

CREATE TABLE shipments (
    planet_id uuid REFERENCES planets,
    id bigint,
    arrive bigint NOT NULL,
    seller text NOT NULL,
    buyer text NOT NULL,
    actor text NOT NULL,
    res text NOT NULL,
    qty bigint NOT NULL CHECK (qty > 0),
    value bigint NOT NULL CHECK (value >= 0),
    fee bigint NOT NULL CHECK (fee >= 0),
    freight bigint NOT NULL CHECK (freight >= 0),
    credit boolean NOT NULL,
    essential boolean NOT NULL,
    deadline bigint NOT NULL,
    PRIMARY KEY (planet_id, id)
);

CREATE TABLE trades (
    planet_id uuid REFERENCES planets,
    seq bigint,
    minute bigint NOT NULL,
    res text NOT NULL,
    price bigint NOT NULL,
    qty bigint NOT NULL,
    PRIMARY KEY (planet_id, seq)
);

-- Commands already applied. Sending the same key again returns the stored result.
CREATE TABLE commands (
    planet_id uuid REFERENCES planets,
    key text,
    seq bigint NOT NULL,
    result jsonb,
    PRIMARY KEY (planet_id, key),
    UNIQUE (planet_id, seq)
);

-- The daily report of each country. Shares are in millionths.
CREATE TABLE country_days (
    planet_id uuid,
    country_id text,
    day integer,
    stage integer NOT NULL,
    food integer NOT NULL, water integer NOT NULL, power integer NOT NULL, shelter integer NOT NULL,
    health integer NOT NULL, education integer NOT NULL, employment integer NOT NULL,
    environment integer NOT NULL, welfare integer NOT NULL,
    gdp bigint NOT NULL, gov bigint NOT NULL, firm bigint NOT NULL, home bigint NOT NULL,
    debt bigint NOT NULL, defaults integer NOT NULL,
    profit bigint NOT NULL, firm_cost bigint NOT NULL, gov_cost bigint NOT NULL,
    receipts bigint NOT NULL, debt_service bigint NOT NULL,
    food_days bigint NOT NULL, handled bigint NOT NULL, plots integer NOT NULL,
    tax integer NOT NULL, clinics integer NOT NULL,
    PRIMARY KEY (planet_id, country_id, day),
    FOREIGN KEY (planet_id, country_id) REFERENCES countries DEFERRABLE INITIALLY DEFERRED
);

-- Any row here means a balance no longer matches its history. It must always be empty.
CREATE VIEW account_mismatches AS
SELECT a.planet_id, a.name, a.balance, coalesce(sum(p.amount), 0) AS posted
FROM accounts a
LEFT JOIN ledger_postings p ON p.planet_id = a.planet_id AND p.account = a.name
GROUP BY a.planet_id, a.name, a.balance
HAVING a.balance <> coalesce(sum(p.amount), 0);
