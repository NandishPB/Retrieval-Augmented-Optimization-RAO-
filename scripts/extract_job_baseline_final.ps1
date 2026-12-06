
param(
    [string]$JsonDirectory,
    [string]$OutputDirectory
)

$ErrorActionPreference = "Stop"

# --------------------------------------------------
# 1. Resolve project paths
# --------------------------------------------------

$base = Split-Path -Parent $PSScriptRoot

if (-not $JsonDirectory) {
    $JsonDirectory = Join-Path $base "results\baseline_automated\json"
}

if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $base "results\baseline_automated"
}

if (-not (Test-Path $JsonDirectory)) {
    throw "JSON directory not found: $JsonDirectory"
}

New-Item -ItemType Directory -Force -Path $OutputDirectory |
    Out-Null

# --------------------------------------------------
# 2. Helper: recursively build plan signature
# --------------------------------------------------

function Get-PlanSignature {
    param(
        $Node,
        [int]$Depth = 0
    )

    $line = "Depth=$Depth;Node=$($Node.'Node Type');Join=$($Node.'Join Type');Strategy=$($Node.Strategy);Relation=$($Node.'Relation Name');Index=$($Node.'Index Name');Alias=$($Node.Alias)"

    $signature = @($line)

    foreach ($child in $Node.Plans) {
        $signature += Get-PlanSignature -Node $child -Depth ($Depth + 1)
    }

    return ,$signature
}


# --------------------------------------------------
# 3. Read and validate measured JSON files
# --------------------------------------------------

$files = Get-ChildItem $JsonDirectory `
    -Filter "job_*_run_*.json" -File |
    Sort-Object Name

if ($files.Count -eq 0) {
    throw "No measured-run JSON files found."
}

$runRecords = @()

foreach ($file in $files) {

    if ($file.BaseName -notmatch '^job_(.+)_run_([1-5])$') {
        throw "Unexpected filename format: $($file.Name)"
    }

    $queryId = $Matches[1]
    $runNumber = [int]$Matches[2]

    # Exclude unreliable/incomplete measurements for query 17f.
    if ($queryId -eq "17f" -and $runNumber -in @(4, 5)) {
        Write-Host "Skipping $($file.Name) - excluded from final baseline."
        continue
    }

    $data = Get-Content $file.FullName -Raw |
        ConvertFrom-Json -ErrorAction Stop

    $result = @($data)[0]

    if ($null -eq $result -or $null -eq $result.Plan) {
        throw "Missing execution plan: $($file.Name)"
    }

    $plan = $result.Plan

    $signature = Get-PlanSignature -Node $plan

    $nodeCount = @($signature).Count

    $runRecords += [PSCustomObject]@{
        QueryID           = $queryId
        RunNumber         = $runNumber
        PlanningTimeMs    = [double]$result."Planning Time"
        ExecutionTimeMs   = [double]$result."Execution Time"
        TotalCost         = [double]$plan."Total Cost"
        PlanRows          = [double]$plan."Plan Rows"
        ActualRows        = [double]$plan."Actual Rows"
        SharedHitBlocks   = [long]$plan."Shared Hit Blocks"
        SharedReadBlocks  = [long]$plan."Shared Read Blocks"
        TempReadBlocks    = [long]$plan."Temp Read Blocks"
        TempWrittenBlocks = [long]$plan."Temp Written Blocks"
        PlanNodeCount     = $nodeCount
        PlanSignature     = ($signature -join " || ")
    }
}



# --------------------------------------------------
# 4. Check completeness: five runs normally, three for 17f
# --------------------------------------------------

$groups = @($runRecords | Group-Object QueryID)

foreach ($group in $groups) {

    if ($group.Name -eq "17f") {
        $expectedNumbers = @(1, 2, 3)
    }
    else {
        $expectedNumbers = @(1, 2, 3, 4, 5)
    }

    $numbers = @(
        $group.Group.RunNumber | Sort-Object -Unique
    )

    if ($group.Count -ne $expectedNumbers.Count -or
        ($numbers -join ",") -ne ($expectedNumbers -join ",")) {

        throw "Incomplete measured runs for query: $($group.Name). Expected runs: $($expectedNumbers -join ','); Found runs: $($numbers -join ',')"
    }
}

Write-Host "`nRun completeness validation passed."
Write-Host "Queries included: $($groups.Count)"
Write-Host "Measured runs included: $($runRecords.Count)"


