param(
    [Parameter(Mandatory = $true)]
    [string]$MappingJson
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $MappingJson)) {
    throw "MappingJson not found: $MappingJson"
}

$resolvedMapping = (Resolve-Path -LiteralPath $MappingJson).Path
$mapping = Get-Content -LiteralPath $resolvedMapping -Raw | ConvertFrom-Json
$openItems = @()

function Add-OpenIfNotManual {
    param(
        [string]$Label,
        [object]$Status,
        [object]$ReviewedBy
    )

    $statusText = if ($null -eq $Status) { "missing" } else { [string]$Status }
    if ($statusText -ne "manual") {
        $script:openItems += "${Label}: ${statusText}"
        return
    }
    if ([string]::IsNullOrWhiteSpace([string]$ReviewedBy)) {
        $script:openItems += "${Label}: reviewed_by missing"
    }
}

function Get-ArrayOrEmpty {
    param([object]$Value)

    if ($null -eq $Value) {
        return @()
    }
    return @($Value)
}

$networkBindings = Get-ArrayOrEmpty $mapping.network_bindings
for ($index = 0; $index -lt $networkBindings.Count; $index++) {
    $item = $networkBindings[$index]
    Add-OpenIfNotManual "network_bindings[$index] $($item.network)" $item.status $item.reviewed_by
}

if ($null -ne $mapping.tx_hth_policy) {
    Add-OpenIfNotManual "tx_hth_policy" $mapping.tx_hth_policy.status $mapping.tx_hth_policy.reviewed_by
    $rules = Get-ArrayOrEmpty $mapping.tx_hth_policy.rules
    for ($index = 0; $index -lt $rules.Count; $index++) {
        $rule = $rules[$index]
        Add-OpenIfNotManual "tx_hth_policy.rules[$index] $($rule.controller)" $rule.status $rule.reviewed_by
    }
}

$txBindings = Get-ArrayOrEmpty $mapping.tx_bindings
for ($index = 0; $index -lt $txBindings.Count; $index++) {
    $item = $txBindings[$index]
    Add-OpenIfNotManual "tx_bindings[$index] $($item.pdu_key.original_name)" $item.status $item.reviewed_by
}

$rxBindings = Get-ArrayOrEmpty $mapping.rx_bindings
for ($index = 0; $index -lt $rxBindings.Count; $index++) {
    $item = $rxBindings[$index]
    Add-OpenIfNotManual "rx_bindings[$index] $($item.pdu_key.original_name)" $item.status $item.reviewed_by
}

$excludedPdus = Get-ArrayOrEmpty $mapping.excluded_pdus
for ($index = 0; $index -lt $excludedPdus.Count; $index++) {
    $item = $excludedPdus[$index]
    Add-OpenIfNotManual "excluded_pdus[$index] $($item.original_name)" $item.status $item.reviewed_by
}

if ($openItems.Count -gt 0) {
    Write-Output ("Mapping confirmation gate failed. Open items: " + ($openItems -join "; "))
    exit 2
}

Write-Output "Mapping confirmation gate passed: $resolvedMapping"
