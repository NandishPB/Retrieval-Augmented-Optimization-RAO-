# RAO: Retrieval-Augmented Optimization
## A Rule-Based Multi-Agent Advisory Framework for PostgreSQL Query Optimization

RAO (Retrieval-Augmented Optimization) is a retrieval-augmented, multi-agent advisory framework designed to support PostgreSQL query optimization. It analyzes incoming SQL queries, retrieves previously validated optimization recommendations when available, and invokes selected specialist agents for queries that require further analysis.

RAO works alongside PostgreSQL's native query optimizer. It does not replace PostgreSQL's query planner or execution engine.

---

## 1. Overview

Database query optimization is challenging because query performance depends on several factors, including query structure, join conditions, filtering predicates, execution-plan characteristics, and available indexes.

PostgreSQL provides a native cost-based query optimizer. However, identifying possible optimization opportunities and evaluating whether a proposed change actually improves performance can require additional analysis.

**RAO addresses this problem through three execution paths:**

- **Path 1 – Native PostgreSQL Execution:** Simple queries bypass the optimization workflow and are executed directly through PostgreSQL.
- **Path 2 – Historical Recommendation Retrieval:** RAO searches for a matching historical query and retrieves an optimization recommendation whose latest validation results satisfy the required eligibility checks.
- **Path 3 – Specialist Agent Optimization:** When no eligible historical recommendation is available, RAO selects relevant specialist agents using rule-based selection, consolidates their recommendations through a Supervisor Agent, and stores the results.

For explicitly selected and executable index recommendations, RAO can perform a controlled experiment, evaluate performance, roll back the experimental index, and persist the resulting evidence and validation outcome.

The primary objective is to combine historical optimization knowledge, specialist-agent analysis, and measured experimental evidence within a single framework.

---

## 2. System Architecture

RAO follows a three-path architecture with a rule-based main router and a separate rule-based specialist-agent selector.

### 2.1 Architecture Diagram

```mermaid
flowchart TD
    A([Incoming SQL Query])

    subgraph ANALYSIS["Query Analysis"]
        B["SQL Structural Feature Extraction"]
        C{"Simple Query?"}
    end

    subgraph ROUTING["Three-Path Rule-Based Router"]
        D["Path 1: Native PostgreSQL"]
        E["Path 2: Historical Recommendation Retrieval"]
        F{"Eligible Validated Recommendation Found?"}
        G["Path 3: Specialist Agent Workflow"]
    end

    subgraph NATIVE["Path 1"]
        H["Execute Query Directly"]
        I["Return Query Result"]
    end

    subgraph RETRIEVAL["Path 2"]
        J["Generate Query Fingerprint"]
        K["Match Historical Query Template"]
        L["Check Latest Recommendation Validation"]
        M["Return Eligible Historical Recommendation"]
    end

    subgraph AGENTS["Path 3: Specialist Agent Workflow"]
        N["PostgreSQL EXPLAIN Plan Analysis"]
        O["Plan Feature Extraction"]
        P["Rule-Based Agent Selector"]
        Q["Join Order Agent"]
        R["SQL Rewrite Agent"]
        S["Index Recommendation Agent"]
        T["Cost Analysis Agent"]
        U["Supervisor Agent"]
        V["Consolidated Findings and Recommendations"]
    end

    subgraph EXPERIMENT["Optional Controlled Experiment"]
        W["Explicit Recommendation Selection"]
        X["Execution Eligibility Check"]
        Y["Transactional Index Experiment"]
        Z["Performance Evaluation and Validation"]
        AA["Rollback Experimental Index"]
    end

    subgraph FEEDBACK["RAO Knowledge Base and Feedback"]
        AB["Persist Recommendations"]
        AC["Persist Optimized Plans and Measurements"]
        AD["Persist Validation Results"]
        AE["Persist Experiment Outcome"]
    end

    A --> B --> C

    C -- "Yes" --> D
    D --> H --> I

    C -- "No" --> J
    J --> K --> L --> F

    F -- "Yes" --> M
    F -- "No" --> G

    G --> N --> O --> P

    P --> Q
    P --> R
    P --> S
    P --> T

    Q --> U
    R --> U
    S --> U
    T --> U

    U --> V
    V --> AB
    V --> W

    W --> X --> Y --> Z
    Z --> AA

    Y --> AC
    Z --> AD
    AA --> AE
```

