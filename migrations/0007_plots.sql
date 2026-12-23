-- Which building stands on which plot: {"plot": [type, level, project]}. An empty value means that the country
-- is older than plots; the server then places its buildings itself.
ALTER TABLE countries ADD COLUMN plots jsonb NOT NULL DEFAULT '{}';
