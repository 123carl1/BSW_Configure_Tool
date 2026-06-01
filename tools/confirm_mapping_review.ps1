param(
    [Parameter(Mandatory = $true)]
    [string]$InputJson,
    [Parameter(Mandatory = $true)]
    [string]$OutJson,
    [Parameter(Mandatory = $true)]
    [string]$ReviewedBy
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $InputJson)) {
    throw "InputJson not found: $InputJson"
}
if ([string]::IsNullOrWhiteSpace($ReviewedBy)) {
    throw "ReviewedBy must not be empty"
}

$resolvedInput = (Resolve-Path -LiteralPath $InputJson).Path
$resolvedOut = [System.IO.Path]::GetFullPath($OutJson)
$mapping = Get-Content -LiteralPath $resolvedInput -Raw | ConvertFrom-Json
$errors = @()

function Get-ArrayOrEmpty {
    param([object]$Value)

    if ($null -eq $Value) {
        return @()
    }
    return @($Value)
}

function Test-Blank {
    param([object]$Value)

    return ($null -eq $Value) -or [string]::IsNullOrWhiteSpace([string]$Value)
}

function Set-JsonProperty {
    param(
        [Parameter(Mandatory = $true)]
        [object]$Object,
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [object]$Value
    )

    if ($null -eq $Object.PSObject.Properties[$Name]) {
        Add-Member -InputObject $Object -NotePropertyName $Name -NotePropertyValue $Value
        return
    }
    $Object.$Name = $Value
}

function Add-MissingIfBlank {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Label,
        [Parameter(Mandatory = $true)]
        [object]$Item,
        [Parameter(Mandatory = $true)]
        [string]$Property
    )

    if (Test-Blank $Item.$Property) {
        $script:errors += "${Label}: ${Property} missing"
    }
}

function Pdu-LabelName {
    param([object]$Item)

    if (($null -ne $Item.pdu_key) -and (-not (Test-Blank $Item.pdu_key.original_name))) {
        return [string]$Item.pdu_key.original_name
    }
    if (-not (Test-Blank $Item.original_name)) {
        return [string]$Item.original_name
    }
    return "<unknown>"
}

function Confirm-Decision {
    param([object]$Item)

    Set-JsonProperty $Item "status" "manual"
    Set-JsonProperty $Item "reviewed_by" $ReviewedBy
}

$networkBindings = Get-ArrayOrEmpty $mapping.network_bindings
for ($index = 0; $index -lt $networkBindings.Count; $index++) {
    $item = $networkBindings[$index]
    Add-MissingIfBlank "network_bindings[$index] $($item.network)" $item "network"
    Add-MissingIfBlank "network_bindings[$index] $($item.network)" $item "controller"
}

if ($null -ne $mapping.tx_hth_policy) {
    $rules = Get-ArrayOrEmpty $mapping.tx_hth_policy.rules
    for ($index = 0; $index -lt $rules.Count; $index++) {
        $rule = $rules[$index]
        Add-MissingIfBlank "tx_hth_policy.rules[$index] $($rule.controller)" $rule "controller"
        Add-MissingIfBlank "tx_hth_policy.rules[$index] $($rule.controller)" $rule "hth"
    }
}

$txBindings = Get-ArrayOrEmpty $mapping.tx_bindings
for ($index = 0; $index -lt $txBindings.Count; $index++) {
    $item = $txBindings[$index]
    Add-MissingIfBlank "tx_bindings[$index] $(Pdu-LabelName $item)" $item "hth"
}

$rxBindings = Get-ArrayOrEmpty $mapping.rx_bindings
for ($index = 0; $index -lt $rxBindings.Count; $index++) {
    $item = $rxBindings[$index]
    Add-MissingIfBlank "rx_bindings[$index] $(Pdu-LabelName $item)" $item "hrh"
}

$excludedPdus = Get-ArrayOrEmpty $mapping.excluded_pdus
for ($index = 0; $index -lt $excludedPdus.Count; $index++) {
    $item = $excludedPdus[$index]
    Add-MissingIfBlank "excluded_pdus[$index] $(Pdu-LabelName $item)" $item "network"
    Add-MissingIfBlank "excluded_pdus[$index] $(Pdu-LabelName $item)" $item "original_name"
    Add-MissingIfBlank "excluded_pdus[$index] $(Pdu-LabelName $item)" $item "can_id"
}

if ($errors.Count -gt 0) {
    Write-Output ("Mapping review confirmation failed. Missing required values: " + ($errors -join "; "))
    exit 2
}

foreach ($item in $networkBindings) {
    Confirm-Decision $item
}

if ($null -ne $mapping.tx_hth_policy) {
    Confirm-Decision $mapping.tx_hth_policy
    foreach ($rule in (Get-ArrayOrEmpty $mapping.tx_hth_policy.rules)) {
        Confirm-Decision $rule
    }
}

foreach ($item in $txBindings) {
    Confirm-Decision $item
}
foreach ($item in $rxBindings) {
    Confirm-Decision $item
}
foreach ($item in $excludedPdus) {
    Confirm-Decision $item
}

$outParent = Split-Path -Parent $resolvedOut
if ($outParent -and (-not (Test-Path -LiteralPath $outParent))) {
    New-Item -ItemType Directory -Force -Path $outParent | Out-Null
}

$mapping | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $resolvedOut -Encoding UTF8
Write-Output "Mapping review confirmed"
Write-Output "input: $resolvedInput"
Write-Output "output: $resolvedOut"
Write-Output "reviewed_by: $ReviewedBy"
