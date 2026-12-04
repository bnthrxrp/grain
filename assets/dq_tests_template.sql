-- Data-quality test templates (ANSI SQL). Each query returns the FAILING rows: 0 rows = pass.
-- Replace <placeholders>. Severity in brackets follows references/quality-and-naming.md.

-- [blocker] Primary key unique
SELECT <pk>, COUNT(*) AS n FROM <model> GROUP BY <pk> HAVING COUNT(*) > 1;

-- [blocker] Primary key not null
SELECT * FROM <model> WHERE <pk> IS NULL;

-- [blocker] Declared grain unique
SELECT <grain_col_1>, <grain_col_2>, COUNT(*) AS n
FROM <fact> GROUP BY <grain_col_1>, <grain_col_2> HAVING COUNT(*) > 1;

-- [blocker] Foreign key resolves to the dimension
SELECT f.<fk> FROM <fact> f LEFT JOIN <dim> d ON f.<fk> = d.<pk> WHERE d.<pk> IS NULL;

-- [blocker] SCD2: at most one current row per business key
SELECT <business_id> FROM <dim>
GROUP BY <business_id>
HAVING SUM(CASE WHEN is_current THEN 1 ELSE 0 END) > 1;

-- [blocker] SCD2: no overlapping validity windows
SELECT a.<business_id>
FROM <dim> a JOIN <dim> b
  ON a.<business_id> = b.<business_id> AND a.effective_from < b.effective_from
WHERE COALESCE(a.effective_to, DATE '9999-12-31') > b.effective_from;

-- [blocker] Reconciliation to source (returns a row only when outside tolerance)
SELECT s.total AS source_total, m.total AS model_total
FROM (SELECT SUM(<measure>) AS total FROM <source>) s
CROSS JOIN (SELECT SUM(<measure>) AS total FROM <model>) m
WHERE ABS(s.total - m.total) > <tolerance>;

-- [risk] Future dates
SELECT * FROM <fact> WHERE <date_col> > CURRENT_DATE;

-- [risk] Rows mapped to the unknown member
SELECT COUNT(*) AS unresolved FROM <fact> WHERE <dim>_key = -1 HAVING COUNT(*) > 0;
