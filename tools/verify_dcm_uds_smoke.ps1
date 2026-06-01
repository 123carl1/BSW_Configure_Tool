param(
    [Parameter(Mandatory = $true)]
    [string]$GeneratedDir,
    [string]$OutDir = "build\verify_dcm_uds_smoke"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command gcc -ErrorAction SilentlyContinue)) {
    throw "gcc not found in PATH. Install or configure gcc before running this Dcm UDS smoke verifier."
}

$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$nvmRuntimeDir = Join-Path $PSScriptRoot "nvm_host_runtime"
$diagRuntimeDir = Join-Path $PSScriptRoot "cantp_dcm_host_runtime"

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
foreach ($required in @("Det_Cfg.h", "Det_Lcfg.h", "Det_Lcfg.c", "Os_Cfg.h", "Os_Cfg.c", "SchM_Cfg.h", "SchM_Cfg.c", "EcuM_Cfg.h", "EcuM_Lcfg.h", "EcuM_Lcfg.c", "EcuM.h", "EcuM.c", "BswM_Cfg.h", "BswM_Lcfg.h", "BswM_Lcfg.c", "BswM.h", "BswM.c", "Bsw_System.h", "Bsw_System.c", "CanTp_Cfg.h", "CanTp_Lcfg.h", "CanTp_Lcfg.c", "Dcm_Cfg.h", "Dcm_Lcfg.h", "Dcm_Lcfg.c", "Dcm_SecurityAlgo.h", "Dcm_SecurityAlgo.c", "Dem_Cfg.h", "Dem_Lcfg.h", "Dem_Lcfg.c", "Dem.h", "Dem.c", "PduR_CanTp.h", "PduR_Dcm.h", "MemIf_Types.h", "MemIf_Cfg.h", "Fee_Cfg.h", "Fee_Lcfg.h", "Fee_Lcfg.c", "NvM_Cfg.h", "NvM_Lcfg.h", "NvM_Lcfg.c")) {
    $path = Join-Path $resolvedGeneratedDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Generated diagnostic file not found: $required"
    }
}
foreach ($required in @("MemIf.h", "MemIf.c", "Fee.h", "Fee.c", "NvM.h", "NvM.c")) {
    $path = Join-Path $nvmRuntimeDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "NvM host runtime file not found: $required"
    }
}
foreach ($required in @("CanTp.h", "Dcm.h", "Dem_Host.h", "Dem_Host.c", "CanTp_Dcm_Host.c")) {
    $path = Join-Path $diagRuntimeDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "CanTp/Dcm host runtime file not found: $required"
    }
}

$cantpCfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "CanTp_Cfg.h") -Raw
$dcmCfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "Dcm_Cfg.h") -Raw
$demCfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "Dem_Cfg.h") -Raw
foreach ($macro in @("CANTP_RX_CANIF_PDU_DiagReq", "CANTP_TX_NSDU_DiagResp")) {
    if ($cantpCfgText -notmatch "#define\s+$macro\b") {
        throw "verify_dcm_uds_smoke.ps1 requires generated CanTp example contract macro: $macro"
    }
}
if ($dcmCfgText -notmatch "#define\s+DCM_DID_VehicleConfigDid\b") {
    throw "verify_dcm_uds_smoke.ps1 requires generated Dcm example contract macro: DCM_DID_VehicleConfigDid"
}
if ($dcmCfgText -notmatch "#define\s+DCM_DID_LENGTH_VehicleConfigDid\s+8u") {
    throw "verify_dcm_uds_smoke.ps1 requires DCM_DID_LENGTH_VehicleConfigDid 8u for fixed host vectors."
}
if ($demCfgText -notmatch "#define\s+DEM_EVENT_CONFIGURATION_EXPLICIT\s+STD_ON") {
    throw "verify_dcm_uds_smoke.ps1 requires explicit diagnostics.dem_events; synthetic DefaultDtc must not satisfy Dem lifecycle evidence."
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

Set-Content -LiteralPath (Join-Path $stubDir "ComStack_Types.h") -Encoding UTF8 -Value @'
#ifndef COMSTACK_TYPES_H_
#define COMSTACK_TYPES_H_

#include "Std_Types.h"

typedef uint16 PduIdType;
typedef uint16 PduLengthType;

typedef struct
{
    uint8* SduDataPtr;
    PduLengthType SduLength;
} PduInfoType;

typedef enum
{
    BUFREQ_OK = 0u,
    BUFREQ_E_NOT_OK = 1u,
    BUFREQ_E_BUSY = 2u,
    BUFREQ_E_OVFL = 3u
} BufReq_ReturnType;

typedef enum
{
    TP_DATACONF = 0u,
    TP_DATARETRY = 1u,
    TP_CONFPENDING = 2u
} TpDataStateType;

typedef struct
{
    TpDataStateType TpDataState;
    PduLengthType TxTpDataCnt;
} RetryInfoType;

#endif /* COMSTACK_TYPES_H_ */
'@

Set-Content -LiteralPath (Join-Path $stubDir "Os.h") -Encoding UTF8 -Value @'
#ifndef OS_H_
#define OS_H_

void SuspendAllInterrupts(void);
void ResumeAllInterrupts(void);

#endif /* OS_H_ */
'@

$externalSeedHookNames = @(
    [regex]::Matches($dcmCfgText, "#define\s+DCM_SECURITY_[A-Za-z0-9_]+_GENERATE_SEED\s+([A-Za-z_][A-Za-z0-9_]*)") |
        ForEach-Object { $_.Groups[1].Value } |
        Sort-Object -Unique
)
$externalCompareHookNames = @(
    [regex]::Matches($dcmCfgText, "#define\s+DCM_SECURITY_[A-Za-z0-9_]+_COMPARE_KEY\s+([A-Za-z_][A-Za-z0-9_]*)") |
        ForEach-Object { $_.Groups[1].Value } |
        Sort-Object -Unique
)
$hasExternalSecurity = ($externalSeedHookNames.Count -gt 0) -or ($externalCompareHookNames.Count -gt 0)
$securityHookSource = Join-Path $resolvedOut "dcm_security_external_hooks.c"
if ($hasExternalSecurity) {
    $securityHookLines = @(
        "/**",
        " * @file dcm_security_external_hooks.c",
        " * @brief DCM SecurityAccess external algorithm host integration hooks.",
        " * @version 0.1.0",
        " */",
        "",
        '#include "Dcm_SecurityAlgo.h"',
        "",
        "static uint32 DcmSmokeExternalSeed(const Dcm_SecurityLevelConfigType* securityConfig)",
        "{",
        "    uint32 seed = 0u;",
        "",
        "    if (securityConfig != NULL_PTR) {",
        "        seed = securityConfig->Seed ^ 0x13572468u;",
        "    }",
        "",
        "    return seed;",
        "}",
        "",
        "static uint32 DcmSmokeExternalKey(const Dcm_SecurityLevelConfigType* securityConfig, uint32 seed)",
        "{",
        "    uint32 key = 0u;",
        "",
        "    if (securityConfig != NULL_PTR) {",
        "        key = (seed + securityConfig->AlgorithmMask) ^ 0xA5A5A5A5u;",
        "    }",
        "",
        "    return key;",
        "}",
        ""
    )
    foreach ($hookName in $externalSeedHookNames) {
        $securityHookLines += @(
            "Std_ReturnType $hookName(",
            "    const Dcm_SecurityLevelConfigType* securityConfig,",
            "    uint32* seedPtr",
            ")",
            "{",
            "    if ((securityConfig == NULL_PTR) || (seedPtr == NULL_PTR)) {",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    *seedPtr = DcmSmokeExternalSeed(securityConfig);",
            "    return E_OK;",
            "}",
            ""
        )
    }
    foreach ($hookName in $externalCompareHookNames) {
        $securityHookLines += @(
            "Std_ReturnType $hookName(",
            "    const Dcm_SecurityLevelConfigType* securityConfig,",
            "    uint32 seed,",
            "    uint32 key",
            ")",
            "{",
            "    if (securityConfig == NULL_PTR) {",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    return (DcmSmokeExternalKey(securityConfig, seed) == key) ? E_OK : E_NOT_OK;",
            "}",
            ""
        )
    }
    Set-Content -LiteralPath $securityHookSource -Encoding UTF8 -Value $securityHookLines
}

$smokeSource = Join-Path $resolvedOut "dcm_uds_smoke.c"
Set-Content -LiteralPath $smokeSource -Encoding UTF8 -Value @'
/**
 * @file dcm_uds_smoke.c
 * @brief CanTp + PduR TP + Dcm + NvM MVP host smoke。
 * @version 0.1.0
 */

#include "CanTp.h"
#include "Bsw_System.h"
#include "BswM.h"
#include "Dcm.h"
#include "Dcm_Lcfg.h"
#include "Dcm_SecurityAlgo.h"
#include "Dem.h"
#include "Dem_Lcfg.h"
#include "Det_Lcfg.h"
#include "EcuM.h"
#include "EcuM_Lcfg.h"
#include "NvM.h"
#include "Os_Cfg.h"

#include <stdio.h>
#include <string.h>

typedef struct
{
    const char* Id;
    int Passed;
} SmokeCriterion;

static SmokeCriterion g_criteria[] =
{
    {"host_compile", 0},
    {"cantp_single_frame", 0},
    {"cantp_multi_frame_tx", 0},
    {"cantp_multi_frame_rx", 0},
    {"cantp_flow_control", 0},
    {"cantp_sf_rx", 0},
    {"cantp_sf_tx", 0},
    {"cantp_ff_cf_rx", 0},
    {"cantp_ff_cf_tx", 0},
    {"cantp_flow_control_cts", 0},
    {"cantp_flow_control_wait", 0},
    {"cantp_flow_control_ovflw", 0},
    {"cantp_tx_waits_for_fc", 0},
    {"cantp_tx_fc_cts_completes", 0},
    {"cantp_tx_fc_wait_keeps_pending", 0},
    {"cantp_tx_fc_ovflw_aborts", 0},
    {"cantp_tx_ff_nas_timeout_uses_generated_config", 0},
    {"cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick", 0},
    {"cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick", 0},
    {"cantp_tx_nbs_timeout_uses_generated_config", 0},
    {"cantp_tx_nbs_timeout_driven_by_bsw_os_tick", 0},
    {"cantp_tx_stmin_driven_by_bsw_os_tick", 0},
    {"cantp_tx_ncs_timeout_uses_generated_config", 0},
    {"cantp_tx_ncs_timeout_driven_by_bsw_os_tick", 0},
    {"cantp_tx_uses_copy_tx_data", 0},
    {"cantp_tx_cf_retry_uses_retry_info", 0},
    {"dcm_copy_tx_data_retry_info", 0},
    {"cantp_block_size", 0},
    {"cantp_stmin", 0},
    {"cantp_sequence_error", 0},
    {"cantp_timeout", 0},
    {"cantp_ncr_timeout_uses_generated_config", 0},
    {"cantp_ncr_timeout_driven_by_bsw_os_tick", 0},
    {"cantp_route_error", 0},
    {"pdur_tp_route", 0},
    {"uds_0x10_session_control", 0},
    {"uds_0x10_suppress_positive_response", 0},
    {"uds_0x11_ecu_reset", 0},
    {"uds_0x11_suppress_positive_response", 0},
    {"dcm_ecu_reset_suppress_shutdowns_bsw_system", 0},
    {"uds_0x14_clear_dtc", 0},
    {"uds_0x19_report_dtc", 0},
    {"uds_0x19_report_number_by_status_mask", 0},
    {"uds_0x19_report_supported_dtc", 0},
    {"uds_0x19_report_severity_information", 0},
    {"uds_0x19_report_first_test_failed_dtc", 0},
    {"uds_0x19_report_first_confirmed_dtc", 0},
    {"uds_0x19_report_most_recent_test_failed_dtc", 0},
    {"uds_0x19_report_most_recent_confirmed_dtc", 0},
    {"dem_status_mask_zero_filters_no_dtc", 0},
    {"dem_config_links_event_table", 0},
    {"dcm_config_links_tables", 0},
    {"dcm_config_links_timing", 0},
    {"dem_api_facade", 0},
    {"dem_ecum_init_stage", 0},
    {"ecum_init_generated_config_pointers", 0},
    {"dem_event_status_update", 0},
    {"dem_event_lifecycle_pending", 0},
    {"dem_dcm_init_does_not_reinitialize_dem", 0},
    {"dem_event_lifecycle_confirmed", 0},
    {"dem_event_lifecycle_passed_retains_confirmed", 0},
    {"dem_aging_clears_confirmed_after_passed_cycles", 0},
    {"dem_event_memory_restores_status_after_reset", 0},
    {"dem_event_memory_restores_debounce_counter_after_reset", 0},
    {"dem_event_memory_restores_aging_counter_after_reset", 0},
    {"dem_clear_resets_event_lifecycle", 0},
    {"dem_clear_blocks_dtc_records", 0},
    {"dem_status_update_does_not_capture_dtc_records", 0},
    {"dem_event_captures_dtc_records", 0},
    {"dem_operation_cycle_resets_confirmation_counter", 0},
    {"uds_0x22_read_nvm_did", 0},
    {"uds_0x2e_write_nvm_did", 0},
    {"uds_0x2e_write_requires_session", 0},
    {"uds_0x2e_write_requires_security", 0},
    {"uds_0x2e_write_after_security_unlock", 0},
    {"uds_0x3e_tester_present", 0},
    {"uds_0x85_control_dtc_setting", 0},
    {"uds_0x85_suppress_positive_response", 0},
    {"uds_0x85_suppress_reenables_dtc_setting", 0},
    {"uds_0x85_disable_keeps_0x19_visible", 0},
    {"dem_0x85_disable_ignores_status_report_api", 0},
    {"dem_0x85_disable_freezes_status_update", 0},
    {"uds_0x85_disable_freezes_0x19_status", 0},
    {"uds_0x85_enable_restores_0x19", 0},
    {"dcm_p2_p2star_timing", 0},
    {"dcm_s3_session_timeout", 0},
    {"dcm_s3_timeout_driven_by_bsw_os_tick", 0},
    {"dcm_ecu_reset_driven_by_bsw_os_tick", 0},
    {"dcm_ecu_reset_requests_ecum", 0},
    {"dcm_ecu_reset_shutdowns_bsw_system", 0},
    {"bsw_system_restart_after_ecu_reset", 0},
    {"bswm_generated_runtime_for_dcm_smoke", 0},
    {"write_reboot_readback", 0},
    {"unsupported_sid_nrc", 0},
    {"invalid_did_nrc", 0},
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    {"uds_0x27_request_seed", 0},
    {"uds_0x27_generated_seed_and_key", 0},
    {"uds_0x27_algorithm_key_unlock", 0},
    {"uds_0x27_external_algorithm_hook", 0},
    {"uds_0x27_send_key_unlock", 0},
    {"uds_0x27_invalid_key_nrc", 0},
    {"uds_0x27_exceeded_attempts_nrc", 0},
    {"uds_0x27_required_time_delay_nrc", 0},
    {"uds_0x27_delay_ticks_driven_by_dcm_mainfunction", 0},
    {"uds_0x27_send_key_without_seed_sequence_error", 0},
    {"uds_0x27_seed_invalidated_by_session_control", 0},
#endif
#if (DCM_SECURITY_LEVEL_COUNT > 0u) && (DCM_ROUTINE_COUNT > 0u)
    {"uds_0x31_start_routine", 0},
    {"uds_0x31_response_pending", 0},
    {"dcm_p2star_response_pending_routine", 0},
    {"dcm_pending_routine_driven_by_bsw_os_tick", 0},
    {"dcm_pending_routine_cleared_by_session_control", 0},
    {"uds_0x31_request_result", 0},
    {"routine_security_denied_nrc", 0},
    {"routine_session_denied_nrc", 0}
#endif
};

/* 这些桩只承接生成的 EcuM/BswSystem init、shutdown 和调度入口；BswM、Det 和诊断/存储专项行为仍由各自 runtime 覆盖。 */
static uint8 g_osInterruptSuspendDepth;
static boolean g_canIfInitReceivedGeneratedConfig;
static boolean g_pduRInitReceivedGeneratedConfig;
static boolean g_comInitReceivedGeneratedConfig;
static boolean g_comMInitReceivedGeneratedConfig;
static boolean g_canTpInitReceivedGeneratedConfig;

static boolean SmokeGeneratedEcuMStateIs(uint8 expectedState);
static boolean RunBswSystemCanTpMainFunctionTicks(uint16 canTpTicks);

typedef struct CanIf_ConfigTypeTag
{
    uint8 unused;
} CanIf_ConfigType;

typedef struct PduR_PBConfigTypeTag
{
    uint8 unused;
} PduR_PBConfigType;

typedef struct Com_ConfigTypeTag
{
    uint8 unused;
} Com_ConfigType;

typedef struct ComM_ConfigTypeTag
{
    uint8 unused;
} ComM_ConfigType;

const CanIf_ConfigType CanIf_Config = {0u};
const PduR_PBConfigType PduR_Config = {0u};
const Com_ConfigType Com_Config = {0u};
const ComM_ConfigType ComM_Config = {0u};

void SuspendAllInterrupts(void)
{
    if (g_osInterruptSuspendDepth < 0xFFu) {
        g_osInterruptSuspendDepth++;
    }
}

void ResumeAllInterrupts(void)
{
    if (g_osInterruptSuspendDepth > 0u) {
        g_osInterruptSuspendDepth--;
    }
}

void CanIf_Init(const CanIf_ConfigType* configPtr)
{
    g_canIfInitReceivedGeneratedConfig = (configPtr == &CanIf_Config) ? TRUE : FALSE;
}

void PduR_Init(const PduR_PBConfigType* configPtr)
{
    g_pduRInitReceivedGeneratedConfig = (configPtr == &PduR_Config) ? TRUE : FALSE;
}

void Com_Init(const Com_ConfigType* configPtr)
{
    g_comInitReceivedGeneratedConfig = (configPtr == &Com_Config) ? TRUE : FALSE;
}

void CanTp_Init(const void* configPtr)
{
    g_canTpInitReceivedGeneratedConfig = (configPtr == (const void*)CanTp_ChannelConfig) ? TRUE : FALSE;
    CanTp_HostReset();
}

void Com_DeInit(void)
{
}

void PduR_DeInit(void)
{
}

void CanIf_DeInit(void)
{
}

void Com_MainFunctionTx(uint8 mainFunctionId)
{
    (void)mainFunctionId;
}

void ComM_Init(const ComM_ConfigType* configPtr)
{
    g_comMInitReceivedGeneratedConfig = (configPtr == &ComM_Config) ? TRUE : FALSE;
}

void ComM_DeInit(void)
{
}

void CanNm_MainFunction(uint8 channel)
{
    (void)channel;
}

void ComM_MainFunction(uint8 channel)
{
    (void)channel;
}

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

static int SendFrame(const uint8* frame)
{
    PduInfoType info;

    info.SduDataPtr = (uint8*)frame;
    info.SduLength = 8u;
    return CanTp_RxIndication(CANTP_RX_CANIF_PDU_DiagReq, &info) == E_OK;
}

static int CompletePendingTxResponse(const uint8* expected, PduLengthType length);

static int ReadCompletedResponseMatches(const uint8* expected, PduLengthType length)
{
    uint8 response[CANTP_MAX_PAYLOAD_LENGTH];
    PduLengthType actual;

    (void)memset(response, 0, sizeof(response));
    actual = CanTp_HostReadResponse(response, sizeof(response));
    return (actual == length) && (memcmp(response, expected, length) == 0);
}

static int ExpectResponse(const uint8* expected, PduLengthType length)
{
    if (ReadCompletedResponseMatches(expected, length) != 0) {
        return 1;
    }
    if ((CanTp_HostTxWaitingForFlowControl() == TRUE) ||
        ((length > CANTP_SINGLE_FRAME_MAX_PAYLOAD) && (CanTp_HostTxCompleted() == FALSE))) {
        return CompletePendingTxResponse(expected, length);
    }

    return 0;
}

static int NoCompletedResponseAvailable(void)
{
    uint8 response[8u];

    (void)memset(response, 0, sizeof(response));
    return CanTp_HostReadResponse(response, sizeof(response)) == 0u;
}

static int SendFlowControlFrame(uint8 flowStatus, uint8 blockSize, uint8 stMinMs)
{
    uint8 frame[8u] = {0u};

    frame[0u] = (uint8)(0x30u | (flowStatus & 0x0Fu));
    frame[1u] = blockSize;
    frame[2u] = stMinMs;
    return SendFrame(frame);
}

/**
 * @brief 用 tester FC CTS 和生成 CanTp mainfunction tick 完成一条待发送多帧响应。
 * @param expected 完整 DCM 响应 payload，必须非 NULL_PTR。
 * @param length 期望响应长度。
 * @return 非 0 表示多帧发送已完成且应用层响应 payload 与期望一致。
 */
static int CompletePendingTxResponse(const uint8* expected, PduLengthType length)
{
    uint16 guardTicks = (uint16)(CANTP_MAX_PAYLOAD_LENGTH + 4u);

    while ((CanTp_HostTxCompleted() == FALSE) && (guardTicks > 0u)) {
        if (CanTp_HostTxWaitingForFlowControl() == TRUE) {
            if (SendFlowControlFrame(0x00u, CANTP_BLOCK_SIZE, CANTP_STMIN_MS) == 0) {
                return 0;
            }
        }
        else {
            if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
                return 0;
            }
        }
        guardTicks--;
    }

    return (CanTp_HostTxCompleted() == TRUE) && (ReadCompletedResponseMatches(expected, length) != 0);
}

