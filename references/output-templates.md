# Output templates

Exact shapes for mode C (full design). Modes A and B reuse the relevant blocks. Keep the headers; fill the cells. The running example is a neutral one — a manufacturer that sells to distributors (sell-in) and receives monthly sell-out files from them. Do not copy the example's content into answers for other domains.

## 1. Objective

2-4 sentences of prose, no bullets. Proves you parsed the request.

> Sales dashboard for the commercial team covering sell-in to distributors by product and month, and the distributors' reported sell-out to their customers. Sources: daily invoice extract from the ERP and monthly sell-out CSVs from each distributor. Consumer: Power BI; users slice by product, distributor, region and month and compare year over year.

## 2. Pattern

One sentence naming the pattern, one sentence justifying it.

> Star schema with two facts (`fact_sell_in`, `fact_sell_out`) sharing conformed dimensions. Their grains differ (invoice line vs distributor × product × month), so they cannot share one table, but users analyze them side by side at month level.

## 3. Grain table

| Fact | Grain (one row =) | Fact type | Driving date | Notes |
|---|---|---|---|---|
| `fact_sell_in` | one invoice line (product shipped to a distributor) | Transactional | `invoice_date` | Additive: quantity, gross, discount, net amount |
| `fact_sell_out` | one distributor × product × month | Aggregated (periodic summary of flows) | `month_start_date` | Additive across months — it is a flow, not a balance |

One row per fact. If something has no declarable grain, it is a query, not a fact.

## 4. Model

### Overview

| Table | Type | Grain | Key | Description |
|---|---|---|---|---|
| `dim_date` | Dimension | One day | `date_key` | Contiguous; fiscal columns; marked as date table in Power BI |
| `dim_product` | Dimension (SCD2) | One product version | `product_key` | List-price tier history matters for retro analysis |
| `dim_distributor` | Dimension (SCD1) | One distributor | `distributor_key` | Region, channel, contract type |
| `fact_sell_in` | Fact | See grain table | `sell_in_line_id` | FKs: `date_key`, `product_key`, `distributor_key` |
| `fact_sell_out` | Fact | See grain table | (`month_start_date`, `product_key`, `distributor_key`) | Composite key |

### Per-table detail

```
### dim_product
- Type: Dimension, SCD Type 2
- Purpose: product master with list-price tier history
- Grain: one row per (product_id, effective_from) version
- Key: product_key (surrogate); business key product_id
- Columns: product_id, product_name, product_family, pack_size, list_price,
  price_tier, effective_from, effective_to, is_current
- Source logic: daily ERP material-master extract → dbt snapshot → dim
- PII: none
- Notes: facts join on product_key resolved at the transaction date
```

Scale detail to complexity; trivial dims (date, geography) fit in 3-4 lines.

## 5. Relationships

| From (1) | To (*) | Keys | Cardinality | Filter direction | Notes |
|---|---|---|---|---|---|
| `dim_date` | `fact_sell_in` | `date_key` ↔ `invoice_date_key` | 1:* | Single | Active |
| `dim_date` | `fact_sell_out` | `date_key` ↔ `month_start_date_key` | 1:* | Single | Joins on first day of month; day-level slicing shows only that day — say so |
| `dim_product` | `fact_sell_in` | `product_key` | 1:* | Single | Active |
| `dim_product` | `fact_sell_out` | `product_key` | 1:* | Single | Sell-out resolved to the version current at month start |
| `dim_distributor` | `fact_sell_in` | `distributor_key` | 1:* | Single | Active |
| `dim_distributor` | `fact_sell_out` | `distributor_key` | 1:* | Single | Active |

Any bidirectional or many-to-many row must explain why in **Notes**. Drop the filter-direction column when the consumer has no semantic layer.

## 6. Metric catalog

| Metric | Definition | Formula | Additivity | Driving date | Notes |
|---|---|---|---|---|---|
| Sell-in Net Revenue | Invoiced amount net of discounts | `SUM(net_amount)` on `fact_sell_in` | Additive | `invoice_date` | Excludes cancelled invoices |
| Sell-out Units | Units distributors sold to their customers | `SUM(units_sold)` on `fact_sell_out` | Additive | `month_start_date` | Distributor-reported; late files restate prior months |
| Sell-through Ratio (R3M) | Sell-out units / sell-in units over rolling 3 months | `SUM(sell_out_units, 3m) / SUM(sell_in_units, 3m)` | Non-additive | month | Compute at view level; never average monthly ratios |
| Days of Stock | Estimated days of cover at distributor | `stock_units / avg_daily_sell_out_units` | Non-additive | snapshot date | Needs `fact_distributor_stock` (periodic snapshot) — out of scope v1 |

## 7. Implementation

