# Native PostgreSQL Baseline Experiment

## 1. Objective

Establish a native PostgreSQL performance baseline for the IMDb database using the Join Order Benchmark (JOB) query workload. These measurements will serve as the reference for evaluating the Retrieval-Augmented Optimization (RAO) system.

No RAO agents, retrieval mechanisms, or optimization recommendations were applied during these baseline runs.

## 2. Experimental Environment

- Operating system: Windows 11
- Database system: PostgreSQL 18.7
- Database name: imdb
- Host: localhost
- Port: 5432
- Database user: postgres
- Workload: Join Order Benchmark (JOB)
- Number of JOB SQL query files: 113
- Dataset source: https://zenodo.org/records/19205561

The IMDb dataset is a later snapshot than the original JOB benchmark dataset. Results should therefore be interpreted in the context of this dataset version.

## 3. Measurement Methodology

The automated baseline was collected using:

`EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, FORMAT JSON)`

The execution script also applies:

`SET statement_timeout = '180s';`

For each query:
1. One warm-up execution was performed.
2. Five measured executions were attempted.
3. Execution plans and buffer statistics were captured in JSON format.
4. The extraction script calculated execution-time and plan statistics.

The measurements use repeated executions after a warm-up. They are not cold-cache measurements.

The benchmark records PostgreSQL planning and execution information, including execution time, planning time, estimated cost, buffer statistics, and plan structure.

## 4. Automated Baseline Results

The automated benchmark covered the JOB workload, excluding query 1a, which was measured separately.

Final extraction results:

- Queries included: 111
- Total measured execution records: 553
- Queries with five measured runs: 110
- Query 17f: three measured runs
- Query 30a: excluded because its warm-up execution timed out
- Query 17f runs 4 and 5: excluded from the final extraction

### Exceptions and exclusions

**Query 17f**

Runs 1, 2, and 3 were retained:

| Run | Execution time (ms) |
|---|---:|
| 1 | 146050.747 |
| 2 | 145769.597 |
| 3 | 139087.027 |

Run 4 recorded 890818.722 ms. The laptop was suspected to have entered sleep during the benchmark, so this result was excluded.

Run 5 did not produce valid JSON because the execution timed out.

**Query 30a**

The warm-up execution timed out. No measured runs were available, so the query was excluded from the final summary.

These exclusions are retained as experimental limitations and are not treated as successful measurements.

## 5. Plan Consistency

The final extraction reported structurally consistent plans across repeated runs for all 111 included queries.

- Queries with consistent repeated-run plan structures: 111
- Queries with inconsistent repeated-run plan structures: 0

This means each query retained a consistent plan structure across its included runs. It does not mean that all 111 queries shared the same execution plan.

## 6. Separate Manual Baseline: Query 1a

Query 1a was measured separately using one warm-up and five measured executions.

| Metric | Result |
|---|---:|
| Mean execution time | 126.7438 ms |
| Median execution time | 126.461 ms |
| Minimum execution time | 115.970 ms |
| Maximum execution time | 132.810 ms |
| Mean planning time | 2.1614 ms |

Execution times:

115.970, 126.461, 132.482, 132.810, 125.996 ms.

Query 1a is not included in the automated extraction CSV files. Its measurements are reported separately here.

## 7. Output Files

### Automated extraction

Final extracted results:

- `results/baseline_automated/final_extraction_2026-12-06/baseline_runs.csv`
- `results/baseline_automated/final_extraction_2026-12-06/baseline_summary.csv`

Earlier pilot results for queries 10a, 10b, and 10c are retained separately:

- `results/baseline_automated/baseline_runs.csv`
- `results/baseline_automated/baseline_summary.csv`

The pilot files should not be confused with the final workload extraction.

### Scripts

- `scripts/run_job_baseline.ps1` — executes the automated native PostgreSQL baseline.
- `scripts/extract_job_baseline.ps1` — original extraction script.
- `scripts/extract_job_baseline_final.ps1` — final extraction script with the documented exclusions.

Raw JSON plans and execution logs are retained locally but excluded from Git tracking.

## 8. Limitations

1. Query 17f has only three valid measured executions instead of five.
2. Query 30a is excluded because its warm-up timed out.
3. Query 1a was measured separately and is not included in the automated CSV files.
4. The benchmark was conducted with a later IMDb dataset snapshot, not necessarily the exact original JOB database snapshot.
5. The measurements are repeated executions after a warm-up, not controlled cold-cache measurements.
6. The laptop sleep interruption affected query 17f and required excluding an unreliable run.

These limitations should be considered when comparing future RAO results against the native PostgreSQL baseline.
