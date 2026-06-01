param(
    [Parameter(Mandatory = $true)]
    [string]$GeneratedDir,
    [string]$OutDir = "build\verify_nvm_smoke"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command gcc -ErrorAction SilentlyContinue)) {
    throw "gcc not found in PATH. Install or configure gcc before running this NvM smoke verifier."
}

$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$runtimeDir = Join-Path $PSScriptRoot "nvm_host_runtime"

function Resolve-RepositoryBuildOutDir([string]$PathValue) {
    if ([System.IO.Path]::IsPathRooted($PathValue)) {
        $fullPath = [System.IO.Path]::GetFullPath($PathValue)
    } else {
        $fullPath = [System.IO.Path]::GetFullPath((Join-Path $workspace $PathValue))
    }

    $buildRoot = [System.IO.Path]::GetFullPath((Join-Path $workspace "build")).TrimEnd("\")
    $buildPrefix = $buildRoot + "\"
    if (($fullPath -ne $buildRoot) -and (-not $fullPath.StartsWith($buildPrefix, [System.StringComparison]::OrdinalIgnoreCase))) {
        throw "OutDir must stay under the repository build directory: $fullPath"
    }
    return $fullPath
}

function ConvertTo-PsSingleQuotedString([string]$Value) {
    return "'" + $Value.Replace("'", "''") + "'"
}

$generatedInput = if ([System.IO.Path]::IsPathRooted($GeneratedDir)) { $GeneratedDir } else { Join-Path $workspace $GeneratedDir }
$resolvedGeneratedDir = (Resolve-Path -LiteralPath $generatedInput).Path
foreach ($required in @("MemIf_Types.h", "MemIf_Cfg.h", "Fee_Cfg.h", "Fee_Lcfg.h", "Fee_Lcfg.c", "NvM_Cfg.h", "NvM_Lcfg.h", "NvM_Lcfg.c")) {
    $path = Join-Path $resolvedGeneratedDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Generated NvM file not found: $required"
    }
}
foreach ($required in @("MemIf.h", "MemIf.c", "Fee.h", "Fee.c", "NvM.h", "NvM.c")) {
    $path = Join-Path $runtimeDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "NvM host runtime file not found: $required"
    }
}

$nvmCfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "NvM_Cfg.h") -Raw
foreach ($macro in @("NVM_BLOCK_VehicleConfig", "NVM_BLOCK_ReadOnlyCal", "NVM_BLOCK_LENGTH_VehicleConfig")) {
    if ($nvmCfgText -notmatch "#define\s+$macro\b") {
        throw "verify_nvm_smoke.ps1 requires generated NvM example contract macro: $macro"
    }
}
if ($nvmCfgText -match "#define\s+NVM_BLOCK_LENGTH_VehicleConfig\s+([0-9]+)u") {
    if ([int]$Matches[1] -gt 8) {
        throw "verify_nvm_smoke.ps1 requires NVM_BLOCK_LENGTH_VehicleConfig -gt 8 to be false; fixed host vectors support <= 8 bytes."
    }
}

