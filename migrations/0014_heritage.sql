-- Records, important firsts and season medals of a country; empty until the end of its first day.
ALTER TABLE countries ADD COLUMN heritage jsonb NOT NULL DEFAULT '{}';
