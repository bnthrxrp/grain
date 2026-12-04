# Decision rules — picking the modeling pattern

Pattern selection is not aesthetic. Each pattern answers a different question. Pick by what the user is asking and how the source data is shaped, then defend the choice in one sentence.

## Star schema — the baseline

Recommend when:
- The output is Power BI, a dashboard, a self-service tool, or any reporting layer where business users will slice and filter.
- Fact and dimensions separate cleanly.
- Performance, simplicity, and easy DAX matter.

A star has:
- One or more **fact** tables — long, narrow, numeric, one row per business event, FKs only to dimensions, no descriptive text beyond what defines the grain.
- Several **dimension** tables — short, wide, descriptive, one row per entity, single primary key, no aggregable measures.
- **1:* relationships** from each dim to the fact, **single-direction** filter propagation, dim → fact.

This is what the rest of this file deviates *from*. Every alternative pattern below should be justified against the star baseline.

## Snowflake schema — only when necessary

Snowflake = a dimension normalized into multiple tables (e.g. `dim_product` → `dim_product_category` → `dim_product_subcategory`).

Recommend only when:
- A dimension is large enough that storing the hierarchy denormalized costs meaningful memory.
- The hierarchy is reused by many dims (e.g. a shared `dim_geography` used by both `dim_store` and `dim_customer`).
- Governance forces normalized dims (rare).

Warn the user:
- Each extra hop adds a relationship to chase, which Power BI users find harder to navigate.
- Filter propagation across snowflake levels works but visually clutters the model diagram.
- Storage savings are often marginal in columnar engines (VertiPaq compresses repeated strings well).

Default answer: flatten the snowflake into a single dim unless there is a concrete reason to keep it normalized.

## Wide / flat analytical table (One Big Table) — a serving layer, not a model

A single table with fact columns and dimension attributes denormalized together.

Legitimate uses — always **built from the star**, never instead of it:
- A fixed export or extract for one consumer (Excel, a flat file for a partner).
- A feature table for ML, or a columnar warehouse table queried by SQL-only users where joins are the bottleneck.
- A pre-aggregated table behind one slow report page.

Warn the user when they want it as *the* model:
- Business logic gets duplicated every time someone needs a variant; metrics drift across consumers.
- It does not scale to a second use case without rebuilding.
- It hides the grain, and dimension attributes that change (SCD) are frozen at load time.

For Power BI (Import or Direct Lake), push back once: the engine is optimized for a star. A wide table works but compresses worse, makes time intelligence and role-playing awkward, and makes measures brittle. If the user keeps the wide table, help them mitigate (fixed grain, documented columns, a separate date table).

## Bridge table — the right way to model many-to-many

Use a bridge when a fact relates to a dimension that has cardinality * on both sides — e.g. one order can be attributed to many campaigns, one campaign drives many orders.

```text
dim_campaign
   1 ──── *  bridge_order_campaign  * ──── 1  fact_order_line
```

For every bridge, declare:
- **Bridge grain** — one row per (order, campaign) pair.
- **Weighting logic** — equal split? last-touch? attribution model? If the analyst needs allocated revenue, the bridge must carry a weight column (`attribution_weight` summing to 1.0 per fact row), and the measure must multiply by that weight.
- **Duplication risk** — without a weight, summing facts through the bridge double-counts. Spell this out.

Common bridge use cases: orders × campaigns, customers × segments, transactions × tags, employees × projects, tickets × topics, claims × diagnoses.

Avoid the lazy alternative — a direct M:M relationship in Power BI. It works, but the engine inserts a hidden virtual bridge and you lose control over weighting.

## Periodic snapshot vs aggregated fact — do not confuse them

Two patterns share "one row per entity per period" but behave differently:

| | Periodic snapshot (state) | Aggregated / periodic-summary fact (flow) |
|---|---|---|
| Measures | Balances, levels, counts *as of* a date (stock on hand, AR balance, headcount) | Totals of events *during* a period (units sold in the month, monthly sell-out) |
| Over time | **Semi-additive** — never sum across periods; take last / average | **Additive** — summing months gives the quarter |
| Typical source | State captured on a schedule | Transactions rolled up, or a vendor that only delivers monthly totals |

Label the fact type precisely in the grain table. A monthly sell-out file is an aggregated fact (additive), not a snapshot.

## Periodic snapshot fact — for "status over time"

Use when:
- The user needs to track state at regular intervals (daily inventory, monthly account balance, weekly subscription status).
- The source system only reflects current state ("the inventory table has today's quantity, no history").
- Trend analysis requires the historical sequence.

