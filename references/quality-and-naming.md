# Data quality tests + naming conventions

Two intertwined topics: how to name objects so tests have a consistent target, and which tests to recommend for every model.

## Naming conventions — pick once, enforce everywhere

### Tables / models

| Layer / role | Pattern | Example |
|---|---|---|
| Staging | `stg_<source>_<entity>` | `stg_salesforce_account`, `stg_sap_billing` |
| Intermediate | `int_<process_or_outcome>` | `int_orders_joined_payments`, `int_customers_scd2_versioned` |
| Dimension | `dim_<entity>` | `dim_customer`, `dim_sku`, `dim_date` |
| Fact | `fact_<business_process>` | `fact_order_line`, `fact_sell_in`, `fact_inventory_daily` |
| Bridge | `bridge_<a>_<b>` | `bridge_order_campaign`, `bridge_customer_segment` |
| Mart (denormalized / aggregated) | `mart_<subject_area>` | `mart_sales_monthly`, `mart_customer_360` |
| Snapshot (dbt snapshot) | `snap_<entity>` | `snap_sku_pricing` |

Lowercase, snake_case, singular for dims, singular noun for facts (`fact_order_line`, not `fact_order_lines`).

### Columns

| Type | Pattern | Examples |
|---|---|---|
| Surrogate key | `<entity>_key` | `customer_key`, `sku_key`, `date_key` |
| Business / natural key | `<entity>_id` | `customer_id`, `sku_id`, `order_id` |
| Date (no time component) | `<event>_date` | `order_date`, `shipped_date`, `closed_date` |
| Timestamp with timezone | `<event>_at` | `created_at`, `updated_at`, `event_at` |
| Boolean flag | `is_<state>` / `has_<thing>` | `is_active`, `is_current`, `has_discount` |
| Currency amount | `<thing>_amount` | `revenue_amount`, `discount_amount`, `refund_amount` |
| Count | `<thing>_count` | `order_count`, `session_count`, `complaint_count` |
| Percentage / ratio (**measure or view only — never a stored fact column**, see H4) | `<thing>_pct` / `<thing>_rate` | `margin_pct`, `conversion_rate` |
| Duration in days | `<thing>_days` | `lead_time_days`, `tenure_days` |
| Currency code (if multi-currency) | `<amount>_currency` | `revenue_currency` |

### Banned ambiguous names

Reject any of these in a final mart. They're allowed in `stg_` if the source mandates them (and renamed in the same model).

