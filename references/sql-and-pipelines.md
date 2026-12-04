# SQL layer & pipelines

How the model is built physically — staging, intermediate, mart layers; dbt structure; materialization; SQL style; validation queries.

## Layered architecture

Every analytical model goes through three layers. Skipping a layer is the most common reason a mart becomes unmaintainable.

```
sources (raw)        — physical landing of source data, no transformations
   │
   ▼
stg_<source>_<entity>   — column rename, type cast, light cleaning. 1:1 to source.
   │
   ▼
int_<process>           — joins, business logic, deduplication, SCD logic. Reusable.
   │
   ▼
dim_*, fact_*           — final analytical objects. Star schema. What the BI layer queries.
   │
   ▼
mart_<subject_area>     — pre-aggregated or denormalized views for specific consumers (optional)
```

### Staging (`stg_*`)

One staging model per source table. Purpose: stabilize the schema so the rest of the pipeline doesn't depend on the quirks of the source.

Allowed transformations:
- Rename columns to convention (`CustID` → `customer_id`, `dt_created` → `created_at`)
- Cast types intentionally (no implicit casts)
- Trim whitespace, normalize case for IDs
- Parse timestamps with explicit timezone
- Drop columns the analytics layer will never need (audit columns, system fields)

**Not allowed at staging:**
- Joins across sources
- Aggregations
- Business logic ("active customer = ...")
- Deduplication of business rows (system-level dedup of refresh duplicates is OK)

If you find yourself wanting to join in staging, that work belongs in `int_`.

Materialization: usually **view** (cheap, always fresh). Switch to `table` only if the staging itself is slow.

### Intermediate (`int_*`)

One intermediate model per logical transformation step. Purpose: hold reusable joined / cleaned datasets that more than one downstream model uses.

Allowed transformations:
- Joins across staged sources
- Business rule application (`is_active` calc, status normalization)
- SCD2 versioning logic
- Deduplication with explicit business rules (`ROW_NUMBER() OVER (PARTITION BY business_key ORDER BY updated_at DESC)`)
- Window functions for derived columns
- Light aggregations IF the result feeds multiple downstreams

**Naming convention:** `int_<verb_or_outcome>` — `int_orders_joined_payments`, `int_customers_deduped`, `int_inventory_scd2_versioned`. The name describes what happened, not what's coming next.

Materialization: **view** by default. **Table** when the int is expensive and feeds many downstreams.

### Marts (`dim_*`, `fact_*`)

One model per analytical object. This is what BI / SQL consumers query directly.

- `dim_<entity>` — see naming below
- `fact_<process>` — one per business process at one declared grain
- `bridge_<a>_<b>` — only when M:M with allocation

Materialization: **table** for facts (queries are frequent, freshness is via scheduled refresh). **Table** or **view** for dims (small dims as views, large dims as tables).

### Marts on top of marts (`mart_*`) — optional

Sometimes the final mart layer needs another layer above it — a wide flat denormalized table for a specific export, a pre-aggregated summary for a slow Power BI page, a feature store for a model.

Reserved suffix: `mart_<subject_area>` — `mart_sales_monthly`, `mart_customer_360`. Use only when the simpler answer (query the star) is genuinely insufficient.

## dbt project structure

If the user is using dbt, the directory layout follows the layers:

```
models/
  staging/
    <source_system>/
      _src_<source_system>.yml     — source definitions
      _stg_<source_system>__models.yml  — stg model docs + tests
      stg_<source>_<entity>.sql
  intermediate/
    <subject_area>/
      _int_<subject_area>__models.yml
      int_<process>.sql
  marts/
    <subject_area>/
      _<subject_area>__models.yml
      dim_<entity>.sql
      fact_<process>.sql
```