### 2.2 Architecture Explanation

| Component | Responsibility |
|---|---|
| Query Feature Extractor | Extracts structural features such as query type, table count, join conditions, predicates, aggregations, and subqueries. |
| Main Rule-Based Router | Determines whether a query follows Path 1, Path 2, or Path 3. |
| Historical Retriever | Searches for a matching query fingerprint and an eligible validated recommendation. |
| Plan Analyzer | Obtains and analyzes PostgreSQL estimated execution-plan information for Path 3. |
| Rule-Based Agent Selector | Selects specialist agents based on query structure and execution-plan features. |
| Specialist Agents | Analyze join ordering, SQL rewrite opportunities, index recommendations, and estimated costs. |
| Supervisor Agent | Consolidates agent findings, recommendations, evidence, risks, and assumptions. |
| Execution Manager | Checks recommendation eligibility and coordinates supported optimization experiments. |
| Validation and Performance Evaluator | Evaluates execution evidence and determines whether an experiment passes, fails, or remains inconclusive. |
| Feedback Pipeline | Persists recommendations, optimized execution evidence, validation results, and experiment outcomes. |
| PostgreSQL | Remains the database system responsible for query planning and execution. |

---

## 3. Three-Path Rule-Based Routing

The main router is implemented in `src/router/rule_based_router.py`.

It first extracts query structural features and determines the appropriate execution path.

### Path 1 – Native PostgreSQL Execution

Simple single-table SELECT queries are routed directly to PostgreSQL.

The current simple-query conditions are:

- Query type is `SELECT`.
- Exactly one table is referenced.
- No join conditions are present.
- No subqueries are present.
- No aggregation is present.
- No `GROUP BY` clause is present.

These queries bypass historical retrieval and specialist-agent execution.

### Path 2 – Historical Recommendation Retrieval

For queries that do not qualify for Path 1, RAO searches its historical knowledge base.

The retrieval process:

1. Generates a normalized query fingerprint.
2. Searches for a matching historical query template.
3. Retrieves associated optimization recommendations.
4. Checks the latest validation result for each candidate recommendation.
5. Returns the most recent eligible recommendation.

A recommendation is eligible when the latest validation record satisfies the following conditions:

- SQL validation passed.
- Semantic equivalence passed.
- Execution-plan validation passed.
- No performance regression was detected.

If an eligible recommendation is found, the router selects Path 2. Otherwise, the query proceeds to Path 3.

Historical retrieval currently uses query fingerprint matching rather than embedding-based semantic retrieval.

### Path 3 – Specialist Agent Optimization

When no eligible historical recommendation is found, RAO obtains PostgreSQL estimated execution-plan information and extracts plan features.

The rule-based agent selector then determines which specialist agents should analyze the query.

This path is designed for queries that require additional optimization analysis.

---

## 4. Specialist Agents and Supervisor

The specialist-agent workflow is implemented under `src/agents/` and coordinated through `src/orchestration/orchestrator.py`.

### 4.1 Specialist Agents

RAO currently includes four specialist agents.

**1. Join Order Agent**

Analyzes join conditions and execution-plan characteristics to identify possible join-order or join-method optimization opportunities.

**2. SQL Rewrite Agent**

Analyzes filtering predicates and aggregation structures to identify potential SQL rewrite opportunities.

**3. Index Recommendation Agent**

Identifies possible index candidates based on filtering predicates and execution-plan scan information.

**4. Cost Analysis Agent**

Analyzes PostgreSQL estimated execution-plan costs and structural characteristics to identify potential optimization opportunities.

### 4.2 Rule-Based Agent Selection

The agent selector is implemented in `src/router/agent_selector.py`.

It selects agents using query structural features and estimated execution-plan features.

| Specialist Agent | Current Selection Condition |
|---|---|
| Join Order Agent | At least two join conditions |
| SQL Rewrite Agent | At least one aggregation or filter predicate |
| Index Recommendation Agent | At least one filter predicate and at least one scan node |
| Cost Analysis Agent | Positive estimated plan cost and at least one plan node |

Only selected agents are executed. This avoids invoking the complete agent team for every query.

### 4.3 Supervisor Agent

The Supervisor receives the outputs of the selected specialist agents.

