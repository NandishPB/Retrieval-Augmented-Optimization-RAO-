
-- =====================================================
-- RAO KNOWLEDGE BASE SCHEMA
-- =====================================================

CREATE SCHEMA IF NOT EXISTS rao;


-- =====================================================
-- 1. QUERY RECORDS
-- Stores query identity and structural information.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.queries (
    query_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    fingerprint VARCHAR(64) NOT NULL,

    normalized_query TEXT NOT NULL,

    query_type VARCHAR(30),

    structural_features JSONB,

    first_seen_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    last_seen_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (fingerprint)
);


-- =====================================================
-- 2. EXECUTION PLANS
-- Stores PostgreSQL estimated and actual plans.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.execution_plans (
    plan_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    query_id BIGINT NOT NULL
        REFERENCES rao.queries(query_id)
        ON DELETE CASCADE,

    plan_type VARCHAR(30) NOT NULL,

    plan_data JSONB NOT NULL,

    estimated_cost DOUBLE PRECISION,

    planning_time_ms DOUBLE PRECISION,

    execution_time_ms DOUBLE PRECISION,

    captured_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- 3. OPTIMIZATION RECOMMENDATIONS
-- Stores recommendations from specialist agents.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.optimization_recommendations (
    recommendation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    query_id BIGINT NOT NULL
        REFERENCES rao.queries(query_id)
        ON DELETE CASCADE,

    agent_name VARCHAR(100) NOT NULL,

    recommendation_type VARCHAR(100),

    recommendation_data JSONB NOT NULL,

    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- 4. EXECUTION MEASUREMENTS
-- Stores repeated performance measurements.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.execution_measurements (
    measurement_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    query_id BIGINT NOT NULL
        REFERENCES rao.queries(query_id)
        ON DELETE CASCADE,

    plan_id BIGINT
        REFERENCES rao.execution_plans(plan_id)
        ON DELETE SET NULL,

    execution_mode VARCHAR(50),

    planning_time_ms DOUBLE PRECISION,

    execution_time_ms DOUBLE PRECISION,

    rows_returned BIGINT,

    buffers_hit BIGINT,

    buffers_read BIGINT,

    measured_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- 5. VALIDATION RESULTS
-- Stores validation outcomes for recommendations.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.validation_results (
    validation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    recommendation_id BIGINT NOT NULL
        REFERENCES rao.optimization_recommendations(recommendation_id)
        ON DELETE CASCADE,

    sql_valid BOOLEAN,

    semantic_equivalence BOOLEAN,

    plan_valid BOOLEAN,

    regression_detected BOOLEAN,

    validation_details JSONB,

    validated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);


-- =====================================================
-- INDEXES
-- =====================================================

CREATE INDEX IF NOT EXISTS idx_rao_queries_fingerprint
    ON rao.queries(fingerprint);

CREATE INDEX IF NOT EXISTS idx_rao_execution_plans_query
    ON rao.execution_plans(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_recommendations_query
    ON rao.optimization_recommendations(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_measurements_query
    ON rao.execution_measurements(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_validation_recommendation
    ON rao.validation_results(recommendation_id);


-- =====================================================
-- QUERY INSTANCES
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.query_instances (
    instance_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    query_id BIGINT NOT NULL
        REFERENCES rao.queries(query_id)
        ON DELETE CASCADE,
    source_workload VARCHAR(100) NOT NULL,
    source_query_id VARCHAR(100) NOT NULL,
    raw_query TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_workload, source_query_id)
);


-- Link execution plans to individual query instances.
ALTER TABLE rao.execution_plans
ADD COLUMN IF NOT EXISTS instance_id BIGINT
    REFERENCES rao.query_instances(instance_id)
    ON DELETE CASCADE;


-- Link execution measurements to individual query instances.
ALTER TABLE rao.execution_measurements
ADD COLUMN IF NOT EXISTS instance_id BIGINT
    REFERENCES rao.query_instances(instance_id)
    ON DELETE CASCADE;


-- Indexes for query-instance lookups.
CREATE INDEX IF NOT EXISTS idx_rao_query_instances_template
    ON rao.query_instances(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_execution_plans_instance
    ON rao.execution_plans(instance_id);

CREATE INDEX IF NOT EXISTS idx_rao_measurements_instance
    ON rao.execution_measurements(instance_id);



-- =====================================================
-- DATA LOADING: IDEMPOTENCY CONSTRAINTS
-- =====================================================

-- Store the original baseline run number.
ALTER TABLE rao.execution_measurements
ADD COLUMN IF NOT EXISTS run_number INTEGER;

-- One estimated baseline plan per query instance and plan type.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_plans_instance_type
ON rao.execution_plans(instance_id, plan_type)
WHERE instance_id IS NOT NULL;

-- Prevent duplicate measurements when the loader is rerun.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_measurements_instance_run
ON rao.execution_measurements(
    instance_id,
    execution_mode,
    run_number
)
WHERE instance_id IS NOT NULL
  AND execution_mode IS NOT NULL
  AND run_number IS NOT NULL;