$resolvedOut = Resolve-RepositoryBuildOutDir $OutDir
$resolvedOutParent = Split-Path -Parent $resolvedOut
if (-not (Test-Path -LiteralPath $resolvedOutParent)) {
    New-Item -ItemType Directory -Force -Path $resolvedOutParent | Out-Null
}
if (Test-Path -LiteralPath $resolvedOut) {
    Remove-Item -LiteralPath $resolvedOut -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $resolvedOut | Out-Null

$stubDir = Join-Path $resolvedOut "verify_stubs"
New-Item -ItemType Directory -Force -Path $stubDir | Out-Null

Set-Content -LiteralPath (Join-Path $stubDir "Std_Types.h") -Encoding UTF8 -Value @'
#ifndef STD_TYPES_H_
#define STD_TYPES_H_

#include <stdint.h>

typedef uint8_t uint8;
typedef uint16_t uint16;
typedef uint32_t uint32;
typedef uint8_t boolean;
typedef uint8_t Std_ReturnType;

#ifndef TRUE
#define TRUE 1u
#endif
#ifndef FALSE
#define FALSE 0u
#endif
#ifndef STD_ON
#define STD_ON 1u
#endif
#ifndef STD_OFF
#define STD_OFF 0u
#endif
#ifndef E_OK
#define E_OK 0u
#endif
#ifndef E_NOT_OK
#define E_NOT_OK 1u
#endif
#ifndef NULL_PTR
#define NULL_PTR ((void*)0)
#endif

#endif /* STD_TYPES_H_ */
'@

$smokeSource = Join-Path $resolvedOut "nvm_host_smoke.c"
Set-Content -LiteralPath $smokeSource -Encoding UTF8 -Value @'
/**
 * @file nvm_host_smoke.c
 * @brief NvM MVP host smoke，验证默认值、异步读写、重启恢复、CRC 和错误路径。
 * @version 0.1.0
 */

#include "NvM.h"
#include "MemIf.h"
#include <stdio.h>
#include <string.h>

typedef struct
{
    const char* Id;
    int Passed;
} SmokeCriterion;

static SmokeCriterion g_criteria[] =
{
    {"uninitialized", 0},
    {"init_status", 0},
    {"default_restore", 0},
    {"write_block", 0},
    {"mainfunction_async", 0},
    {"busy", 0},
    {"read_block", 0},
    {"reboot_recovery", 0},
    {"length_guard", 0},
    {"restore_defaults", 0},
    {"illegal_block", 0},
    {"null_ptr", 0},
    {"write_protected", 0},
    {"crc_corruption", 0},
    {"host_compile", 0},
    {"nvm_init_default_restore", 0},
    {"nvm_read_block", 0},
    {"nvm_write_block", 0},
    {"nvm_write_reboot_readback", 0},
    {"nvm_crc_integrity_failed", 0},
    {"nvm_readall", 0},
    {"nvm_writeall", 0},
    {"nvm_write_protected", 0},
    {"nvm_set_ram_block_status", 0},
    {"nvm_failed_request_status", 0},
    {"ram_or_file_mock_storage", 0},
    {"memif_write_job_ok", 0},
    {"memif_read_job_ok", 0},
    {"nvm_uses_memif_backend", 0}
};

static int SmokeRequire(int condition, const char* label)
{
    unsigned int index;

    if (!condition) {
        printf("FAIL: %s\n", label);
        return 1;
    }
    for (index = 0u; index < (sizeof(g_criteria) / sizeof(g_criteria[0])); index++) {
        if (strcmp(g_criteria[index].Id, label) == 0) {
            g_criteria[index].Passed = 1;
        }
    }
    printf("%s: pass\n", label);
    return 0;
}

static int SmokeRequireReturn(Std_ReturnType value, Std_ReturnType expected, const char* label)
{
    return SmokeRequire(value == expected, label);
}

int main(void)
{
    const uint8 expectedDefault[8u] = {1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u};
    const uint8 expectedPram[8u] = {0x21u, 0x22u, 0x23u, 0x24u, 0x25u, 0x26u, 0x27u, 0x28u};
    const uint8 expectedWriteAll[8u] = {0x31u, 0x32u, 0x33u, 0x34u, 0x35u, 0x36u, 0x37u, 0x38u};
    uint8 writeBuffer[8u] = {9u, 8u, 7u, 6u, 5u, 4u, 3u, 2u};
    uint8 readBuffer[10u] = {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0xA5u, 0x5Au};
    uint8 defaultBuffer[8u] = {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u};
    NvM_RequestResultType status = NVM_REQ_NOT_OK;
    int failures = 0;

    readBuffer[NVM_BLOCK_LENGTH_VehicleConfig] = 0xA5u;
    readBuffer[NVM_BLOCK_LENGTH_VehicleConfig + 1u] = 0x5Au;

    failures += SmokeRequire(1, "host_compile");
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, readBuffer), E_NOT_OK, "uninitialized");
    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_VehicleConfig, writeBuffer), E_NOT_OK, "uninitialized_write");
    failures += SmokeRequireReturn(NvM_RestoreBlockDefaults(NVM_BLOCK_VehicleConfig, defaultBuffer), E_NOT_OK, "uninitialized_restore");
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, &status), E_NOT_OK, "uninitialized_status");
    NvM_MainFunction();

    NvM_Init(&NvM_Config);
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, &status), E_OK, "init_status_query");
    failures += SmokeRequire(status == NVM_REQ_RESTORED_FROM_ROM, "init_status");
    failures += SmokeRequire(memcmp(NvM_RamBlock_VehicleConfig, expectedDefault, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "default_restore");
    failures += SmokeRequire(memcmp(NvM_RamBlock_VehicleConfig, expectedDefault, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "nvm_init_default_restore");

    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_VehicleConfig, writeBuffer), E_OK, "write_accept");
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, &status), E_OK, "pending_status_query");
    failures += SmokeRequire(status == NVM_REQ_PENDING, "mainfunction_async");
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, readBuffer), E_NOT_OK, "busy");
    NvM_MainFunction();
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, &status), E_OK, "write_status_query");
    failures += SmokeRequire(status == NVM_REQ_OK, "write_block");
    failures += SmokeRequire(status == NVM_REQ_OK, "nvm_write_block");
    failures += SmokeRequire(MemIf_GetJobResult(MEMIF_DEVICE_INDEX_FEE) == MEMIF_JOB_OK, "memif_write_job_ok");

    NvM_HostResetRuntime();
    NvM_Init(&NvM_Config);
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, readBuffer), E_OK, "read_accept_after_reboot");
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(readBuffer, writeBuffer, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "read_block");
    failures += SmokeRequire(memcmp(readBuffer, writeBuffer, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "reboot_recovery");
    failures += SmokeRequire(memcmp(readBuffer, writeBuffer, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "nvm_read_block");
    failures += SmokeRequire(memcmp(readBuffer, writeBuffer, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "nvm_write_reboot_readback");
    failures += SmokeRequire(MemIf_GetJobResult(MEMIF_DEVICE_INDEX_FEE) == MEMIF_JOB_OK, "memif_read_job_ok");
    failures += SmokeRequire((readBuffer[NVM_BLOCK_LENGTH_VehicleConfig] == 0xA5u) && (readBuffer[NVM_BLOCK_LENGTH_VehicleConfig + 1u] == 0x5Au), "length_guard");

    failures += SmokeRequireReturn(NvM_RestoreBlockDefaults(NVM_BLOCK_VehicleConfig, defaultBuffer), E_OK, "restore_accept");
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(defaultBuffer, expectedDefault, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "restore_defaults");

    failures += SmokeRequireReturn(NvM_WriteBlock(99u, writeBuffer), E_NOT_OK, "illegal_block");
    failures += SmokeRequireReturn(NvM_ReadBlock(99u, readBuffer), E_NOT_OK, "illegal_block_read");
    failures += SmokeRequireReturn(NvM_RestoreBlockDefaults(99u, defaultBuffer), E_NOT_OK, "illegal_block_restore");
    failures += SmokeRequireReturn(NvM_GetErrorStatus(99u, &status), E_NOT_OK, "illegal_block_status");
    memcpy(NvM_RamBlock_VehicleConfig, expectedPram, NVM_BLOCK_LENGTH_VehicleConfig);
    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_VehicleConfig, NULL_PTR), E_OK, "null_ptr_write_pram_accept");
    NvM_MainFunction();
    memset(NvM_RamBlock_VehicleConfig, 0, NVM_BLOCK_LENGTH_VehicleConfig);
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, NULL_PTR), E_OK, "null_ptr_read_pram_accept");
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(NvM_RamBlock_VehicleConfig, expectedPram, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "null_ptr");
    failures += SmokeRequireReturn(NvM_RestoreBlockDefaults(NVM_BLOCK_VehicleConfig, NULL_PTR), E_OK, "null_ptr_restore_pram_accept");
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(NvM_RamBlock_VehicleConfig, expectedDefault, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "null_ptr_restore_defaults");
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, NULL_PTR), E_NOT_OK, "null_ptr_status");
    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_ReadOnlyCal, writeBuffer), E_NOT_OK, "write_protected");
    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_ReadOnlyCal, writeBuffer), E_NOT_OK, "nvm_write_protected");
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_ReadOnlyCal, &status), E_OK, "failed_status_query");
    failures += SmokeRequire(status == NVM_REQ_NOT_OK, "nvm_failed_request_status");

    memcpy(NvM_RamBlock_VehicleConfig, expectedWriteAll, NVM_BLOCK_LENGTH_VehicleConfig);
    failures += SmokeRequireReturn(NvM_SetRamBlockStatus(NVM_BLOCK_VehicleConfig, TRUE), E_OK, "nvm_set_ram_block_status");
    NvM_WriteAll();
    NvM_MainFunction();
    NvM_MainFunction();
    NvM_MainFunction();
    NvM_HostResetRuntime();
    NvM_Init(&NvM_Config);
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, readBuffer), E_OK, "writeall_read_accept");
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(readBuffer, expectedWriteAll, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "nvm_writeall");
    (void)memset(NvM_RamBlock_VehicleConfig, 0, NVM_BLOCK_LENGTH_VehicleConfig);
    NvM_ReadAll();
    NvM_MainFunction();
    NvM_MainFunction();
    NvM_MainFunction();
    failures += SmokeRequire(memcmp(NvM_RamBlock_VehicleConfig, expectedWriteAll, NVM_BLOCK_LENGTH_VehicleConfig) == 0, "nvm_readall");

    failures += SmokeRequireReturn(NvM_WriteBlock(NVM_BLOCK_VehicleConfig, writeBuffer), E_OK, "crc_write_accept");
    NvM_MainFunction();
    NvM_HostCorruptBlock(NVM_BLOCK_VehicleConfig);
    failures += SmokeRequireReturn(NvM_ReadBlock(NVM_BLOCK_VehicleConfig, readBuffer), E_OK, "crc_read_accept");
    NvM_MainFunction();
    failures += SmokeRequireReturn(NvM_GetErrorStatus(NVM_BLOCK_VehicleConfig, &status), E_OK, "crc_status_query");
    failures += SmokeRequire(status == NVM_REQ_INTEGRITY_FAILED, "crc_corruption");
    failures += SmokeRequire(status == NVM_REQ_INTEGRITY_FAILED, "nvm_crc_integrity_failed");
    failures += SmokeRequire((MemIf_HostReadCount() > 0u) && (MemIf_HostWriteCount() > 0u), "ram_or_file_mock_storage");
    failures += SmokeRequire((MemIf_HostReadCount() > 0u) && (MemIf_HostWriteCount() > 0u), "nvm_uses_memif_backend");

    if (failures == 0) {
        printf("NvM host smoke passed\n");
        return 0;
    }
    return 1;
}
'@

