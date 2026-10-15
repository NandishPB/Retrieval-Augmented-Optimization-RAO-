# RAO: Retrieval-Augmented Optimization — Agentic Query Optimization Advisor for PostgreSQL

> An adaptive, multi-agent AI advisory layer that augments PostgreSQL's native query optimizer with retrieved historical knowledge — without ever replacing PostgreSQL as the execution engine.

---

## Overview

Traditional and even learned query optimizers struggle on queries that are structurally unlike anything they've seen before (out-of-distribution / "long-tail" queries). **RAO** addresses this by giving PostgreSQL's optimizer a *memory*: a knowledge base of past SQL queries, their execution plans, join orders, index decisions, and outcomes. When a new query arrives, RAO retrieves similar historical cases and hands them to a team of specialist AI agents, which recommend concrete, PostgreSQL-executable hints — join order changes, rewrite suggestions, index candidates — while PostgreSQL itself remains the sole, unmodified execution engine.

The system is **adaptively multi-agent**: a lightweight routing layer decides, per query, which specialist agents are actually worth invoking, so simple queries aren't dragged through five agents' worth of overhead.

---

## Architecture

The architecture follows a two-phase pattern adapted from **IDSTune** (*A Multi-Agent Collaborative Framework for Integrated Database System Tuning*) — Phase I handles workload/query understanding and agent selection, Phase II runs specialist agents under a Supervisor Agent — but re-targets it from workload-level *configuration* tuning to **per-query plan optimization**, with PostgreSQL as the fixed execution substrate.

```mermaid
flowchart TB
    A([User submits SQL query])

    subgraph PHASE1["PHASE I — Query Understanding & Adaptive Routing"]
        direction TB
        B[PostgreSQL Parser / Rewriter<br/>+ Baseline EXPLAIN]
        C[Query Feature Extractor<br/><i>joins, predicates, cardinality profile</i>]
        D[("RAO Knowledge Base<br/><i>SQL + Plans + Join Orders + Indexes + Costs + Outcomes</i>")]
        E{{Selection / Router Agent<br/><i>confidence-aware agent routing</i>}}
    end

    subgraph PHASE2["PHASE II — Multi-Agent Optimization Advisory"]
        direction TB
        F1[Join Order Agent]
        F2[SQL Rewrite Agent]
        F3[Index Recommendation Agent]
        F4[Cost Analysis Agent]
        G[[Supervisor Agent<br/><i>consolidates & resolves conflicts</i>]]
        H[Explainability Agent]
    end

    subgraph PHASE3["PHASE III — Execution & Feedback"]
        direction TB
        I[/pg_hint_plan — Hook-Based<br/>Hint Injection/]
        J[("PostgreSQL Native Optimizer<br/><i>sole, unmodified execution engine</i>")]
        K[Query Execution<br/>+ EXPLAIN ANALYZE]
        L[Feedback: Record Outcome<br/>Update Knowledge Base]
    end

    A --> B --> C --> D
    C --> E
    D --> E
    E -- "simple / high-confidence match" --> I
    E -- "complex / novel (OOD) query" --> F1
    E --> F2
    E --> F3
    E --> F4
    F1 --> G
    F2 --> G
    F3 --> G
    F4 --> G
    G --> H
    G --> I
    I --> J --> K --> L --> D
```

### Phase-by-phase summary

| Phase | Role | Key design principle |
|---|---|---|
| **I — Understanding & Routing** | Parse the query, extract structural features, retrieve similar historical cases, and decide *which* specialist agents are worth invoking | Not every query needs the full agent team — route by complexity and retrieval confidence |
| **II — Multi-Agent Advisory** | Specialist agents each propose a narrow, verifiable recommendation; a Supervisor Agent reconciles conflicts; an Explainability Agent justifies the final recommendation using retrieved evidence | Agents propose *hints*, never raw plans — PostgreSQL's planner stays in control |
| **III — Execution & Feedback** | Recommendations are applied via `pg_hint_plan` hooks; PostgreSQL executes; actual outcomes are written back into the knowledge base | PostgreSQL is never bypassed, modified, or replaced |

---

## Components

- **Query Feature Extractor** — derives join-graph shape, predicate complexity, and cardinality profile from PostgreSQL's own parser output (no duplicate parsing logic).
- **RAO Knowledge Base** — stores `(SQL, plan, join order, indexes, cost estimate, actual runtime, outcome)` tuples; supports hybrid semantic (embedding) + structural (feature) similarity search.
- **Selection / Router Agent** — a lightweight, non-LLM gate (rules or a small classifier) that scores each specialist agent's likely usefulness for the current query and skips agents below a confidence threshold.
- **Join Order Agent** — proposes join-order / join-method hints based on retrieved analogous plans.
- **SQL Rewrite Agent** — proposes bounded, semantically-checked rewrites only when a high-confidence historical rewrite pattern is retrieved.
- **Index Recommendation Agent** — proposes index candidates grounded in retrieved index decisions and their observed impact.
- **Cost Analysis Agent** — estimates expected benefit of proposed changes before they're applied, and evaluates actual benefit after execution.
- **Supervisor Agent** — consolidates specialist outputs, resolves conflicting recommendations, and decides the final hint set to apply.
- **Explainability Agent** — generates a plain-language justification for the final recommendation, grounded in the retrieved evidence that motivated it.
- **PostgreSQL Native Optimizer** — the unmodified, sole execution engine; all recommendations arrive as hints via `pg_hint_plan` / planner hooks, never as a replacement plan.

---

## Why PostgreSQL stays in control

RAO never generates or executes a plan on its own. Every recommendation is expressed as a hint PostgreSQL's own optimizer consumes, and any SQL rewrite is required to pass a semantic-equivalence check before being applied. This mirrors how production-adjacent learned optimizers (e.g., Bao) and recent LLM-rewrite-safety work (e.g., Microsoft's optimizer-based rewrite verification) are designed — augmentation, not replacement.

---

## Getting Started

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>

# 2. Set up PostgreSQL with the pg_hint_plan extension
#    https://github.com/ossc-db/pg_hint_plan

# 3. Create a Python environment
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 4. Load the Join Order Benchmark (JOB) dataset
#    See benchmarks/README.md for download and import instructions

# 5. Run the baseline comparison
python benchmarks/run_baseline.py
```

> Setup details are placeholders — replace with your actual environment/config once implemented.