-- New towns of a country: [{"id": 1, "name": "...", "x": 0, "y": 0, "project": 0}]. The project is 0 once a town stands.
-- Building places of town 1 are the plots 1000 to 1129, of town 2 the plots 2000 to 2129, and so on.
ALTER TABLE countries ADD COLUMN towns jsonb NOT NULL DEFAULT '[]';
