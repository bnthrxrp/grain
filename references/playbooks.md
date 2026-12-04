# Playbooks for recurring inputs

Five recurring input shapes and the playbook for each. Mode D (review/diagnosis) uses §1, §3 and §5; the report format is in `output-templates.md` → *Review report*.

1. The user shares an **existing SQL query** and asks for help.
2. The user shares **raw CSV / Excel column names only** (no model yet).
3. The user describes a **Power BI problem** ("totals wrong", "filter not propagating") that's actually a modeling problem.
4. The user mentions **dbt** or asks for a transformation pipeline.
5. The user asks for a **full model review** of an existing system.

---

## 1. Existing SQL query → model

Parse the query as if it were the implicit model definition. Most ad-hoc queries are a fact-and-dim pattern hiding in a `SELECT ... FROM ... LEFT JOIN ... GROUP BY ...`.

### Diagnostic pass

For the query the user shared, identify:

- **Source entities** — tables in the `FROM` and `JOIN` clauses.
- **Implied grain** — what does one row of the result represent? If the query has `GROUP BY`, the grain is the GROUP BY columns. If not, the grain is whatever table is on the left of the joins, possibly multiplied by joined tables.
- **Join correctness** — are the joins on PKs or on something fragile? `LEFT JOIN` vs `INNER` — is the choice intentional?
- **Filters in `WHERE`** — are they business logic that belongs in the mart, or analyst-specific scope filters?
- **Aggregations** — what's being summed, counted, averaged? Are any of them ratios that won't aggregate cleanly?
- **Duplicated row risk** — a join from a `1:*` side to a `*` side without aggregation duplicates the left side's rows. Flag this.
- **Performance issues** — `SELECT *` from a huge table, missing predicate pushdown, scalar subquery per row, `NOT IN` with nulls.
- **Hidden business logic** — `CASE WHEN status = 'X' THEN ... ELSE ...`, `COALESCE` of multiple amount columns, complex `DATEDIFF` calculations. These belong in the mart, not in every ad-hoc query.

### Refactor decision

Ask: should this become…

- **A `stg_` model** if it's source-shape with light cleaning.
- **An `int_` model** if it's a joined / cleaned dataset used in multiple downstream places.
- **A `dim_` or `fact_` model** if it's the analytical object the user keeps re-deriving.
- **A `mart_` model** if it's a fixed denormalized export.

When in doubt, the answer is "extract the business logic into `int_`, build the proper `dim_` / `fact_`, leave the query as a thin select on top".

### Deliverables for SQL refactor

1. **Diagnostic** — annotated copy of the original query with comments on grain, joins, filters, hidden logic.
2. **Refactored SQL** — CTEs, explicit casts, named business rules, ready for the target layer.
3. **Recommended target model** — which table this becomes.
4. **Validation queries** — to prove the refactor returns the same numbers as the original.
5. **BI implications** — what changes in Power BI / the BI layer when the model is restructured.

---

## 2. Raw CSV / Excel column names only

User pastes a list of columns or a header row. No model yet.

### Inference pass

For the column list, do all of these before answering:

1. **Identify entities.** Group columns by what they describe. `customer_*` columns belong to a customer entity. `product_*` to a product. `order_*` to an order.
2. **Detect facts vs dims.** Numeric, additive columns are fact measures. Descriptive text, categories, IDs, dates are dimension attributes (or fact FKs).
3. **Identify the grain.** One row = ? Look for the most granular ID column (`order_line_id` ⇒ line grain, `order_id` ⇒ order grain).
4. **Identify dates.** Which columns are dates? Which one drives the analytical time axis?
5. **Identify status and category columns.** These are dim attributes.
6. **Identify ambiguity** — columns like `value`, `amount`, `date`, `status` without entity context. These need profiling.

### Profiling checks to suggest

Before committing to a model, the user should run:

- `SELECT COUNT(*), COUNT(DISTINCT <id_col>) FROM raw;` — duplicates?
- `SELECT MIN(<date_col>), MAX(<date_col>) FROM raw;` — date range?
- `SELECT <category_col>, COUNT(*) FROM raw GROUP BY 1 ORDER BY 2 DESC;` — categorical distribution?
- `SELECT COUNT(*) FROM raw WHERE <important_col> IS NULL;` — nullability?
- `SELECT MIN(<amount>), MAX(<amount>), AVG(<amount>), STDDEV(<amount>) FROM raw;` — sane range?

