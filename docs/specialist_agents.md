# Specialist Optimization Agents

## 1. Overview

RAO uses four specialist agents to analyze complex SQL queries when the main router selects Path 3.

Each agent focuses on a different optimization area:

1. Join Order Agent
2. SQL Rewrite Agent
3. Index Recommendation Agent
4. Cost Analysis Agent

The agents operate independently and share a common input/output contract defined in `src/agents/contracts.py`.

The contract uses Python `TypedDict` definitions for consistent structure. These provide static type information; they do not perform runtime validation.

## 2. Join Order Agent

**Files**
- `src/agents/join_order_analyzer.py`
- `src/agents/join_order_agent.py`

The agent analyzes the query's join relationships and PostgreSQL estimated plan information.

Its initial implementation:
- Extracts relations and join edges.
- Uses estimated relation row counts to guide join ordering.
- Builds a connected greedy join order, ensuring each newly selected relation is connected to an already selected relation.
- Produces a candidate PostgreSQL `Leading` hint.

**JOB 10a result**

The agent generated:

`Leading((((((chn ci) rt) t) mc) cn) ct)`

The candidate was checked to ensure that each successive relation was connected to the existing join order.

**Limitations**

- The ordering is heuristic, not guaranteed to be optimal.
- It uses estimated rows rather than actual runtime cardinalities.
- It currently focuses on equality-connected inner joins.
- The candidate hint has not been executed or performance-validated.
- `pg_hint_plan` installation is deferred.

## 3. SQL Rewrite Agent

**Files**
- `src/agents/sql_rewrite_analyzer.py`
- `src/agents/sql_rewrite_agent.py`

The agent detects selected SQL patterns that may deserve optimization review:

- `SELECT *` projections.
- Repeated predicates.
- Subquery expressions.

It produces findings and recommendations but does not automatically modify SQL.

**Test results**

- JOB 10a returned `no_op` because none of the currently supported patterns were detected.
- A controlled test query containing `SELECT *` and a repeated predicate detected both patterns and generated two recommendations.

**Limitations**

- Pattern detection is intentionally limited.
- Equivalent expressions written in different forms may not be recognized.
- No SQL rewrite is performed.
- Semantic equivalence has not yet been validated.

## 4. Index Recommendation Agent

**Files**
- `src/agents/index_recommendation_analyzer.py`
- `src/agents/index_recommendation_agent.py`

The agent examines SQL columns used in filtering and joining, then checks PostgreSQL catalog metadata to identify existing index coverage.

The catalog inspection considers:
- Index key columns and their order.
- Partial-index status.
- Index validity and readiness.

It uses the leading key column when checking ordinary index coverage. This avoids incorrectly treating a later column in a multicolumn index as equivalent to a leading key.

**JOB 10a result**

The agent generated four candidate recommendations:

| Table | Candidate column |
|---|---|
| `cast_info` | `note` |
| `company_name` | `country_code` |
| `role_type` | `role` |
| `title` | `production_year` |

The catalog inspection found no matching leading-key index for these candidate columns.

**Limitations**

- No index was created.
- Candidate generation does not prove that an index will improve performance.
- Selectivity, table size, write overhead, storage cost, and actual plan changes are not yet incorporated into a complete cost-benefit model.
- Expression indexes and more advanced index configurations need further consideration.

## 5. Cost Analysis Agent

**Files**
- `src/agents/cost_analysis_analyzer.py`
- `src/agents/cost_analysis_agent.py`

The agent examines PostgreSQL's estimated plan tree and identifies areas for further investigation, including:

- High estimated-cost plan nodes.
- Sequential scans.
- Join operations.
- Large estimated intermediate results.

The current implementation uses initial heuristic thresholds:
- A node is flagged when its estimated cost is at least 25% of the root plan cost.
- An intermediate result is flagged when its estimated rows exceed 100,000.

**JOB 10a result**

- Plan nodes examined: 15
- Findings generated: 11
- Root estimated total cost: 221544.4
- Sequential scans identified: `role_type` and `company_type`
- Recommendations: 1 generic execution-plan investigation recommendation

**Limitations and interpretation**

PostgreSQL plan-node costs are cumulative: a parent node's cost includes the costs of its child nodes. Therefore, multiple high-cost nodes should not be interpreted as independent costs or separate bottlenecks.

A sequential scan is not automatically inefficient. For small tables, it may be the optimal access method.

Estimated cost is an optimizer estimate, not execution time. The current implementation does not compare estimated rows with actual rows from `EXPLAIN ANALYZE`.

The thresholds are initial heuristics and have not been experimentally calibrated.

## 6. Common Agent Contract

All four agents use the common structures in `src/agents/contracts.py`.

The input `AgentContext` provides:
- Raw and normalized SQL.
- Query fingerprint and query type.
- Structural features.
- PostgreSQL plan features and, where available, the plan tree.
- Optional database metadata and historical context.

The output `AgentResult` provides:
- Agent name and execution status.
- Analysis summary.
- Findings and evidence.
- Recommendations and potential risks.
- Assumptions.
- Whether further validation is required.

This consistent interface allows the Supervisor to combine outputs from multiple agents without requiring each agent to use a different result format.

## 7. Testing Summary

The following individual test modules were executed successfully:

- `tests/test_join_order_agent.py`
- `tests/test_sql_rewrite_agent.py`
- `tests/test_index_recommendation_agent.py`
- `tests/test_cost_analysis_agent.py`

These tests establish that the initial agents can execute their analysis workflows and produce structured outputs for the tested inputs.

They do not establish that the recommendations improve query performance. That requires a separate validation and benchmarking stage.

## 8. Current Limitations and Future Work

The current agents are initial functional implementations. Important future work includes:

1. Implementing the Supervisor to coordinate agents and consolidate their outputs.
2. Building recommendation validation for SQL validity, semantic equivalence, and plan validity.
3. Measuring actual performance changes against the baseline workload.
4. Evaluating index recommendations for benefit, storage, and write overhead.
5. Calibrating heuristic thresholds using experimental results.
6. Integrating and evaluating `pg_hint_plan` when the required build environment is available.

The Supervisor is a separate implementation stage and is not included in this milestone.