# --------------------------------------------------
# 5. Export detailed run-level CSV
# --------------------------------------------------

$runCsv = Join-Path $OutputDirectory "baseline_runs.csv"

$runRecords |
    Sort-Object QueryID, RunNumber |
    Export-Csv -Path $runCsv -NoTypeInformation -Encoding UTF8

# --------------------------------------------------
# 6. Calculate per-query summary statistics
# --------------------------------------------------

$summaryRecords = foreach ($group in $groups) {

    $records = @($group.Group)

    $executionTimes = @(
        $records | ForEach-Object { $_.ExecutionTimeMs } |
            Sort-Object
    )

    $planningTimes = @(
        $records | ForEach-Object { $_.PlanningTimeMs }
    )

    $count = $executionTimes.Count

    $meanExecution = (
        ($executionTimes | Measure-Object -Average).Average
    )

    $medianExecution = if ($count % 2 -eq 1) {
        $executionTimes[[int][math]::Floor($count / 2)]
    }
    else {
        (
            $executionTimes[($count / 2) - 1] +
            $executionTimes[$count / 2]
        ) / 2
    }

    $variance = (
        ($executionTimes | ForEach-Object {
            [math]::Pow($_ - $meanExecution, 2)
        } | Measure-Object -Sum).Sum
    ) / ($count - 1)

    $standardDeviation = [math]::Sqrt($variance)

    $signatures = @(
        $records.PlanSignature | Select-Object -Unique
    )

    [PSCustomObject]@{
        QueryID                = $group.Name
        MeasuredRuns           = $count
        MeanExecutionTimeMs    = [math]::Round($meanExecution, 3)
        MedianExecutionTimeMs  = [math]::Round($medianExecution, 3)
        StdDevExecutionTimeMs  = [math]::Round($standardDeviation, 3)
        MinExecutionTimeMs     = [math]::Round(
            ($executionTimes | Measure-Object -Minimum).Minimum, 3
        )
        MaxExecutionTimeMs     = [math]::Round(
            ($executionTimes | Measure-Object -Maximum).Maximum, 3
        )
        MeanPlanningTimeMs     = [math]::Round(
            ($planningTimes | Measure-Object -Average).Average, 3
        )
        EstimatedTotalCost     = $records[0].TotalCost
        PlanNodeCount          = $records[0].PlanNodeCount
        DistinctPlanStructures = $signatures.Count
        PlanConsistent         = ($signatures.Count -eq 1)
    }
}

# --------------------------------------------------
# 7. Export summary CSV
# --------------------------------------------------

$summaryCsv = Join-Path $OutputDirectory "baseline_summary.csv"

$summaryRecords |
    Sort-Object QueryID |
    Export-Csv -Path $summaryCsv -NoTypeInformation -Encoding UTF8

# --------------------------------------------------
# 8. Report completion
# --------------------------------------------------

Write-Host "`n======================================"
Write-Host "BASELINE EXTRACTION COMPLETED"
Write-Host "======================================"

Write-Host "Queries processed: $($groups.Count)"
Write-Host "Measured executions: $($runRecords.Count)"

Write-Host "`nDetailed CSV:"
Write-Host $runCsv

Write-Host "`nSummary CSV:"
Write-Host $summaryCsv

Write-Host "`nPlan consistency:"
$summaryRecords |
    Select-Object QueryID, DistinctPlanStructures, PlanConsistent |
    Format-Table -AutoSize