Its responsibilities include:

- Consolidating findings and recommendations.
- Combining supporting evidence.
- Namespacing evidence identifiers to maintain traceability.
- Collecting risks and assumptions.
- Checking evidence-reference integrity.
- Determining the overall agent-workflow status.
- Indicating whether validation is required.

The Supervisor does not independently execute recommendations or perform the optimization experiment.

---

## 5. Validation and Controlled Execution

RAO separates recommendation generation from recommendation execution.

Recommendations are not automatically executed merely because an agent proposes them.

An explicitly selected recommendation must pass execution-eligibility checks before an experiment can begin.

### 5.1 Recommendation Validation

The validation framework evaluates applicable checks, including:

- SQL validity.
- Semantic equivalence where applicable.
- Execution-plan validity.
- Performance regression.

The applicable checks depend on the recommendation type.

For example, semantic equivalence is not applicable to an index-creation experiment because the original SQL query is not rewritten.

### 5.2 Controlled Index Experiment

The current execution manager supports controlled experiments for eligible index-creation recommendations.

The experiment workflow is:

1. Check whether the recommendation is executable.
2. Create the proposed index transactionally.
3. Execute the original query under the experimental configuration.
4. Capture optimized execution measurements and plans.
5. Compare optimized measurements against baseline measurements.
6. Evaluate the experiment outcome.
7. Roll back the experimental index.

The execution workflow requires at least three baseline measurements and uses at least three experimental repetitions.

**Experimental indexes are rolled back.** The current experiment workflow does not permanently retain the proposed index.

### 5.3 Experiment Decisions

An experiment can produce one of the following decisions:

| Decision | Meaning |
|---|---|
| Accepted | The applicable validation checks passed. |
| Rejected | Validation detected a failure or performance regression. |
| Inconclusive | Available evidence was insufficient to establish a reliable result. |
| Not Applicable | The recommendation could not be executed under the supported workflow. |

---

## 6. Feedback and Knowledge Persistence

The feedback pipeline is implemented in `src/feedback/feedback_pipeline.py`.

It connects recommendation generation, experimental execution, validation, and database persistence.

The feedback pipeline supports the following operations:

1. Persist specialist-agent recommendations.
2. Associate recommendations with their corresponding query records.
3. Create and track optimization experiment records.
4. Persist optimized execution measurements and plan evidence.
5. Persist validation results.
6. Record experiment decisions and rollback information.

The RAO knowledge base uses PostgreSQL tables under the `rao` schema.

Important database entities include:

| Table | Purpose |
|---|---|
| `rao.queries` | Stores normalized query information and fingerprints. |
| `rao.query_instances` | Stores workload-specific query instances. |
| `rao.execution_plans` | Stores baseline and optimized execution plans. |
| `rao.optimization_recommendations` | Stores recommendations generated by specialist agents. |
| `rao.execution_measurements` | Stores planning and execution measurements. |
| `rao.validation_results` | Stores recommendation validation outcomes. |
| `rao.optimization_experiments` | Tracks optimization experiment execution and decisions. |

Persisted execution evidence can be used by the historical retrieval workflow when a matching recommendation has an eligible latest validation result.

The feedback pipeline records experimental evidence and outcomes. It does not currently train a machine-learning router or automatically modify the specialist agents' selection rules.

---

## 7. Implementation Structure

The main implementation is organized into the following modules:

```text
RAO/
│
├── src/
│   ├── analysis/
│   │   ├── feature_extractor.py
│   │   ├── plan_analyzer.py
│   │   └── query_normalizer.py
│   │
│   ├── router/
│   │   ├── rule_based_router.py
│   │   └── agent_selector.py
│   │
│   ├── retrieval/
│   │   └── historical_retriever.py
│   │
│   ├── agents/
│   │   ├── join_order_agent.py
│   │   ├── sql_rewrite_agent.py
│   │   ├── index_recommendation_agent.py
│   │   ├── cost_analysis_agent.py
│   │   └── supervisor.py
│   │
│   ├── orchestration/
│   │   └── orchestrator.py
│   │
│   ├── execution/
│   │   ├── execution_manager.py
│   │   ├── execution_controller.py
│   │   ├── performance_evaluator.py
│   │   └── transactional_index_experiment.py
│   │
│   ├── validation/
│   │   ├── applicability.py
│   │   ├── sql_validator.py
│   │   └── validation_engine.py
│   │
│   ├── feedback/
│   │   ├── feedback_pipeline.py
│   │   ├── recommendation_persister.py
│   │   ├── execution_evidence_persister.py
│   │   └── experiment_persister.py
│   │
│   └── database/
│       ├── connection.py
│       └── rao_schema.sql
│
├── tests/
├── docs/
├── scripts/
├── datasets/
└── README.md
```

