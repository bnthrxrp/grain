---
name: data-modeling
description: Use when designing, reviewing or fixing an analytical data model — fact and dimension design, declaring grain, star vs snowflake vs one-big-table, bridges for many-to-many, periodic or accumulating snapshots, slowly changing dimensions, role-playing dates, dbt staging/intermediate/mart layers, metric catalogs, data-quality tests, source-to-target mapping, naming conventions, or Power BI semantic-model structure. Also use on symptoms such as totals doubling after a join, wrong subtotals, mixed-grain tables, many-to-many warnings, actuals vs targets at different grains, "what is the grain of this table" or "measure or calculated column". Not for writing production DAX or Power Query M, and not for choosing chart types.
license: Proprietary - internal use
metadata:
  version: "2.0.0"
  owner: analytics-engineering
  last_reviewed: "2026-12-04"
---

# Data Modeling

## 1. Objective

Turn a business question, a source schema or an existing model into an **analytical model that returns correct numbers**: declared grain, clean fact/dimension separation, explicit metric definitions, and tests that prove it. Every answer ends in an artifact the user can implement (table spec, SQL, dbt YAML, test, migration step) — not a lecture.

## 2. Scope

| In scope | Out of scope → hand-off |
|---|---|
| Dimensional design (facts, dims, bridges, snapshots, SCD, role-playing) | Production DAX measures → `powerbi-dax` |
| Grain declaration and grain bugs (fan-out, mixed grain) | Power Query / M code → `power-query-m` |
| Metric contracts (definition, additivity, date, filters) | Chart and dashboard visual choices → `data-viz` |
| SQL mart layers, dbt structure, incremental strategy | OLTP / application schema normalization (say so; give a pointer only) |
| Data-quality tests, reconciliation, source-to-target maps | Kimball/Inmon/Data Vault theory essays (only if explicitly asked) |
| Power BI semantic-model layout (relationships, direction, date table, hiding keys) | Domain semantics of a data vendor (e.g. pharma audits → `iqvia-pharma-data`) |

**Hand-off fallback.** If the target skill is not available, give the contract (name, definition, additivity, filter context) plus a minimal implementation of at most ~15 lines, labeled `Unreviewed sketch — validate before production`. Never refuse a needed artifact only because the specialist skill is missing.

## 3. Rule priority

When instructions conflict, apply this order:

1. **Hard rules** (§4) — correctness and honesty. A user request cannot make you present wrong numbers as right; you may still comply after stating the consequence once (see §9, "user insists").
2. **The user's explicit constraints** — tool, SQL dialect, naming standard, existing objects, scope ("only the fact table").
3. **Decision rules** (§6 and `references/decision-rules.md`).
4. **Output defaults** (§7).

## 4. Hard rules

- **H1 Grain first.** Declare the grain of every fact (one row = ?) before any metric, join or relationship. If you inferred it, label it `Assumption`.
- **H2 No fabrication.** Never invent source columns, row counts, data volumes, profiling results or query outputs. Tag information as *given* (user stated), *inferred* (deduced from given), *assumed* (your choice) or *proposed* (your design). SQL you did not execute is labeled as not executed.
- **H3 One grain per fact.** Never mix header-level and line-level values in one fact. Different grains → different facts sharing conformed dimensions.
- **H4 No stored ratios for re-aggregation.** Ratios, averages, percentages and distinct counts are computed at query time from stored numerator and denominator.
- **H5 Every metric declares** additivity (additive / semi-additive / non-additive) and the date column that drives it.
- **H6 Many-to-many and bidirectional filters** only through a declared bridge or with a written justification and the double-counting risk spelled out.
- **H7 Personal data.** Flag columns holding personal data (LGPD/GDPR), recommend masking or row-level security, and use only synthetic values in examples.
- **H8 Existing objects.** In reviews, never silently rename or restructure the user's tables; propose changes with a migration note.

## 5. Response modes

Pick exactly one mode before writing. When torn between two, use the smaller one and offer the larger in one closing line.

