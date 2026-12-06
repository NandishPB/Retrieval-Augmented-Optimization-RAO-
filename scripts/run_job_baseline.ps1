
param(
    [string[]]$QueryIds = @("10a", "10b", "10c"),
    [switch]$AllQueries
)

$ErrorActionPreference = "Stop"

# --------------------------------------------------
# 1. Project paths
# --------------------------------------------------

$base = Split-Path -Parent $PSScriptRoot

$queryDir = Join-Path $base "datasets\job\queries\job"
$autoDir = Join-Path $base "results\baseline_automated"
$jsonDir = Join-Path $autoDir "json"
$logDir = Join-Path $autoDir "logs"

$pgBin = "C:\Program Files\PostgreSQL\18\bin"
$psqlPath = Join-Path $pgBin "psql.exe"

# --------------------------------------------------
# 2. Validate required paths
# --------------------------------------------------

if (-not (Test-Path $queryDir)) {
    throw "JOB query directory not found: $queryDir"
}

if (-not (Test-Path $psqlPath)) {
    throw "psql.exe not found: $psqlPath"
}

New-Item -ItemType Directory -Force -Path $jsonDir | Out-Null
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

# --------------------------------------------------
# 3. Select queries
# --------------------------------------------------

if ($AllQueries) {
    $queries = Get-ChildItem $queryDir -Filter "*.sql" -File |
        Sort-Object Name
}
else {
    $queries = foreach ($id in $QueryIds) {
        $file = Join-Path $queryDir "$id.sql"

        if (-not (Test-Path $file)) {
            throw "Query file not found: $file"
        }

        Get-Item $file
    }
}

if (-not $queries -or $queries.Count -eq 0) {
    throw "No SQL queries selected."
}

# --------------------------------------------------
# 4. Protect existing output files
# --------------------------------------------------

foreach ($queryFile in $queries) {
    $id = $queryFile.BaseName

    $expectedFiles = @(
        "job_${id}_warmup.json"
        "job_${id}_run_1.json"
        "job_${id}_run_2.json"
        "job_${id}_run_3.json"
        "job_${id}_run_4.json"
        "job_${id}_run_5.json"
    )

    foreach ($fileName in $expectedFiles) {
        $outputPath = Join-Path $jsonDir $fileName

        if (Test-Path $outputPath) {
            throw "Output already exists. Refusing to overwrite: $outputPath"
        }
    }
}

# --------------------------------------------------
# 5. Run selected queries
# --------------------------------------------------

foreach ($queryFile in $queries) {

    $id = $queryFile.BaseName

    Write-Host "`n===================================="
    Write-Host "Processing JOB query: $id"
    Write-Host "===================================="

    $query = (Get-Content $queryFile.FullName -Raw).Trim()

    # Remove the final semicolon before adding EXPLAIN.
    $query = $query -replace ';\s*$', ''

    # JOB benchmark queries should be SELECT statements.
    if ($query -notmatch '(?is)^\s*(SELECT|WITH)\b') {
        throw "Unexpected SQL statement in query $id. Expected SELECT or WITH."
    }

    $explainCommand = @"
SET statement_timeout = '180s';
EXPLAIN (ANALYZE, BUFFERS, SETTINGS, TIMING OFF, FORMAT JSON)
$query;
"@

    # One warm-up followed by five measured executions.
    $runs = @("warmup", "run_1", "run_2", "run_3", "run_4", "run_5")

    foreach ($runName in $runs) {

        $jsonFile = "job_${id}_${runName}.json"
        $jsonPath = Join-Path $jsonDir $jsonFile

        $logFile = "job_${id}_${runName}_stderr.txt"
        $stderrPath = Join-Path $logDir $logFile

        Write-Host "Running $id - $runName ..."

        & $psqlPath `
            -X `
            -q `
            -A `
            -t `
            -h localhost `
            -p 5432 `
            -U postgres `
            -d imdb `
            -v ON_ERROR_STOP=1 `
            -c $explainCommand `
            1> $jsonPath `
            2> $stderrPath

        $exitCode = $LASTEXITCODE

        if ($exitCode -ne 0) {
            throw "PostgreSQL execution failed for $id - $runName. Check: $stderrPath"
        }

        # Validate that PostgreSQL produced valid JSON.
        $rawJson = Get-Content $jsonPath -Raw

        try {
            $parsedJson = ConvertFrom-Json -InputObject $rawJson -ErrorAction Stop
        }
        catch {
            throw "Invalid JSON for $id - $runName. Inspect: $jsonPath"
        }

        $firstResult = @($parsedJson)[0]

        if ($null -eq $firstResult -or
            $null -eq $firstResult.Plan) {
            throw "EXPLAIN plan missing for $id - $runName."
        }

        Write-Host "Completed and JSON validated: $jsonFile"
    }

    Write-Host "Finished JOB query: $id"
}

Write-Host "`n===================================="
Write-Host "BENCHMARK EXECUTION COMPLETED"
Write-Host "Queries processed: $($queries.Count)"
Write-Host "Runs per query: 6 (1 warm-up + 5 measured)"
Write-Host "===================================="
