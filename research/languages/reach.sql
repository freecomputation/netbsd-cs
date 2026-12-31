-- SQLite. UNION deduplicates rows so a cycle cannot grow the table forever.
CREATE TABLE edge (src TEXT, dst TEXT, PRIMARY KEY (src, dst));
INSERT INTO edge VALUES ('A','B'), ('A','C'), ('B','D'), ('C','D'), ('D','B');
BEGIN;
INSERT INTO edge VALUES ('D','E');
ROLLBACK;
WITH RECURSIVE walk(v) AS (
  SELECT 'A'
  UNION
  SELECT edge.dst FROM edge JOIN walk ON edge.src = walk.v
)
SELECT group_concat(v, ' ') FROM (SELECT v FROM walk ORDER BY v);