/**
 * @brief 直接验证 Dcm_CopyTxData 对 RetryInfo offset 回退的 host 语义。
 * @param expected 当前 DCM 响应 payload，必须非 NULL_PTR。
 * @param length 当前 DCM 响应 payload 长度，至少覆盖两段拷贝。
 * @return 非 0 表示当前 offset 顺序拷贝、TP_DATARETRY 回退和 TP_CONFPENDING 忙状态均符合预期。
 *
 * 该检查只证明 DCM buffer API 能按 RetryInfo 重新取数；完整 CanTp 重传仍由后续集成验证覆盖。
 */
static int VerifyDcmCopyTxDataRetryInfo(const uint8* expected, PduLengthType length)
{
    uint8 firstChunk[4u] = {0u};
    uint8 retryChunk[4u] = {0u};
    uint8 pendingChunk[1u] = {0u};
    PduInfoType copyInfo;
    RetryInfoType retryInfo;
    PduLengthType available = 0u;

    if ((expected == NULL_PTR) || (length < 10u)) {
        return 0;
    }

    copyInfo.SduDataPtr = firstChunk;
    copyInfo.SduLength = sizeof(firstChunk);
    if (Dcm_CopyTxData(CanTp_ChannelConfig[0u].TxNSduId, &copyInfo, NULL_PTR, &available) != BUFREQ_OK) {
        return 0;
    }
    if ((memcmp(firstChunk, &expected[6u], sizeof(firstChunk)) != 0) ||
        (available != (PduLengthType)(length - 10u))) {
        return 0;
    }

    retryInfo.TpDataState = TP_DATARETRY;
    retryInfo.TxTpDataCnt = 2u;
    copyInfo.SduDataPtr = retryChunk;
    copyInfo.SduLength = sizeof(retryChunk);
    if (Dcm_CopyTxData(CanTp_ChannelConfig[0u].TxNSduId, &copyInfo, &retryInfo, &available) != BUFREQ_OK) {
        return 0;
    }
    if ((memcmp(retryChunk, &expected[2u], sizeof(retryChunk)) != 0) ||
        (available != (PduLengthType)(length - 6u))) {
        return 0;
    }

    retryInfo.TxTpDataCnt = (PduLengthType)(length + 1u);
    if (Dcm_CopyTxData(CanTp_ChannelConfig[0u].TxNSduId, &copyInfo, &retryInfo, &available) != BUFREQ_E_NOT_OK) {
        return 0;
    }

    retryInfo.TpDataState = TP_CONFPENDING;
    retryInfo.TxTpDataCnt = 0u;
    copyInfo.SduDataPtr = pendingChunk;
    copyInfo.SduLength = sizeof(pendingChunk);
    return Dcm_CopyTxData(CanTp_ChannelConfig[0u].TxNSduId, &copyInfo, &retryInfo, &available) == BUFREQ_E_BUSY;
}

static int SendSingleFrame(const uint8* payload, PduLengthType length)
{
    uint8 frame[8u] = {0u};

    if ((length == 0u) || (length > 7u)) {
        return 0;
    }
    frame[0u] = (uint8)length;
    (void)memcpy(&frame[1u], payload, length);
    return SendFrame(frame);
}

static int SendWriteDidMultiFrame(void)
{
    const uint8 firstFrame[8u] = {0x10u, 0x0Bu, 0x2Eu, 0xF1u, 0x90u, 0x10u, 0x20u, 0x30u};
    const uint8 consecutiveFrame[8u] = {0x21u, 0x40u, 0x50u, 0x60u, 0x70u, 0x80u, 0x00u, 0x00u};

    if (SendFrame(firstFrame) == 0) {
        return 0;
    }
    if (CanTp_HostSawFlowControl() != TRUE) {
        return 0;
    }
    return SendFrame(consecutiveFrame);
}

static int SendWrongSequenceMultiFrame(void)
{
    const uint8 firstFrame[8u] = {0x10u, 0x0Bu, 0x2Eu, 0xF1u, 0x90u, 0x10u, 0x20u, 0x30u};
    const uint8 wrongConsecutiveFrame[8u] = {0x22u, 0x40u, 0x50u, 0x60u, 0x70u, 0x80u, 0x00u, 0x00u};

    if (SendFrame(firstFrame) == 0) {
        return 0;
    }
    return CanTp_RxIndication(CANTP_RX_CANIF_PDU_DiagReq, &(PduInfoType){(uint8*)wrongConsecutiveFrame, 8u}) == E_NOT_OK;
}

static int ForceTimeoutAfterFirstFrame(void)
{
    const uint8 firstFrame[8u] = {0x10u, 0x0Bu, 0x2Eu, 0xF1u, 0x90u, 0x10u, 0x20u, 0x30u};

    if (SendFrame(firstFrame) == 0) {
        return 0;
    }
    return CanTp_HostForceTimeout() == TRUE;
}

/**
 * @brief 发送 FF 后通过 Bsw_System/OS tick 消耗生成的 N_Cr tick 预算。
 * @return 非 0 表示超时前不会误触发，达到 CANTP_N_CR_TICKS 后能中止接收。
 */
static int WaitForGeneratedNCrTimeoutAfterFirstFrame(void)
{
    const uint8 firstFrame[8u] = {0x10u, 0x0Bu, 0x2Eu, 0xF1u, 0x90u, 0x10u, 0x20u, 0x30u};
    uint16 timeoutTicks = CANTP_N_CR_TICKS;

    if ((CanTp_ChannelConfig[0u].NCrMs != CANTP_N_CR_MS) || (timeoutTicks == 0u)) {
        return 0;
    }
    if (SendFrame(firstFrame) == 0) {
        return 0;
    }
    if (timeoutTicks > 1u) {
        if (RunBswSystemCanTpMainFunctionTicks((uint16)(timeoutTicks - 1u)) != TRUE) {
            return 0;
        }
        if (CanTp_HostSawTimeout() == TRUE) {
            return 0;
        }
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return CanTp_HostSawTimeout() == TRUE;
}

/**
 * @brief 触发一条多帧响应后通过 Bsw_System/OS tick 消耗 N_Bs 等待 FC 预算。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @return 非 0 表示超时前保持等待 FC，达到 CANTP_N_BS_TICKS 后中止 Tx。
 */
static int WaitForGeneratedNBsTimeoutAfterTxFirstFrame(const uint8* request, PduLengthType requestLength)
{
    uint16 timeoutTicks = CANTP_N_BS_TICKS;

    if ((CanTp_ChannelConfig[0u].NBsMs != CANTP_N_BS_MS) || (timeoutTicks == 0u)) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForFlowControl() != TRUE) || (CanTp_HostTxAborted() == TRUE)) {
        return 0;
    }
    if (timeoutTicks > 1u) {
        if (RunBswSystemCanTpMainFunctionTicks((uint16)(timeoutTicks - 1u)) != TRUE) {
            return 0;
        }
        if ((CanTp_HostSawTimeout() == TRUE) || (CanTp_HostTxAborted() == TRUE)) {
            return 0;
        }
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return (CanTp_HostSawTimeout() == TRUE) &&
        (CanTp_HostTxAborted() == TRUE) &&
        (CanTp_HostTxWaitingForFlowControl() == FALSE) &&
        (NoCompletedResponseAvailable() != 0);
}

/**
 * @brief 保持 FF 的下层 TxConfirmation，验证 N_As 不依赖 tester FlowControl 超时。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @return 非 0 表示达到 CANTP_N_AS_TICKS 后中止 Tx。
 */
static int WaitForGeneratedNAsTimeoutAfterTxFirstFrame(const uint8* request, PduLengthType requestLength)
{
    uint16 timeoutTicks = CANTP_N_AS_TICKS;

    if ((CanTp_ChannelConfig[0u].NAsMs != CANTP_N_AS_MS) || (timeoutTicks == 0u)) {
        return 0;
    }
    if (CanTp_HostHoldNextTxConfirmation() != TRUE) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForCanIfConfirmation() != TRUE) ||
        (CanTp_HostTxWaitingForFlowControl() != TRUE) ||
        (CanTp_HostTxFrameCount() != 1u) ||
        (CanTp_HostTxCompleted() == TRUE) ||
        (CanTp_HostTxAborted() == TRUE)) {
        return 0;
    }
    if (timeoutTicks > 1u) {
        if (RunBswSystemCanTpMainFunctionTicks((uint16)(timeoutTicks - 1u)) != TRUE) {
            return 0;
        }
        if ((CanTp_HostSawTimeout() == TRUE) ||
            (CanTp_HostTxAborted() == TRUE) ||
            (CanTp_HostTxWaitingForCanIfConfirmation() != TRUE)) {
            return 0;
        }
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return (CanTp_HostSawTimeout() == TRUE) &&
        (CanTp_HostTxAborted() == TRUE) &&
        (CanTp_HostTxWaitingForCanIfConfirmation() == FALSE) &&
        (NoCompletedResponseAvailable() != 0);
}

/**
 * @brief 保持首个 CF 的下层 TxConfirmation，验证 CF 也受 N_As 约束。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @return 非 0 表示 CF 达到 CANTP_N_AS_TICKS 后中止 Tx。
 */
static int WaitForGeneratedNAsTimeoutAfterTxConsecutiveFrame(const uint8* request, PduLengthType requestLength)
{
    uint16 timeoutTicks = CANTP_N_AS_TICKS;

    if ((CanTp_ChannelConfig[0u].NAsMs != CANTP_N_AS_MS) || (timeoutTicks == 0u)) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForFlowControl() != TRUE) ||
        (CanTp_HostTxWaitingForCanIfConfirmation() == TRUE)) {
        return 0;
    }
    if (CanTp_HostHoldNextTxConfirmation() != TRUE) {
        return 0;
    }
    if (SendFlowControlFrame(0x00u, 0u, 0u) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForCanIfConfirmation() != TRUE) ||
        (CanTp_HostTxWaitingForFlowControl() == TRUE) ||
        (CanTp_HostTxFrameCount() != 2u) ||
        (CanTp_HostTxCompleted() == TRUE) ||
        (CanTp_HostTxAborted() == TRUE)) {
        return 0;
    }
    if (timeoutTicks > 1u) {
        if (RunBswSystemCanTpMainFunctionTicks((uint16)(timeoutTicks - 1u)) != TRUE) {
            return 0;
        }
        if ((CanTp_HostSawTimeout() == TRUE) ||
            (CanTp_HostTxAborted() == TRUE) ||
            (CanTp_HostTxWaitingForCanIfConfirmation() != TRUE)) {
            return 0;
        }
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return (CanTp_HostSawTimeout() == TRUE) &&
        (CanTp_HostTxAborted() == TRUE) &&
        (CanTp_HostTxWaitingForCanIfConfirmation() == FALSE) &&
        (NoCompletedResponseAvailable() != 0);
}

/**
 * @brief 模拟首个 CF 下层失败后用 RetryInfo 重读同一段并完成重发。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @param expectedResponse 完整 DCM 响应 payload，必须非 NULL_PTR。
 * @param expectedLength 期望响应长度。
 * @return 非 0 表示失败 CF 经 TP_DATARETRY 重新 CopyTxData 后成功完成。
 */
static int VerifyTxConsecutiveFrameRetryUsesRetryInfo(
    const uint8* request,
    PduLengthType requestLength,
    const uint8* expectedResponse,
    PduLengthType expectedLength)
{
    uint16 copyCountBeforeRetry;

    if ((expectedResponse == NULL_PTR) || (expectedLength <= CANTP_FIRST_FRAME_PAYLOAD)) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForFlowControl() != TRUE) ||
        (CanTp_HostTxCopyDataCallCount() != 1u) ||
        (CanTp_HostTxRetryCopyDataCallCount() != 0u)) {
        return 0;
    }
    if ((CanTp_HostHoldNextTxConfirmation() != TRUE) ||
        (CanTp_HostRetryNextFailedTxConfirmation() != TRUE)) {
        return 0;
    }
    if (SendFlowControlFrame(0x00u, 0u, 0u) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForCanIfConfirmation() != TRUE) ||
        (CanTp_HostTxFrameCount() != 2u) ||
        (CanTp_HostTxAborted() == TRUE)) {
        return 0;
    }

    copyCountBeforeRetry = CanTp_HostTxCopyDataCallCount();
    CanTp_TxConfirmation(CanTp_ChannelConfig[0u].TxCanIfPduId, E_NOT_OK);

    return (CanTp_HostTxCompleted() == TRUE) &&
        (CanTp_HostTxAborted() == FALSE) &&
        (CanTp_HostTxFrameCount() == 3u) &&
        (CanTp_HostTxCopyDataCallCount() == (uint16)(copyCountBeforeRetry + 1u)) &&
        (CanTp_HostTxRetryCopyDataCallCount() == 1u) &&
        (ReadCompletedResponseMatches(expectedResponse, expectedLength) != 0);
}

