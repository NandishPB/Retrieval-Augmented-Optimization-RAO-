# RAO Query Analysis Module

## 1. Overview

The Query Analysis module is the first implementation component of the Retrieval-Augmented Optimization (RAO) system.

Its responsibility is to analyze incoming SQL queries and produce structured information that can be consumed by the RAO router, retrieval system, and specialist agents.

The module currently supports PostgreSQL SELECT queries.

## 2. Architecture

The query analysis pipeline consists of five main stages:

1. SQL Parsing
2. Query Normalization and Fingerprint Generation
3. Structural Feature Extraction
4. PostgreSQL Estimated Execution Plan Analysis
5. Combined Query Analysis

## 3. Source Code Structure

### `src/analysis/sql_parser.py`

Responsibilities:
- Parse SQL queries using SQLGlot with the PostgreSQL dialect.
- Validate that the input contains exactly one SQL statement.
- Identify the SQL statement type.
- Extract table names.

### `src/analysis/query_normalizer.py`

Responsibilities:
- Replace literal values with type-specific placeholders.
- Generate normalized SQL.
- Generate SHA-256 fingerprints from normalized queries.

Note: The current fingerprint is syntactic. It does not establish semantic equivalence between SQL queries.

### `src/analysis/feature_extractor.py`

Responsibilities:
- Extract query type and referenced tables.
- Count tables and joins.
- Count WHERE predicates.
- Identify column-to-column equality predicates as join conditions.
- Calculate filter predicate count.
- Identify subqueries and aggregate functions.
- Detect GROUP BY, ORDER BY, and LIMIT clauses.

### `src/analysis/plan_analyzer.py`

Responsibilities:
- Retrieve PostgreSQL estimated execution plans using EXPLAIN (FORMAT JSON).
- Construct a recursive representation of the execution plan.
- Extract root-level estimated costs and cardinality.
- Identify scan and join algorithms.
- Count plan nodes and calculate maximum plan depth.
- Identify accessed relations and parallel-aware nodes.

The current implementation does not execute the query using EXPLAIN ANALYZE. Actual execution measurements are collected separately by the baseline experiment.

### `src/analysis/query_analyzer.py`

Responsibilities:
- Integrate SQL parsing, normalization, fingerprint generation, structural feature extraction, and plan analysis.
- Return a combined dictionary containing the original query and its analysis results.

### `src/database/connection.py`

Responsibilities:
- Load PostgreSQL connection configuration from the root `.env` file.
- Establish database connections using Psycopg 3.
- Validate the required connection settings.

## 4. Dependencies

- Python 3.11
- SQLGlot 30.38.0
- Psycopg 3.3.9
- python-dotenv

PostgreSQL environment:
- PostgreSQL 18.7
- Database: imdb
- Host: localhost
- Port: 5432

Credentials are stored locally in `.env` and are not committed to GitHub.

## 5. Testing

The following tests have been implemented:

| Test file | Purpose |
|---|---|
| `test_connection.py` | Verify PostgreSQL connectivity |
| `test_sql_parser.py` | Verify SQL parsing and table extraction |
| `test_query_normalizer.py` | Verify normalization and fingerprint consistency |
| `test_query_analyzer.py` | Verify the integrated analysis pipeline |
| `test_job_query_analysis.py` | Test analysis using JOB workload query 1a |

### JOB 1a validation

The integrated analyzer was tested using `datasets/job/queries/job/1a.sql`.

Observed results:

- Query type: SELECT
- Tables identified: 5
- Join operations identified: 4
- WHERE predicates: 10
- Join-condition predicates: 5
- Filter predicates: 5
- Aggregate functions: 3
- Subqueries: 0
- Execution-plan nodes: 14
- Scan nodes: 5
- Join nodes: 4
- Maximum plan depth: 8

The estimated PostgreSQL total cost was 33106.13, matching the corresponding native baseline plan value.

## 6. Current Limitations

1. Query normalization is syntactic and does not guarantee semantic equivalence.
2. String literals are currently replaced with a common placeholder, so pattern-specific distinctions such as LIKE patterns are not retained in the normalized fingerprint.
3. Join-condition identification currently focuses on qualified column-to-column equality predicates.
4. Structural feature extraction is an initial implementation and may be extended as additional query patterns are evaluated.
5. Execution-plan analysis currently uses estimated plans rather than actual execution statistics.

## 7. Role in the RAO Architecture

The Query Analysis module provides structured query information to the next stage of the RAO pipeline.

The router will use this information to select among:

- Path 1: Native PostgreSQL execution.
- Path 2: Historical optimization retrieval.
- Path 3: Specialist agent selection.

The router has not yet been implemented as part of this module.

## 8. Implementation Status

Status: Initial Query Analysis implementation completed and validated using JOB query 1a.

Next component: Rule-based RAO router.