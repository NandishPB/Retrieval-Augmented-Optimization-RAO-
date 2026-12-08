
-- =====================================================
-- RAO KNOWLEDGE BASE SCHEMA
-- =====================================================

CREATE SCHEMA IF NOT EXISTS rao;


-- =====================================================
-- 1. QUERY RECORDS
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
-- 6. QUERY INSTANCES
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


-- =====================================================
-- LINK PLANS AND MEASUREMENTS TO QUERY INSTANCES
-- =====================================================

ALTER TABLE rao.execution_plans
ADD COLUMN IF NOT EXISTS instance_id BIGINT
    REFERENCES rao.query_instances(instance_id)
    ON DELETE CASCADE;

ALTER TABLE rao.execution_measurements
ADD COLUMN IF NOT EXISTS instance_id BIGINT
    REFERENCES rao.query_instances(instance_id)
    ON DELETE CASCADE;

ALTER TABLE rao.execution_measurements
ADD COLUMN IF NOT EXISTS run_number INTEGER;


-- =====================================================
-- 7. OPTIMIZATION EXPERIMENTS
-- One record per optimization execution attempt.
-- =====================================================

CREATE TABLE IF NOT EXISTS rao.optimization_experiments (
    experiment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    recommendation_id BIGINT NOT NULL
        REFERENCES rao.optimization_recommendations(recommendation_id)
        ON DELETE CASCADE,

    query_id BIGINT NOT NULL
        REFERENCES rao.queries(query_id)
        ON DELETE CASCADE,

    instance_id BIGINT
        REFERENCES rao.query_instances(instance_id)
        ON DELETE SET NULL,

    experiment_type VARCHAR(100) NOT NULL,

    execution_status VARCHAR(30) NOT NULL
        CHECK (
            execution_status IN (
                'eligible',
                'not_executable',
                'running',
                'completed',
                'failed',
                'rolled_back'
            )
        ),

    decision VARCHAR(30) NOT NULL DEFAULT 'inconclusive'
        CHECK (
            decision IN (
                'accepted',
                'rejected',
                'inconclusive',
                'not_applicable'
            )
        ),

    rollback_performed BOOLEAN,

    index_creation_time_ms DOUBLE PRECISION,

    baseline_summary JSONB,

    optimized_summary JSONB,

    validation_summary JSONB,

    error_message TEXT,

    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    completed_at TIMESTAMPTZ
);


-- =====================================================
-- LINK EXECUTION PLANS AND MEASUREMENTS TO EXPERIMENTS
-- Existing records receive NULL automatically.
-- =====================================================

ALTER TABLE rao.execution_plans
ADD COLUMN IF NOT EXISTS experiment_id BIGINT
    REFERENCES rao.optimization_experiments(experiment_id)
    ON DELETE SET NULL;

ALTER TABLE rao.execution_measurements
ADD COLUMN IF NOT EXISTS experiment_id BIGINT
    REFERENCES rao.optimization_experiments(experiment_id)
    ON DELETE SET NULL;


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

CREATE INDEX IF NOT EXISTS idx_rao_query_instances_template
    ON rao.query_instances(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_execution_plans_instance
    ON rao.execution_plans(instance_id);

CREATE INDEX IF NOT EXISTS idx_rao_measurements_instance
    ON rao.execution_measurements(instance_id);

CREATE INDEX IF NOT EXISTS idx_rao_experiments_recommendation
    ON rao.optimization_experiments(recommendation_id);

CREATE INDEX IF NOT EXISTS idx_rao_experiments_query
    ON rao.optimization_experiments(query_id);

CREATE INDEX IF NOT EXISTS idx_rao_experiments_instance
    ON rao.optimization_experiments(instance_id);

CREATE INDEX IF NOT EXISTS idx_rao_plans_experiment
    ON rao.execution_plans(experiment_id);

CREATE INDEX IF NOT EXISTS idx_rao_measurements_experiment
    ON rao.execution_measurements(experiment_id);


-- =====================================================
-- DATA LOADING AND EXPERIMENT IDEMPOTENCY
-- =====================================================

-- Baseline plans: one plan per instance and plan type.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_plans_instance_type
ON rao.execution_plans(instance_id, plan_type)
WHERE instance_id IS NOT NULL
  AND experiment_id IS NULL;

-- Experiment plans: one plan per experiment and plan type.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_plans_experiment_type
ON rao.execution_plans(experiment_id, plan_type)
WHERE experiment_id IS NOT NULL;

-- Baseline measurements: preserve original uniqueness.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_measurements_instance_run
ON rao.execution_measurements(
    instance_id,
    execution_mode,
    run_number
)
WHERE instance_id IS NOT NULL
  AND execution_mode IS NOT NULL
  AND run_number IS NOT NULL
  AND experiment_id IS NULL;

-- Experiment measurements: uniqueness within each experiment.
CREATE UNIQUE INDEX IF NOT EXISTS uq_rao_measurements_experiment_run
ON rao.execution_measurements(
    experiment_id,
    execution_mode,
    run_number
)
WHERE experiment_id IS NOT NULL
  AND execution_mode IS NOT NULL
  AND run_number IS NOT NULL;