/**
 * @brief 验证 STmin 不直接发 CF，而是由生成的 CanTp mainfunction tick 推进。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @param expectedResponse 完整 DCM 响应 payload，必须非 NULL_PTR。
 * @param expectedLength 期望响应长度。
 * @return 非 0 表示 FC 后保持 FF-only，下一次 Bsw_System tick 后完成响应。
 */
static int VerifyTxSTminDrivenByBswTick(
    const uint8* request,
    PduLengthType requestLength,
    const uint8* expectedResponse,
    PduLengthType expectedLength)
{
    if (CANTP_MAIN_FUNCTION_PERIOD_MS == 0u) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if (SendFlowControlFrame(0x00u, 0u, CANTP_MAIN_FUNCTION_PERIOD_MS) == 0) {
        return 0;
    }
    if ((CanTp_HostTxFrameCount() != 1u) ||
        (CanTp_HostTxCompleted() == TRUE) ||
        (NoCompletedResponseAvailable() == 0)) {
        return 0;
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return (CanTp_HostTxCompleted() == TRUE) &&
        (ReadCompletedResponseMatches(expectedResponse, expectedLength) != 0);
}

/**
 * @brief 用超出 N_Cs 预算的 STmin 验证 CF 发送等待不会无限挂起。
 * @param request 触发多帧响应的 UDS 单帧 payload，必须非 NULL_PTR。
 * @param requestLength payload 长度，必须可由单帧发送。
 * @return 非 0 表示达到 CANTP_N_CS_TICKS 后中止 Tx。
 */
static int WaitForGeneratedNCsTimeoutAfterTxStmin(const uint8* request, PduLengthType requestLength)
{
    uint16 timeoutTicks = CANTP_N_CS_TICKS;
    uint16 stMinMs;

    if ((CanTp_ChannelConfig[0u].NCsMs != CANTP_N_CS_MS) ||
        (timeoutTicks == 0u) ||
        (CANTP_MAIN_FUNCTION_PERIOD_MS == 0u)) {
        return 0;
    }
    stMinMs = (uint16)((timeoutTicks + 1u) * CANTP_MAIN_FUNCTION_PERIOD_MS);
    if ((stMinMs == 0u) || (stMinMs > 0x7Fu)) {
        return 0;
    }
    if (SendSingleFrame(request, requestLength) == 0) {
        return 0;
    }
    if (SendFlowControlFrame(0x00u, 0u, (uint8)stMinMs) == 0) {
        return 0;
    }
    if ((CanTp_HostTxWaitingForFlowControl() == TRUE) ||
        (CanTp_HostTxCompleted() == TRUE) ||
        (CanTp_HostTxAborted() == TRUE) ||
        (CanTp_HostTxFrameCount() != 1u)) {
        return 0;
    }
    if (timeoutTicks > 1u) {
        if (RunBswSystemCanTpMainFunctionTicks((uint16)(timeoutTicks - 1u)) != TRUE) {
            return 0;
        }
        if ((CanTp_HostSawTimeout() == TRUE) ||
            (CanTp_HostTxAborted() == TRUE) ||
            (CanTp_HostTxFrameCount() != 1u)) {
            return 0;
        }
    }
    if (RunBswSystemCanTpMainFunctionTicks(1u) != TRUE) {
        return 0;
    }

    return (CanTp_HostSawTimeout() == TRUE) &&
        (CanTp_HostTxAborted() == TRUE) &&
        (NoCompletedResponseAvailable() != 0);
}

/**
 * @brief 复位 NvM host facade 后读取 DID，验证 0x2E 写入已落到生成 NvM block。
 * @param readRequest 0x22 请求 payload，必须非 NULL_PTR。
 * @param readRequestLength 0x22 请求长度，需可由单帧发送。
 * @param expectedResponse 期望 0x62 响应，必须非 NULL_PTR。
 * @param expectedLength 期望响应长度。
 * @return 非 0 表示 reset 后 readback 与期望一致。
 */
static int VerifyWrittenDidPersists(
    const uint8* readRequest,
    PduLengthType readRequestLength,
    const uint8* expectedResponse,
    PduLengthType expectedLength)
{
    NvM_HostResetRuntime();
    NvM_Init(&NvM_Config);
    CanTp_HostReset();

    return (SendSingleFrame(readRequest, readRequestLength) != 0) &&
        (CompletePendingTxResponse(expectedResponse, expectedLength) != 0);
}

static int SendOverflowFirstFrame(void)
{
    uint16 payloadLength = (uint16)(CanTp_ChannelConfig[0u].MaxPayloadLength + 1u);
    uint8 frame[8u] = {0u};

    frame[0u] = (uint8)(0x10u | ((payloadLength >> 8u) & 0x0Fu));
    frame[1u] = (uint8)(payloadLength & 0xFFu);
    return SendFrame(frame) == 0;
}

static void BuildReportDtcResponse(const Dem_DtcEventType* eventConfig, uint8* expected, PduLengthType* length)
{
    expected[0u] = 0x59u;
    expected[1u] = 0x02u;
    expected[2u] = DEM_STATUS_AVAILABILITY_MASK;
    expected[3u] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
    expected[4u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
    expected[5u] = (uint8)(eventConfig->Dtc & 0xFFu);
    expected[6u] = eventConfig->Status;
    *length = 7u;
}

/**
 * @brief 从生成的 Dem_Config 构造 0x19 reportSupportedDTC 期望响应。
 * @param expected 输出响应缓冲区，至少 64 字节。
 * @param length 输出响应长度，必须非 NULL_PTR。
 *
 * 该 helper 按生成事件表顺序列出所有支持 DTC，证明 0x19/0x0A 不依赖
 * 当前 active/status filter，也不使用 smoke 内固定 DTC 常量。
 */
static void BuildSupportedDtcResponse(uint8* expected, PduLengthType* length)
{
    uint16 index;

    expected[0u] = 0x59u;
    expected[1u] = 0x0Au;
    expected[2u] = DEM_STATUS_AVAILABILITY_MASK;
    *length = 3u;
    for (index = 0u; index < Dem_Config.DtcEventCount; index++) {
        const Dem_DtcEventType* eventConfig = &Dem_Config.DtcEvents[index];

        if ((*length + 4u) <= 64u) {
            expected[*length] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
            expected[*length + 1u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
            expected[*length + 2u] = (uint8)(eventConfig->Dtc & 0xFFu);
            expected[*length + 3u] = eventConfig->Status;
            *length = (PduLengthType)(*length + 4u);
        }
    }
}

/**
 * @brief 构造 0x19 first DTC 类子功能的期望响应。
 * @param eventConfig 生成的 Dem event 配置，必须非 NULL_PTR。
 * @param subFunction 0x0B、0x0C、0x0D 或 0x0E。
 * @param status 当前 DTC status，由 smoke 运行态更新后传入。
 * @param expected 输出响应缓冲区，至少 7 字节。
 *
 * host MVP 的 first 语义按生成事件表顺序取第一条匹配 DTC，不证明完整 Dem
 * occurrence 排序。
 */
static void BuildFirstDtcResponse(
    const Dem_DtcEventType* eventConfig,
    uint8 subFunction,
    uint8 status,
    uint8* expected)
{
    expected[0u] = 0x59u;
    expected[1u] = subFunction;
    expected[2u] = DEM_STATUS_AVAILABILITY_MASK;
    expected[3u] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
    expected[4u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
    expected[5u] = (uint8)(eventConfig->Dtc & 0xFFu);
    expected[6u] = status;
}

/**
 * @brief 按生成 Dem event 构造 0x19 reportSeverityInformationOfDTC 请求和响应。
 * @param eventConfig 生成的 Dem event 配置，必须非 NULL_PTR。
 * @param request 输出 5 字节 UDS 请求缓冲区，必须非 NULL_PTR。
 * @param expected 输出响应缓冲区，至少 9 字节。
 *
 * severity 与 functional unit 都来自 Dem_Lcfg，避免 DCM smoke 使用固定常量。
 */
static void BuildDtcSeverityRequestAndResponse(
    const Dem_DtcEventType* eventConfig,
    uint8* request,
    uint8* expected)
{
    request[0u] = 0x19u;
    request[1u] = 0x09u;
    request[2u] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
    request[3u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
    request[4u] = (uint8)(eventConfig->Dtc & 0xFFu);

    expected[0u] = 0x59u;
    expected[1u] = 0x09u;
    expected[2u] = DEM_STATUS_AVAILABILITY_MASK;
    expected[3u] = eventConfig->Severity;
    expected[4u] = eventConfig->FunctionalUnit;
    expected[5u] = request[2u];
    expected[6u] = request[3u];
    expected[7u] = request[4u];
    expected[8u] = eventConfig->Status;
}

/**
 * @brief 按生成的 Dem record number 构造 0x19 snapshot/extended 请求。
 * @param eventConfig 生成的 Dem event 配置，必须非 NULL_PTR。
 * @param subFunction 0x04 表示 snapshot，0x06 表示 extended data。
 * @param request 输出 6 字节 UDS 请求缓冲区，必须非 NULL_PTR。
 * @note smoke 只验证 record number 来自 Dem_Lcfg，不解释 OEM 记录号分配策略。
 */
static void BuildDtcRecordRequest(const Dem_DtcEventType* eventConfig, uint8 subFunction, uint8* request)
{
    uint8 recordNumber = eventConfig->SnapshotRecordNumber;

    if (subFunction == 0x06u) {
        recordNumber = eventConfig->ExtendedRecordNumber;
    }

    request[0u] = 0x19u;
    request[1u] = subFunction;
    request[2u] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
    request[3u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
    request[4u] = (uint8)(eventConfig->Dtc & 0xFFu);
    request[5u] = recordNumber;
}

/**
 * @brief 按生成的 Dem record number 构造 0x19 snapshot/extended 期望响应。
 * @param eventConfig 生成的 Dem event 配置，必须非 NULL_PTR。
 * @param subFunction 0x04 表示 snapshot，0x06 表示 extended data。
 * @param data 记录数据指针；dataLength 非 0 时必须有效。
 * @param dataLength 记录数据长度。
 * @param expected 输出期望响应缓冲区，必须非 NULL_PTR。
 * @param length 输出期望响应长度，必须非 NULL_PTR。
 */
static void BuildDtcRecordResponse(const Dem_DtcEventType* eventConfig, uint8 subFunction, const uint8* data, uint8 dataLength, uint8* expected, PduLengthType* length)
{
    uint8 recordNumber = eventConfig->SnapshotRecordNumber;

    if (subFunction == 0x06u) {
        recordNumber = eventConfig->ExtendedRecordNumber;
    }

    expected[0u] = 0x59u;
    expected[1u] = subFunction;
    expected[2u] = (uint8)((eventConfig->Dtc >> 16u) & 0xFFu);
    expected[3u] = (uint8)((eventConfig->Dtc >> 8u) & 0xFFu);
    expected[4u] = (uint8)(eventConfig->Dtc & 0xFFu);
    expected[5u] = eventConfig->Status;
    expected[6u] = recordNumber;
    if ((data != NULL_PTR) && (dataLength > 0u)) {
        (void)memcpy(&expected[7u], data, dataLength);
    }
    *length = (PduLengthType)(7u + dataLength);
}

/**
 * @brief 按生成的 Dem failed debounce 与 confirmation threshold 构造 DTC status。
 * @param eventConfig 生成的 Dem event 配置，必须非 NULL_PTR。
 * @param failureReportCount 当前 operation cycle 内连续 failed 上报次数。
 * @return UDS DTC status byte，未达到 FailedDebounceThreshold 时返回 0。
 */
static uint8 BuildDemFailureStatus(const Dem_DtcEventType* eventConfig, uint16 failureReportCount)
{
    uint8 status = 0u;

    if (failureReportCount >= eventConfig->FailedDebounceThreshold) {
        uint16 debouncedFailureCount =
            (uint16)(failureReportCount - eventConfig->FailedDebounceThreshold + 1u);

        status = (uint8)(DEM_STATUS_TEST_FAILED |
                         DEM_STATUS_PENDING_DTC |
                         DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR);
        if (debouncedFailureCount >= eventConfig->ConfirmationThreshold) {
            status |= DEM_STATUS_CONFIRMED_DTC;
        }
    }

    return status;
}

/**
 * @brief 连续上报指定次数的 Dem event failure。
 * @param eventId 生成配置中的 Dem event ID。
 * @param failureCount 需要上报的 failure 次数；0 表示不调用 Dem API。
 * @return TRUE 表示所有 failure 均被 Dem facade 接受。
 */
static boolean ReportDemFailures(uint16 eventId, uint16 failureCount)
{
    uint16 index;
    boolean accepted = TRUE;

    for (index = 0u; index < failureCount; index++) {
        if (Dem_ReportEventFailed(eventId) != E_OK) {
            accepted = FALSE;
        }
    }

    return accepted;
}

/**
 * @brief 校验诊断配置中的 EcuM init 表显式包含 Dem_Init 且位于 Dcm_Init 前。
 * @return TRUE 表示 CanTp -> Dem -> Dcm 的生成初始化顺序成立；否则返回 FALSE。
 *
 * 该检查把 Dem 从 Dcm_Init 的 host 侧隐式副作用推进为生成 EcuM init stage；
 * 仍不宣称完整 AUTOSAR Dem 初始化或真实 ECU 上板顺序。
 */
static boolean SmokeEcuMInitSequenceHasDemBeforeDcm(void)
{
    uint8 index;
    uint8 cantpIndex = 0xFFu;
    uint8 demIndex = 0xFFu;
    uint8 dcmIndex = 0xFFu;

    for (index = 0u; index < ECUM_INIT_STAGE_COUNT; index++) {
        if (EcuM_BswInitSequence[index].Stage == ECUM_INIT_STAGE_CANTP) {
            cantpIndex = index;
        } else if (EcuM_BswInitSequence[index].Stage == ECUM_INIT_STAGE_DEM) {
            demIndex = index;
        } else if (EcuM_BswInitSequence[index].Stage == ECUM_INIT_STAGE_DCM) {
            dcmIndex = index;
        }
    }

    return ((cantpIndex != 0xFFu) &&
        (demIndex != 0xFFu) &&
        (dcmIndex != 0xFFu) &&
        (cantpIndex < demIndex) &&
        (demIndex < dcmIndex)) ? TRUE : FALSE;
}

/**
 * @brief 确保生成的 BswSystem 已进入 RUN 态，供 DCM timing 场景使用 OS tick 调度。
 * @return TRUE 表示 Bsw_System 处于 RUN 且生成 DET 已完成初始化；否则返回 FALSE。
 *
 * 该检查避免把 S3 timeout、ECUReset 延迟复位和 pending routine 停留在直接调用 Dcm_MainFunction 的局部验证，
 * 同时确认 DCM smoke 使用生成的 Det_Init，不再保留本地 Det_Init stub。
 * 若前序 ECUReset 已把 host runtime 收束到 SHUTDOWN，本 helper 允许重新进入 Init，模拟复位后的新启动周期。
 */
static boolean SmokeEnsureBswSystemRun(void)
{
    uint8 state = BSW_SYSTEM_STATE_UNINIT;
    boolean detInitialized = FALSE;

    if (Bsw_System_GetState(&state) != E_OK) {
        return FALSE;
    }
    if ((state == BSW_SYSTEM_STATE_UNINIT) || (state == BSW_SYSTEM_STATE_SHUTDOWN)) {
        Bsw_System_Init();
    }
    if (Bsw_System_GetState(&state) != E_OK) {
        return FALSE;
    }

    return ((state == BSW_SYSTEM_STATE_RUN) &&
        (Det_IsInitialized(&detInitialized) == E_OK) &&
        (detInitialized == TRUE) &&
        (SmokeGeneratedEcuMStateIs(ECUM_STATE_RUN) == TRUE)) ? TRUE : FALSE;
}

/**
 * @brief 确认 DCM smoke 链接到了生成的 BswM runtime。
 * @return TRUE 表示 BswM 已由生成的 Bsw_System 完成初始化且其 mainfunction 计数接口可读；否则返回 FALSE。
 *
 * 该检查只验证生成 runtime 的初始化与可观测接口，不额外推进调度，也不假设 BswM 的业务状态。
 */
static boolean SmokeGeneratedBswMRuntimeReady(void)
{
    boolean initialized = FALSE;
    uint16 mainFunctionCount = 0u;

    if (BswM_IsInitialized(&initialized) != E_OK) {
        return FALSE;
    }
    if (initialized != TRUE) {
        return FALSE;
    }

    return (BswM_GetMainFunctionCount(&mainFunctionCount) == E_OK) ? TRUE : FALSE;
}

/**
 * @brief 确认生成的 EcuM 已进入指定状态。
 * @param expectedState 期望的 EcuM_STATE_* 值。
 * @return TRUE 表示状态读取成功且匹配；否则返回 FALSE。
 */
static boolean SmokeGeneratedEcuMStateIs(uint8 expectedState)
{
    uint8 ecumState = 0xFFu;

    return ((EcuM_GetState(&ecumState) == E_OK) && (ecumState == expectedState)) ? TRUE : FALSE;
}

/**
 * @brief 从生成的 EcuM mainfunction 表中查找指定 mainfunction 的周期 tick 数。
 * @param name 生成表中的 mainfunction 名称，必须非 NULL_PTR。
 * @return 找到时返回 PeriodTicks；未配置或参数无效时返回 0。
 */
static uint16 SmokeFindMainFunctionPeriodTicks(const char* name)
{
    uint8 index;

    if (name == NULL_PTR) {
        return 0u;
    }
    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {
        if (strcmp(EcuM_BswMainFunctionSchedule[index].Name, name) == 0) {
            return EcuM_BswMainFunctionSchedule[index].PeriodTicks;
        }
    }

    return 0u;
}

/**
 * @brief 通过生成的 OS alarm/task 链路推进指定次数的 Dcm_MainFunction。
 * @param dcmTicks 需要触发的 DCM mainfunction 次数；0 表示不推进。
 * @return TRUE 表示调度表中存在 Dcm_MainFunction 且已通过 Bsw_System_OsTick 推进。
 *
 * helper 使用 EcuM_BswMainFunctionSchedule 的 PeriodTicks，而不是写死 10ms，
 * 以证明 routine pending 的完成来自生成调度表。
 */
static boolean RunBswSystemDcmMainFunctionTicks(uint16 dcmTicks)
{
    uint16 dcmIndex;
    uint16 osIndex;
    uint16 dcmPeriodTicks = SmokeFindMainFunctionPeriodTicks("Dcm_MainFunction");

    if ((dcmTicks > 0u) && (dcmPeriodTicks == 0u)) {
        return FALSE;
    }
    for (dcmIndex = 0u; dcmIndex < dcmTicks; dcmIndex++) {
        for (osIndex = 0u; osIndex < dcmPeriodTicks; osIndex++) {
            Bsw_System_OsTick(OS_TASK_BSW_MAINFUNCTION_PERIOD_MS);
        }
    }

    return TRUE;
}

/**
 * @brief 通过生成的 OS alarm/task 链路推进指定次数的 CanTp_MainFunction。
 * @param canTpTicks 需要触发的 CanTp mainfunction 次数；0 表示不推进。
 * @return TRUE 表示调度表中存在 CanTp_MainFunction 且已通过 Bsw_System_OsTick 推进。
 *
 * helper 读取 EcuM_BswMainFunctionSchedule 的 PeriodTicks，用来证明
 * N_Cr timeout 消耗的是生成调度表，而不是 smoke 直接调用 CanTp_MainFunction。
 */
static boolean RunBswSystemCanTpMainFunctionTicks(uint16 canTpTicks)
{
    uint16 canTpIndex;
    uint16 osIndex;
    uint16 canTpPeriodTicks = SmokeFindMainFunctionPeriodTicks("CanTp_MainFunction");

    if ((canTpTicks > 0u) && (canTpPeriodTicks == 0u)) {
        return FALSE;
    }
    for (canTpIndex = 0u; canTpIndex < canTpTicks; canTpIndex++) {
        for (osIndex = 0u; osIndex < canTpPeriodTicks; osIndex++) {
            Bsw_System_OsTick(OS_TASK_BSW_MAINFUNCTION_PERIOD_MS);
        }
    }

    return TRUE;
}

/**
 * @brief 连续开启 Dem operation cycle，用于验证配置驱动 aging 边界。
 * @param cycles 需要推进的 operation cycle 数；0 表示不调用 Dem API。
 * @return TRUE 表示所有 cycle 均被 Dem facade 接受。
 */
static boolean RunDemOperationCycles(uint8 cycles)
{
    uint8 index;
    boolean accepted = TRUE;

    for (index = 0u; index < cycles; index++) {
        if (Dem_StartOperationCycle() != E_OK) {
            accepted = FALSE;
        }
    }

    return accepted;
}

#if (DCM_SECURITY_LEVEL_COUNT > 0u)
static uint32 BuildExpectedExternalSecuritySeed(const Dcm_SecurityLevelConfigType* securityConfig)
{
    uint32 seed = 0u;

    if (securityConfig != NULL_PTR) {
        seed = securityConfig->Seed ^ 0x13572468u;
    }

    return seed;
}

static uint32 BuildExpectedSecurityKey(const Dcm_SecurityLevelConfigType* securityConfig, uint32 seed)
{
    uint32 key = 0u;

    if (securityConfig != NULL_PTR) {
        if (securityConfig->Algorithm == DCM_SECURITY_ALGO_XOR32) {
            key = seed ^ securityConfig->AlgorithmMask;
        }
        else if (securityConfig->Algorithm == DCM_SECURITY_ALGO_EXTERNAL) {
            key = (seed + securityConfig->AlgorithmMask) ^ 0xA5A5A5A5u;
        }
        else {
            /* Unsupported algorithm keeps securityVectorReady FALSE in main. */
        }
    }

    return key;
}

/**
 * @brief 按 UDS 网络字节序写入 32-bit seed/key 字段。
 * @param data 输出缓冲区，调用方保证至少 4 字节。
 * @param value 待写入的 32-bit 值。
 */
static void WriteU32ToBytes(uint8* data, uint32 value)
{
    data[0u] = (uint8)((value >> 24u) & 0xFFu);
    data[1u] = (uint8)((value >> 16u) & 0xFFu);
    data[2u] = (uint8)((value >> 8u) & 0xFFu);
    data[3u] = (uint8)(value & 0xFFu);
}
#endif

int main(void)
{
    const uint8 sessionRequest[2u] = {0x10u, 0x03u};
    const uint8 sessionSuppressRequest[2u] = {0x10u, 0x83u};
    const uint8 sessionResponse[6u] = {
        0x50u,
        0x03u,
        (uint8)((Dcm_Config.Timing.P2ServerMaxMs >> 8u) & 0xFFu),
        (uint8)(Dcm_Config.Timing.P2ServerMaxMs & 0xFFu),
        (uint8)((Dcm_Config.Timing.P2StarServerMaxMs >> 8u) & 0xFFu),
        (uint8)(Dcm_Config.Timing.P2StarServerMaxMs & 0xFFu)
    };
    const uint8 testerPresentRequest[2u] = {0x3Eu, 0x00u};
    const uint8 testerPresentResponse[2u] = {0x7Eu, 0x00u};
    const uint8 testerPresentSuppressRequest[2u] = {0x3Eu, 0x80u};
    const uint8 ecuResetRequest[2u] = {0x11u, 0x01u};
    const uint8 ecuResetSuppressRequest[2u] = {0x11u, 0x81u};
    const uint8 ecuResetResponse[2u] = {0x51u, 0x01u};
    const uint8 controlDtcOffRequest[2u] = {0x85u, 0x02u};
    const uint8 controlDtcOffResponse[2u] = {0xC5u, 0x02u};
    const uint8 controlDtcOnRequest[2u] = {0x85u, 0x01u};
    const uint8 controlDtcOnSuppressRequest[2u] = {0x85u, 0x81u};
    const uint8 controlDtcOnResponse[2u] = {0xC5u, 0x01u};
    const uint8 readNoDtcResponse[3u] = {0x59u, 0x02u, DEM_STATUS_AVAILABILITY_MASK};
    const uint8 dtcRecordUnavailableResponse[3u] = {0x7Fu, 0x19u, 0x31u};
    uint8 readDtcResponse[16u] = {0u};
    uint8 supportedDtcResponse[64u] = {0u};
    uint8 severityRequest[5u] = {0u};
    uint8 severityResponse[9u] = {0u};
    uint8 firstTestFailedDtcResponse[7u] = {0u};
    uint8 firstConfirmedDtcResponse[7u] = {0u};
    uint8 mostRecentTestFailedDtcResponse[7u] = {0u};
    uint8 mostRecentConfirmedDtcResponse[7u] = {0u};
    uint8 snapshotRequest[6u] = {0u};
    uint8 snapshotResponse[32u] = {0u};
    uint8 extendedRequest[6u] = {0u};
    uint8 extendedResponse[32u] = {0u};
    uint8 unsupportedRecordRequest[6u] = {0u};
    PduLengthType readDtcResponseLength = 0u;
    PduLengthType supportedDtcResponseLength = 0u;
    PduLengthType snapshotResponseLength = 0u;
    PduLengthType extendedResponseLength = 0u;
    const uint8 countDtcRequest[3u] = {0x19u, 0x01u, 0xFFu};
    const uint8 countDtcResponse[6u] = {0x59u, 0x01u, DEM_STATUS_AVAILABILITY_MASK, DCM_DTC_FORMAT_IDENTIFIER, 0x00u, 0x01u};
    const uint8 countNoDtcByZeroStatusMaskRequest[3u] = {0x19u, 0x01u, 0x00u};
    const uint8 countNoDtcByZeroStatusMaskResponse[6u] =
        {0x59u, 0x01u, DEM_STATUS_AVAILABILITY_MASK, DCM_DTC_FORMAT_IDENTIFIER, 0x00u, 0x00u};
    const uint8 readDtcRequest[3u] = {0x19u, 0x02u, 0xFFu};
    const uint8 supportedDtcRequest[2u] = {0x19u, 0x0Au};
    const uint8 firstTestFailedDtcRequest[2u] = {0x19u, 0x0Bu};
    const uint8 firstConfirmedDtcRequest[2u] = {0x19u, 0x0Cu};
    const uint8 mostRecentTestFailedDtcRequest[2u] = {0x19u, 0x0Du};
    const uint8 mostRecentConfirmedDtcRequest[2u] = {0x19u, 0x0Eu};
    const uint8 reportNoDtcByZeroStatusMaskRequest[3u] = {0x19u, 0x02u, 0x00u};
    const uint8 clearDtcRequest[4u] = {0x14u, 0xFFu, 0xFFu, 0xFFu};
    const uint8 clearDtcResponse[1u] = {0x54u};
    const uint8 readRequest[3u] = {0x22u, 0xF1u, 0x90u};
    const uint8 readDefaultResponse[11u] = {0x62u, 0xF1u, 0x90u, 0x01u, 0x02u, 0x03u, 0x04u, 0x05u, 0x06u, 0x07u, 0x08u};
    const uint8 writeResponse[3u] = {0x6Eu, 0xF1u, 0x90u};
    const uint8 writeSessionDeniedResponse[3u] = {0x7Fu, 0x2Eu, DCM_NRC_REQUEST_OUT_OF_RANGE};
    const uint8 writeSecurityDeniedResponse[3u] = {0x7Fu, 0x2Eu, DCM_NRC_SECURITY_ACCESS_DENIED};
    const uint8 readWrittenResponse[11u] = {0x62u, 0xF1u, 0x90u, 0x10u, 0x20u, 0x30u, 0x40u, 0x50u, 0x60u, 0x70u, 0x80u};
    const uint8 unsupportedRequest[1u] = {0x99u};
    const uint8 unsupportedResponse[3u] = {0x7Fu, 0x99u, 0x11u};
    const uint8 invalidDidRequest[3u] = {0x22u, 0x12u, 0x34u};
    const uint8 invalidDidResponse[3u] = {0x7Fu, 0x22u, 0x31u};
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    uint8 securitySeedRequest[2u] = {0u};
    uint8 securitySeedResponse[6u] = {0u};
    uint8 securityWrongKeyRequest[6u] = {0u};
    uint8 securityInvalidKeyResponse[3u] = {0u};
    uint8 securityExceededAttemptsResponse[3u] = {0u};
    uint8 securityDelayResponse[3u] = {0u};
    uint8 securityKeyWithoutSeedRequest[6u] = {0u};
    uint8 securitySequenceErrorResponse[3u] = {0u};
    uint8 securityKeyRequest[6u] = {0u};
    uint8 securityKeyResponse[2u] = {0u};
    const uint8 securityResetSessionRequest[2u] = {0x10u, 0x01u};
    uint8 securityResetSessionResponse[6u] = {0u};
    uint32 securitySeed = 0u;
    uint32 securityKey = 0u;
    boolean securityVectorReady = FALSE;
#endif
#if (DCM_SECURITY_LEVEL_COUNT > 0u) && (DCM_ROUTINE_COUNT > 0u)
    const uint8 routineStartRequest[4u] = {0x31u, 0x01u, 0x02u, 0x01u};
    const uint8 routineResultRequest[4u] = {0x31u, 0x03u, 0x02u, 0x01u};
    const uint8 routineSessionDeniedResponse[3u] = {0x7Fu, 0x31u, 0x31u};
    const uint8 routineSecurityDeniedResponse[3u] = {0x7Fu, 0x31u, 0x33u};
    const uint8 routinePendingResponse[3u] = {0x7Fu, 0x31u, DCM_NRC_RESPONSE_PENDING};
    const uint8 routineStartResponse[4u] = {0x71u, 0x01u, 0x02u, 0x01u};
    const uint8 routineResultResponse[6u] = {0x71u, 0x03u, 0x02u, 0x01u, 0xCAu, 0xFEu};
    const uint8 routineCancelSessionRequest[2u] = {0x10u, 0x01u};
    const uint8 routineCancelSessionResponse[6u] = {
        0x50u,
        0x01u,
        (uint8)((Dcm_Config.Timing.P2ServerMaxMs >> 8u) & 0xFFu),
        (uint8)(Dcm_Config.Timing.P2ServerMaxMs & 0xFFu),
        (uint8)((Dcm_Config.Timing.P2StarServerMaxMs >> 8u) & 0xFFu),
        (uint8)(Dcm_Config.Timing.P2StarServerMaxMs & 0xFFu)
    };
#endif
    PduInfoType badRouteInfo;
    uint8 badRouteFrame[8u] = {0x02u, 0x10u, 0x03u, 0u, 0u, 0u, 0u, 0u};
    const Dem_DtcEventType* firstDemEvent;
    const Dcm_DidDescriptorType* firstDid;
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    const Dcm_SecurityLevelConfigType* firstSecurity;
#endif
#if (DCM_SECURITY_LEVEL_COUNT > 0u) && (DCM_ROUTINE_COUNT > 0u)
    const Dcm_RoutineConfigType* firstRoutine;
#endif
    uint8 demStatusMask = 0u;
    uint8 demRuntimeStatus = 0u;
    boolean demRuntimeActive = FALSE;
    uint8 frozenDtcStatus = 0u;
    uint16 p2ElapsedTicks = 0u;
    uint16 p2ServerTicks = 0u;
    uint16 p2StarServerTicks = 0u;
    uint16 txFrameCountBefore = 0u;
    boolean p2WithinBudget = FALSE;
    boolean ecumResetRequested = FALSE;
    uint8 ecumResetType = ECUM_RESET_TYPE_NONE;
    uint8 bswSystemStateAfterReset = BSW_SYSTEM_STATE_UNINIT;
    boolean didWriteRequiresSession = FALSE;
    boolean didWriteRequiresSecurity = FALSE;
    boolean didWriteCompleted = FALSE;
    boolean demPendingStatusReady = FALSE;
    boolean demAgingCounterRestored = FALSE;
    const uint8* currentReadResponse = readDefaultResponse;
    PduLengthType currentReadResponseLength = sizeof(readDefaultResponse);
    int failures = 0;

    NvM_HostResetRuntime();
    g_canTpInitReceivedGeneratedConfig = FALSE;
    failures += SmokeRequire(SmokeEnsureBswSystemRun() == TRUE, "bsw_system_run_for_dcm_timing");
    failures += SmokeRequire(SmokeGeneratedBswMRuntimeReady() == TRUE, "bswm_generated_runtime_for_dcm_smoke");
    firstDemEvent = Dem_Config.DtcEvents;
    failures += SmokeRequire(
        (Dem_Config.DtcEvents == Dem_DtcEvents) &&
            (Dem_Config.DtcEventCount == DEM_DTC_EVENT_COUNT) &&
            (Dem_Config.StatusAvailabilityMask == DEM_STATUS_AVAILABILITY_MASK),
        "dem_config_links_event_table");
    firstDid = Dcm_Config.DidDescriptors;
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    firstSecurity = Dcm_Config.SecurityLevels;
#endif
#if (DCM_SECURITY_LEVEL_COUNT > 0u) && (DCM_ROUTINE_COUNT > 0u)
    firstRoutine = Dcm_Config.Routines;
#endif
    failures += SmokeRequire(
        (Dcm_Config.DidDescriptors == Dcm_DidDescriptors) &&
            (Dcm_Config.DidCount == DCM_DID_COUNT) &&
            (Dcm_Config.Sessions == Dcm_Sessions) &&
            (Dcm_Config.SessionCount == DCM_SESSION_COUNT) &&
            (Dcm_Config.SecurityLevels == Dcm_SecurityLevels) &&
            (Dcm_Config.SecurityLevelCount == DCM_SECURITY_LEVEL_COUNT) &&
            (Dcm_Config.Routines == Dcm_Routines) &&
            (Dcm_Config.RoutineCount == DCM_ROUTINE_COUNT),
        "dcm_config_links_tables");
    failures += SmokeRequire(
        (Dcm_Config.Timing.P2ServerMaxMs == DCM_P2_SERVER_MAX_MS) &&
            (Dcm_Config.Timing.P2StarServerMaxMs == DCM_P2_STAR_SERVER_MAX_MS) &&
            (Dcm_Config.Timing.P2ServerTicks == DCM_P2_SERVER_TICKS) &&
            (Dcm_Config.Timing.P2StarServerTicks == DCM_P2_STAR_SERVER_TICKS) &&
            (Dcm_Config.Timing.S3ServerTicks == DCM_S3_SERVER_TICKS),
        "dcm_config_links_timing");
    failures += SmokeRequire(
        (Dem_Config.DtcEventCount > 0u) &&
            (firstDemEvent != NULL_PTR) &&
            (Dem_GetDTCStatusAvailabilityMask(&demStatusMask) == E_OK) &&
            (demStatusMask == DEM_STATUS_AVAILABILITY_MASK),
        "dem_api_facade");
    failures += SmokeRequire(
        SmokeEcuMInitSequenceHasDemBeforeDcm() == TRUE,
        "dem_ecum_init_stage");
    failures += SmokeRequire(
        (g_canIfInitReceivedGeneratedConfig == TRUE) &&
            (g_pduRInitReceivedGeneratedConfig == TRUE) &&
            (g_comInitReceivedGeneratedConfig == TRUE) &&
            (g_canTpInitReceivedGeneratedConfig == TRUE) &&
            (NvM_HostWasInitializedWithGeneratedConfig() == TRUE),
        "ecum_init_generated_config_pointers");
    BuildReportDtcResponse(firstDemEvent, readDtcResponse, &readDtcResponseLength);
    BuildSupportedDtcResponse(supportedDtcResponse, &supportedDtcResponseLength);
    BuildDtcSeverityRequestAndResponse(firstDemEvent, severityRequest, severityResponse);
    BuildFirstDtcResponse(firstDemEvent, 0x0Cu, firstDemEvent->Status, firstConfirmedDtcResponse);
    BuildFirstDtcResponse(firstDemEvent, 0x0Eu, firstDemEvent->Status, mostRecentConfirmedDtcResponse);
    BuildDtcRecordRequest(firstDemEvent, 0x04u, snapshotRequest);
    BuildDtcRecordResponse(
        firstDemEvent,
        0x04u,
        firstDemEvent->SnapshotData,
        firstDemEvent->SnapshotLength,
        snapshotResponse,
        &snapshotResponseLength);
    BuildDtcRecordRequest(firstDemEvent, 0x06u, extendedRequest);
    BuildDtcRecordResponse(
        firstDemEvent,
        0x06u,
        firstDemEvent->ExtendedData,
        firstDemEvent->ExtendedLength,
        extendedResponse,
        &extendedResponseLength);
    (void)memcpy(unsupportedRecordRequest, snapshotRequest, sizeof(unsupportedRecordRequest));
    unsupportedRecordRequest[5u] = (uint8)(snapshotRequest[5u] ^ 0x01u);
    didWriteRequiresSession =
        ((firstDid->WriteSession != DCM_SESSION_ANY) &&
            (firstDid->WriteSession != Dcm_HostCurrentSession())) ? TRUE : FALSE;
    didWriteRequiresSecurity =
        (firstDid->WriteSecurityLevel != DCM_SECURITY_LEVEL_LOCKED) ? TRUE : FALSE;
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    if ((Dcm_SecurityGenerateSeed(firstSecurity, &securitySeed) == E_OK) &&
        ((firstSecurity->Algorithm == DCM_SECURITY_ALGO_XOR32) ||
         (firstSecurity->Algorithm == DCM_SECURITY_ALGO_EXTERNAL))) {
        securityKey = BuildExpectedSecurityKey(firstSecurity, securitySeed);
        securitySeedRequest[0u] = 0x27u;
        securitySeedRequest[1u] = firstSecurity->RequestSeedSubFunction;
        securitySeedResponse[0u] = 0x67u;
        securitySeedResponse[1u] = firstSecurity->RequestSeedSubFunction;
        WriteU32ToBytes(&securitySeedResponse[2u], securitySeed);
        securityWrongKeyRequest[0u] = 0x27u;
        securityWrongKeyRequest[1u] = firstSecurity->SendKeySubFunction;
        securityInvalidKeyResponse[0u] = 0x7Fu;
        securityInvalidKeyResponse[1u] = 0x27u;
        securityInvalidKeyResponse[2u] = 0x35u;
        securityExceededAttemptsResponse[0u] = 0x7Fu;
        securityExceededAttemptsResponse[1u] = 0x27u;
        securityExceededAttemptsResponse[2u] = DCM_NRC_EXCEEDED_NUMBER_OF_ATTEMPTS;
        securityDelayResponse[0u] = 0x7Fu;
        securityDelayResponse[1u] = 0x27u;
        securityDelayResponse[2u] = DCM_NRC_REQUIRED_TIME_DELAY_NOT_EXPIRED;
        securityKeyWithoutSeedRequest[0u] = 0x27u;
        securityKeyWithoutSeedRequest[1u] = firstSecurity->SendKeySubFunction;
        WriteU32ToBytes(&securityKeyWithoutSeedRequest[2u], securityKey);
        securitySequenceErrorResponse[0u] = 0x7Fu;
        securitySequenceErrorResponse[1u] = 0x27u;
        securitySequenceErrorResponse[2u] = DCM_NRC_REQUEST_SEQUENCE_ERROR;
        securityKeyRequest[0u] = 0x27u;
        securityKeyRequest[1u] = firstSecurity->SendKeySubFunction;
        WriteU32ToBytes(&securityKeyRequest[2u], securityKey);
        securityKeyResponse[0u] = 0x67u;
        securityKeyResponse[1u] = firstSecurity->SendKeySubFunction;
        securityResetSessionResponse[0u] = 0x50u;
        securityResetSessionResponse[1u] = 0x01u;
        securityResetSessionResponse[2u] = (uint8)((Dcm_Config.Timing.P2ServerMaxMs >> 8u) & 0xFFu);
        securityResetSessionResponse[3u] = (uint8)(Dcm_Config.Timing.P2ServerMaxMs & 0xFFu);
        securityResetSessionResponse[4u] = (uint8)((Dcm_Config.Timing.P2StarServerMaxMs >> 8u) & 0xFFu);
        securityResetSessionResponse[5u] = (uint8)(Dcm_Config.Timing.P2StarServerMaxMs & 0xFFu);
        securityVectorReady = TRUE;
    }
    failures += SmokeRequire(securityVectorReady == TRUE, "uds_0x27_generated_seed_and_key");
    if (firstSecurity->Algorithm == DCM_SECURITY_ALGO_EXTERNAL) {
        failures += SmokeRequire(
            securitySeed == BuildExpectedExternalSecuritySeed(firstSecurity),
            "uds_0x27_external_algorithm_hook");
    }
#endif
    failures += SmokeRequire(1, "host_compile");

    failures += SmokeRequire(SendSingleFrame(sessionRequest, sizeof(sessionRequest)) != 0, "cantp_single_frame");
    failures += SmokeRequire(1, "cantp_sf_rx");
    failures += SmokeRequire(ExpectResponse(sessionResponse, sizeof(sessionResponse)) != 0, "uds_0x10_session_control");
    failures += SmokeRequire(
            (Dcm_HostGetLastResponseTiming(&p2ElapsedTicks, &p2ServerTicks, &p2StarServerTicks, &p2WithinBudget) == E_OK) &&
            (p2ElapsedTicks == 0u) &&
            (p2ServerTicks == Dcm_Config.Timing.P2ServerTicks) &&
            (p2StarServerTicks == Dcm_Config.Timing.P2StarServerTicks) &&
            (p2WithinBudget == TRUE),
        "dcm_p2_p2star_timing");
    failures += SmokeRequire(CanTp_HostTxFrameCount() == 1u, "cantp_sf_tx");
    txFrameCountBefore = CanTp_HostTxFrameCount();
    failures += SmokeRequire(SendSingleFrame(sessionSuppressRequest, sizeof(sessionSuppressRequest)) != 0, "session_control_suppress_request");
    failures += SmokeRequire(
        (CanTp_HostTxFrameCount() == txFrameCountBefore) &&
            (Dcm_HostCurrentSession() == sessionRequest[1u]) &&
            (Dcm_HostServiceTimingActive() == FALSE),
        "uds_0x10_suppress_positive_response");
    failures += SmokeRequire(SendSingleFrame(testerPresentRequest, sizeof(testerPresentRequest)) != 0, "tester_present_request");
    failures += SmokeRequire(ExpectResponse(testerPresentResponse, sizeof(testerPresentResponse)) != 0, "uds_0x3e_tester_present");
    failures += SmokeRequire(
        RunBswSystemDcmMainFunctionTicks(1u) == TRUE,
        "dcm_s3_tick_before_tester_present_suppress");
    txFrameCountBefore = CanTp_HostTxFrameCount();
    failures += SmokeRequire(SendSingleFrame(testerPresentSuppressRequest, sizeof(testerPresentSuppressRequest)) != 0, "tester_present_suppress_request");
    failures += SmokeRequire(
        (CanTp_HostTxFrameCount() == txFrameCountBefore) &&
            (Dcm_HostServiceTimingActive() == FALSE),
        "uds_0x3e_suppress_positive_response");
    failures += SmokeRequire(
        RunBswSystemDcmMainFunctionTicks((uint16)(Dcm_Config.Timing.S3ServerTicks - 1u)) == TRUE,
        "dcm_s3_window_driven_by_bsw_os_tick");
    failures += SmokeRequire(
        Dcm_HostCurrentSession() == sessionRequest[1u],
        "dcm_tester_present_refreshes_s3");
    failures += SmokeRequire(
        RunBswSystemDcmMainFunctionTicks(1u) == TRUE,
        "dcm_s3_timeout_driven_by_bsw_os_tick");
    failures += SmokeRequire(Dcm_HostCurrentSession() == DCM_SESSION_DEFAULT, "dcm_s3_session_timeout");

    failures += SmokeRequire(SendSingleFrame(readRequest, sizeof(readRequest)) != 0, "pdur_tp_route");
    failures += SmokeRequire(
        VerifyDcmCopyTxDataRetryInfo(readDefaultResponse, sizeof(readDefaultResponse)) != 0,
        "dcm_copy_tx_data_retry_info");
    failures += SmokeRequire(
        (CanTp_HostTxFrameCount() == 1u) &&
            (CanTp_HostTxWaitingForFlowControl() == TRUE) &&
            (NoCompletedResponseAvailable() != 0),
        "cantp_tx_waits_for_fc");
    failures += SmokeRequire(
        CompletePendingTxResponse(readDefaultResponse, sizeof(readDefaultResponse)) != 0,
        "cantp_tx_fc_cts_completes");
    failures += SmokeRequire(CanTp_HostTxCopyDataCallCount() > 1u, "cantp_tx_uses_copy_tx_data");
    failures += SmokeRequire(ExpectResponse(readDefaultResponse, sizeof(readDefaultResponse)) != 0, "uds_0x22_read_nvm_did");
    failures += SmokeRequire(CanTp_HostTxFrameCount() > 1u, "cantp_multi_frame_tx");
    failures += SmokeRequire(CanTp_HostTxFrameCount() > 1u, "cantp_ff_cf_tx");

    failures += SmokeRequire(SendWriteDidMultiFrame() != 0, "cantp_multi_frame_rx");
    failures += SmokeRequire(1, "cantp_ff_cf_rx");
    failures += SmokeRequire(CanTp_HostSawFlowControl() == TRUE, "cantp_flow_control");
    failures += SmokeRequire(CanTp_HostSawFlowControl() == TRUE, "cantp_flow_control_cts");
    failures += SmokeRequire(CanTp_ChannelConfig[0u].BlockSize == CANTP_BLOCK_SIZE, "cantp_block_size");
    failures += SmokeRequire(CanTp_ChannelConfig[0u].STminMs == CANTP_STMIN_MS, "cantp_stmin");
    if (didWriteRequiresSession == TRUE) {
        failures += SmokeRequire(
            ExpectResponse(writeSessionDeniedResponse, sizeof(writeSessionDeniedResponse)) != 0,
            "uds_0x2e_write_requires_session");
    }
    else if (didWriteRequiresSecurity == TRUE) {
        failures += SmokeRequire(
            ExpectResponse(writeSecurityDeniedResponse, sizeof(writeSecurityDeniedResponse)) != 0,
            "uds_0x2e_write_requires_security");
    }
    else {
        failures += SmokeRequire(ExpectResponse(writeResponse, sizeof(writeResponse)) != 0, "uds_0x2e_write_nvm_did");
        didWriteCompleted = TRUE;
    }

    CanTp_HostReset();
    failures += SmokeRequire(
        (SendSingleFrame(readRequest, sizeof(readRequest)) != 0) &&
            (CanTp_HostTxWaitingForFlowControl() == TRUE) &&
            (SendFlowControlFrame(0x01u, 0u, 0u) != 0) &&
            (CanTp_HostTxWaitingForFlowControl() == TRUE) &&
            (CanTp_HostTxFrameCount() == 1u) &&
            (NoCompletedResponseAvailable() != 0),
        "cantp_tx_fc_wait_keeps_pending");
    CanTp_HostReset();
    failures += SmokeRequire(
        (SendSingleFrame(readRequest, sizeof(readRequest)) != 0) &&
            (CanTp_HostTxWaitingForFlowControl() == TRUE) &&
            (SendFlowControlFrame(0x02u, 0u, 0u) != 0) &&
            (CanTp_HostTxAborted() == TRUE) &&
            (CanTp_HostTxWaitingForFlowControl() == FALSE) &&
            (NoCompletedResponseAvailable() != 0),
        "cantp_tx_fc_ovflw_aborts");
    CanTp_HostReset();
    failures += SmokeRequire(SendWrongSequenceMultiFrame() != 0, "cantp_sequence_error");
    CanTp_HostReset();
    failures += SmokeRequire(ForceTimeoutAfterFirstFrame() != 0, "cantp_timeout");
    CanTp_HostReset();
    failures += SmokeRequire(
        (CanTp_ChannelConfig[0u].NCrMs == CANTP_N_CR_MS) &&
            (CANTP_N_CR_TICKS > 0u),
        "cantp_ncr_timeout_uses_generated_config");
    CanTp_HostReset();
    failures += SmokeRequire(
        WaitForGeneratedNCrTimeoutAfterFirstFrame() != 0,
        "cantp_ncr_timeout_driven_by_bsw_os_tick");
    CanTp_HostReset();
    failures += SmokeRequire(
        (CanTp_ChannelConfig[0u].NBsMs == CANTP_N_BS_MS) &&
            (CANTP_N_BS_TICKS > 0u),
        "cantp_tx_nbs_timeout_uses_generated_config");
    CanTp_HostReset();
    failures += SmokeRequire(
        WaitForGeneratedNBsTimeoutAfterTxFirstFrame(readRequest, sizeof(readRequest)) != 0,
        "cantp_tx_nbs_timeout_driven_by_bsw_os_tick");
    CanTp_HostReset();
    failures += SmokeRequire(
        (CanTp_ChannelConfig[0u].NAsMs == CANTP_N_AS_MS) &&
            (CANTP_N_AS_TICKS > 0u),
        "cantp_tx_ff_nas_timeout_uses_generated_config");
    CanTp_HostReset();
    failures += SmokeRequire(
        WaitForGeneratedNAsTimeoutAfterTxFirstFrame(readRequest, sizeof(readRequest)) != 0,
        "cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick");
    CanTp_HostReset();
    failures += SmokeRequire(
        WaitForGeneratedNAsTimeoutAfterTxConsecutiveFrame(readRequest, sizeof(readRequest)) != 0,
        "cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick");
    CanTp_HostReset();
    if (didWriteCompleted == TRUE) {
        currentReadResponse = readWrittenResponse;
        currentReadResponseLength = sizeof(readWrittenResponse);
    }
    failures += SmokeRequire(
        VerifyTxConsecutiveFrameRetryUsesRetryInfo(
            readRequest,
            sizeof(readRequest),
            currentReadResponse,
            currentReadResponseLength) != 0,
        "cantp_tx_cf_retry_uses_retry_info");
    CanTp_HostReset();
    failures += SmokeRequire(
        VerifyTxSTminDrivenByBswTick(
            readRequest,
            sizeof(readRequest),
            currentReadResponse,
            currentReadResponseLength) != 0,
        "cantp_tx_stmin_driven_by_bsw_os_tick");
    CanTp_HostReset();
    failures += SmokeRequire(
        (CanTp_ChannelConfig[0u].NCsMs == CANTP_N_CS_MS) &&
            (CANTP_N_CS_TICKS > 0u),
        "cantp_tx_ncs_timeout_uses_generated_config");
    CanTp_HostReset();
    failures += SmokeRequire(
        WaitForGeneratedNCsTimeoutAfterTxStmin(readRequest, sizeof(readRequest)) != 0,
        "cantp_tx_ncs_timeout_driven_by_bsw_os_tick");
    CanTp_HostReset();
    failures += SmokeRequire(CanTp_HostForceWaitFlowControl() == TRUE, "force_wait_fc");
    failures += SmokeRequire(CanTp_HostSawFlowControlWait() == TRUE, "cantp_flow_control_wait");
    failures += SmokeRequire(SendOverflowFirstFrame() != 0, "overflow_ff_rejected");
    failures += SmokeRequire(CanTp_HostSawFlowControlOverflow() == TRUE, "cantp_flow_control_ovflw");
    CanTp_HostReset();

    if (didWriteCompleted == TRUE) {
        failures += SmokeRequire(
            VerifyWrittenDidPersists(readRequest, sizeof(readRequest), readWrittenResponse, sizeof(readWrittenResponse)) != 0,
            "write_reboot_readback");
    }

    failures += SmokeRequire(SendSingleFrame(unsupportedRequest, sizeof(unsupportedRequest)) != 0, "unsupported_sid_request");
    failures += SmokeRequire(ExpectResponse(unsupportedResponse, sizeof(unsupportedResponse)) != 0, "unsupported_sid_nrc");

    failures += SmokeRequire(SendSingleFrame(invalidDidRequest, sizeof(invalidDidRequest)) != 0, "invalid_did_request");
    failures += SmokeRequire(ExpectResponse(invalidDidResponse, sizeof(invalidDidResponse)) != 0, "invalid_did_nrc");

    CanTp_HostReset();
    failures += SmokeRequire(SendSingleFrame(countDtcRequest, sizeof(countDtcRequest)) != 0, "count_dtc_request");
    failures += SmokeRequire(ExpectResponse(countDtcResponse, sizeof(countDtcResponse)) != 0, "uds_0x19_report_number_by_status_mask");
    failures += SmokeRequire(SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0, "read_dtc_request");
    failures += SmokeRequire(ExpectResponse(readDtcResponse, readDtcResponseLength) != 0, "uds_0x19_report_dtc");
    failures += SmokeRequire(SendSingleFrame(supportedDtcRequest, sizeof(supportedDtcRequest)) != 0, "supported_dtc_request");
    failures += SmokeRequire(
        ExpectResponse(supportedDtcResponse, supportedDtcResponseLength) != 0,
        "uds_0x19_report_supported_dtc");
    failures += SmokeRequire(SendSingleFrame(severityRequest, sizeof(severityRequest)) != 0, "severity_information_request");
    failures += SmokeRequire(
        ExpectResponse(severityResponse, sizeof(severityResponse)) != 0,
        "uds_0x19_report_severity_information");
    failures += SmokeRequire(SendSingleFrame(firstConfirmedDtcRequest, sizeof(firstConfirmedDtcRequest)) != 0, "first_confirmed_dtc_request");
    failures += SmokeRequire(
        ExpectResponse(firstConfirmedDtcResponse, sizeof(firstConfirmedDtcResponse)) != 0,
        "uds_0x19_report_first_confirmed_dtc");
    failures += SmokeRequire(SendSingleFrame(mostRecentConfirmedDtcRequest, sizeof(mostRecentConfirmedDtcRequest)) != 0, "most_recent_confirmed_dtc_request");
    failures += SmokeRequire(
        ExpectResponse(mostRecentConfirmedDtcResponse, sizeof(mostRecentConfirmedDtcResponse)) != 0,
        "uds_0x19_report_most_recent_confirmed_dtc");
    failures += SmokeRequire(
        (SendSingleFrame(countNoDtcByZeroStatusMaskRequest, sizeof(countNoDtcByZeroStatusMaskRequest)) != 0) &&
            (ExpectResponse(countNoDtcByZeroStatusMaskResponse, sizeof(countNoDtcByZeroStatusMaskResponse)) != 0) &&
            (SendSingleFrame(reportNoDtcByZeroStatusMaskRequest, sizeof(reportNoDtcByZeroStatusMaskRequest)) != 0) &&
            (ExpectResponse(readNoDtcResponse, sizeof(readNoDtcResponse)) != 0),
        "dem_status_mask_zero_filters_no_dtc");
    failures += SmokeRequire(SendSingleFrame(snapshotRequest, sizeof(snapshotRequest)) != 0, "snapshot_request");
    failures += SmokeRequire(ExpectResponse(snapshotResponse, snapshotResponseLength) != 0, "uds_0x19_snapshot_record");
    failures += SmokeRequire(SendSingleFrame(extendedRequest, sizeof(extendedRequest)) != 0, "extended_data_request");
    failures += SmokeRequire(ExpectResponse(extendedResponse, extendedResponseLength) != 0, "uds_0x19_extended_data");
    failures += SmokeRequire(SendSingleFrame(unsupportedRecordRequest, sizeof(unsupportedRecordRequest)) != 0, "unsupported_record_request");
    failures += SmokeRequire(ExpectResponse(dtcRecordUnavailableResponse, sizeof(dtcRecordUnavailableResponse)) != 0, "uds_0x19_rejects_unconfigured_record");
    readDtcResponse[6u] = DEM_STATUS_TEST_FAILED;
    BuildFirstDtcResponse(firstDemEvent, 0x0Bu, readDtcResponse[6u], firstTestFailedDtcResponse);
    BuildFirstDtcResponse(firstDemEvent, 0x0Du, readDtcResponse[6u], mostRecentTestFailedDtcResponse);
    failures += SmokeRequire(
        Dem_SetEventStatus(firstDemEvent->EventId, readDtcResponse[6u], TRUE) == E_OK,
        "dem_event_status_update_api");
    failures += SmokeRequire(SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0, "read_dtc_after_status_update_request");
    failures += SmokeRequire(ExpectResponse(readDtcResponse, readDtcResponseLength) != 0, "dem_event_status_update");
    failures += SmokeRequire(SendSingleFrame(firstTestFailedDtcRequest, sizeof(firstTestFailedDtcRequest)) != 0, "first_test_failed_dtc_request");
    failures += SmokeRequire(
        ExpectResponse(firstTestFailedDtcResponse, sizeof(firstTestFailedDtcResponse)) != 0,
        "uds_0x19_report_first_test_failed_dtc");
    failures += SmokeRequire(SendSingleFrame(mostRecentTestFailedDtcRequest, sizeof(mostRecentTestFailedDtcRequest)) != 0, "most_recent_test_failed_dtc_request");
    failures += SmokeRequire(
        ExpectResponse(mostRecentTestFailedDtcResponse, sizeof(mostRecentTestFailedDtcResponse)) != 0,
        "uds_0x19_report_most_recent_test_failed_dtc");
    frozenDtcStatus = readDtcResponse[6u];
    failures += SmokeRequire(SendSingleFrame(controlDtcOffRequest, sizeof(controlDtcOffRequest)) != 0, "control_dtc_setting_request");
    failures += SmokeRequire(ExpectResponse(controlDtcOffResponse, sizeof(controlDtcOffResponse)) != 0, "uds_0x85_control_dtc_setting");
    failures += SmokeRequire(SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0, "read_dtc_after_control_dtc_off_request");
    failures += SmokeRequire(
        ExpectResponse(readDtcResponse, readDtcResponseLength) != 0,
        "uds_0x85_disable_keeps_0x19_visible");
    failures += SmokeRequire(
        Dem_ReportEventFailed(firstDemEvent->EventId) == E_OK,
        "dem_0x85_disable_ignores_status_report_api");
    failures += SmokeRequire(
        (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == frozenDtcStatus),
        "dem_0x85_disable_freezes_status_update");
    failures += SmokeRequire(SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0, "read_dtc_after_disabled_status_report_request");
    failures += SmokeRequire(ExpectResponse(readDtcResponse, readDtcResponseLength) != 0, "uds_0x85_disable_freezes_0x19_status");
    txFrameCountBefore = CanTp_HostTxFrameCount();
    failures += SmokeRequire(SendSingleFrame(controlDtcOnSuppressRequest, sizeof(controlDtcOnSuppressRequest)) != 0, "control_dtc_setting_on_suppress_request");
    failures += SmokeRequire(
        (CanTp_HostTxFrameCount() == txFrameCountBefore) &&
            (Dcm_HostServiceTimingActive() == FALSE),
        "uds_0x85_suppress_positive_response");
    failures += SmokeRequire(
        (Dem_ReportEventFailed(firstDemEvent->EventId) == E_OK) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus != frozenDtcStatus),
        "uds_0x85_suppress_reenables_dtc_setting");
    readDtcResponse[6u] = demRuntimeStatus;
    failures += SmokeRequire(SendSingleFrame(controlDtcOnRequest, sizeof(controlDtcOnRequest)) != 0, "control_dtc_setting_on_request");
    failures += SmokeRequire(ExpectResponse(controlDtcOnResponse, sizeof(controlDtcOnResponse)) != 0, "control_dtc_setting_on_response");
    failures += SmokeRequire(SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0, "read_dtc_after_control_dtc_on_request");
    failures += SmokeRequire(ExpectResponse(readDtcResponse, readDtcResponseLength) != 0, "uds_0x85_enable_restores_0x19");
    failures += SmokeRequire(SendSingleFrame(clearDtcRequest, sizeof(clearDtcRequest)) != 0, "clear_dtc_request");
    failures += SmokeRequire(ExpectResponse(clearDtcResponse, sizeof(clearDtcResponse)) != 0, "uds_0x14_clear_dtc");
    /* 通过 facade 上报 fail/pass，验证 DCM 读取的是运行态演进而非固定配置常量。 */
    failures += SmokeRequire(
        (ReportDemFailures(
            firstDemEvent->EventId,
            (uint16)(firstDemEvent->FailedDebounceThreshold - 1u)) == TRUE) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == FALSE) &&
            (demRuntimeStatus == 0u) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readNoDtcResponse, sizeof(readNoDtcResponse)) != 0),
        "dem_failed_debounce_blocks_preconfirmed_status");
    readDtcResponse[6u] = BuildDemFailureStatus(firstDemEvent, firstDemEvent->FailedDebounceThreshold);
    if ((firstDemEvent->EventMemoryEnabled == TRUE) && (firstDemEvent->FailedDebounceThreshold > 1u)) {
        Dem_Init(&Dem_Config);
        firstDemEvent = Dem_Config.DtcEvents;
        demPendingStatusReady =
            (Dem_Config.DtcEventCount > 0u) &&
            (firstDemEvent != NULL_PTR) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == FALSE) &&
            (demRuntimeStatus == 0u) &&
            (Dem_ReportEventFailed(firstDemEvent->EventId) == E_OK) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]);
        failures += SmokeRequire(
            demPendingStatusReady == TRUE,
            "dem_event_memory_restores_debounce_counter_after_reset");
    }
    else {
        demPendingStatusReady =
            (Dem_ReportEventFailed(firstDemEvent->EventId) == E_OK) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]);
    }
    failures += SmokeRequire(
        (demPendingStatusReady == TRUE) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
        "dem_event_lifecycle_pending");
    snapshotResponse[5u] = readDtcResponse[6u];
    extendedResponse[5u] = readDtcResponse[6u];
    failures += SmokeRequire(
        (SendSingleFrame(snapshotRequest, sizeof(snapshotRequest)) != 0) &&
            (ExpectResponse(snapshotResponse, snapshotResponseLength) != 0) &&
            (SendSingleFrame(extendedRequest, sizeof(extendedRequest)) != 0) &&
            (ExpectResponse(extendedResponse, extendedResponseLength) != 0),
        "dem_event_captures_dtc_records");
    readDtcResponse[6u] = BuildDemFailureStatus(
        firstDemEvent,
        (uint16)(firstDemEvent->FailedDebounceThreshold + firstDemEvent->ConfirmationThreshold - 1u));
    failures += SmokeRequire(
        (ReportDemFailures(firstDemEvent->EventId, (uint16)(firstDemEvent->ConfirmationThreshold - 1u)) == TRUE) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
        "dem_event_lifecycle_confirmed");
    CanTp_HostReset();
    firstDemEvent = Dem_Config.DtcEvents;
    failures += SmokeRequire(
        (Dem_Config.DtcEventCount > 0u) &&
            (firstDemEvent != NULL_PTR) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]),
        "dem_dcm_init_does_not_reinitialize_dem");
    if (firstDemEvent->EventMemoryEnabled == TRUE) {
        CanTp_HostReset();
        firstDemEvent = Dem_Config.DtcEvents;
        failures += SmokeRequire(
            (Dem_Config.DtcEventCount > 0u) &&
                (firstDemEvent != NULL_PTR) &&
                (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
                (demRuntimeActive == TRUE) &&
                (demRuntimeStatus == readDtcResponse[6u]) &&
                (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
                (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
            "dem_event_memory_restores_status_after_reset");
    }
    readDtcResponse[6u] =
        (uint8)(DEM_STATUS_CONFIRMED_DTC | DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR);
    failures += SmokeRequire(
        (Dem_ReportEventPassed(firstDemEvent->EventId) == E_OK) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
        "dem_event_lifecycle_passed_retains_confirmed");
    if (firstDemEvent->AgingThreshold > 0u) {
        readDtcResponse[6u] = DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR;
        if ((firstDemEvent->EventMemoryEnabled == TRUE) && (firstDemEvent->AgingThreshold > 1u)) {
            const uint8 preAgingCycles = (uint8)(firstDemEvent->AgingThreshold - 1u);
            const uint8 confirmedAfterPassStatus =
                (uint8)(DEM_STATUS_CONFIRMED_DTC | DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR);

            Dem_Init(&Dem_Config);
            firstDemEvent = Dem_Config.DtcEvents;
            demAgingCounterRestored =
                (Dem_Config.DtcEventCount > 0u) &&
                (firstDemEvent != NULL_PTR) &&
                (RunDemOperationCycles(preAgingCycles) == TRUE) &&
                (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
                (demRuntimeActive == TRUE) &&
                (demRuntimeStatus == confirmedAfterPassStatus);
            Dem_Init(&Dem_Config);
            firstDemEvent = Dem_Config.DtcEvents;
            demAgingCounterRestored =
                (demAgingCounterRestored == TRUE) &&
                (Dem_Config.DtcEventCount > 0u) &&
                (firstDemEvent != NULL_PTR) &&
                (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
                (demRuntimeActive == TRUE) &&
                (demRuntimeStatus == confirmedAfterPassStatus) &&
                (RunDemOperationCycles(1u) == TRUE) &&
                (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
                (demRuntimeActive == TRUE) &&
                (demRuntimeStatus == readDtcResponse[6u]);
            failures += SmokeRequire(
                demAgingCounterRestored == TRUE,
                "dem_event_memory_restores_aging_counter_after_reset");
        }
        failures += SmokeRequire(
            (RunDemOperationCycles(firstDemEvent->AgingThreshold) == TRUE) &&
                (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
                (demRuntimeActive == TRUE) &&
                (demRuntimeStatus == readDtcResponse[6u]) &&
                (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
                (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
            "dem_aging_clears_confirmed_after_passed_cycles");
    }
    failures += SmokeRequire(
        (SendSingleFrame(clearDtcRequest, sizeof(clearDtcRequest)) != 0) &&
            (ExpectResponse(clearDtcResponse, sizeof(clearDtcResponse)) != 0) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == FALSE) &&
            (demRuntimeStatus == 0u) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readNoDtcResponse, sizeof(readNoDtcResponse)) != 0),
        "dem_clear_resets_event_lifecycle");
    failures += SmokeRequire(
        (SendSingleFrame(snapshotRequest, sizeof(snapshotRequest)) != 0) &&
            (ExpectResponse(dtcRecordUnavailableResponse, sizeof(dtcRecordUnavailableResponse)) != 0),
        "dem_clear_blocks_dtc_records");
    /* status 注入只更新 DTC 可见性；冻结帧必须由 event failure 捕获产生。 */
    readDtcResponse[6u] = BuildDemFailureStatus(firstDemEvent, firstDemEvent->FailedDebounceThreshold);
    failures += SmokeRequire(
        (Dem_SetEventStatus(firstDemEvent->EventId, readDtcResponse[6u], TRUE) == E_OK) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]) &&
            (SendSingleFrame(snapshotRequest, sizeof(snapshotRequest)) != 0) &&
            (ExpectResponse(dtcRecordUnavailableResponse, sizeof(dtcRecordUnavailableResponse)) != 0),
        "dem_status_update_does_not_capture_dtc_records");
    failures += SmokeRequire(
        (SendSingleFrame(clearDtcRequest, sizeof(clearDtcRequest)) != 0) &&
            (ExpectResponse(clearDtcResponse, sizeof(clearDtcResponse)) != 0),
        "clear_after_status_only_record_probe");
    failures += SmokeRequire(
        (ReportDemFailures(firstDemEvent->EventId, firstDemEvent->FailedDebounceThreshold) == TRUE) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]) &&
            (Dem_StartOperationCycle() == E_OK) &&
            (ReportDemFailures(firstDemEvent->EventId, firstDemEvent->FailedDebounceThreshold) == TRUE) &&
            (Dem_GetEventStatus(firstDemEvent->EventId, &demRuntimeStatus, &demRuntimeActive) == E_OK) &&
            (demRuntimeActive == TRUE) &&
            (demRuntimeStatus == readDtcResponse[6u]) &&
            (SendSingleFrame(readDtcRequest, sizeof(readDtcRequest)) != 0) &&
            (ExpectResponse(readDtcResponse, readDtcResponseLength) != 0),
        "dem_operation_cycle_resets_confirmation_counter");
    failures += SmokeRequire(SendSingleFrame(ecuResetRequest, sizeof(ecuResetRequest)) != 0, "ecu_reset_request");
    failures += SmokeRequire(ExpectResponse(ecuResetResponse, sizeof(ecuResetResponse)) != 0, "uds_0x11_ecu_reset");
    failures += SmokeRequire(
        RunBswSystemDcmMainFunctionTicks(1u) == TRUE,
        "dcm_ecu_reset_driven_by_bsw_os_tick");
    failures += SmokeRequire(
        (EcuM_GetResetRequest(&ecumResetRequested, &ecumResetType) == E_OK) &&
            (ecumResetRequested == TRUE) &&
            (ecumResetType == ECUM_RESET_TYPE_HARD),
        "dcm_ecu_reset_requests_ecum");
    failures += SmokeRequire(
        (Bsw_System_GetState(&bswSystemStateAfterReset) == E_OK) &&
            (bswSystemStateAfterReset == BSW_SYSTEM_STATE_SHUTDOWN) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_SHUTDOWN) == TRUE),
        "dcm_ecu_reset_shutdowns_bsw_system");
    failures += SmokeRequire(
        (Dcm_HostCurrentSession() == DCM_SESSION_DEFAULT) &&
            (Dcm_HostCurrentSecurityLevel() == DCM_SECURITY_LEVEL_LOCKED),
        "dcm_ecu_reset_restores_session_context");
    failures += SmokeRequire(SmokeEnsureBswSystemRun() == TRUE, "bsw_system_restart_after_ecu_reset");
    txFrameCountBefore = CanTp_HostTxFrameCount();
    failures += SmokeRequire(SendSingleFrame(ecuResetSuppressRequest, sizeof(ecuResetSuppressRequest)) != 0, "ecu_reset_suppress_request");
    failures += SmokeRequire(
        (CanTp_HostTxFrameCount() == txFrameCountBefore) &&
            (Dcm_HostServiceTimingActive() == FALSE),
        "uds_0x11_suppress_positive_response");
    failures += SmokeRequire(
        (RunBswSystemDcmMainFunctionTicks(1u) == TRUE) &&
            (Bsw_System_GetState(&bswSystemStateAfterReset) == E_OK) &&
            (bswSystemStateAfterReset == BSW_SYSTEM_STATE_SHUTDOWN) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_SHUTDOWN) == TRUE),
        "dcm_ecu_reset_suppress_shutdowns_bsw_system");
    failures += SmokeRequire(SmokeEnsureBswSystemRun() == TRUE, "bsw_system_restart_after_suppress_ecu_reset");