Pattern:
- One row per (entity, snapshot date) pair.
- `snapshot_date` is part of the grain.
- Measures are semi-additive: balance can be summed across entities on a given date, but **not summed across dates** (you'd double-count).

Common cases: inventory balance, AR balance, headcount by month, pipeline value by day, subscription status by month.

Build with a daily/weekly/monthly job that captures the state from the source and appends.

## Accumulating snapshot fact — for process lifecycles

Use when:
- The business process has a defined lifecycle with multiple milestone dates (order → shipped → delivered → returned).
- Analysts ask "how long between X and Y?" or "what % completed step N within Z days?".

Pattern:
- One row per process instance (one order, one ticket, one claim).
- Multiple date columns — one per milestone (`order_date`, `shipped_date`, `delivered_date`, `returned_date`, etc.).
- Rows are **updated in place** as the process advances. Each load overwrites the row.
- Measures are durations and step-completion flags.

Common cases: order fulfillment, claims processing, recruitment pipeline, support ticket resolution.

Caveat: accumulating snapshots conflict with append-only data lake conventions. You'll need MERGE / UPSERT semantics in the load.

## Factless fact table — for events without measures

Use when:
- You need to track occurrences with no inherent numeric measure (attendance, eligibility, coverage, assignments, relationships over time).
- The count of rows IS the measure.

Patterns:
- **Event tracking**: one row per (student, class, date) for attendance. Measure = COUNT.
- **Coverage**: one row per (employee, training_required, date_window) — answers "who was eligible but didn't take the training?" via anti-join.

Two patterns sometimes look identical but answer different questions — be explicit which.

## Facts at different grains — targets, budgets, forecasts

Targets are usually coarser than actuals (e.g. actuals per day × seller × product; targets per month × seller). Never join targets onto the actuals fact and never allocate them down silently.

Pattern:
- `fact_sales` at its native grain; `fact_sales_target` at (month, seller) — its own grain, its own PK.
- Conformed dimensions shared at the **common level**: `dim_seller` (same key in both facts) and the date dimension. The target fact joins to the date dimension at month level (via a `month_start_date` key, or a month-grain date table) — state which.
- Product does not exist in the target fact: slicing target by product returns the unfiltered total (in Power BI the product filter does not reach the target fact). Say this and decide: hide product from target visuals, or allocate targets explicitly.
- **Blank below the target grain** (default for Power BI). The target measure returns BLANK when the visual is filtered or grouped by something the target fact does not carry — e.g. a product filter or a single day. Contract (production DAX → `powerbi-dax`):
  `Target := IF ( ISFILTERED ( dim_product ) || ISINSCOPE ( 'Date'[Date] ), BLANK (), SUM ( fact_sales_target[target_amount] ) )`
  Without this, a product slice shows the unfiltered seller target next to a filtered actual, and attainment looks wrong.
- "Attainment %" = `[Actual] / [Target]`, computed at the view level, only meaningful at month level or above, and only for dimensions both facts share.
- **Reconciliation test** at the shared grain (adapt `DATE_TRUNC` to the dialect):
  ```sql
  WITH actual AS (
    SELECT DATE_TRUNC('month', sale_date) AS month_start_date, seller_key, SUM(net_amount) AS actual_amount
    FROM fact_sales GROUP BY DATE_TRUNC('month', sale_date), seller_key
  )
  SELECT t.month_start_date, t.seller_key, t.target_amount, a.actual_amount,
         a.actual_amount / NULLIF(t.target_amount, 0) AS attainment
  FROM fact_sales_target t
  LEFT JOIN actual a ON a.month_start_date = t.month_start_date AND a.seller_key = t.seller_key;
  -- Compare a sample against the report visual at month × seller; also check targets with no matching seller (anti-join).
  ```
- If allocation down to a finer grain is required (e.g. daily target), make it an explicit, documented rule (equal split by working days, prior-year seasonality) in its own model, not a hidden join.

## Degenerate, junk and unknown members

- **Degenerate dimension** — a transaction identifier with no attributes (`order_id`, `invoice_number`) stays on the fact; do not build a one-column dim.
- **Junk dimension** — several low-cardinality flags (`is_promo`, `payment_type`, `channel_flag`) combined into one small dim instead of many tiny dims or many fact columns.
- **Unknown member** — every dim gets a sentinel row (key `-1`, labels `Unknown`) so facts with unresolved keys still join; count rows hitting it as a data-quality signal.

## Multi-currency

Store amounts in transaction currency plus a currency code; convert through a rate fact (`fact_fx_rate` at date × currency pair) at query or mart time. Declare the rate type (daily spot, monthly average, budget rate) in the metric definition. Never mix currencies in one summed column.

## Slowly changing dimensions (SCD)

How to handle changes in dimension attributes over time.

- **Type 1 — overwrite.** Update the dim row in place. History is lost. Default when history doesn't matter (e.g. fixing a typo in `customer_name`).
- **Type 2 — versioned rows.** New row per change, with `effective_from`, `effective_to`, `is_current` flag, and a surrogate key per version. Use when historical analysis must reflect the state at the time of the fact (e.g. customer's segment when they placed an order, not today).
- **Type 3 — column with prior value.** Single row with `current_value` + `previous_value`. Limited; only tracks one level of history. Rarely the right choice.
- **Type 4 — historical mini-dimension.** A separate dimension for the volatile attributes. Edge case.
- **Type 6 — hybrid (1 + 2 + 3).** Versioned rows AND a current-value column on every row, so analysts can pick "state-at-event-time" or "current state" without re-joining.

Default recommendation: **Type 2 for any dim where the business asks "what was the customer's segment **at the time** of the sale?"**. Otherwise, Type 1.

When you propose Type 2, also propose:
- Surrogate key per version (`customer_key`) distinct from business key (`customer_id`).
- Fact joins on the surrogate key.
- A view exposing `is_current = TRUE` for analysts who want the "today's value" join.
- Implementation: in dbt, a snapshot (`strategy: timestamp` when a reliable `updated_at` exists, otherwise `check` on the tracked columns), with `dbt_valid_from` / `dbt_valid_to` renamed to `effective_from` / `effective_to` in the dim. Close open rows with `NULL` or a far-future date — pick one convention and test it.

## Role-playing dimensions

When the same dim is used multiple times with different roles — typically `dim_date` joined as Order Date, Ship Date, Delivery Date.

Two implementations:

- **Multiple inactive relationships + `USERELATIONSHIP`** — one physical `dim_date`, multiple FK columns on the fact, one active and the rest inactive. Measures use `CALCULATE ( ..., USERELATIONSHIP ( fact[ship_date], 'Date'[Date] ) )` to switch perspective. Lighter model; heavier DAX.
- **Cloned dim per role** — `dim_order_date`, `dim_ship_date`, `dim_delivery_date`, each a copy of `dim_date` with role-prefixed column names. Heavier model; cleaner DAX and clearer for analysts.

Pick by audience:
- Power BI for analysts who'll slice freely → clone dim per role.
- Programmatic / engineer-built measures → inactive + `USERELATIONSHIP`.

## Grain choice — heuristics

When the user is undecided about grain:

1. **Lowest sensible grain wins.** Aggregations are cheap; disaggregations are impossible. Capture per-line-item, not per-order, if line-level data exists.
2. **Match the business question.** "Average order value" — fact at order grain, not line. "Average discount per line" — fact at line grain.
3. **Avoid mixed grain.** Never put order-level totals and line-level details in the same fact. They will be summed together by Power BI and the totals will be wrong.
4. **If multiple grains are needed, use multiple facts.** `fact_order` at order grain, `fact_order_line` at line grain, sharing dims (`dim_customer`, `dim_date`, `dim_product` on the line fact).
5. **Snapshot grain is (entity, period).** Period column is part of the PK.
6. **Accumulating grain is one row per process instance**, dates are columns.

## Pattern picker — quick lookup

| Symptom in the user's request | Recommended pattern |
|---|---|
| "I need a dashboard / report / Power BI model" | Star schema |
| "We have orders, line items, products, customers, dates" | Star with `fact_order_line` |
| "We need today's balance, last month's balance, balance over time" | Periodic snapshot |
| "Track how long an order takes from placed to delivered" | Accumulating snapshot |
| "Track who attended what, even if no quantity is measured" | Factless fact |
| "One sale can be attributed to multiple campaigns" | Bridge table with weighting |
| "Track customer segment changes over time" | SCD Type 2 |
| "Order date, ship date, delivery date — all relevant" | Role-playing date |
| "Compare actuals vs monthly targets / budget" | Separate target fact at its own grain, conformed dims at the shared level |
| "Combine sales and payments in one big table" | **No** — separate facts, conformed dims |
| "Make it all one big flat table for an export" | Wide table, narrow use case only |

If the request maps to no row above, re-read it: the pattern is usually implicit in the business question. If it still maps to none, design the plain star and state why no special pattern applies.