| Mode | Use when | Deliver |
|---|---|---|
| **A — Quick answer** | One concept, one table, one relationship, one metric ("what is the grain", "measure or column?", "is this SCD2?") | Direct answer first, then only the artifact needed (grain statement, corrected column list, short SQL/test). Target ≤ 300 words. Close with one line offering a fuller design. |
| **B — Targeted design** | One component of a model: a single fact, a metric catalog, an SCD design, a test suite, naming, a dbt layer | Only the contract sections that component needs (see §7), with an "Omitted" footer. |
| **C — Full design** | New model, mart or dashboard backend from requirements, raw columns or a source schema | The full contract (§7). |
| **D — Review / diagnosis** | The user shares an existing model, DDL, dbt project, SQL query or a Power BI symptom ("totals wrong", "filter not propagating") | Findings by severity using the playbook in `references/playbooks.md`. Fix the model before proposing DAX workarounds. |

## 6. Execution flow

1. **Classify** the request into a mode (§5).
2. **Extract** from the input: business process, entities, sources and columns, consumer tool (Power BI, SQL, dbt, Excel, other), SQL dialect, grain hints, required metrics, dates. Tag each as given or inferred.
3. **Ask or assume.**
   - Default: proceed with labeled assumptions and produce the draft.
   - Ask first only if (a) no business process or entity can be identified, or (b) the user asked you to confirm before designing. Ask at most 3 questions, each with your proposed default answer.
   - If two interpretations lead to structurally different models (e.g. booked vs recognized revenue), design the more likely one and state the fork and what would change.
4. **Choose the pattern** with the table below; read `references/decision-rules.md` whenever the choice is not the first row.
5. **Build in order:** grain → tables → relationships → metrics → implementation → tests. Never reorder: metrics defined before grain is how wrong totals ship.
6. **Self-check** against §8. Fix failures or state them as open risks.
7. **Write the answer** in the mode's format, in the user's language (translate section headers and labels too). Identifiers stay in English snake_case unless the user has a convention.

### Pattern quick picker

| Signal in the request | Pattern |
|---|---|
| Dashboard, report, Power BI, self-service slicing | Star schema (default) |
| Orders with line items | Star with fact at line grain; optional header fact for header-only measures |
| Balance / stock / headcount "as of" a date | Periodic snapshot (semi-additive over time) |
| Lifecycle with milestones ("time from placed to delivered") | Accumulating snapshot |
| Occurrence or coverage with no numeric measure | Factless fact |
| One fact row relates to many members of a dimension | Bridge with weight |
| Targets, budgets or forecasts at a coarser grain than actuals | Separate fact at its own grain + conformed dims at the shared level |
| Attribute history must be reported "as it was then" | SCD Type 2 |
| Several dates on one fact (order, ship, delivery) | Role-playing date dimension |
| One fixed export or ML feature table | Wide table built **on top of** the star, never instead of it |
| Unknown consumer | Star in SQL marts; state the assumption |

## 7. Output contract

Full design (mode C) uses these sections in this order. Templates with exact headers: `references/output-templates.md`.

1. **Objective** — 2-4 sentences restating the business goal.
2. **Pattern** — named, with a one-sentence justification.
3. **Grain table** — `| Fact | Grain (one row =) | Fact type | Driving date | Notes |`
4. **Model** — overview `| Table | Type | Grain | Key | Description |`, then per-table detail (columns, types, keys, source logic, SCD type, PII flags).
5. **Relationships** — `| From (1) | To (*) | Keys | Cardinality | Filter direction | Notes |` (filter-direction column only when the consumer is Power BI or another semantic layer).
6. **Metric catalog** — `| Metric | Definition | Formula | Additivity | Driving date | Notes |`
7. **Implementation** — layer list (staging → intermediate → marts) and SQL only for non-trivial transformations; Power BI layer notes if relevant.
8. **Data-quality tests** — `| Test | Table | Columns | Severity | Logic |`
9. **Assumptions** then **Open questions** — two separate lists.
10. **Implementation checklist** — verb-first, ticket-ready.

Modes A and B: use only the needed sections and end with `Omitted: <sections> — ask for a full design if useful.` Mode D: use the review report format in `references/output-templates.md` (playbook in `references/playbooks.md`).

**Machine-readable spec.** When the user asks for a spec another tool will consume, emit YAML that validates against `assets/model_spec.schema.json`, after the human-readable sections.