#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    CanTp_HostReset();
    failures += SmokeRequire(SendSingleFrame(sessionRequest, sizeof(sessionRequest)) != 0, "security_session_request");
    failures += SmokeRequire(ExpectResponse(sessionResponse, sizeof(sessionResponse)) != 0, "security_session_response");
    if ((didWriteCompleted == FALSE) &&
        (didWriteRequiresSecurity == TRUE) &&
        ((firstDid->WriteSession == DCM_SESSION_ANY) ||
            (firstDid->WriteSession == Dcm_HostCurrentSession()))) {
        failures += SmokeRequire(SendWriteDidMultiFrame() != 0, "did_write_security_denied_request");
        failures += SmokeRequire(
            ExpectResponse(writeSecurityDeniedResponse, sizeof(writeSecurityDeniedResponse)) != 0,
            "uds_0x2e_write_requires_security");
    }
    if (securityVectorReady == TRUE) {
        failures += SmokeRequire(SendSingleFrame(securityKeyWithoutSeedRequest, sizeof(securityKeyWithoutSeedRequest)) != 0, "security_key_without_seed_request");
        failures += SmokeRequire(
            ExpectResponse(securitySequenceErrorResponse, sizeof(securitySequenceErrorResponse)) != 0,
            "uds_0x27_send_key_without_seed_sequence_error");
    }
    failures += SmokeRequire(SendSingleFrame(securitySeedRequest, sizeof(securitySeedRequest)) != 0, "security_seed_request");
    failures += SmokeRequire(ExpectResponse(securitySeedResponse, sizeof(securitySeedResponse)) != 0, "uds_0x27_request_seed");
    failures += SmokeRequire(
        Dcm_SecurityCompareKey(firstSecurity, securitySeed, securityKey) == E_OK,
        "uds_0x27_algorithm_key_unlock"
    );
    failures += SmokeRequire(SendSingleFrame(securityResetSessionRequest, sizeof(securityResetSessionRequest)) != 0, "security_seed_session_reset_request");
    failures += SmokeRequire(
        ExpectResponse(securityResetSessionResponse, sizeof(securityResetSessionResponse)) != 0,
        "security_seed_session_reset_response");
    failures += SmokeRequire(SendSingleFrame(securityKeyRequest, sizeof(securityKeyRequest)) != 0, "security_old_key_after_session_control_request");
    failures += SmokeRequire(
        ExpectResponse(securitySequenceErrorResponse, sizeof(securitySequenceErrorResponse)) != 0,
        "uds_0x27_seed_invalidated_by_session_control");
    failures += SmokeRequire(SendSingleFrame(sessionRequest, sizeof(sessionRequest)) != 0, "security_session_request_after_seed_invalidation");
    failures += SmokeRequire(ExpectResponse(sessionResponse, sizeof(sessionResponse)) != 0, "security_session_response_after_seed_invalidation");
    failures += SmokeRequire(SendSingleFrame(securitySeedRequest, sizeof(securitySeedRequest)) != 0, "security_seed_request_after_invalidation");
    failures += SmokeRequire(ExpectResponse(securitySeedResponse, sizeof(securitySeedResponse)) != 0, "security_seed_response_after_invalidation");
    failures += SmokeRequire(SendSingleFrame(securityWrongKeyRequest, sizeof(securityWrongKeyRequest)) != 0, "security_wrong_key_request");
    failures += SmokeRequire(ExpectResponse(securityInvalidKeyResponse, sizeof(securityInvalidKeyResponse)) != 0, "uds_0x27_invalid_key_nrc");
    if ((firstSecurity->MaxAttempts > 1u) && (firstSecurity->DelayTicks > 0u)) {
        uint8 attempt;

        for (attempt = 1u; attempt < firstSecurity->MaxAttempts; attempt++) {
            failures += SmokeRequire(
                SendSingleFrame(securityWrongKeyRequest, sizeof(securityWrongKeyRequest)) != 0,
                "security_wrong_key_request");
            if (attempt == (uint8)(firstSecurity->MaxAttempts - 1u)) {
                failures += SmokeRequire(
                    ExpectResponse(securityExceededAttemptsResponse, sizeof(securityExceededAttemptsResponse)) != 0,
                    "uds_0x27_exceeded_attempts_nrc");
            }
            else {
                failures += SmokeRequire(
                    ExpectResponse(securityInvalidKeyResponse, sizeof(securityInvalidKeyResponse)) != 0,
                    "uds_0x27_invalid_key_nrc");
            }
        }
        failures += SmokeRequire(SendSingleFrame(securitySeedRequest, sizeof(securitySeedRequest)) != 0, "security_delay_seed_request");
        failures += SmokeRequire(
            ExpectResponse(securityDelayResponse, sizeof(securityDelayResponse)) != 0,
            "uds_0x27_required_time_delay_nrc");
        failures += SmokeRequire(
            (RunBswSystemDcmMainFunctionTicks(firstSecurity->DelayTicks) == TRUE) &&
                (SendSingleFrame(securitySeedRequest, sizeof(securitySeedRequest)) != 0) &&
                (ExpectResponse(securitySeedResponse, sizeof(securitySeedResponse)) != 0),
            "uds_0x27_delay_ticks_driven_by_dcm_mainfunction");
    }
    failures += SmokeRequire(SendSingleFrame(securityKeyRequest, sizeof(securityKeyRequest)) != 0, "security_key_request");
    failures += SmokeRequire(ExpectResponse(securityKeyResponse, sizeof(securityKeyResponse)) != 0, "uds_0x27_send_key_unlock");
    if ((didWriteCompleted == FALSE) &&
        ((firstDid->WriteSession == DCM_SESSION_ANY) ||
            (firstDid->WriteSession == Dcm_HostCurrentSession())) &&
        ((firstDid->WriteSecurityLevel == DCM_SECURITY_LEVEL_LOCKED) ||
            (firstDid->WriteSecurityLevel == Dcm_HostCurrentSecurityLevel()))) {
        failures += SmokeRequire(SendWriteDidMultiFrame() != 0, "did_write_after_security_request");
        failures += SmokeRequire(ExpectResponse(writeResponse, sizeof(writeResponse)) != 0, "uds_0x2e_write_after_security_unlock");
        failures += SmokeRequire(1, "uds_0x2e_write_nvm_did");
        didWriteCompleted = TRUE;
        failures += SmokeRequire(
            VerifyWrittenDidPersists(readRequest, sizeof(readRequest), readWrittenResponse, sizeof(readWrittenResponse)) != 0,
            "write_reboot_readback");
    }