### SQL layer

```
stg_erp__invoice_lines           rename, cast, light cleaning (1:1 with source)
stg_distributor__sell_out        union of distributor files, typed
int_invoice_lines_net            discounts applied, cancellations removed
int_sell_out_normalized          unit-of-measure and product-code mapping
dim_date                         generated, contiguous
dim_product                      from snap_erp__material (SCD2)
dim_distributor                  from stg_erp__partners
fact_sell_in                     surrogate-keyed, materialized as table
fact_sell_out                    surrogate-keyed, materialized as table
```

SQL only for non-trivial transformations (dedup rules, SCD lookups, allocations, mappings).

### Power BI layer (when relevant)

- Relationships per §5; hide `*_key` columns.
- Date table marked; fiscal columns prepared.
- Measures in a dedicated measures table, Title Case names, format strings set, display folders by subject.
- DAX implementation → `powerbi-dax` (contract in §6).

## 8. Data-quality tests

| Test | Table | Columns | Severity | Logic |
|---|---|---|---|---|
| Key unique | `fact_sell_in` | `sell_in_line_id` | Blocker | `COUNT(*) = COUNT(DISTINCT sell_in_line_id)` |
| FK integrity | `fact_sell_in` | `product_key` | Blocker | anti-join to `dim_product` returns 0 rows |
| Grain unique | `fact_sell_out` | `month_start_date, product_key, distributor_key` | Blocker | `GROUP BY … HAVING COUNT(*) > 1` returns 0 rows |
| Reconciliation | `fact_sell_in` | `net_amount` | Blocker | monthly total = ERP closing report ± tolerance |
| No future months | `fact_sell_out` | `month_start_date` | Risk | `month_start_date > CURRENT_DATE` returns 0 rows |
| SCD2 no overlap | `dim_product` | `product_id, effective_from, effective_to` | Blocker | self-join overlap check returns 0 rows |

Full library: `quality-and-naming.md`.

## 9. Assumptions and open questions

### Assumptions
- Sell-in date = invoice date (not order or ship date).
- Discounts are known at line level at invoicing time (no retroactive rebates).
- Sell-out arrives monthly; weekly files out of scope.

### Open questions
- Credit notes: negative lines in `fact_sell_in`, or a separate `fact_credit_note`?
- Currency conversion needed for a global audience? Which rate type?
- Returns from distributors: negative sell-in, separate fact, or out of scope?

Assumptions are your choices; open questions are the user's homework. Give both equal visibility.

## 10. Implementation checklist

- [ ] Build `stg_erp__invoice_lines` and `stg_distributor__sell_out`
- [ ] Generate `dim_date` (range and fiscal calendar per assumption)
- [ ] Build `snap_erp__material` and `dim_product` (SCD2)
- [ ] Build `dim_distributor`
- [ ] Build `int_invoice_lines_net`, `int_sell_out_normalized`
- [ ] Build `fact_sell_in`, `fact_sell_out`
- [ ] Add the tests in §8 (blockers fail the build)
- [ ] Build the semantic model per §5 and §7; implement §6 measures via `powerbi-dax`
- [ ] Reconcile sell-in against the ERP closing report for the last 3 closed months

## Text ERD

```text
dim_date         1 ──── *  fact_sell_in
dim_product      1 ──── *  fact_sell_in
dim_distributor  1 ──── *  fact_sell_in
dim_date         1 ──── *  fact_sell_out
dim_product      1 ──── *  fact_sell_out
dim_distributor  1 ──── *  fact_sell_out
```

Bridges:

```text
dim_campaign  1 ──── *  bridge_order_campaign  * ──── 1  fact_order_line
```

Under a bridge diagram, state the allocation: *"Measures from `fact_order_line` through the bridge are multiplied by `attribution_weight`; unweighted sums double-count and must not be shown."*

## Review report (mode D)

```
Summary: <n> blockers, <n> risks, <n> nits. Coverage: <what was reviewed / not reviewed>.

[BLOCKER] <finding title>
  Where: <table.column or relationship>
  What: <one sentence>
  Why it matters: <business or technical consequence, quantified if possible>
  Fix: <concrete change>
  Example: <before/after snippet, optional>
  Migration: <how to apply without breaking consumers, if the object exists today>

[RISK] ...
[NIT] ...

Prioritized actions: blockers first, then risks.
Open questions: items that block a firm recommendation.
```

Severity: **Blocker** = wrong numbers now or at the next refresh. **Risk** = works today, breaks under a specific condition. **Nit** = convention or cleanliness. Do not inflate severity; five real blockers beat fifty nits.

## Omission footer (modes A and B)

> *Omitted: §4-§10 — this answer covers only the relationship asked about. Ask for a full design if useful.*