Recommendations (current dbt Core / Cloud conventions — confirm the user's dbt version before using version-specific syntax):
- `sources` define the raw inputs with `freshness` SLAs and `loaded_at_field`.
- Every `dim_` and `fact_` model has a `.yml` block with description, documented columns, and tests on keys. Since dbt 1.8 the YAML key is `data_tests:` (`tests:` still works); use whichever matches the project.
- **Model contracts** (`contract: {enforced: true}` with declared `data_type` per column) on marts consumed by BI — they fail the build when a column or type changes.
- **Unit tests** (dbt ≥ 1.8) for non-trivial business logic (SCD logic, allocation, CASE-heavy mappings): fixed input rows → expected output rows.
- **Snapshots** for SCD2 — dbt ≥ 1.9 also allows defining them in YAML.
- `exposures` declare which Power BI reports / downstream tools consume which marts (impact analysis).
- **Semantic layer** (dbt Semantic Layer / MetricFlow or the BI tool's semantic model): when several tools consume the same metrics, define metrics once there instead of re-implementing them per tool.
- CI: `dbt build --select state:modified+` with deferral to production state.

Include YAML examples when the user asks for project structure or tests.

## Incremental strategy

For large facts, full refresh is wasteful. Incremental options:

| Strategy | When to use | Caveats |
|---|---|---|
| **Append** | New rows only, source emits monotonically (event logs, immutable transactions) | Cannot handle late-arriving updates |
| **Merge / upsert by PK** | Rows can be inserted or updated (orders, accumulating snapshots) | Requires a reliable unique key; engine must support `MERGE` (Snowflake, BigQuery, Databricks, SQL Server, PostgreSQL ≥ 15) |
| **Delete + insert by partition** | Source restates a window (e.g. last 7 days) | Atomic per partition; simple to reason about |
| **Microbatch** (dbt ≥ 1.9) | Large time-series facts processed in independent time batches | Needs an `event_time` column; simplifies backfills and late data per batch |
| **Snapshot table** | dim_*, SCD2 | dbt snapshot mechanism handles this |

Default recommendation: full refresh until size forces incremental. Premature incremental complexity costs more than the compute it saves.

When proposing incremental, **always** declare:
- The watermark column (`updated_at`, `loaded_at`, partition date)
- The lookback window (how far back to scan for late updates)
- The recovery plan (how to force a full refresh if state is corrupted)

## Views vs tables

Decision tree:

- **Source is fresh-on-query and small?** → view.
- **Source is fresh-on-query but slow?** → table with scheduled refresh.
- **Downstream queries are frequent and the model is non-trivial?** → table.
- **Model is used once daily by one report?** → view.
- **Engine supports materialized views with auto-refresh (Snowflake, BigQuery)?** → consider for medium-frequency dims.

Don't over-materialize. Every table is a refresh job to monitor, an inconsistency window, and storage cost.

## SQL standards

When generating SQL in answers:

- **Use clear CTEs.** One transformation per CTE. CTEs are free; readability isn't.
- **Descriptive aliases.** `o` for `orders` is fine in a 5-line query, but in a 30-line query prefer `orders` or `o_billed` if multiple uses of the same table exist.
- **No `SELECT *` in final models.** Explicit column lists. `SELECT *` is OK at the top of a `stg_` CTE that immediately renames everything below.
- **Explicit type casts.** `CAST(created_at AS TIMESTAMP)` (ANSI) or the dialect's form; no implicit conversions.
- **Normalize timestamps.** Pick a canonical timezone (usually UTC) at staging; convert for display at the visualization layer.
- **Deduplicate with business rules**, not `DISTINCT`. `ROW_NUMBER() OVER (PARTITION BY business_key ORDER BY updated_at DESC) = 1` makes the rule explicit.
- **Window functions when appropriate.** `LAG`, `LEAD`, `ROW_NUMBER`, `SUM() OVER`, `FIRST_VALUE`. Don't reimplement what windows do.
- **Comments for business logic, not for syntax.** `-- Discount tier B applies only to orders > 10k BRL` is good. `-- join orders to customers` is noise.
- **Readable beats compressed.** 80-column-wide CTEs are fine. Don't squeeze a query into 5 nested subqueries to save lines.
- **Validation queries after complex transformations** — see below.
- **Portable SQL when the dialect is unknown.** ANSI standard. Note non-portable functions explicitly when used.

### Example shape

```sql
-- int_orders_joined_payments.sql
-- Joins orders to payments, computes outstanding amount, dedupes refreshed source rows.
-- Dialect: Snowflake (QUALIFY and :: casts are not ANSI; use a ROW_NUMBER() subquery elsewhere).
WITH orders AS (
    SELECT
        order_id,
        customer_id,
        order_date::DATE        AS order_date,
        gross_amount,
        discount_amount,
        gross_amount - discount_amount  AS net_amount,
        updated_at::TIMESTAMP_TZ AS updated_at
    FROM {{ ref('stg_oms_orders') }}
    QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC) = 1
),

payments AS (
    SELECT
        order_id,
        SUM(amount) AS paid_amount
    FROM {{ ref('stg_oms_payments') }}
    WHERE payment_status = 'completed'
    GROUP BY order_id
),

joined AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.net_amount,
        o.updated_at,
        COALESCE(p.paid_amount, 0)            AS paid_amount,
        o.net_amount - COALESCE(p.paid_amount, 0) AS outstanding_amount
    FROM orders o
    LEFT JOIN payments p ON o.order_id = p.order_id
)

SELECT * FROM joined  -- acceptable: final CTE already has an explicit column list
```

## Validation queries

After every non-trivial transformation, the user should be able to run a query that proves correctness. Generate these alongside the model.

Standard validation set:

```sql
-- 1. PK uniqueness
SELECT order_id, COUNT(*) AS dup_count
FROM {{ ref('int_orders_joined_payments') }}
GROUP BY order_id
HAVING COUNT(*) > 1;

-- 2. Row count vs source (expect model_count <= source_count after dedup; investigate the difference)
SELECT
    (SELECT COUNT(*) FROM {{ ref('stg_oms_orders') }}) AS source_count,
    (SELECT COUNT(*) FROM {{ ref('int_orders_joined_payments') }}) AS model_count;

-- 3. Reconciliation — total net amount matches source
SELECT
    (SELECT SUM(gross_amount - discount_amount) FROM {{ ref('stg_oms_orders') }}) AS source_total,
    (SELECT SUM(net_amount) FROM {{ ref('int_orders_joined_payments') }}) AS model_total;

-- 4. Outstanding amount sanity — no negative outstanding without a credit note
SELECT *
FROM {{ ref('int_orders_joined_payments') }}
WHERE outstanding_amount < 0
LIMIT 100;
```

The four shapes — uniqueness, count match, sum reconciliation, sanity filter — cover 80% of validation needs.

## Source-to-target mapping

When the model is non-trivial, include a source-to-target map. Format:

| Target table | Target column | Source table | Source column | Transformation |
|---|---|---|---|---|
| `fact_order_line` | `order_line_id` | `stg_oms_order_lines` | `id` | direct |
| `fact_order_line` | `net_amount` | `stg_oms_order_lines` | `gross_amount`, `discount_amount` | `gross_amount - discount_amount` |
| `fact_order_line` | `customer_key` | `dim_customer` | `customer_key` | lookup on `customer_id` from `stg_oms_orders` |
| `dim_customer` | `customer_segment` | `stg_crm_accounts` | `tier`, `industry` | CASE WHEN tier IN ('A','B') THEN 'enterprise' WHEN industry = 'public' THEN 'public_sector' ELSE 'smb' END |

This is the artifact engineering hands to QA. It's also the easiest place to spot business logic creep — every CASE expression in this table is a business rule that needs ownership.

## Hand-off boundaries

- **Power Query / M code** for ingestion in Excel scenarios → `power-query-m` skill.
- **DAX measures** for the Power BI layer → `powerbi-dax` skill.
- **Visualization choice** for the consuming dashboard → `data-viz` skill.

This skill stops at the mart layer. Anything above the mart is another skill's domain.