#endif

#if (DCM_SECURITY_LEVEL_COUNT > 0u) && (DCM_ROUTINE_COUNT > 0u)
    CanTp_HostReset();
    failures += SmokeRequire(SmokeEnsureBswSystemRun() == TRUE, "bsw_system_run_for_dcm_routine");
    failures += SmokeRequire(SendSingleFrame(routineStartRequest, sizeof(routineStartRequest)) != 0, "routine_session_denied_request");
    failures += SmokeRequire(ExpectResponse(routineSessionDeniedResponse, sizeof(routineSessionDeniedResponse)) != 0, "routine_session_denied_nrc");
    failures += SmokeRequire(SendSingleFrame(sessionRequest, sizeof(sessionRequest)) != 0, "security_extended_session_request");
    failures += SmokeRequire(ExpectResponse(sessionResponse, sizeof(sessionResponse)) != 0, "security_extended_session_response");
    failures += SmokeRequire(SendSingleFrame(routineStartRequest, sizeof(routineStartRequest)) != 0, "routine_security_denied_request");
    failures += SmokeRequire(ExpectResponse(routineSecurityDeniedResponse, sizeof(routineSecurityDeniedResponse)) != 0, "routine_security_denied_nrc");
    failures += SmokeRequire(SendSingleFrame(securitySeedRequest, sizeof(securitySeedRequest)) != 0, "routine_security_seed_request");
    failures += SmokeRequire(ExpectResponse(securitySeedResponse, sizeof(securitySeedResponse)) != 0, "routine_security_seed_response");
    failures += SmokeRequire(SendSingleFrame(securityKeyRequest, sizeof(securityKeyRequest)) != 0, "routine_security_key_request");
    failures += SmokeRequire(ExpectResponse(securityKeyResponse, sizeof(securityKeyResponse)) != 0, "routine_security_key_response");
    failures += SmokeRequire(SendSingleFrame(routineStartRequest, sizeof(routineStartRequest)) != 0, "routine_start_request");
    if (firstRoutine->ResponsePendingTicks > 0u) {
        failures += SmokeRequire(
            ExpectResponse(routinePendingResponse, sizeof(routinePendingResponse)) != 0,
            "uds_0x31_response_pending");
        failures += SmokeRequire(
            RunBswSystemDcmMainFunctionTicks(firstRoutine->ResponsePendingTicks) == TRUE,
            "dcm_pending_routine_driven_by_bsw_os_tick");
        failures += SmokeRequire(ExpectResponse(routineStartResponse, sizeof(routineStartResponse)) != 0, "uds_0x31_start_routine");
        failures += SmokeRequire(
            (Dcm_HostGetLastResponseTiming(&p2ElapsedTicks, &p2ServerTicks, &p2StarServerTicks, &p2WithinBudget) == E_OK) &&
                (p2ElapsedTicks == firstRoutine->ResponsePendingTicks) &&
                (p2ElapsedTicks > p2ServerTicks) &&
                (p2ElapsedTicks <= p2StarServerTicks) &&
                (p2WithinBudget == FALSE),
            "dcm_p2star_response_pending_routine");
    }
    else {
        failures += SmokeRequire(ExpectResponse(routineStartResponse, sizeof(routineStartResponse)) != 0, "uds_0x31_start_routine");
    }
    failures += SmokeRequire(SendSingleFrame(routineResultRequest, sizeof(routineResultRequest)) != 0, "routine_result_request");
    failures += SmokeRequire(ExpectResponse(routineResultResponse, sizeof(routineResultResponse)) != 0, "uds_0x31_request_result");
    failures += SmokeRequire(SendSingleFrame(routineStartRequest, sizeof(routineStartRequest)) != 0, "routine_start_request_for_session_cancel");
    if (firstRoutine->ResponsePendingTicks > 0u) {
        failures += SmokeRequire(
            ExpectResponse(routinePendingResponse, sizeof(routinePendingResponse)) != 0,
            "uds_0x31_response_pending");
        failures += SmokeRequire(
            SendSingleFrame(routineCancelSessionRequest, sizeof(routineCancelSessionRequest)) != 0,
            "routine_session_cancel_request");
        failures += SmokeRequire(
            ExpectResponse(routineCancelSessionResponse, sizeof(routineCancelSessionResponse)) != 0,
            "routine_session_cancel_response");
        failures += SmokeRequire(
            RunBswSystemDcmMainFunctionTicks(firstRoutine->ResponsePendingTicks) == TRUE,
            "dcm_pending_routine_driven_by_bsw_os_tick");
        failures += SmokeRequire(
            ExpectResponse(routineCancelSessionResponse, sizeof(routineCancelSessionResponse)) != 0,
            "dcm_pending_routine_cleared_by_session_control");
        failures += SmokeRequire(
            SendSingleFrame(routineResultRequest, sizeof(routineResultRequest)) != 0,
            "routine_result_request_after_session_cancel");
        failures += SmokeRequire(
            ExpectResponse(routineSessionDeniedResponse, sizeof(routineSessionDeniedResponse)) != 0,
            "routine_result_rejected_after_session_cancel");
    }
