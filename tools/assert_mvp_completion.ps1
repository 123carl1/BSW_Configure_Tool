param(
    [Parameter(Mandatory = $true)]
    [string]$AuditJson
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $AuditJson)) {
    throw "AuditJson not found: $AuditJson"
}

$resolvedAudit = (Resolve-Path -LiteralPath $AuditJson).Path
$audit = Get-Content -LiteralPath $resolvedAudit -Raw | ConvertFrom-Json
$criteria = @($audit.success_criteria)
if ($criteria.Count -eq 0) {
    throw "AuditJson does not contain success_criteria: $resolvedAudit"
}

$acceptedStatuses = @("pass", "pass_with_tests")
$requiredCriteria = @(
    "dbc_epc_mapping_generates_code",
    "xmen_full_project_build",
    "tx_link",
    "rx_link",
    "clear_errors"
)
$softCriteria = @(
    "xmen_full_project_build"
)
$openCriteria = @()
$softOpenCriteria = @()
$seenCriteria = @{}
foreach ($criterion in $criteria) {
    if ([string]::IsNullOrWhiteSpace($criterion.id)) {
        $openCriteria += "<missing_id>: $($criterion.status)"
        continue
    }
    $seenCriteria[$criterion.id] = $true
    if ($acceptedStatuses -notcontains $criterion.status) {
        if ($softCriteria -contains $criterion.id) {
            $softOpenCriteria += "$($criterion.id): $($criterion.status)"
        }
        else {
            $openCriteria += "$($criterion.id): $($criterion.status)"
        }
    }
}
foreach ($requiredCriterion in $requiredCriteria) {
    if (-not $seenCriteria.ContainsKey($requiredCriterion)) {
        $openCriteria += "${requiredCriterion}: missing"
    }
}

if ($softOpenCriteria.Count -gt 0) {
    Write-Output ("Out-of-MVP scope criteria still open (not gating): " + ($softOpenCriteria -join "; "))
}

if ($openCriteria.Count -gt 0) {
    Write-Output ("MVP completion gate failed. Open criteria: " + ($openCriteria -join "; "))
    exit 2
}

Write-Output "MVP completion gate passed: $resolvedAudit"
