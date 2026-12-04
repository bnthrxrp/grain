# Metric design

Every important metric in the catalog gets a full definition. Loose metrics — defined once in a measure, recomputed slightly differently in a SQL extract, and remembered subtly differently by each team — are the single biggest source of "the dashboards don't match the report".

## Required fields per metric

For each metric in the catalog:

- **Metric name** — Title Case, business-facing (`Net Revenue`, not `net_rev_v2`).
- **Business definition** — one or two sentences in plain language. The non-technical sponsor must be able to read this and agree.
- **Calculation formula** — symbolic, language-agnostic. `Net Revenue = SUM(gross_amount - discount_amount - refund_amount)`.
- **Required grain** — the fact table grain the metric assumes. If the metric is computed over `fact_order_line` it cannot be computed over `fact_order` without re-deriving.
- **Additivity** — additive / semi-additive / non-additive. **Every** metric has this.
- **Required filters** — the conditions baked in. E.g. "excludes order status = 'cancelled'", "includes only sales transactions, excludes returns".
- **Edge cases** — what does the metric return when the denominator is zero? When a SKU has no sales? When a date is in the future?
- **SQL expression** — runnable SQL for the metric at its native grain.
- **DAX expression** — when the metric is consumed in Power BI; can be marked TODO with a contract spec if hand-off to `powerbi-dax` is planned.
- **Validation method** — how do we know it's right? Reconciliation to a known total, comparison to last year, sanity floor/ceiling.
- **Common pitfalls** — bear traps in this specific metric.

If any field is unknown, label it `TBD` — don't quietly omit. Omission is how metric drift starts.

## Additivity — get this right or every total is wrong

The single most useful classification.

### Additive

Can be summed across **any** dimension without distortion.

- `SUM(quantity_sold)`, `SUM(gross_amount)`, `COUNT(orders)`, `SUM(units_shipped)`.
- All clean transactional measures on a `fact_*` at its native grain.
- Power BI: implicit aggregation works. Subtotals and grand totals are correct.

### Semi-additive

Can be summed across **some** dimensions, **not all**. Most commonly: additive across non-time dimensions, **not over time**.

- Inventory balance, account balance, headcount, subscription count, pipeline value.
- Why: summing yesterday's balance and today's balance gives a meaningless number — you'd be counting the same money twice.
- Power BI: default `SUM` produces wrong totals across the Date axis. The measure must pick a representative date. Decide which, and write it in the metric definition:
  - **Last date with data** (most common for stock): last date in the filter context on which the snapshot has rows.
  - **Last calendar date of the period**: returns blank if the snapshot for that day is missing — useful only when snapshots are guaranteed daily.
  - **Average over the period** (average balance): average of daily balances, not a sum.

Contract sketch (implementation belongs to `powerbi-dax`):

```dax
Stock On Hand :=
VAR _LastDateWithData =
    CALCULATE ( MAX ( fact_inventory_daily[snapshot_date] ) )  -- respects current filters
RETURN
    CALCULATE (
        SUM ( fact_inventory_daily[on_hand_units] ),
        'Date'[Date] = _LastDateWithData
    )
```

Pitfall to name explicitly: `LASTNONBLANK ( 'Date'[Date], 1 )` with a constant second argument is **not** "last date with data" — the constant is never blank, so it simply returns the last date in context. The second argument must be an expression over the fact (e.g. `CALCULATE ( SUM ( fact_inventory_daily[on_hand_units] ) )`), or use the pattern above. Also decide whether the grand total across warehouses uses each warehouse's own last date or one common date.

When you ship a semi-additive metric, **always** include this caveat in its definition. Otherwise someone will sum it across months and call it "stock build-up".

### Non-additive

Cannot be summed at all. Computed via formulas that don't decompose under aggregation.

- Ratios, percentages, averages, medians, distinct counts.
- `Conversion Rate = orders / sessions`.
- `Average Order Value = total_revenue / order_count`.
- `Customer Count = COUNT(DISTINCT customer_id)`.

The trap: it is tempting to pre-compute the ratio at row level, then average. **This is wrong**. The arithmetic mean of ratios is not the ratio of sums.

Correct pattern: compute numerator and denominator separately, divide at the level the user is viewing.

```sql
-- Conversion rate at the daily grain, computed correctly per period
SELECT
    order_date,
    SUM(order_count)::FLOAT / NULLIF(SUM(session_count), 0) AS conversion_rate
FROM fact_daily_funnel
GROUP BY order_date;
```

Never store a precomputed ratio in a fact table.

## Ratio metrics — the danger zone

For every ratio:

- **Numerator** — defined as its own metric. Reusable.
- **Denominator** — defined as its own metric. Reusable.
- **Filter context** — both numerator and denominator filter on the same context. If one filters out cancellations and the other doesn't, the ratio lies.
- **Zero handling** — `DIVIDE(num, den)` in DAX, `num / NULLIF(den, 0)` in SQL. Never plain `/`.
- **Aggregation rule** — the ratio is computed AT the level the consumer is viewing, not pre-computed at row level and averaged.

If the user wants a weighted average, do it explicitly:

```sql
SUM(metric * weight) / NULLIF(SUM(weight), 0) AS weighted_metric
```

State the weight explicitly in the definition (e.g. "weighted by revenue", "weighted by order count").

## Time-based metrics — pick one date and defend it

