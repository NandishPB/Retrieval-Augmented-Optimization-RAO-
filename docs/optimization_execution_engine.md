
# Optimization Execution Engine

## 1. Objective

The Optimization Execution Engine evaluates whether a proposed
database optimization improves query performance under controlled
conditions.

The initial implementation supports transactional index experiments.

## 2. Architecture

The execution workflow consists of five components:

1. Execution Controller
   - Checks recommendation eligibility.
   - Supports index_creation recommendations.
   - Rejects unsupported recommendation types and
     CREATE INDEX CONCURRENTLY.

2. Index Executor
   - Parses candidate index statements.
   - Verifies the target schema, table, and column.
   - Checks for an existing valid, ready, non-partial index
     with the same leading key column.

3. Transactional Index Experiment
   - Opens a PostgreSQL transaction.
   - Applies statement and lock timeouts.
   - Creates a temporary experimental index.
   - Executes repeated EXPLAIN ANALYZE measurements.
   - Rolls back the transaction.

4. Performance Evaluator
   - Compares baseline and optimized measurements.
   - Uses the existing performance validation rules.
   - Keeps index creation overhead separate.

5. Execution Manager
   - Coordinates eligibility, experimentation, and evaluation.
   - Returns accepted, rejected, or inconclusive decisions.
   - Confirms that the experimental index was rolled back.

## 3. Execution Lifecycle

1. Receive an optimization recommendation.
2. Perform eligibility checks.
3. Inspect the candidate index against PostgreSQL metadata.
4. Start a controlled transaction.
5. Create the experimental index.
6. Measure optimized query performance.
7. Roll back experimental changes.
8. Compare optimized measurements with baseline measurements.
9. Return the execution decision.

## 4. Performance Acceptance Criteria

The existing performance validator uses these initial criteria:

- At least three valid measurements for baseline and optimized
  execution.
- Median planning and execution times are compared.
- Combined planning and execution time must improve by more
  than 5% for acceptance.
- Execution time must not regress by more than 5%.
- A significant regression results in rejection.
- Insufficient or inconclusive evidence does not result in
  acceptance.

Index creation time is recorded separately and is not included
in the query-performance acceptance calculation.

## 5. Safety Measures

- Only trusted benchmark SELECT queries are intended.
- Data-modifying statements, data-modifying CTEs, SELECT INTO,
  and locking clauses are rejected.
- Candidate indexes are restricted to the public schema.
- CREATE INDEX CONCURRENTLY is not supported.
- Statement timeout: 180 seconds.
- Lock timeout: 10 seconds.
- Experimental changes are rolled back.
- Original baseline measurements remain immutable.

## 6. Current Limitations

- Only single-column index creation is supported.
- No permanent index deployment is performed.
- No actual benchmark index experiment has been conducted.
- User-defined functions may have side effects and cannot
  be made safe by the current SQL checks.
- Index inspection is a preliminary safety check, not proof
  that an index is beneficial.
- Join-order hints and SQL rewrites are not executable yet.
- Performance results require controlled experimental
  conditions for reliable conclusions.

## 7. Testing

The execution and validation test suites currently pass
49 unit tests.

Database execution and rollback behavior are tested using
mocked connections. Real PostgreSQL experiments remain
future integration work.