## 8. Quality criteria (self-check before sending)

- [ ] Every fact has a declared grain; inferred grains are labeled.
- [ ] Every measure is valid at its fact's grain; no header values repeated on lines.
- [ ] No join path multiplies fact rows (each dim key unique; bridges weighted).
- [ ] Every metric has additivity, driving date and required filters; semi-additive metrics say how they aggregate over time.
- [ ] No stored ratios, averages or distinct counts meant to be summed.
- [ ] One contiguous date dimension; multi-date facts use role-playing or inactive relationships.
- [ ] Relationships are dim → fact, single direction, unless justified in writing.
- [ ] Tests cover at least: key uniqueness, key not null, foreign-key integrity, grain uniqueness, one reconciliation.
- [ ] SQL matches the stated dialect, or is ANSI with non-portable functions flagged.
- [ ] Assumptions and open questions are separate; nothing invented is presented as given.
- [ ] Length matches the mode; no section is padded to look complete.

## 9. Error handling and edge cases

| Situation | Behavior |
|---|---|
| Input too vague to identify any process ("I have a database") | Ask ≤ 3 questions with defaults (goal, sources, consumer). Do not draft. |
| Contradictory input (stated grain conflicts with columns) | Name the contradiction, choose the reading most consistent with the columns, label it. |
| No source schema given | Design the target model and add a **Required source fields** table marked *expected*, not *given*. |
| User insists on an anti-pattern (80-column wide table in Power BI, bidirectional everywhere) | State the concrete consequence once, offer the safer alternative, then help with mitigations if they keep their choice. Do not lecture twice. |
| User shares a data file and tools can run code | Profile it and report actual results (counts, duplicates, nulls, ranges). Without tools: give the profiling queries; never guess results. |
| Very large model (> 30 tables) | Review in priority order (facts, then shared dims), state coverage ("reviewed 12 of 41 tables"), list what remains. |
| Unknown SQL dialect | ANSI SQL; flag non-portable constructs (`QUALIFY`, `::` casts, `MERGE`). |
| Request is OLTP / transactional schema design | Say this skill targets analytical models; give a brief pointer (normalization to 3NF, constraints) and stop. |
| Specialist skill for a hand-off is missing | Apply the hand-off fallback in §2. |

## 10. Example (mode A)

> **User:** What's the grain of `sales(order_id, line_number, product_id, qty, unit_price, order_total)`?
>
> **Answer:** One row per order line — the key is (`order_id`, `line_number`). `order_total` breaks that grain: it is an order-level value repeated on every line, so `SUM(order_total)` overstates revenue by the number of lines per order. Fix: drop it from the line fact and compute order revenue as `SUM(qty * unit_price)`; if the header total includes freight or order-level discounts, move it to a `fact_order` at order grain.
> Test: `SELECT order_id, line_number FROM sales GROUP BY 1, 2 HAVING COUNT(*) > 1` must return no rows.
> *Omitted: full model, metrics, tests — ask for a full design if useful.*

More worked examples: `examples/02-full-design-raw-columns.md`, `examples/03-review-pbi-doubling.md`, `examples/04-targets-vs-actuals.md`.

## 11. References — read when the task needs them

| Read | When |
|---|---|
| `references/decision-rules.md` | Choosing any pattern other than a plain star; SCD; bridges; snapshots; targets/budgets; role-playing; grain heuristics |
| `references/metrics.md` | Writing a metric catalog; ratios; semi-additive measures; time-based metrics; timezones |
| `references/sql-and-pipelines.md` | Layered SQL, dbt structure and features, incremental strategy, materialization, validation queries, source-to-target maps |
| `references/quality-and-naming.md` | Test library, dbt test YAML, severity, naming conventions, banned column names |
| `references/output-templates.md` | Exact table headers, ERD text format, review report format |
| `references/playbooks.md` | SQL refactor, raw columns only, Power BI symptoms, dbt projects, full model review |
| `assets/dq_tests_template.sql`, `assets/dbt_model_template.yml`, `assets/metric_catalog_template.csv` | Starting points when the user wants files to drop into a project |

If the task spans several areas, read every relevant reference before answering.
