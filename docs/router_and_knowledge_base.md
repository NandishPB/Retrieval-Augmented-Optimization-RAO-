# Milestone 02: Rule-Based Routing and Historical Knowledge Base

**Project:** Retrieval-Augmented Optimization (RAO)  
**Milestone:** 02  
**Date:** 8 December 2026  
**Status:** Initial implementation completed

## 1. Milestone Objective

Implement the initial RAO routing pipeline and establish a PostgreSQL-based historical knowledge base using the JOB benchmark workload.

The milestone focuses on:
- Implementing the three-path main router.
- Establishing historical query and recommendation retrieval.
- Implementing the initial rule-based specialist agent selector.
- Populating the knowledge base with JOB workload queries, estimated plans, and baseline execution measurements.
- Evaluating query-analysis overhead and workload complexity.

## 2. Architecture Implemented

The main router selects one of three execution paths.

### Path 1: Native PostgreSQL Execution

Simple queries are sent directly to PostgreSQL without invoking historical retrieval or specialist agents.

The initial rule-based condition identifies straightforward single-table SELECT queries without joins, subqueries, or aggregation.

### Path 2: Historical Knowledge Retrieval

The router checks whether a matching query template exists in the historical knowledge base.

A historical recommendation is eligible only when its latest validation establishes:
- SQL validity.
- Semantic equivalence.
- Plan validity.
- No performance regression.

If no eligible recommendation is available, the query proceeds to Path 3.

### Path 3: Specialist Agent Optimization

Queries without an eligible historical recommendation are routed to the specialist agent selection stage.

The initial rule-based selector can select multiple agents for a query.

Four specialist agents have been defined:
1. Join Order Agent
2. SQL Rewrite Agent
3. Index Recommendation Agent
4. Cost Analysis Agent

The selector is implemented, but the specialist agents themselves have not yet been implemented.

## 3. Knowledge Base Implementation

The RAO knowledge base is stored in the `rao` schema inside the existing `imdb` PostgreSQL database.

The schema contains six tables:

- `rao.queries`
- `rao.query_instances`
- `rao.execution_plans`
- `rao.optimization_recommendations`
- `rao.execution_measurements`
- `rao.validation_results`

The separate `query_instances` table preserves individual workload-query identities even when multiple queries share the same normalized fingerprint.

### Loaded Data

| Data | Records |
|---|---:|
| Query templates | 99 |
| Query instances | 113 |
| Estimated execution plans | 113 |
| Automated baseline measurements | 553 |
| Manual baseline measurements | 5 |
| **Total measurements** | **558** |

The only query instance without execution measurements is `30a`, whose baseline execution timed out.

All 113 query instances have estimated plans.

The recommendation and validation tables are currently empty. They will be populated when optimization recommendations are generated and validated.

## 4. Research and Profiling Findings

### 4.1 Workload Complexity

The JOB workload contains 113 queries.

Key observations:
- Average table count: 8.03.
- Average join count: 7.65.
- Average filter predicate count: 6.81.
- Average execution-plan node count: 20.7.
- Average maximum plan depth: 10.87.

All JOB queries are join-heavy. Consequently, JOB alone is insufficient to establish a reliable threshold for identifying simple queries. A separate simple-query workload will be needed for broader router evaluation.

### 4.2 Query Complexity and Performance

The analysis found strong rank correlations between structural complexity and planning time.

For example:
- Join count and planning time: Spearman correlation of approximately 0.9765.
- Join-condition count and planning time: approximately 0.9583.
- Table count and planning time: approximately 0.9358.

However, structural complexity does not consistently predict execution time.

This indicates that planning overhead and execution performance should be evaluated separately.

### 4.3 Query-Analysis Overhead

The complete query-analysis pipeline had an average measured time of approximately 72.44 ms.

The main stages were:

| Stage | Average time |
|---|---:|
| SQL parsing | 1.482 ms |
| Normalization and fingerprinting | 4.335 ms |
| Structural feature extraction | 1.688 ms |
| PostgreSQL plan retrieval | 64.891 ms |
| Plan feature extraction | 0.042 ms |

Plan retrieval through PostgreSQL EXPLAIN is the dominant component of the current analysis overhead.

### 4.4 Connection Strategy

Preliminary profiling showed lower per-query overhead when reusing a PostgreSQL connection instead of creating a new connection for each query.

This result is preliminary because the two strategies were measured sequentially and the initial connection cost was not included in the reused-connection measurements.

These findings motivate connection reuse in the subsequent implementation.

## 5. Implemented Components

| Component | Implementation |
|---|---|
| Historical retriever | `src/retrieval/historical_retriever.py` |
| Rule-based main router | `src/router/rule_based_router.py` |
| Rule-based agent selector | `src/router/agent_selector.py` |
| RAO schema | `src/database/rao_schema.sql` |
| Knowledge-base loader | `scripts/load_rao_knowledge_base.py` |
| Performance-complexity analysis | `scripts/analyze_performance_complexity.py` |
| Query-analysis profiling | `scripts/profile_query_analysis.py` |
| Connection-strategy comparison | `scripts/compare_connection_strategies.py` |

Additional research scripts and CSV outputs are included in this milestone.

## 6. Validation and Tests

The following tests have passed:

- Agent selector test: `python -m tests.test_agent_selector`
- Integrated router test: `python -m tests.test_rule_based_router`

The integrated router test verified:

1. A simple single-table query is routed to Path 1.
2. A JOB query with a matching historical template but no eligible recommendation proceeds to Path 3.
3. The rule-based selector selects the four specialist agents for the tested JOB query.

The historical retriever was also tested to ensure that a later failed validation prevents a recommendation from being considered eligible.

Temporary test records were rolled back.

## 7. Current Limitations

The following limitations remain:

1. The main router uses initial heuristic rules; thresholds have not been empirically calibrated.
2. Historical retrieval currently uses exact query fingerprints rather than structural or semantic similarity.
3. The specialist agent selector currently uses rule-based logic only.
4. The trained multi-label classifier and LLM-based selector have not yet been implemented.
5. The four specialist agents are not yet implemented.
6. Recommendation generation, supervisor consolidation, and end-to-end optimization validation remain future work.
7. Path 1 requires evaluation on a broader workload containing genuinely simple queries.
8. Preliminary profiling results should not be interpreted as conclusive performance claims.

## 8. Next Milestone

The next milestone will establish the common specialist-agent input/output contract and define the responsibilities of each agent.

Planned work:

1. Define a shared input structure for specialist agents.
2. Define a consistent output structure for findings and recommendations.
3. Specify the Join Order Agent contract.
4. Specify the SQL Rewrite Agent contract.
5. Specify the Index Recommendation Agent contract.
6. Specify the Cost Analysis Agent contract.
7. Define how the supervisor will consolidate and validate their recommendations.

Agent implementation will begin only after these contracts are clearly defined.

## 9. Conclusion

This milestone establishes the initial RAO routing pipeline and a populated historical knowledge base using the JOB benchmark.

The implementation provides the foundation for comparing agent-selection approaches and developing specialist optimization agents in subsequent milestones.