These appear as recommendations, not pre-computed answers.

### Deliverables for raw columns

1. **Inferred entity inventory** — list of likely entities and which columns belong to each.
2. **Inferred grain.**
3. **Draft star-schema model** built from the inference.
4. **Assumptions** — clearly listed, including everything the columns don't tell you (timezones, currency, what 'status' means).
5. **Profiling checklist** — queries to run against the raw data to validate assumptions.
6. **Suggested load path** — staging → intermediate → marts, with where each column ends up.
7. **Power BI loading guidance** — if the destination is PBI, how to import (Power Query M, dataflow, direct query).

For Power Query / M code itself, hand off to the `power-query-m` skill.

---

## 3. Power BI problem → modeling fix

Symptoms the user reports vs the actual model cause.

| User says | Most likely modeling cause |
|---|---|
| "Totals don't add up" | Mixed grain in the fact; M:M via direct relationship without bridge; bidirectional filter causing double-count |
| "Blank for some rows" | Inactive relationship; fact keys missing from the dim (no unknown member); filter from a dimension the fact is not related to |
| "Filter not propagating" | Direction is dim→fact only, user wants reverse; missing relationship; ambiguous join path |
| "Visual is slow" | Calculated columns that should be measures; iterating a huge fact in a measure; bidirectional filtering globally |
| "Subtotals wrong" | Non-additive measure summed by an implicit total; semi-additive measure summed over dates instead of taking the last date with data; ratio averaged across rows |
| "Same measure two different values" | Two facts with different grains and the same measure name; filter context differs between visuals |
| "M:M warning" | True many-to-many that needs a bridge; or two tables sharing a non-unique join column |
| "Can't filter by Date" / time intelligence wrong | No marked, contiguous date table; fact date has a time component; fact joined at month grain to a day-grain date table |
| "Target shows the same value for every product" | Target fact is at a coarser grain and not related to the product dim — expected behavior; see decision-rules → *Facts at different grains* |

### Diagnostic order

1. **Get the model diagram** (or ask the user to describe tables, keys, cardinality and direction). Most of these problems are visible there.
2. **Identify the relationship in question.** Cardinality, direction, active/inactive.
3. **Identify the grain of the fact involved.**
4. **Identify whether the measure is additive, semi-additive, or non-additive.**
5. **Check for bidirectional filters added "just in case".**
6. **Check for calculated columns where measures should be used.**
7. **Check the date table — marked? Contiguous? Used in the relationship?**

### Deliverables for PBI problems

1. **Likely root cause** with reasoning.
2. **Verification step** — "Open Performance Analyzer / model view / etc. and check X".
3. **Recommended model fix** — the change to the model that solves the class of problem, not just the symptom.
4. **DAX workaround if model cannot be changed** — secondary, with the caveat that fixing the model is better.
5. **Hand-off to `powerbi-dax`** for the actual DAX implementation.

**Priority: fix the model, not the DAX.** The skill should resist the temptation to write clever DAX that papers over a broken model. Bad model + clever DAX → fragile system; good model + simple DAX → maintainable system.

---

## 4. dbt / analytics-engineering project

When the user mentions dbt:

### Project structure recommendations

See `sql-and-pipelines.md` for the directory layout. In the answer, also recommend:

- **`sources`** — declare every external table with `freshness` and `loaded_at_field`.
- **`exposures`** — declare downstream Power BI reports / dashboards consuming the marts. Enables impact analysis when a column changes.
- **`docs blocks`** — for descriptions reused across multiple columns (e.g. "Foreign key to dim_customer").
- **Tests** — see `quality-and-naming.md` for the library; recommend per-model coverage.
- **Materialization** — view by default; table for facts and slow ints; incremental for large facts (declare watermark and lookback).
- **CI** — `dbt build --select state:modified+` with deferral; contracts on BI-facing marts; unit tests for complex logic.

### YAML examples on request

If the user asks, generate `_<subject>__models.yml` blocks like:

```yaml
version: 2
models:
  - name: fact_order_line
    description: |
      One row per order line. Grain: order × line_item.
      Sourced from `stg_oms_order_lines`, joined to `dim_customer` and `dim_sku` via surrogate keys.
    columns:
      - name: order_line_id
        description: Surrogate PK (hashed from `order_id` + `line_number`)
        data_tests:              # `tests:` on dbt < 1.8
          - unique
          - not_null
      - name: customer_key
        description: FK to dim_customer
        data_tests:
          - relationships:
              to: ref('dim_customer')
              field: customer_key
      - name: net_amount
        description: gross_amount − discount_amount, in transaction currency
        data_tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: ">= 0"
```

### Snapshot configuration

For SCD2 dims, dbt's `snapshot` feature handles versioning (SQL-block form shown; dbt ≥ 1.9 also supports YAML-defined snapshots):

```sql
{% snapshot snap_erp__material %}
{{
    config(
        target_schema='snapshots',
        unique_key='sku_id',
        strategy='timestamp',
        updated_at='updated_at'
    )
}}
SELECT * FROM {{ source('erp', 'material_master') }}
{% endsnapshot %}
```

`dim_product` then selects from `snap_erp__material` with `dbt_valid_from` / `dbt_valid_to` exposed as `effective_from` / `effective_to`.

### Hand-off boundary

dbt strategy ends at the mart layer. Anything above (Power BI semantic model, M / Power Query for refreshes that don't use dbt) belongs to the other skills.

---

## 5. Full model review

The user shares a model (DDL, ERD screenshot description, dbt project, Power BI .pbix description) and asks for a review.

### Six passes in order

For each pass, report findings with severity: **blocker / risk / nit**.

#### Pass 1 — Grain

- Is the grain explicit per fact (in docs, comments, or naming)?
- Do all measures align with the grain?
- Is there a mixed-grain fact (some rows at line level, some at order level)?
- Are snapshot facts properly snapshot-keyed (entity + period)?

#### Pass 2 — Relationships

- Active vs inactive: every active relationship justified? Every inactive one used via `USERELATIONSHIP`?
- Cardinality: any unexpected `1:1` or `*:*`?
- Direction: any bidirectional filter? Defended in writing?
- Join paths: any ambiguous paths from dim → fact via two different chains?
- Circular: any circular filter paths?
- Bridges: any bare M:M that should have a bridge?

#### Pass 3 — Fact / dim hygiene

- Descriptive text columns on facts that belong in a dim.
- Additive numeric columns on dims that belong on a fact.
- Surrogate vs business key strategy consistent?
- Date columns on facts referenced by a single conformed `dim_date`?
- Slowly-changing dim attributes handled (Type 1 vs Type 2) per requirements?

#### Pass 4 — Metrics

- Same metric calculated multiple ways across SQL, DAX, reports?
- Ratios computed at row level and averaged elsewhere (the average-of-averages bug)?
- Non-additive metrics treated as additive by implicit aggregation?
- Time-based metrics — which date column drives them? Documented?
- Refund / cancellation handling consistent across metrics?

#### Pass 5 — Pipeline

- Staging / intermediate / mart separation present?
- Business logic stuck in BI (calculated columns, complex DAX) that should be upstream?
- Calculated columns where measures would do?
- Incremental strategy declared with watermark and lookback?
- Refresh failure handling?

#### Pass 6 — Data quality

- PK uniqueness tests?
- FK integrity tests?
- Grain tests on fact tables?
- Reconciliation to source totals?
- SCD2 overlap tests?
- Snapshot continuity tests?

### Review report format

For each finding:

```
[SEVERITY] Finding title
  - Where: <table.column or relationship>
  - What: one-sentence description of the issue
  - Why it matters: business or technical consequence
  - Recommended fix: concrete change
  - Example (if useful): code snippet, before/after
```

End the review with:

- A **summary** — count of blocker / risk / nit findings.
- A **prioritized action list** — blockers first, then risks.
- **Open questions** for the user that prevent firm recommendations on specific findings.

### Severity definitions

- **Blocker** — model is producing wrong numbers, or will when the next refresh fails. Must fix before deploying / continuing to rely on the model.
- **Risk** — model works but has fragility. Will break under specific conditions (new data, scale, edge case).
- **Nit** — convention, naming, cleanliness. No business impact; address opportunistically.

Don't inflate severity to look thorough. A review with five real blockers is more useful than one with fifty nits and the blockers buried.

### Restraint

A model review is not a rewrite. Recommend changes the user can actually act on. Massive ground-up redesigns are sometimes warranted, but the bar is high — when proposed, justify with the business risk of staying on the current model, not aesthetic preference.
