
# RAO Orchestration Engine

## 1. Overview

The RAO Orchestration Engine coordinates the complete Retrieval-Augmented Optimization workflow.

It receives an SQL query, invokes the Stage 1 rule-based router, and executes the corresponding processing path.

The orchestrator connects existing components without duplicating their internal responsibilities.

## 2. Architecture

The orchestration engine coordinates three execution paths.

### Path 1: Native PostgreSQL Execution

- Receives simple SELECT queries from the router.
- Executes the query directly against PostgreSQL.
- Retrieves column names and result rows.
- Returns the execution results.
- Does not invoke specialist agents.

### Path 2: Historical Recommendation Retrieval

- Receives queries with eligible historical recommendations.
- Returns the retrieved recommendation and its validation information.
- Does not execute or apply the recommendation.
- Leaves optimization execution to a future component.

### Path 3: Specialist Agent Execution

- Reuses the agent selection produced by the Stage 1 router.
- Constructs a shared AgentContext.
- Executes only the selected specialist agents.
- Collects their AgentResult objects.
- Passes the results to the Supervisor.
- Returns the consolidated SupervisorResult.

## 3. Agent Dispatch

The orchestrator maintains a dispatch dictionary connecting agent names to their execution functions.

Supported agents:

- join_order_agent
- sql_rewrite_agent
- index_recommendation_agent
- cost_analysis_agent

Only agents selected by the existing agent selector are executed.

## 4. Query and Plan Reuse

The router already performs structural query analysis and retrieves the estimated PostgreSQL execution plan when required.

The orchestrator reuses:

- Query structural features
- Execution-plan features
- Execution-plan tree
- Existing agent selection

It calculates the normalized query and fingerprint for AgentContext construction.

It does not call analyze_query() again or perform a duplicate EXPLAIN operation.

## 5. Error Handling

The orchestrator catches exceptions and returns a unified error result containing the original query and error description.

Unsupported routing paths are rejected.

Unknown specialist agent names produce an explicit error.

## 6. Implementation Files

| File | Responsibility |
|---|---|
| src/orchestration/contracts.py | Orchestration result definitions |
| src/orchestration/orchestrator.py | Main orchestration logic |
| tests/test_orchestrator.py | Orchestration unit tests |

## 7. Testing

The following tests were implemented:

1. Path 1 native execution.
2. Path 2 historical retrieval.
3. Path 3 selected-agent execution.
4. Supervisor receives the correct agent results.
5. Invalid routing path handling.
6. Router exception handling.

All five unit tests passed.

Integration testing with JOB query 10a also succeeded:

- Selected path: 3
- Agents executed: 4
- Supervisor status: success
- Findings: 16
- Recommendations: 6
- Evidence items: 28
- Unresolved evidence references: 0

Regression tests for the supervisor, agent selector, and rule-based router also passed.

## 8. Current Limitations

- Path 2 has not yet been tested end-to-end with a genuine validated recommendation.
- Path 1 currently retrieves all query results using fetchall(); pagination is not implemented.
- Recommendations are not automatically applied.
- Optimization validation and performance measurement remain separate future responsibilities.
- Successful orchestration does not establish actual query performance improvement.

## 9. Conclusion

The RAO Orchestration Engine successfully connects the router, specialist agents, and supervisor into a unified workflow.

It provides the coordination layer required before implementing recommendation validation and optimization execution.