- `value` — value of what?
- `amount` — amount of what?
- `date` — which date?
- `status` — status of which entity?
- `type` — type of which thing?
- `name` — name of which entity, when more than one is in scope?
- `id` — id of what? (`id` alone is acceptable only as the source's own PK in a staging model)
- `description`, `category`, `code` — same problem.

If the column needs the entity name to make sense, prefix it: `customer_status`, `order_date`, `product_category`.

### Power BI naming

Different conventions apply in the semantic layer (these are exposed to business users):

- Tables: `Customer`, `Product`, `Sales` — singular, Title Case, no underscores.
- Columns shown to users: Title Case with spaces — `Customer Name`, `Order Date`.
- Measures: Title Case with spaces — `Total Sales`, `Sales YoY %`. Never use the column name (`total_sales`) — measures and columns must look different.
- Hidden helper measures: `_<name>` — `_Sales LY`.
- Hidden technical columns: hidden in report view, even if the underlying name is still snake_case.

The SQL layer is engineer-facing (snake_case). The Power BI layer is user-facing (Title Case with spaces). Don't blur the two.

## Data quality test library

For every mart, recommend tests from this library. Most marts need at least the four basics: PK uniqueness, PK not null, FK integrity, source-count reconciliation.

### Key tests

**PK uniqueness** — every row has a unique primary key.
```sql
SELECT <pk_col>, COUNT(*) FROM <model> GROUP BY 1 HAVING COUNT(*) > 1;
```

**PK not null** — primary key column has no nulls.
```sql
SELECT COUNT(*) FROM <model> WHERE <pk_col> IS NULL;
```

**Composite PK uniqueness** — for facts with multi-column grain (e.g. periodic snapshot).
```sql
SELECT <col_a>, <col_b>, COUNT(*) FROM <model> GROUP BY 1,2 HAVING COUNT(*) > 1;
```

**FK integrity** — every FK in the fact resolves to a row in the dim.
```sql
SELECT f.* FROM <fact> f LEFT JOIN <dim> d ON f.<fk> = d.<pk> WHERE d.<pk> IS NULL LIMIT 100;
```

**Duplicate business key in dim** — natural ID should be unique per active version.
```sql
SELECT <business_id>, COUNT(*) FROM <dim> WHERE is_current GROUP BY 1 HAVING COUNT(*) > 1;
```

**Unresolved surrogate keys** — facts whose business key found no dimension row and fell back to the unknown member (`-1`). A rising count means the dimension load is late or incomplete.
```sql
SELECT COUNT(*) AS unresolved_rows FROM <fact> WHERE <dim>_key = -1;
```

### Grain tests

**One row per declared grain** — the most-violated test in practice.
```sql
SELECT <grain_cols>, COUNT(*) FROM <fact> GROUP BY <grain_cols> HAVING COUNT(*) > 1;
```

**No multiple active records when only one allowed** — SCD2 dim should have at most one `is_current = TRUE` per business key.
```sql
SELECT <business_id>, SUM(CASE WHEN is_current THEN 1 ELSE 0 END) AS active_count
FROM <dim> GROUP BY <business_id>
HAVING SUM(CASE WHEN is_current THEN 1 ELSE 0 END) > 1;   -- aliases in HAVING are not portable
```

**No overlapping date ranges in SCD2** — `effective_from` / `effective_to` per business key must not overlap.
```sql
SELECT a.<business_id>, a.effective_from AS a_start, a.effective_to AS a_end,
       b.effective_from AS b_start, b.effective_to AS b_end
FROM <dim> a JOIN <dim> b
  ON a.<business_id> = b.<business_id> AND a.effective_from <> b.effective_from
WHERE a.effective_from < COALESCE(b.effective_to, '9999-12-31')
  AND COALESCE(a.effective_to, '9999-12-31') > b.effective_from;
```

### Metric tests

**Reconciliation to source total** — sum of a metric in the mart equals the same sum in the source.
```sql
SELECT
  (SELECT SUM(<metric>) FROM <stg_source>) AS source_total,
  (SELECT SUM(<metric>) FROM <mart>) AS mart_total;
```

**Reconciliation to known external total** — closing-period report, finance trial balance.

**Null measure check** — important numerics should not be null.
```sql
SELECT COUNT(*) FROM <fact> WHERE <amount_col> IS NULL;
```

**Negative value check** — amounts expected positive (or with explicit sign convention).
```sql
SELECT * FROM <fact> WHERE <amount_col> < 0 LIMIT 100;
-- expected zero unless refunds are stored as negatives
```

**Outlier detection** — values outside a sane range flag for review.
```sql
SELECT * FROM <fact>
WHERE <amount_col> > (SELECT AVG(<amount_col>) + 5 * STDDEV(<amount_col>) FROM <fact>);
```

**Ratio denominator not zero** — for row-level ratios that are legitimately per-row (e.g. `unit_price = amount / qty` in staging), never for ratios meant to be re-aggregated.
```sql
SELECT * FROM <model> WHERE <denominator> = 0;
```

### Date tests

**No impossible future dates** — protect against bad source data.
```sql
SELECT * FROM <fact> WHERE <date_col> > CURRENT_DATE;
```

**End date after start date** — for date-range columns.
```sql
SELECT * FROM <model> WHERE <end_date> < <start_date>;
```

**Snapshot date continuity** — periodic snapshot facts should have one row per (entity, period) with no gaps.
```sql
WITH expected AS (
    -- only dates on which the entity existed; otherwise new/retired entities show false gaps
    SELECT e.entity_key, d.date AS snapshot_date
    FROM <dim_entity> e
    JOIN <dim_date> d
      ON d.date BETWEEN GREATEST(e.active_from, DATE '<start>')
                    AND LEAST(COALESCE(e.active_to, DATE '<end>'), DATE '<end>')
)
SELECT e.* FROM expected e
LEFT JOIN <fact_snapshot> f
    ON e.entity_key = f.entity_key AND e.snapshot_date = f.snapshot_date
WHERE f.snapshot_date IS NULL;
```

**No missing calendar dates** in the date dim.
```sql
SELECT MIN(date), MAX(date), COUNT(*) FROM <dim_date>;
-- Compare count to expected (date_max - date_min + 1)
```

**Timezone consistency** — all timestamps in the same timezone or with explicit `_utc` / `_local` suffix.

### Dimension tests

**Unknown member handling** — dim should include a sentinel row (`-1`, `"Unknown"`) for unresolved FKs. Otherwise the fact has to be filtered.
```sql
SELECT * FROM <dim> WHERE <pk> = -1;
-- expect exactly one row with descriptive 'Unknown' name
```

**Accepted values** — categorical columns match a known list.
```sql
SELECT DISTINCT <category_col> FROM <dim>
WHERE <category_col> NOT IN ('A', 'B', 'C');
```

**No orphaned dimension records** — dim rows not referenced by any fact (acceptable if intentional, flag otherwise).
```sql
SELECT d.* FROM <dim> d LEFT JOIN <fact> f ON d.<pk> = f.<fk> WHERE f.<fk> IS NULL;
```

## How tests appear in the answer

Section 8 of the output template (see `output-templates.md`) holds the DQ test table. Pick the tests relevant to the proposed model — do not dump the entire library. A typical sales mart has ~6-10 tests; an SCD2 dim has ~4-6; a snapshot fact has ~5-8.

In dbt, these translate to:
- `unique` and `not_null` generic tests → cover most key tests.
- `relationships` generic test → FK integrity.
- `accepted_values` → categorical columns.
- `dbt_utils.expression_is_true` → grain, date range, sanity checks.
- Singular tests (a SQL file returning rows = failures) → reconciliation, overlap, continuity.

When recommending dbt tests, give the YAML stanza:

```yaml
models:
  - name: fact_order_line
    data_tests:                      # `tests:` on dbt < 1.8
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns: [order_id, line_number]
    columns:
      - name: order_line_id
        data_tests: [unique, not_null]
      - name: customer_key
        data_tests:
          - relationships:
              to: ref('dim_customer')
              field: customer_key
      - name: net_amount
        data_tests:
          - dbt_utils.expression_is_true:
              expression: ">= 0"
              config:
                severity: warn       # refunds live in fact_refund; negatives here are suspicious, not fatal
```

## Test severity

Tests are not all equal. Tag them in the catalog:

- **Blocker** — failure means the data is unusable. PK uniqueness, FK integrity, source reconciliation within tolerance. Block the deploy.
- **Risk** — failure means a known limitation. Outliers, null measures in non-mandatory columns, orphan dims. Alert, investigate, don't block.
- **Nit** — surface for visibility. Slow refresh, unusual but plausible values. Log only.

When the user is setting up CI for dbt, the `severity: error` vs `severity: warn` tag corresponds.

## Sensitive data tagging

Tag columns holding personal data in the model docs (`meta: {pii: true}` in dbt, or a data-classification column in the spec). Typical candidates: names, emails, phone numbers, tax IDs of individuals (CPF), health-related attributes, precise addresses. Recommend: keep them out of facts, mask or hash in marts consumed broadly, and enforce row-level security in the BI layer when needed. Company tax IDs (CNPJ) are not personal data, but may still be commercially confidential.