Every metric that filters by time has one date column at its core. The choice is rarely obvious:

| Choice | When to use |
|---|---|
| `order_date` | Booked sales, commercial pipeline analysis |
| `invoice_date` | Revenue recognition, AR reporting |
| `payment_date` | Cash collection analysis |
| `ship_date` | Logistics SLA, fulfillment KPIs |
| `event_date` | Product analytics, user behavior |
| `snapshot_date` | Periodic-snapshot facts (inventory, balance) |

**Rule:** name the date in the metric definition. "Net Revenue (by invoice_date)" — explicit, unambiguous.

When the business asks for the same metric on two different dates (e.g. booked revenue vs collected cash), **build two metrics**, not one with a parameter. The two answer different business questions and conflating them is a source of bugs forever.

For role-playing dates in Power BI, the implementation is in `decision-rules.md` and the DAX is in `powerbi-dax`. Here you just declare which date the metric depends on.

### Timezone

If the consumer is multi-region, the metric definition must declare the timezone the date filter assumes. "Net Revenue by invoice_date, timezone America/Sao_Paulo, day boundary at 00:00 local."

This sounds pedantic until the moment someone notices that 30 minutes of December's revenue landed in January.

## Common pitfalls — catalogue these for every model

- **Averaging averages.** AOV averaged across customers ≠ total revenue / total orders. Always recompute at the target grain.
- **Counting through a bridge without weight.** Customer × segment bridge with no weight → "total customers" is inflated by segment multiplicity.
- **Counting distinct on a non-additive dim.** `COUNT(DISTINCT customer_id)` is non-additive across time. Pre-aggregating monthly distinct counts and summing them is wrong.
- **YoY on a partial period.** Comparing month-to-date with the full prior month is misleading. Compare like-for-like windows (same number of days, or same working days) and state the rule.
- **Excluding cancellations once but not always.** A metric that excludes cancellations should declare that filter. Don't apply it sometimes.
- **Refunds with wrong sign.** Refunds entered as positive numbers in a "refund_amount" column and then added to revenue → revenue overstated. Pick a convention (`refund_amount` is always positive, subtracted in the formula) and document it.

## Metric catalog — finalized format

This is the table shape that lands in the answer:

| Metric | Definition | Formula | Additivity | Driving date | Notes |
|---|---|---|---|---|
| Net Revenue | Invoiced sales net of discounts, before refunds | `SUM(gross_amount - discount_amount)` on `fact_order_line` | Additive | `invoice_date` | Excludes `order_status = 'cancelled'`. |
| Refund Amount | Money returned to customers on refunded orders | `SUM(refund_amount)` on `fact_refund` | Additive | `refund_date` | Stored positive; subtract in net calculations. |
| Net Revenue After Refunds | Net Revenue − Refund Amount | `[Net Revenue] - [Refund Amount]` | Additive | Mixed: `invoice_date` / `refund_date` | Inputs use different dates — state that a refund lands in the month it was paid, not the month of the sale. |
| Average Order Value | Mean invoiced amount per order | `[Net Revenue] / [Order Count]` | Non-additive | `invoice_date` | Computed at view grain. Never stored. |
| Active Customers | Distinct customers with ≥1 order in the period | `COUNT(DISTINCT customer_key)` on `fact_order_line` | Non-additive | `order_date` | Cannot be summed across months. |
| Inventory On Hand | Units in stock at end of day | `SUM(on_hand_units)` on `fact_inventory_daily`, at the last date with data in the period | Semi-additive | Never sum across dates. DAX: last-date-with-data pattern above (hand off to `powerbi-dax`). |

For each row, hand off the DAX implementation to `powerbi-dax` if the consumer is Power BI. The catalog defines the **contract**; the DAX skill writes the code.

## Reusing metrics — the layered approach

Define base metrics first, then derived ones reference them:

```
Order Count          — base, additive
Net Revenue          — base, additive
Refund Amount        — base, additive
Net Revenue After Refunds  — = Net Revenue − Refund Amount  (derived)
Average Order Value        — = Net Revenue / Order Count   (derived)
Refund Rate                — = Refund Amount / Net Revenue (derived, ratio)
```

In DAX, this means base measures reference physical tables; derived measures reference base measures, never tables directly. Same in SQL via CTEs.

The payoff: if "Net Revenue" needs to change (e.g. now exclude a specific product category), the change happens in one place and propagates to every derived metric. No drift.

## Validation methods per metric

State how each metric is validated:

- **Reconciliation to source total.** "Sum of Net Revenue for FY2025 equals the ERP closing-period report total within ± 0.01 in the reporting currency."
- **Comparison to prior period.** "Order Count for the current month is within ±20% of the same month last year, accounting for known seasonality."
- **Sanity bound.** "Refund Rate is between 0% and 15%; values outside this range flag the day for review."
- **Spot check.** "10 randomly selected orders, the metric matches what the operational system reports."

Without a validation method, the metric is unverifiable. Don't ship metrics that can't be validated.

## Rolling and to-date windows

- **MAT / rolling 12 months**: sum of the last 12 complete months ending at the selected month. State whether the current partial month is included.
- **YTD / QTD / MTD**: to-date from the start of the (fiscal) period. Declare the fiscal calendar in `dim_date`.
- Rolling windows of **non-additive** metrics (e.g. rolling distinct customers) must be recomputed over the window, not summed from monthly values.