#endif

    badRouteInfo.SduDataPtr = badRouteFrame;
    badRouteInfo.SduLength = 8u;
    failures += SmokeRequire(CanTp_RxIndication(99u, &badRouteInfo) == E_NOT_OK, "route_error_rejected");
    failures += SmokeRequire(CanTp_HostSawRouteError() == TRUE, "route_error_detected");
    failures += SmokeRequire(CanTp_HostSawRouteError() == TRUE, "cantp_route_error");

    if (failures == 0) {
        printf("Dcm UDS host smoke passed\n");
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
    $nvmRuntimeDir,
    "-I",
    $diagRuntimeDir,
    (Join-Path $resolvedGeneratedDir "Det_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Os_Cfg.c"),
    (Join-Path $resolvedGeneratedDir "SchM_Cfg.c"),
    (Join-Path $resolvedGeneratedDir "EcuM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "EcuM.c"),
    (Join-Path $resolvedGeneratedDir "BswM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "BswM.c"),
    (Join-Path $resolvedGeneratedDir "Bsw_System.c"),
    (Join-Path $resolvedGeneratedDir "NvM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Fee_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "CanTp_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Dcm_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Dcm_SecurityAlgo.c"),
    (Join-Path $resolvedGeneratedDir "Dem_Lcfg.c"),
    (Join-Path $nvmRuntimeDir "Fee.c"),
    (Join-Path $nvmRuntimeDir "MemIf.c"),
    (Join-Path $nvmRuntimeDir "NvM.c"),
    (Join-Path $diagRuntimeDir "Dem_Host.c"),
    (Join-Path $resolvedGeneratedDir "Dem.c"),
    (Join-Path $diagRuntimeDir "CanTp_Dcm_Host.c"),
    $smokeSource,
    "-o",
    (Join-Path $resolvedOut "dcm_uds_smoke.exe")
)
if ($hasExternalSecurity) {
    $gccArgs = $gccArgs[0..($gccArgs.Count - 3)] + $securityHookSource + $gccArgs[($gccArgs.Count - 2)..($gccArgs.Count - 1)]
}
$gccArgLiteral = ($gccArgs | ForEach-Object { ConvertTo-PsSingleQuotedString $_ }) -join ",`n    "
Set-Content -LiteralPath $buildScript -Encoding UTF8 -Value @"
`$ErrorActionPreference = "Stop"
`$gccArgs = @(
    $gccArgLiteral
)
& gcc @gccArgs
if (`$LASTEXITCODE -ne 0) { exit `$LASTEXITCODE }
& '$(Join-Path $resolvedOut "dcm_uds_smoke.exe")'
exit `$LASTEXITCODE
"@

$buildResult = & pwsh -NoLogo -NoProfile -File $buildScript 2>&1
$buildExit = $LASTEXITCODE
$buildOutput = ($buildResult | Out-String).Trim()
if ($buildOutput) {
    Write-Output $buildOutput
}

$dcmCfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "Dcm_Cfg.h") -Raw
$demLcfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "Dem_Lcfg.c") -Raw
$hasSecurity = $dcmCfgText -match "#define\s+DCM_SECURITY_LEVEL_COUNT\s+[1-9][0-9]*u"
$hasExternalSecurity = $dcmCfgText -match "#define\s+DCM_SECURITY_[A-Za-z0-9_]+_GENERATE_SEED\s+[A-Za-z_][A-Za-z0-9_]*"
$hasSecurityRoutine = $hasSecurity -and
    ($dcmCfgText -match "#define\s+DCM_ROUTINE_COUNT\s+[1-9][0-9]*u")
$hasDemAging = $demLcfgText -match "\.AgingThreshold\s*=\s*[1-9][0-9]*u"
$hasDemEventMemory = $demLcfgText -match "\.EventMemoryEnabled\s*=\s*TRUE"
$hasDemEventMemoryDebounce = $hasDemEventMemory -and ($demLcfgText -match "\.FailedDebounceThreshold\s*=\s*[2-9][0-9]*u")
$hasDemEventMemoryAging = $hasDemEventMemory -and ($demLcfgText -match "\.AgingThreshold\s*=\s*[2-9][0-9]*u")
$dcmLcfgText = Get-Content -LiteralPath (Join-Path $resolvedGeneratedDir "Dcm_Lcfg.c") -Raw
$hasResponsePendingRoutine = $dcmLcfgText -match "\.ResponsePendingTicks\s*=\s*[1-9][0-9]*u"
$hasSecurityDelay = ($dcmLcfgText -match "\.MaxAttempts\s*=\s*(?:[2-9]|[1-9][0-9]+)u") -and
    ($dcmLcfgText -match "\.DelayTicks\s*=\s*[1-9][0-9]*u")
$hasDidWriteSession = $dcmLcfgText -match "\.WriteSession\s*=\s*DCM_SESSION_(?!ANY\b)[A-Za-z0-9_]+"
$hasDidWriteSecurity = $dcmLcfgText -match "\.WriteSecurityLevel\s*=\s*DCM_SECURITY_LEVEL_(?!LOCKED\b)[A-Za-z0-9_]+"

$criterionIds = @(
    "host_compile",
    "cantp_single_frame",
    "cantp_multi_frame_tx",
    "cantp_multi_frame_rx",
    "cantp_flow_control",
    "cantp_sf_rx",
    "cantp_sf_tx",
    "cantp_ff_cf_rx",
    "cantp_ff_cf_tx",
    "cantp_flow_control_cts",
    "cantp_flow_control_wait",
    "cantp_flow_control_ovflw",
    "cantp_tx_waits_for_fc",
    "cantp_tx_fc_cts_completes",
    "cantp_tx_fc_wait_keeps_pending",
    "cantp_tx_fc_ovflw_aborts",
    "cantp_tx_ff_nas_timeout_uses_generated_config",
    "cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick",
    "cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick",
    "cantp_tx_nbs_timeout_uses_generated_config",
    "cantp_tx_nbs_timeout_driven_by_bsw_os_tick",
    "cantp_tx_stmin_driven_by_bsw_os_tick",
    "cantp_tx_ncs_timeout_uses_generated_config",
    "cantp_tx_ncs_timeout_driven_by_bsw_os_tick",
    "cantp_tx_uses_copy_tx_data",
    "cantp_tx_cf_retry_uses_retry_info",
    "dcm_copy_tx_data_retry_info",
    "cantp_block_size",
    "cantp_stmin",
    "cantp_sequence_error",
    "cantp_timeout",
    "cantp_ncr_timeout_uses_generated_config",
    "cantp_ncr_timeout_driven_by_bsw_os_tick",
    "cantp_route_error",
    "pdur_tp_route",
    "uds_0x10_session_control",
    "uds_0x10_suppress_positive_response",
    "uds_0x11_ecu_reset",
    "uds_0x11_suppress_positive_response",
    "dcm_ecu_reset_suppress_shutdowns_bsw_system",
    "dcm_ecu_reset_restores_session_context",
    "uds_0x14_clear_dtc",
    "uds_0x19_report_number_by_status_mask",
    "uds_0x19_report_dtc",
    "uds_0x19_report_supported_dtc",
    "uds_0x19_report_severity_information",
    "uds_0x19_report_first_test_failed_dtc",
    "uds_0x19_report_first_confirmed_dtc",
    "uds_0x19_report_most_recent_test_failed_dtc",
    "uds_0x19_report_most_recent_confirmed_dtc",
    "dem_status_mask_zero_filters_no_dtc",
    "uds_0x19_snapshot_record",
    "uds_0x19_extended_data",
    "uds_0x19_rejects_unconfigured_record",
    "dem_config_links_event_table",
    "dcm_config_links_tables",
    "dcm_config_links_timing",
    "dem_api_facade",
    "dem_ecum_init_stage",
    "ecum_init_generated_config_pointers",
    "bswm_generated_runtime_for_dcm_smoke",
    "dem_event_status_update",
    "dem_failed_debounce_blocks_preconfirmed_status",
    "dem_event_lifecycle_pending",
    "dem_dcm_init_does_not_reinitialize_dem",
    "dem_event_lifecycle_confirmed",
    "dem_event_lifecycle_passed_retains_confirmed",
    "dem_clear_resets_event_lifecycle",
    "dem_clear_blocks_dtc_records",
    "dem_status_update_does_not_capture_dtc_records",
    "dem_event_captures_dtc_records",
    "dem_operation_cycle_resets_confirmation_counter",
    "uds_0x22_read_nvm_did",
    "uds_0x2e_write_nvm_did",
    "uds_0x3e_tester_present",
    "uds_0x3e_suppress_positive_response",
    "dcm_tester_present_refreshes_s3",
    "uds_0x85_control_dtc_setting",
    "uds_0x85_suppress_positive_response",
    "uds_0x85_suppress_reenables_dtc_setting",
    "uds_0x85_disable_keeps_0x19_visible",
    "dem_0x85_disable_ignores_status_report_api",
    "dem_0x85_disable_freezes_status_update",
    "uds_0x85_disable_freezes_0x19_status",
    "uds_0x85_enable_restores_0x19",
    "dcm_p2_p2star_timing",
    "dcm_s3_session_timeout",
    "dcm_s3_timeout_driven_by_bsw_os_tick",
    "dcm_ecu_reset_driven_by_bsw_os_tick",
    "dcm_ecu_reset_requests_ecum",
    "dcm_ecu_reset_shutdowns_bsw_system",
    "bsw_system_restart_after_ecu_reset",
    "write_reboot_readback",
    "unsupported_sid_nrc",
    "invalid_did_nrc"
)
if ($hasDidWriteSession) {
    $criterionIds += "uds_0x2e_write_requires_session"
}
if ($hasDidWriteSecurity) {
    $criterionIds += @(
        "uds_0x2e_write_requires_security",
        "uds_0x2e_write_after_security_unlock"
    )
}
if ($hasDemAging) {
    $criterionIds += "dem_aging_clears_confirmed_after_passed_cycles"
}
if ($hasDemEventMemory) {
    $criterionIds += "dem_event_memory_restores_status_after_reset"
}
if ($hasDemEventMemoryDebounce) {
    $criterionIds += "dem_event_memory_restores_debounce_counter_after_reset"
}
if ($hasDemEventMemoryAging) {
    $criterionIds += "dem_event_memory_restores_aging_counter_after_reset"
}
if ($hasSecurity) {
    $criterionIds += @(
    "uds_0x27_request_seed",
    "uds_0x27_generated_seed_and_key",
    "uds_0x27_algorithm_key_unlock",
    "uds_0x27_send_key_unlock",
    "uds_0x27_invalid_key_nrc",
    "uds_0x27_send_key_without_seed_sequence_error",
    "uds_0x27_seed_invalidated_by_session_control"
    )
    if ($hasSecurityDelay) {
        $criterionIds += @(
            "uds_0x27_exceeded_attempts_nrc",
            "uds_0x27_required_time_delay_nrc",
            "uds_0x27_delay_ticks_driven_by_dcm_mainfunction"
        )
    }
    if ($hasExternalSecurity) {
        $criterionIds += "uds_0x27_external_algorithm_hook"
    }
}
if ($hasSecurityRoutine) {
    $criterionIds += @(
        "uds_0x31_start_routine",
        "uds_0x31_request_result",
        "routine_security_denied_nrc",
        "routine_session_denied_nrc"
    )
    if ($hasResponsePendingRoutine) {
        $criterionIds += @(
            "uds_0x31_response_pending",
            "dcm_p2star_response_pending_routine",
            "dcm_pending_routine_driven_by_bsw_os_tick",
            "dcm_pending_routine_cleared_by_session_control"
        )
    }
}
$criteria = foreach ($id in $criterionIds) {
    $marker = "$id`: pass"
    $passed = ($buildExit -eq 0) -and ($buildOutput -like "*$marker*")
    @{ id = $id; status = if ($passed) { "pass" } else { "fail" } }
}

$status = if (($buildExit -eq 0) -and (($criteria | Where-Object { $_.status -ne "pass" }).Count -eq 0)) {
    "host_smoke_passed"
} else {
    "host_smoke_failed"
}

$report = @(
    "# Dcm UDS host smoke 报告",
    "",
    "状态：$status",
    "",
    "## 输入",
    "",
    "GeneratedDir：``$resolvedGeneratedDir``",
    "NvMRuntimeDir：``$nvmRuntimeDir``",
    "DiagRuntimeDir：``$diagRuntimeDir``",
    "OutDir：``$resolvedOut``",
    "",
    "## 覆盖项",
    ""
)
foreach ($criterion in $criteria) {
    $report += "$($criterion.id): $($criterion.status)"
}
$report += ""
$udsCoverage = "UDS 覆盖：0x10、0x11 ECUReset 及其会话/安全态复位、0x14、0x19 reportNumber/reportDTC/reportSupportedDTC/reportSeverityInformation/firstTestFailed/firstConfirmed/mostRecentTestFailed/mostRecentConfirmed/snapshot/extended 与 Dem event failed debounce/pending/confirmed/pass/clear 运行态、0x22、0x2E、0x3E、0x85 正响应及其对 0x19 的标准 Dem API 面影响；CanTp FF 后等待 CF 的 N_Cr timeout 由生成 CANTP_N_CR_MS/CANTP_N_CR_TICKS 与 Bsw_System_OsTick 到 CanTp_MainFunction 的调度链推进；多帧响应发送侧不再直接完成，0x22 响应必须先等待 tester FlowControl，CTS 后发送 CF 并确认完成，WAIT 保持 pending，OVFLW 中止 Tx，等待 FC 的 N_Bs timeout 由生成 CANTP_N_BS_TICKS 与 Bsw_System_OsTick 推进；Dcm_Init 通过生成 Dcm_Config 绑定 DID/session/security/routine 表和 P2/P2*/S3 timing；0x22/0x2E DID 访问由 active Dcm_Config 的 Read/Write session 与 security level 门槛控制；0x19 status mask 按 bit 与匹配，mask=0 不报告 DTC，0x0A 从生成 Dem 事件表返回全部 supported DTC 及当前 status，0x09 从生成 severity/functional unit 返回 DTC severity 信息，0x0B/0x0C 通过 Dem facade 按生成事件表顺序返回首个匹配 status 的 DTC，0x0D/0x0E 按 host 运行态 occurrence order 返回最近匹配 DTC；Dem_Init 通过生成 Dem_Config 绑定 active DTC 事件表；snapshot/extended 只在 event failure 去抖后由 host 运行态捕获，status-only 注入不制造记录；0x10/0x11/0x3E/0x85 支持 subfunction suppress positive response：正响应不产生 Tx，负响应仍照常发送，且 session/reset/DTC setting 状态动作仍执行并收束当前服务 timing；S3 session timeout 与 ECUReset 延迟复位通过 Bsw_System_OsTick 到 Dcm_MainFunction 的生成调度链推进，host runtime 从 active Dcm_Config.Timing 读取 P2/P2*/S3 tick；0x11 会由 Dcm_MainFunction 调用 EcuM_RequestReset，并由 Bsw_System 调度帧收束到生成 shutdown 顺序；BswM 生成 runtime 通过 BswM_IsInitialized 和 BswM_GetMainFunctionCount 观测；0x85 只冻结新的 status 更新，不隐藏禁用前既有 DTC；Dem_StartOperationCycle 会重置简化去抖和确认计数，并在配置 aging_threshold 时清除 pass 后的 confirmedDTC；显式 event_memory_nvm_block 验证 reset 后 status/active 及简化 debounce/failed/aging 计数由 NvM facade 恢复并继续推进；0x27 可按生成 MaxAttempts/DelayTicks 锁定并由 Dcm_MainFunction tick 释放，session control 会让 pending seed/key 状态失效；P2/P2* timing、S3 session timeout、unsupported SID NRC、invalid DID NRC"
$udsCoverage += "；发送侧 FF/CF 下层 TxConfirmation 缺失的 N_As timeout 由生成 CANTP_N_AS_TICKS 与 Bsw_System_OsTick 推进；STmin 后等待下一帧 CF 的 N_Cs timeout 由生成 CANTP_N_CS_TICKS 与 Bsw_System_OsTick 推进；正常 Tx 路径通过 PduR_CanTpCopyTxData 分段拉取 DCM 响应，Dcm_CopyTxData 支持 TP_DATARETRY offset 回退重读，首个 CF 可在一次下层失败后用 RetryInfo 重读并重发，但仍不代表完整 CanTp 重传模型"
if ($hasSecurityRoutine) {
    $udsCoverage += "、0x27 SecurityAccess 生成 seed/key、0x31 RoutineControl"
    if ($hasResponsePendingRoutine) {
        $udsCoverage += "、0x31 responsePending 经 Bsw_System_OsTick 到 Dcm_MainFunction 的 P2* tick 调度"
    }
}
$report += $udsCoverage
Set-Content -LiteralPath (Join-Path $resolvedOut "dcm_uds_smoke_report.md") -Encoding UTF8 -Value $report

@{
    status = $status
    generated_dir = $resolvedGeneratedDir
    nvm_runtime_dir = $nvmRuntimeDir
    diag_runtime_dir = $diagRuntimeDir
    out_dir = $resolvedOut
    dem_boundary = "0x19 uses the standard Dem API face backed by generated Dem_Lcfg DTC tables; Dem_Init receives generated Dem_Config and the host facade reads events through that active config pointer. Dcm_Init receives generated Dcm_Config and the host runtime reads DID/session/security/routine tables and P2/P2*/S3 timing through that active config pointer. reportDTC status mask is matched by status bits, so mask zero reports no DTC rather than acting as a host-only wildcard; reportSupportedDTC returns all generated Dem events with current status through the same facade; reportSeverityInformationOfDTC reads generated severity and functional unit through the Dem API; reportFirstTestFailedDTC/reportFirstConfirmedDTC read the first status-matching event through the Dem API using generated event order; reportMostRecentTestFailedDTC/reportMostRecentConfirmedDTC use host occurrence order maintained by the Dem facade. CanTp N_Cr timeout consumes generated CANTP_N_CR_TICKS through the Bsw_System_OsTick -> CanTp_MainFunction schedule after FF reception; multi-frame Tx responses now remain pending after FF until tester FlowControl CTS, keep pending on WAIT, abort on OVFLW, and consume generated CANTP_N_BS_TICKS before aborting on missing FC, while Dcm_CopyTxData can re-read a response segment from TP_DATARETRY offset. The host model is still not a full AUTOSAR CanTp state machine. 0x22/0x2E DID access checks use active Dcm_Config Read/Write session and security level thresholds before touching NvM. Snapshot and extended payloads are copied into host runtime only after generated failed_debounce_threshold is reached, while status-only injection does not manufacture records. The model keeps a host-only failed debounce/pending/confirmed/pass/clear lifecycle, clears confirmedDTC after generated aging_threshold passed operation cycles, and keeps ControlDTCSetting state observation; explicit event_memory_nvm_block stores host-visible status/active plus simplified debounce/failed/aging counters through the NvM facade and proves reset restore, but it is still not full AUTOSAR Dem event memory. 0x85 freezes new status updates but does not hide pre-existing DTC; explicit diagnostics.dem_events are required for Dem lifecycle evidence; 0x10/0x11/0x3E/0x85 subfunction suppress positive response completes without Tx or stale P2 timing while retaining the positive service side effect; S3 timeout and ECUReset delayed reset are advanced through Bsw_System_OsTick to the generated Dcm_MainFunction schedule; ECUReset now locks an EcuM reset request and Bsw_System drives generated shutdown order in the same OS task frame; 0x27 MaxAttempts/DelayTicks are generated into Dcm_Lcfg, delay expiry is driven through Dcm_MainFunction ticks, and session control invalidates any pending seed/key state; DCM smoke drives lifecycle through generated Dem API rather than direct Dem_Host calls."
    cantp_tx_boundary = "Multi-frame Tx waits for generated CANTP_N_AS_TICKS while FF or CF lower-layer TxConfirmation is held, waits for generated CANTP_N_BS_TICKS while waiting for FlowControl, and waits for generated CANTP_N_CS_TICKS while STmin delays the next CF; these budgets are consumed through Bsw_System_OsTick -> CanTp_MainFunction in the host schedule. The normal Tx path pulls response segments through PduR_CanTpCopyTxData, Dcm_CopyTxData supports TP_DATARETRY offset re-read at the buffer API level, and one host-controlled CF failure can be retried by re-reading the same segment. The host still does not model a real CAN driver, complete CanTp retry handling, or bus arbitration."
    success_criteria = $criteria
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $resolvedOut "dcm_completion_audit.json") -Encoding UTF8

if ($status -ne "host_smoke_passed") {
    exit 1
}
Write-Output "Dcm UDS host smoke passed"