$buildScript = Join-Path $resolvedOut "build.ps1"
$gccArgs = @(
    "-std=c99",
    "-Wall",
    "-Wextra",
    "-I",
    $stubDir,
    "-I",
    $resolvedGeneratedDir,
    "-I",
    $runtimeDir,
    (Join-Path $resolvedGeneratedDir "NvM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Fee_Lcfg.c"),
    (Join-Path $runtimeDir "Fee.c"),
    (Join-Path $runtimeDir "MemIf.c"),
    (Join-Path $runtimeDir "NvM.c"),
    $smokeSource,
    "-o",
    (Join-Path $resolvedOut "nvm_host_smoke.exe")
)
$gccArgLiteral = ($gccArgs | ForEach-Object { ConvertTo-PsSingleQuotedString $_ }) -join ",`n    "
Set-Content -LiteralPath $buildScript -Encoding UTF8 -Value @"
`$ErrorActionPreference = "Stop"
`$gccArgs = @(
    $gccArgLiteral
)
& gcc @gccArgs
if (`$LASTEXITCODE -ne 0) { exit `$LASTEXITCODE }
& '$(Join-Path $resolvedOut "nvm_host_smoke.exe")'
exit `$LASTEXITCODE
"@

$buildResult = & pwsh -NoLogo -NoProfile -File $buildScript 2>&1
$buildExit = $LASTEXITCODE
$buildOutput = ($buildResult | Out-String).Trim()
if ($buildOutput) {
    Write-Output $buildOutput
}

$criterionIds = @(
    "config_generation_host_compile",
    "host_compile",
    "nvm_init_default_restore",
    "nvm_read_block",
    "nvm_write_block",
    "nvm_write_reboot_readback",
    "nvm_crc_integrity_failed",
    "nvm_readall",
    "nvm_writeall",
    "nvm_write_protected",
    "nvm_set_ram_block_status",
    "nvm_failed_request_status",
    "memif_write_job_ok",
    "memif_read_job_ok",
    "nvm_uses_memif_backend",
    "init_status",
    "default_restore",
    "write_block",
    "read_block",
    "restore_defaults",
    "mainfunction_async",
    "reboot_recovery",
    "crc_corruption",
    "illegal_block",
    "null_ptr",
    "length_guard",
    "uninitialized",
    "busy",
    "write_protected",
    "ram_or_file_mock_storage"
)
$criteria = foreach ($id in $criterionIds) {
    $marker = "$id`: pass"
    $passed = ($buildExit -eq 0) -and (($id -eq "config_generation_host_compile") -or ($buildOutput -like "*$marker*"))
    @{ id = $id; status = if ($passed) { "pass" } else { "fail" } }
}

$status = if (($buildExit -eq 0) -and (($criteria | Where-Object { $_.status -ne "pass" }).Count -eq 0)) {
    "host_smoke_passed"
} else {
    "host_smoke_failed"
}

$report = @(
    "# NvM host smoke 报告",
    "",
    "状态：$status",
    "",
    "## 输入",
    "",
    "GeneratedDir：``$resolvedGeneratedDir``",
    "RuntimeDir：``$runtimeDir``",
    "OutDir：``$resolvedOut``",
    "",
    "## 覆盖项",
    ""
)
foreach ($criterion in $criteria) {
    $report += "$($criterion.id): $($criterion.status)"
}
$report += ""
$report += "CRC 损坏路径期望状态：NVM_REQ_INTEGRITY_FAILED"
Set-Content -LiteralPath (Join-Path $resolvedOut "nvm_host_smoke_report.md") -Encoding UTF8 -Value $report

@{
    status = $status
    generated_dir = $resolvedGeneratedDir
    runtime_dir = $runtimeDir
    out_dir = $resolvedOut
    success_criteria = $criteria
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $resolvedOut "nvm_completion_audit.json") -Encoding UTF8

if ($status -ne "host_smoke_passed") {
    exit 1
}
Write-Output "NvM host smoke passed"