The structure above highlights the principal implementation modules. Additional supporting files, scripts, and tests may exist in the repository.

---

## 8. Experimental Evaluation

RAO is evaluated using the Join Order Benchmark (JOB) workload on the IMDb database with PostgreSQL.

The evaluation compares baseline PostgreSQL execution against the RAO-assisted experimental workflow.

The measurements include:

- Baseline planning time.
- Baseline execution time.
- RAO experimental planning time.
- RAO experimental execution time.
- Percentage performance improvement or regression.
- Validation status and final experiment decision.

Performance improvement is calculated using execution time:

\[
\text{Improvement (\%)} =
\frac{T_{\text{baseline}}-T_{\text{RAO}}}
{T_{\text{baseline}}}\times 100
\]

Where:

- \(T_{\text{baseline}}\) is the baseline execution time.
- \(T_{\text{RAO}}\) is the execution time measured during the RAO experiment.

A positive value indicates an execution-time reduction, while a negative value indicates a regression.

An improvement is not automatically considered successful. The experiment must also satisfy the applicable validation requirements.

---

## 9. Current Implementation Scope and Limitations

The following distinctions describe the current implementation and prevent confusion between proposed functionality and implemented functionality.

- **Routing:** The main router and specialist-agent selector are rule-based. A learned classifier or LLM-based router is not currently implemented.
- **Historical retrieval:** Retrieval uses query fingerprint matching and validated recommendation eligibility checks. Embedding-based semantic retrieval is not currently implemented.
- **Join-order optimization:** The Join Order Agent generates recommendations, but automatic hint injection through `pg_hint_plan` is not implemented.
- **SQL rewriting:** The SQL Rewrite Agent generates recommendations; automatic execution of rewritten SQL is not supported by the current execution manager.
- **Index optimization:** Eligible index-creation recommendations are supported by the controlled experimental execution workflow.
- **Cost analysis:** The Cost Analysis Agent uses estimated PostgreSQL plan information. Estimated planner cost is not the same as actual execution time.
- **Supervisor:** The Supervisor consolidates agent outputs and checks evidence references; it does not independently resolve all recommendation conflicts.
- **Feedback:** Experimental measurements, plans, validation results, and outcomes can be persisted. This is evidence persistence, not automatic model training or adaptive policy learning.
- **Index persistence:** Experimental indexes are rolled back after the controlled experiment.

These limitations define the current implementation scope and provide clear directions for future development.

---

## 10. Future Scope

Potential extensions include:

- Learning-based or confidence-aware routing strategies.
- Embedding-based retrieval of structurally or semantically similar historical queries.
- Improved recommendation ranking using accumulated experimental evidence.
- Conflict detection and resolution among specialist-agent recommendations.
- Integration of `pg_hint_plan` for controlled join-order and join-method hint experiments.
- Safe execution and semantic verification of SQL rewrite recommendations.
- Broader support for optimization actions beyond index creation.
- Evaluation across the complete JOB workload and additional database workloads.
- More comprehensive analysis of planning overhead, execution performance, and experiment reliability.

---

## 11. Technology Stack

- **Database:** PostgreSQL
- **Programming Language:** Python
- **SQL Parsing and Normalization:** SQLGlot
- **Database Connectivity:** Psycopg
- **Query Workload:** Join Order Benchmark (JOB)
- **Database:** IMDb benchmark dataset
- **Testing:** Python test suite

---

## 12. Project Objective

The objective of RAO is to build a practical retrieval-augmented optimization advisory framework that combines historical optimization knowledge, rule-based specialist-agent selection, multi-agent recommendation generation, controlled performance experiments, and persistent validation evidence.

Rather than replacing PostgreSQL's native query optimizer, RAO aims to complement it with an evidence-driven optimization workflow in which recommendations can be evaluated before being considered successful.