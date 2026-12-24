-- Decision W3 of Stage 5: how many computer-run countries a planet has from its start. The rest stays free for
-- people, and that is at least half. NULL: only as many as trade needs (decision T1 of Stage 3).
ALTER TABLE planets ADD computers smallint CHECK (computers BETWEEN 0 AND slots / 2);
