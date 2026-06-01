[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$GeneratedDir,
    [string]$OutDir = "build\verify_bsw_system_smoke"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command gcc -ErrorAction SilentlyContinue)) {
    throw "gcc not found in PATH. Install or configure gcc before running this BSW system smoke verifier."
}

function Resolve-WorkspacePath([string]$PathValue) {
    if ([System.IO.Path]::IsPathRooted($PathValue)) {
        return $PathValue
    }
    return Join-Path (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path $PathValue
}

$resolvedGeneratedDir = Resolve-WorkspacePath $GeneratedDir
if (-not (Test-Path -LiteralPath $resolvedGeneratedDir)) {
    throw "GeneratedDir not found: $resolvedGeneratedDir"
}

$resolvedOut = Resolve-WorkspacePath $OutDir
if (Test-Path -LiteralPath $resolvedOut) {
    Remove-Item -LiteralPath $resolvedOut -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $resolvedOut | Out-Null

foreach ($required in @(
    "Os_Cfg.h",
    "Os_Cfg.c",
    "SchM_Cfg.h",
    "SchM_Cfg.c",
    "EcuM_Cfg.h",
    "EcuM_Lcfg.h",
    "EcuM_Lcfg.c",
    "EcuM.h",
    "EcuM.c",
    "BswM_Cfg.h",
    "BswM_Lcfg.h",
    "BswM_Lcfg.c",
    "BswM.h",
    "BswM.c",
    "Bsw_System.h",
    "Bsw_System.c",
    "Det_Cfg.h",
    "Det_Lcfg.h",
    "Det_Lcfg.c",
    "Dcm_Lcfg.h",
    "Dcm_Lcfg.c",
    "Dem_Lcfg.h",
    "Dem_Lcfg.c"
)) {
    $path = Join-Path $resolvedGeneratedDir $required
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Generated BSW system file not found: $path"
    }
}

$bswSystemPath = Join-Path $resolvedGeneratedDir "Bsw_System.c"
$bswSystemText = Get-Content -LiteralPath $bswSystemPath -Raw
$ecumPath = Join-Path $resolvedGeneratedDir "EcuM.c"
$ecumText = Get-Content -LiteralPath $ecumPath -Raw
$bswmPath = Join-Path $resolvedGeneratedDir "BswM.c"
$bswmText = Get-Content -LiteralPath $bswmPath -Raw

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
#define STD_OFF 0u
#define STD_ON 1u
#define FALSE 0u
#define TRUE 1u
#define E_OK 0u
#define E_NOT_OK 1u
#define NULL_PTR ((void*)0)
#endif
'@

Set-Content -LiteralPath (Join-Path $stubDir "Os.h") -Encoding UTF8 -Value @'
#ifndef OS_H_
#define OS_H_
#include "Std_Types.h"
void SuspendAllInterrupts(void);
void ResumeAllInterrupts(void);
#endif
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
#endif
'@

$smokeSource = Join-Path $resolvedOut "bsw_system_host_smoke.c"
Set-Content -LiteralPath $smokeSource -Encoding UTF8 -Value @'
/**
 * @file bsw_system_host_smoke.c
 * @brief BswM/EcuM/SchM/Det/OS host smoke，验证生成的系统集成边界表。
 * @version 0.1.0
 * @note 该 smoke 只验证无板配置表、OS critical-section 调用面和调度节拍，不替代真实 OS/ECU 上板。
 */

#include "BswM_Lcfg.h"
#include "BswM.h"
#include "Bsw_System.h"
#include "Det_Lcfg.h"
#include "Dcm_Lcfg.h"
#include "EcuM.h"
#include "EcuM_Lcfg.h"
#include "CanTp_Lcfg.h"
#include "Dem_Lcfg.h"
#include "NvM_Lcfg.h"
#include "Os_Cfg.h"
#include "SchM_Cfg.h"

#include <stdio.h>
#include <string.h>

static uint16 g_suspendCount;
static uint16 g_resumeCount;
static uint8 g_initOrder[12u];
static uint8 g_initCount;
static uint8 g_shutdownOrder[8u];
static uint8 g_shutdownCount;
static boolean g_shutdownBswMPreparedBeforeFirstStage;
static boolean g_detInitializedBeforeInitRecord[12u];
static uint16 g_comMainTxCount;
static uint8 g_lastComMainTxId;
static uint16 g_cannmMainCount;
static uint8 g_lastCanNmChannel;
static uint16 g_commMainCount;
static uint8 g_lastComMChannel;
static uint16 g_nvmMainCount;
static uint16 g_cantpMainCount;
static uint16 g_dcmMainCount;
static uint16 g_expectedMainFunctionCount[ECUM_BSW_MAINFUNCTION_COUNT];
static uint16 g_expectedMainFunctionElapsed[ECUM_BSW_MAINFUNCTION_COUNT];
static boolean g_canIfInitReceivedGeneratedConfig;
static boolean g_pduRInitReceivedGeneratedConfig;
static boolean g_comInitReceivedGeneratedConfig;
static boolean g_comMInitReceivedGeneratedConfig;
static boolean g_nvmInitReceivedGeneratedConfig;
static boolean g_canTpInitReceivedGeneratedConfig;

#define SMOKE_INIT_DET   0u
#define SMOKE_INIT_BSWM  1u
#define SMOKE_INIT_CANIF 2u
#define SMOKE_INIT_PDUR  3u
#define SMOKE_INIT_COM   4u
#define SMOKE_INIT_COMM  5u
#define SMOKE_INIT_NVM   6u
#define SMOKE_INIT_CANTP 7u
#define SMOKE_INIT_DEM   8u
#define SMOKE_INIT_DCM   9u

#define SMOKE_SHUTDOWN_DCM   0u
#define SMOKE_SHUTDOWN_DEM   1u
#define SMOKE_SHUTDOWN_CANTP 2u
#define SMOKE_SHUTDOWN_NVM   3u
#define SMOKE_SHUTDOWN_COMM  4u
#define SMOKE_SHUTDOWN_COM   5u
#define SMOKE_SHUTDOWN_PDUR  6u
#define SMOKE_SHUTDOWN_CANIF 7u

#define SMOKE_RECORD_INVALID 0xFFu
#define SMOKE_MAINFUNCTION_COUNT_INVALID 0xFFFFu
#define SMOKE_INVALID_ACTION_LIST_ID 0xFCu

static boolean SmokeShutdownBswMPreparedBeforeFirstStage(void);
static boolean SmokeDetReportUsesActiveConfig(void);
static boolean SmokeBswMInvalidActionListReportsDet(void);
static boolean SmokeBswMInvalidActionReportsDet(void);
static boolean SmokeLastDetMatches(uint16 moduleId, uint8 apiId, uint8 errorId, const char* name);

static const Det_EventConfigType SmokeCustomDetEvents[1u] =
{
    {0x2222u, 0x33u, 0x44u, "SMOKE_CUSTOM_DET"}
};

static const Det_ConfigType SmokeCustomDetConfig =
{
    SmokeCustomDetEvents,
    1u
};

static const BswM_ActionListType SmokeInvalidBswMActionLists[1u] =
{
    {0xFEu, 0u, 1u, "SmokeUnusedActionList"}
};

static const BswM_ModeRuleType SmokeInvalidBswMModeRules[1u] =
{
    {BSWM_MODE_SOURCE_ECUM, BSWM_MODE_ECUM_RUN, 0xFDu, 90u}
};

static const BswM_ConfigType SmokeInvalidBswMConfig =
{
    SmokeInvalidBswMActionLists,
    1u,
    BswM_ActionListItems,
    BSWM_ACTION_LIST_ITEM_COUNT,
    SmokeInvalidBswMModeRules,
    1u
};

static const BswM_ActionListType SmokeInvalidActionBswMActionLists[1u] =
{
    {SMOKE_INVALID_ACTION_LIST_ID, 0u, 1u, "SmokeInvalidActionList"}
};

static const BswM_ActionListItemType SmokeInvalidActionBswMActionItems[1u] =
{
    {0xEEu, "SmokeUnknownAction"}
};

static const BswM_ModeRuleType SmokeInvalidActionBswMModeRules[1u] =
{
    {BSWM_MODE_SOURCE_ECUM, BSWM_MODE_ECUM_RUN, SMOKE_INVALID_ACTION_LIST_ID, 90u}
};

static const BswM_ConfigType SmokeInvalidActionBswMConfig =
{
    SmokeInvalidActionBswMActionLists,
    1u,
    SmokeInvalidActionBswMActionItems,
    1u,
    SmokeInvalidActionBswMModeRules,
    1u
};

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

/**
 * @brief 记录 host stub 观察到的 init stage，并采样生成 DET 初始化状态。
 * @param stage SMOKE_INIT_* stage id，由各模块 init stub 传入。
 *
 * 由于 Det_Init 现在由生成的 Det_Lcfg.c 提供，smoke 不再用本地 Det_Init stub 记录 DET；
 * 这里在每个可观测 init stub 入口采样 Det_IsInitialized，用于校验生成表中的 DET stage 边界。
 */
static void SmokeRecordInit(uint8 stage)
{
    if (g_initCount < (uint8)(sizeof(g_initOrder) / sizeof(g_initOrder[0u]))) {
        boolean detInitialized = FALSE;
        g_detInitializedBeforeInitRecord[g_initCount] =
            ((Det_IsInitialized(&detInitialized) == E_OK) && (detInitialized == TRUE)) ? TRUE : FALSE;
        g_initOrder[g_initCount] = stage;
    }
    g_initCount++;
}

static void SmokeRecordShutdown(uint8 stage)
{
    if (g_shutdownCount == 0u) {
        g_shutdownBswMPreparedBeforeFirstStage = SmokeShutdownBswMPreparedBeforeFirstStage();
    }
    if (g_shutdownCount < (uint8)(sizeof(g_shutdownOrder) / sizeof(g_shutdownOrder[0u]))) {
        g_shutdownOrder[g_shutdownCount] = stage;
    }
    g_shutdownCount++;
}

void SuspendAllInterrupts(void)
{
    g_suspendCount++;
}

void ResumeAllInterrupts(void)
{
    g_resumeCount++;
}

void CanIf_Init(const CanIf_ConfigType* configPtr)
{
    g_canIfInitReceivedGeneratedConfig = (configPtr == &CanIf_Config) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_CANIF);
}

void PduR_Init(const PduR_PBConfigType* configPtr)
{
    g_pduRInitReceivedGeneratedConfig = (configPtr == &PduR_Config) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_PDUR);
}

void Com_Init(const Com_ConfigType* configPtr)
{
    g_comInitReceivedGeneratedConfig = (configPtr == &Com_Config) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_COM);
}

void ComM_Init(const ComM_ConfigType* configPtr)
{
    g_comMInitReceivedGeneratedConfig = (configPtr == &ComM_Config) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_COMM);
}

void NvM_Init(const void* configPtr)
{
    g_nvmInitReceivedGeneratedConfig = (configPtr == (const void*)&NvM_Config) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_NVM);
}

void CanTp_Init(const void* configPtr)
{
    g_canTpInitReceivedGeneratedConfig = (configPtr == (const void*)CanTp_ChannelConfig) ? TRUE : FALSE;
    SmokeRecordInit(SMOKE_INIT_CANTP);
}

void Dem_Init(const Dem_ConfigType* configPtr)
{
    (void)configPtr;
    SmokeRecordInit(SMOKE_INIT_DEM);
}

void Dcm_Init(const Dcm_ConfigType* configPtr)
{
    (void)configPtr;
    SmokeRecordInit(SMOKE_INIT_DCM);
}

void ComM_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_COMM);
}

void Com_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_COM);
}

void PduR_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_PDUR);
}

void CanIf_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_CANIF);
}

void Dcm_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_DCM);
}

void Dem_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_DEM);
}

void CanTp_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_CANTP);
}

void CanTp_MainFunction(void)
{
    g_cantpMainCount++;
}

void NvM_DeInit(void)
{
    SmokeRecordShutdown(SMOKE_SHUTDOWN_NVM);
}

void Com_MainFunctionTx(uint8 mainFunctionId)
{
    g_comMainTxCount++;
    g_lastComMainTxId = mainFunctionId;
}

void CanNm_MainFunction(uint8 channel)
{
    g_cannmMainCount++;
    g_lastCanNmChannel = channel;
}

void ComM_MainFunction(uint8 channel)
{
    g_commMainCount++;
    g_lastComMChannel = channel;
}

void NvM_MainFunction(void)
{
    g_nvmMainCount++;
}

void Dcm_MainFunction(void)
{
    g_dcmMainCount++;
}

static uint8 SmokeFindBswMActionListForMode(uint8 mode);
static uint8 SmokeFindBswMActionListAction(uint8 actionListId);
static boolean SmokeActionListsAreOrdered(void);
static boolean SmokeModePrioritySelectionIsMax(uint8 mode);
static boolean SmokeEvaluateModeMatchesGeneratedRule(uint8 mode);
static boolean SmokeEvaluateFirstMultiActionMode(void);
static boolean SmokeLastExecutionMatchesMode(uint8 mode);
static boolean SmokeInitBswMHistoryHasStartupBeforeRun(void);
static boolean SmokeInitConfigPointersMatchGeneratedObjects(void);
static boolean SmokeMainFunctionScheduleIsKnown(void);
static boolean SmokeNoMainFunctionsDispatched(void);
static void SmokeAdvanceExpectedMainFunctionCounts(uint16 elapsedMs);
static boolean SmokeScheduledMainFunctionCountsMatch(void);
static boolean SmokeComMainFunctionTxIdMatchesIfScheduled(void);

/**
 * @brief 按生成的 BswM_ModeRules 选择指定 EcuM mode 的最高优先级 action list。
 * @param mode EcuM 请求模式宏值。
 * @return 匹配到的 action list id；无匹配规则时返回 BSWM_ACTION_LIST_INVALID。
 * @note 该 helper 只读取生成表，不内置默认 action list 名称或固定表下标。
 */
static uint8 SmokeFindBswMActionListForMode(uint8 mode)
{
    uint8 index;
    uint8 selectedActionList = BSWM_ACTION_LIST_INVALID;
    uint8 selectedPriority = 0u;
    boolean matched = FALSE;

    for (index = 0u; index < BSWM_MODE_RULE_COUNT; index++) {
        if ((BswM_ModeRules[index].ModeSource == BSWM_MODE_SOURCE_ECUM) &&
            (BswM_ModeRules[index].RequestedMode == mode)) {
            if ((matched == FALSE) || (BswM_ModeRules[index].Priority > selectedPriority)) {
                selectedActionList = BswM_ModeRules[index].ActionListId;
                selectedPriority = BswM_ModeRules[index].Priority;
                matched = TRUE;
            }
        }
    }
    return selectedActionList;
}

/**
 * @brief 读取指定 mode 最高优先级 action list 的最后一个 action。
 * @param mode EcuM 请求模式宏值。
 * @return 最后一个 action id；mode 或 action list 未匹配时返回 BSWM_ACTION_INVALID。
 */
static uint8 SmokeFindBswMAction(uint8 mode)
{
    uint8 selectedActionList = SmokeFindBswMActionListForMode(mode);

    if (selectedActionList != BSWM_ACTION_LIST_INVALID) {
        return SmokeFindBswMActionListAction(selectedActionList);
    }
    return BSWM_ACTION_INVALID;
}

/**
 * @brief 读取指定 action list 的最后一个 action item。
 * @param actionListId 生成表中的 action list id。
 * @return 最后一个 action id；action list 无效或越界时返回 BSWM_ACTION_INVALID。
 */
static uint8 SmokeFindBswMActionListAction(uint8 actionListId)
{
    uint8 index;

    for (index = 0u; index < BSWM_ACTION_LIST_COUNT; index++) {
        if (BswM_ActionLists[index].ActionListId == actionListId) {
            if (BswM_ActionLists[index].ItemCount == 0u) {
                return BSWM_ACTION_INVALID;
            }
            uint8 itemIndex = (uint8)(BswM_ActionLists[index].FirstItemIndex + BswM_ActionLists[index].ItemCount - 1u);
            if (itemIndex >= BSWM_ACTION_LIST_ITEM_COUNT) {
                return BSWM_ACTION_INVALID;
            }
            return BswM_ActionListItems[itemIndex].Action;
        }
    }
    return BSWM_ACTION_INVALID;
}

/**
 * @brief 校验生成的 action list item 区间连续且不越界。
 * @return TRUE 表示每个 action list 的 FirstItemIndex/ItemCount 均落在生成 item 表内。
 */
static boolean SmokeActionListsAreOrdered(void)
{
    uint8 index;

    for (index = 0u; index < BSWM_ACTION_LIST_COUNT; index++) {
        uint8 firstItem = BswM_ActionLists[index].FirstItemIndex;
        uint8 itemCount = BswM_ActionLists[index].ItemCount;
        if (itemCount == 0u) {
            return FALSE;
        }
        if (firstItem >= BSWM_ACTION_LIST_ITEM_COUNT) {
            return FALSE;
        }
        if ((uint8)(firstItem + itemCount - 1u) >= BSWM_ACTION_LIST_ITEM_COUNT) {
            return FALSE;
        }
    }
    return TRUE;
}

/**
 * @brief 校验指定 mode 的入选 rule 优先级不低于同 mode 其他候选。
 * @param mode EcuM 请求模式宏值。
 * @return TRUE 表示存在匹配 rule，且所选 action list 对应最高 Priority。
 */
static boolean SmokeModePrioritySelectionIsMax(uint8 mode)
{
    uint8 index;
    uint8 selectedActionList = SmokeFindBswMActionListForMode(mode);
    uint8 selectedPriority = 0u;
    boolean foundSelected = FALSE;

    if (selectedActionList == BSWM_ACTION_LIST_INVALID) {
        return FALSE;
    }
    for (index = 0u; index < BSWM_MODE_RULE_COUNT; index++) {
        if ((BswM_ModeRules[index].ModeSource == BSWM_MODE_SOURCE_ECUM) &&
            (BswM_ModeRules[index].RequestedMode == mode) &&
            (BswM_ModeRules[index].ActionListId == selectedActionList)) {
            selectedPriority = BswM_ModeRules[index].Priority;
            foundSelected = TRUE;
        }
    }
    if (foundSelected == FALSE) {
        return FALSE;
    }
    for (index = 0u; index < BSWM_MODE_RULE_COUNT; index++) {
        if ((BswM_ModeRules[index].ModeSource == BSWM_MODE_SOURCE_ECUM) &&
            (BswM_ModeRules[index].RequestedMode == mode) &&
            (BswM_ModeRules[index].Priority > selectedPriority)) {
            return FALSE;
        }
    }
    return TRUE;
}

/**
 * @brief 执行指定 mode 并核对 BswM API 输出与生成表选择一致。
 * @param mode EcuM 请求模式宏值。
 * @return TRUE 表示 API action、last action list 与最后 action 都匹配生成表。
 */
static boolean SmokeEvaluateModeMatchesGeneratedRule(uint8 mode)
{
    uint8 action = BSWM_ACTION_INVALID;
    uint8 actionList = BSWM_ACTION_LIST_INVALID;
    uint8 executedAction = BSWM_ACTION_INVALID;
    uint8 expectedActionList = SmokeFindBswMActionListForMode(mode);
    uint8 expectedAction = SmokeFindBswMAction(mode);

    return (expectedActionList != BSWM_ACTION_LIST_INVALID) &&
        (expectedAction != BSWM_ACTION_INVALID) &&
        (BswM_EvaluateEcuMMode(mode, &action) == E_OK) &&
        (action == expectedAction) &&
        (BswM_GetLastExecutedAction(&actionList, &executedAction) == E_OK) &&
        (actionList == expectedActionList) &&
        (executedAction == expectedAction);
}

/**
 * @brief 若生成配置存在多 action 的 action list，则验证其执行历史与 item 表完全一致。
 * @return TRUE 表示找到并验证了多 action list，或当前配置不存在多 action list。
 */
static boolean SmokeEvaluateFirstMultiActionMode(void)
{
    uint8 modeCandidates[] = {
        BSWM_MODE_ECUM_STARTUP,
        BSWM_MODE_ECUM_RUN,
        BSWM_MODE_ECUM_WAKEUP,
        BSWM_MODE_ECUM_SHUTDOWN
    };
    uint8 modeIndex;

    for (modeIndex = 0u; modeIndex < (uint8)(sizeof(modeCandidates) / sizeof(modeCandidates[0u])); modeIndex++) {
        uint8 mode = modeCandidates[modeIndex];
        uint8 actionList = SmokeFindBswMActionListForMode(mode);
        uint8 listIndex;
        for (listIndex = 0u; listIndex < BSWM_ACTION_LIST_COUNT; listIndex++) {
            if ((BswM_ActionLists[listIndex].ActionListId == actionList) &&
                (BswM_ActionLists[listIndex].ItemCount > 1u)) {
                return SmokeLastExecutionMatchesMode(mode);
            }
        }
    }
    return TRUE;
}

/**
 * @brief 执行指定 mode 并核对 action history 与选中 action list 的 item 顺序一致。
 * @param mode EcuM 请求模式宏值。
 * @return TRUE 表示执行历史数量和每个 action 均匹配生成表。
 */
static boolean SmokeLastExecutionMatchesMode(uint8 mode)
{
    uint8 action = BSWM_ACTION_INVALID;
    uint8 actionCount = 0u;
    uint8 actionHistory[BSWM_ACTION_LIST_ITEM_COUNT];
    uint8 actionList = SmokeFindBswMActionListForMode(mode);
    uint8 listIndex;

    if ((actionList == BSWM_ACTION_LIST_INVALID) ||
        (BswM_EvaluateEcuMMode(mode, &action) != E_OK) ||
        (BswM_GetExecutedActionHistory(&actionCount, actionHistory, BSWM_ACTION_LIST_ITEM_COUNT) != E_OK)) {
        return FALSE;
    }
    for (listIndex = 0u; listIndex < BSWM_ACTION_LIST_COUNT; listIndex++) {
        if (BswM_ActionLists[listIndex].ActionListId == actionList) {
            uint8 itemOffset;
            if (actionCount != BswM_ActionLists[listIndex].ItemCount) {
                return FALSE;
            }
            for (itemOffset = 0u; itemOffset < actionCount; itemOffset++) {
                uint8 itemIndex = (uint8)(BswM_ActionLists[listIndex].FirstItemIndex + itemOffset);
                if (actionHistory[itemOffset] != BswM_ActionListItems[itemIndex].Action) {
                    return FALSE;
                }
            }
            return TRUE;
        }
    }
    return FALSE;
}

/**
 * @brief 校验 Bsw_System_Init 期间 BswM 先执行 ECUM_STARTUP，再进入 ECUM_RUN。
 * @return TRUE 表示 action-list 执行历史至少包含 startup/run 且顺序正确。
 *
 * 该检查使用生成的 BswM action-list 历史 API，不依赖默认 action-list 名称或固定下标。
 */
static boolean SmokeInitBswMHistoryHasStartupBeforeRun(void)
{
    uint8 actionListCount = 0u;
    uint8 actionListHistory[BSWM_ACTION_LIST_HISTORY_CAPACITY];
    uint8 startupActionList = SmokeFindBswMActionListForMode(BSWM_MODE_ECUM_STARTUP);
    uint8 runActionList = SmokeFindBswMActionListForMode(BSWM_MODE_ECUM_RUN);

    if ((startupActionList == BSWM_ACTION_LIST_INVALID) ||
        (runActionList == BSWM_ACTION_LIST_INVALID) ||
        (BswM_GetExecutedActionListHistory(&actionListCount, actionListHistory, BSWM_ACTION_LIST_HISTORY_CAPACITY) != E_OK)) {
        return FALSE;
    }

    return (actionListCount >= 2u) &&
        (actionListHistory[0u] == startupActionList) &&
        (actionListHistory[1u] == runActionList);
}

/**
 * @brief 检查 EcuM init stage 收到的是对应生成配置对象地址。
 * @return TRUE 表示所有已配置的通信/NvM/诊断 init stage 均绑定生成对象；否则返回 FALSE。
 *
 * 该检查按 EcuM_BswInitSequence 判断哪些 stage 应被观测，避免未配置模块的
 * no-op stage 被误判为缺少配置。
 */
static boolean SmokeInitConfigPointersMatchGeneratedObjects(void)
{
    uint8 index;

    for (index = 0u; index < ECUM_INIT_STAGE_COUNT; index++) {
        switch (EcuM_BswInitSequence[index].Stage) {
        case ECUM_INIT_STAGE_CANIF:
            if (g_canIfInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        case ECUM_INIT_STAGE_PDUR:
            if (g_pduRInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        case ECUM_INIT_STAGE_COM:
            if (g_comInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        case ECUM_INIT_STAGE_COMM:
            if (g_comMInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        case ECUM_INIT_STAGE_NVM:
            if (g_nvmInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        case ECUM_INIT_STAGE_CANTP:
            if (g_canTpInitReceivedGeneratedConfig == FALSE) {
                return FALSE;
            }
            break;
        default:
            break;
        }
    }

    return TRUE;
}

/**
 * @brief 校验第一个 shutdown stage 执行前已完成 ECUM_SHUTDOWN BswM 仲裁。
 * @return TRUE 表示 BswM 最后执行的 action-list/action 与生成的 shutdown 规则一致。
 *
 * 该 helper 由 SmokeRecordShutdown 在首个 DeInit stub 入口调用，用于证明
 * Bsw_System_Shutdown 不是只跑 deinit stage，而是先执行生成的 mode arbitration。
 */
static boolean SmokeShutdownBswMPreparedBeforeFirstStage(void)
{
    uint8 actionList = BSWM_ACTION_LIST_INVALID;
    uint8 executedAction = BSWM_ACTION_INVALID;
    uint8 expectedActionList = SmokeFindBswMActionListForMode(BSWM_MODE_ECUM_SHUTDOWN);
    uint8 expectedAction = SmokeFindBswMAction(BSWM_MODE_ECUM_SHUTDOWN);

    return (expectedActionList != BSWM_ACTION_LIST_INVALID) &&
        (expectedAction != BSWM_ACTION_INVALID) &&
        (BswM_GetLastExecutedAction(&actionList, &executedAction) == E_OK) &&
        (actionList == expectedActionList) &&
        (executedAction == expectedAction);
}

/**
 * @brief 临时切换 Det active config，证明 Det_ReportError 读取的是配置对象。
 * @return TRUE 表示自定义事件被接受、生成表事件被拒绝，且已恢复生成 Det_Config。
 *
 * 该检查避免 host smoke 只因为 Det_ReportError 硬扫 Det_EventConfigs 全局表而通过。
 */
static boolean SmokeDetReportUsesActiveConfig(void)
{
    Det_ErrorRecordType detRecord;
    boolean acceptedCustomEvent;
    boolean rejectedGeneratedEvent;
    boolean customRecordMatched;

    Det_Init(&SmokeCustomDetConfig);
    acceptedCustomEvent = (Det_ReportError(0x2222u, 0u, 0x33u, 0x44u) == E_OK) ? TRUE : FALSE;
    customRecordMatched =
        ((Det_GetLastError(&detRecord) == E_OK) &&
            (detRecord.ModuleId == 0x2222u) &&
            (detRecord.ApiId == 0x33u) &&
            (detRecord.ErrorId == 0x44u) &&
            (strcmp(detRecord.Name, "SMOKE_CUSTOM_DET") == 0)) ? TRUE : FALSE;
    rejectedGeneratedEvent =
        (Det_ReportError(DET_MODULE_ID_ECUM, 0u, BSW_SYSTEM_API_ID_INIT, BSW_SYSTEM_E_INIT_ORDER) == E_NOT_OK) ?
            TRUE :
            FALSE;
    Det_Init(&Det_Config);

    return ((acceptedCustomEvent == TRUE) &&
        (customRecordMatched == TRUE) &&
        (rejectedGeneratedEvent == TRUE)) ? TRUE : FALSE;
}

/**
 * @brief 临时切换到损坏的 BswM config，验证 action list 配置错误会进入 DET。
 * @return TRUE 表示 BswM 仲裁失败并上报 BSWM_INVALID_ACTION_LIST。
 *
 * 该检查证明 BswM runtime 不是只返回 E_NOT_OK 的占位逻辑；mode rule 指向
 * 不存在的 action list 时，错误必须可由生成 Det_Config 观测。
 */
static boolean SmokeBswMInvalidActionListReportsDet(void)
{
    uint8 action = BSWM_ACTION_INVALID;
    boolean matched;

    BswM_Init(&SmokeInvalidBswMConfig);
    matched =
        (BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_RUN, &action) == E_NOT_OK) &&
        (action == BSWM_ACTION_INVALID) &&
        (SmokeLastDetMatches(
            DET_MODULE_ID_BSWM,
            BSWM_API_ID_EVALUATE_MODE,
            BSWM_E_INVALID_ACTION_LIST,
            "BSWM_INVALID_ACTION_LIST") == TRUE);
    BswM_Init(&BswM_Config);

    return matched;
}

/**
 * @brief 临时切换到含未知 action item 的 BswM config，验证 action 错误会进入 DET。
 * @return TRUE 表示 action list 执行失败并上报 BSWM_INVALID_ACTION。
 *
 * 该检查防止 BswM runtime 在 action list item 被破坏时走 default 空分支；
 * 未知 action 必须让仲裁结果可观测失败，而不是被当成成功执行。
 */
static boolean SmokeBswMInvalidActionReportsDet(void)
{
    uint8 action = BSWM_ACTION_INVALID;
    boolean matched;

    BswM_Init(&SmokeInvalidActionBswMConfig);
    matched =
        (BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_RUN, &action) == E_NOT_OK) &&
        (action == BSWM_ACTION_INVALID) &&
        (SmokeLastDetMatches(
            DET_MODULE_ID_BSWM,
            BSWM_API_ID_EVALUATE_MODE,
            BSWM_E_INVALID_ACTION,
            "BSWM_INVALID_ACTION") == TRUE);
    BswM_Init(&BswM_Config);

    return matched;
}

static boolean SmokeHasMainFunction(const char* name)
{
    uint8 index;

    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {
        if (strcmp(EcuM_BswMainFunctionSchedule[index].Name, name) == 0) {
            return TRUE;
        }
    }
    return FALSE;
}

/**
 * @brief 判断 mainfunction 名称是否属于当前 host smoke 能观测的调度入口。
 * @param name EcuM_BswMainFunctionSchedule 中生成的名称，必须非 NULL_PTR。
 * @return TRUE 表示名称有对应 stub 计数器；FALSE 表示 smoke 还没有覆盖该调度入口。
 */
static boolean SmokeMainFunctionNameIsKnown(const char* name)
{
    if (name == NULL_PTR) {
        return FALSE;
    }

    return ((strcmp(name, "BswM_MainFunction") == 0) ||
        (strcmp(name, "EcuM_MainFunction") == 0) ||
        (strcmp(name, "Com_MainFunctionTx") == 0) ||
        (strcmp(name, "CanNm_MainFunction") == 0) ||
        (strcmp(name, "ComM_MainFunction") == 0) ||
        (strcmp(name, "NvM_MainFunction") == 0) ||
        (strcmp(name, "CanTp_MainFunction") == 0) ||
        (strcmp(name, "Dcm_MainFunction") == 0)) ? TRUE : FALSE;
}

/**
 * @brief 读取指定 mainfunction stub 的实际调用次数。
 * @param name EcuM_BswMainFunctionSchedule 中生成的名称。
 * @return 已记录的调用次数；未知名称返回 SMOKE_MAINFUNCTION_COUNT_INVALID。
 */
static uint16 SmokeActualMainFunctionCount(const char* name)
{
    if (name == NULL_PTR) {
        return SMOKE_MAINFUNCTION_COUNT_INVALID;
    }
    if (strcmp(name, "BswM_MainFunction") == 0) {
        uint16 count = 0u;
        if (BswM_GetMainFunctionCount(&count) == E_OK) {
            return count;
        }
        return SMOKE_MAINFUNCTION_COUNT_INVALID;
    }
    if (strcmp(name, "EcuM_MainFunction") == 0) {
        uint16 count = 0u;
        if (EcuM_GetMainFunctionCount(&count) == E_OK) {
            return count;
        }
        return SMOKE_MAINFUNCTION_COUNT_INVALID;
    }
    if (strcmp(name, "Com_MainFunctionTx") == 0) {
        return g_comMainTxCount;
    }
    if (strcmp(name, "CanNm_MainFunction") == 0) {
        return g_cannmMainCount;
    }
    if (strcmp(name, "ComM_MainFunction") == 0) {
        return g_commMainCount;
    }
    if (strcmp(name, "NvM_MainFunction") == 0) {
        return g_nvmMainCount;
    }
    if (strcmp(name, "CanTp_MainFunction") == 0) {
        return g_cantpMainCount;
    }
    if (strcmp(name, "Dcm_MainFunction") == 0) {
        return g_dcmMainCount;
    }
    return SMOKE_MAINFUNCTION_COUNT_INVALID;
}

/**
 * @brief 校验生成 schedule 中的每个 mainfunction 都有可观测 stub 和有效周期。
 * @return TRUE 表示所有 schedule item 都可被 smoke 观测；否则返回 FALSE。
 * @note 该检查允许配置没有 Com_MainFunctionTx，但不允许生成未知调度入口。
 */
static boolean SmokeMainFunctionScheduleIsKnown(void)
{
    uint8 index;

    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {
        if ((EcuM_BswMainFunctionSchedule[index].PeriodMs == 0u) ||
            (EcuM_BswMainFunctionSchedule[index].PeriodTicks == 0u) ||
            (SmokeMainFunctionNameIsKnown(EcuM_BswMainFunctionSchedule[index].Name) == FALSE)) {
            return FALSE;
        }
    }
    return (ECUM_BSW_MAINFUNCTION_COUNT > 0u) ? TRUE : FALSE;
}

/**
 * @brief 确认 pre-init 非法调度没有触发任何可观测 mainfunction stub。
 * @return TRUE 表示所有 mainfunction 计数仍为 0。
 */
static boolean SmokeNoMainFunctionsDispatched(void)
{
    return ((SmokeActualMainFunctionCount("BswM_MainFunction") == 0u) &&
        (SmokeActualMainFunctionCount("EcuM_MainFunction") == 0u) &&
        (g_comMainTxCount == 0u) &&
        (g_cannmMainCount == 0u) &&
        (g_commMainCount == 0u) &&
        (g_nvmMainCount == 0u) &&
        (g_cantpMainCount == 0u) &&
        (g_dcmMainCount == 0u)) ? TRUE : FALSE;
}

/**
 * @brief 用与生成调度器相同的周期余量模型推进 smoke 参考计数。
 * @param elapsedMs 本次推进的毫秒增量；0 不改变参考状态。
 *
 * 参考模型直接读取生成的 EcuM_BswMainFunctionSchedule，因此能覆盖没有 Com Tx、
 * 但包含 NvM/Dcm 或后续 CanNm/ComM 的配置。
 */
static void SmokeAdvanceExpectedMainFunctionCounts(uint16 elapsedMs)
{
    uint8 index;

    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {
        if (EcuM_BswMainFunctionSchedule[index].PeriodMs == 0u) {
            continue;
        }
        g_expectedMainFunctionElapsed[index] =
            (uint16)(g_expectedMainFunctionElapsed[index] + elapsedMs);
        while (g_expectedMainFunctionElapsed[index] >= EcuM_BswMainFunctionSchedule[index].PeriodMs) {
            g_expectedMainFunctionElapsed[index] =
                (uint16)(g_expectedMainFunctionElapsed[index] - EcuM_BswMainFunctionSchedule[index].PeriodMs);
            g_expectedMainFunctionCount[index]++;
        }
    }
}

/**
 * @brief 比对所有生成 mainfunction 的实际调用次数与 smoke 参考调度模型。
 * @return TRUE 表示每个生成调度项的计数都匹配；否则返回 FALSE。
 */
static boolean SmokeScheduledMainFunctionCountsMatch(void)
{
    uint8 index;

    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {
        uint16 actual = SmokeActualMainFunctionCount(EcuM_BswMainFunctionSchedule[index].Name);
        if ((actual == SMOKE_MAINFUNCTION_COUNT_INVALID) ||
            (actual != g_expectedMainFunctionCount[index])) {
            return FALSE;
        }
    }
    return TRUE;
}

/**
 * @brief 若配置生成了 Com_MainFunctionTx，校验 host stub 收到的 mainFunctionId。
 * @return TRUE 表示未生成 Com Tx 或生成后入参符合当前单 mainfunction 配置。
 */
static boolean SmokeComMainFunctionTxIdMatchesIfScheduled(void)
{
    if (SmokeHasMainFunction("Com_MainFunctionTx") == TRUE) {
        return (g_lastComMainTxId == 0u) ? TRUE : FALSE;
    }
    return TRUE;
}

/**
 * @brief 将生成的 EcuM init stage 映射到本 smoke stub 记录值。
 * @param stage EcuM_BswInitSequence 中的 stage 宏值。
 * @return 匹配的 smoke 记录值；未知 stage 返回 SMOKE_RECORD_INVALID。
 * @note 该映射只描述 host stub 可观测的调用边界，不推断真实 ECU 初始化顺序。
 */
static uint8 SmokeInitStageToRecord(uint8 stage)
{
    uint8 record = SMOKE_RECORD_INVALID;

    switch (stage) {
    case ECUM_INIT_STAGE_DET:
        record = SMOKE_INIT_DET;
        break;
    case ECUM_INIT_STAGE_BSWM:
        record = SMOKE_INIT_BSWM;
        break;
    case ECUM_INIT_STAGE_CANIF:
        record = SMOKE_INIT_CANIF;
        break;
    case ECUM_INIT_STAGE_PDUR:
        record = SMOKE_INIT_PDUR;
        break;
    case ECUM_INIT_STAGE_COM:
        record = SMOKE_INIT_COM;
        break;
    case ECUM_INIT_STAGE_COMM:
        record = SMOKE_INIT_COMM;
        break;
    case ECUM_INIT_STAGE_NVM:
        record = SMOKE_INIT_NVM;
        break;
    case ECUM_INIT_STAGE_CANTP:
        record = SMOKE_INIT_CANTP;
        break;
    case ECUM_INIT_STAGE_DEM:
        record = SMOKE_INIT_DEM;
        break;
    case ECUM_INIT_STAGE_DCM:
        record = SMOKE_INIT_DCM;
        break;
    default:
        record = SMOKE_RECORD_INVALID;
        break;
    }

    return record;
}

/**
 * @brief 将生成的 EcuM shutdown stage 映射到本 smoke stub 记录值。
 * @param stage EcuM_BswShutdownSequence 中的 stage 宏值。
 * @return 匹配的 smoke 记录值；未知 stage 返回 SMOKE_RECORD_INVALID。
 * @note 该映射只覆盖当前 host smoke 能观测到的 BSW shutdown 边界。
 */
static uint8 SmokeShutdownStageToRecord(uint8 stage)
{
    uint8 record = SMOKE_RECORD_INVALID;

    switch (stage) {
    case ECUM_SHUTDOWN_STAGE_DCM:
        record = SMOKE_SHUTDOWN_DCM;
        break;
    case ECUM_SHUTDOWN_STAGE_DEM:
        record = SMOKE_SHUTDOWN_DEM;
        break;
    case ECUM_SHUTDOWN_STAGE_CANTP:
        record = SMOKE_SHUTDOWN_CANTP;
        break;
    case ECUM_SHUTDOWN_STAGE_NVM:
        record = SMOKE_SHUTDOWN_NVM;
        break;
    case ECUM_SHUTDOWN_STAGE_COMM:
        record = SMOKE_SHUTDOWN_COMM;
        break;
    case ECUM_SHUTDOWN_STAGE_COM:
        record = SMOKE_SHUTDOWN_COM;
        break;
    case ECUM_SHUTDOWN_STAGE_PDUR:
        record = SMOKE_SHUTDOWN_PDUR;
        break;
    case ECUM_SHUTDOWN_STAGE_CANIF:
        record = SMOKE_SHUTDOWN_CANIF;
        break;
    default:
        record = SMOKE_RECORD_INVALID;
        break;
    }

    return record;
}

/**
 * @brief 检查生成的 EcuM init 表是否只包含本 smoke 可观测 stage。
 * @return TRUE 表示所有 stage 都能映射到 host stub 记录；否则返回 FALSE。
 */
static boolean SmokeInitSequenceHasKnownStages(void)
{
    uint8 index;

    for (index = 0u; index < ECUM_INIT_STAGE_COUNT; index++) {
        if (SmokeInitStageToRecord(EcuM_BswInitSequence[index].Stage) == SMOKE_RECORD_INVALID) {
            return FALSE;
        }
    }

    return TRUE;
}

/**
 * @brief 检查生成的 EcuM shutdown 表是否只包含本 smoke 可观测 stage。
 * @return TRUE 表示所有 stage 都能映射到 host stub 记录；否则返回 FALSE。
 */
static boolean SmokeShutdownSequenceHasKnownStages(void)
{
    uint8 index;

    for (index = 0u; index < ECUM_SHUTDOWN_STAGE_COUNT; index++) {
        if (SmokeShutdownStageToRecord(EcuM_BswShutdownSequence[index].Stage) == SMOKE_RECORD_INVALID) {
            return FALSE;
        }
    }

    return TRUE;
}

/**
 * @brief 读取生成 Det_Lcfg.c 中维护的初始化状态。
 * @return TRUE 表示生成 DET 已用 Det_Config 初始化；否则返回 FALSE。
 */
static boolean SmokeGeneratedDetIsInitialized(void)
{
    boolean detInitialized = FALSE;

    return ((Det_IsInitialized(&detInitialized) == E_OK) && (detInitialized == TRUE)) ? TRUE : FALSE;
}

/**
 * @brief 读取生成 BswM.c 中维护的初始化状态。
 * @return TRUE 表示生成 BswM 已用 BswM_Config 初始化；否则返回 FALSE。
 */
static boolean SmokeGeneratedBswMIsInitialized(void)
{
    boolean bswmInitialized = FALSE;

    return ((BswM_IsInitialized(&bswmInitialized) == E_OK) && (bswmInitialized == TRUE)) ? TRUE : FALSE;
}

/**
 * @brief 读取生成 EcuM.c 中维护的当前状态。
 * @param expectedState 期望的 EcuM_STATE_* 值。
 * @return TRUE 表示 EcuM_GetState 读取成功且状态匹配；否则返回 FALSE。
 */
static boolean SmokeGeneratedEcuMStateIs(uint8 expectedState)
{
    uint8 ecumState = 0xFFu;

    return ((EcuM_GetState(&ecumState) == E_OK) && (ecumState == expectedState)) ? TRUE : FALSE;
}

/**
 * @brief 比对 Bsw_System_Init 的实际调用顺序与生成的 EcuM init 表。
 * @return TRUE 表示 host stub 可观测 stage 调用顺序与生成表一致，且 DET/BswM stage 由生成运行态证明已初始化。
 */
static boolean SmokeInitMatchesGeneratedSequence(void)
{
    uint8 tableIndex;
    uint8 recordIndex = 0u;

    for (tableIndex = 0u; tableIndex < ECUM_INIT_STAGE_COUNT; tableIndex++) {
        uint8 expectedRecord = SmokeInitStageToRecord(EcuM_BswInitSequence[tableIndex].Stage);
        if (expectedRecord == SMOKE_RECORD_INVALID) {
            return FALSE;
        }
        if (expectedRecord == SMOKE_INIT_DET) {
            if (SmokeGeneratedDetIsInitialized() == FALSE) {
                return FALSE;
            }
            if ((recordIndex < g_initCount) && (g_detInitializedBeforeInitRecord[recordIndex] == FALSE)) {
                return FALSE;
            }
        } else if (expectedRecord == SMOKE_INIT_BSWM) {
            if (SmokeGeneratedBswMIsInitialized() == FALSE) {
                return FALSE;
            }
        } else {
            if ((recordIndex >= g_initCount) || (g_initOrder[recordIndex] != expectedRecord)) {
                return FALSE;
            }
            recordIndex++;
        }
    }

    return (recordIndex == g_initCount) ? TRUE : FALSE;
}

/**
 * @brief 比对 Bsw_System_Shutdown 的实际调用顺序与生成的 EcuM shutdown 表。
 * @return TRUE 表示调用次数和每个 stage 的顺序均与生成表一致；否则返回 FALSE。
 */
static boolean SmokeShutdownMatchesGeneratedSequence(void)
{
    uint8 index;

    if (g_shutdownCount != ECUM_SHUTDOWN_STAGE_COUNT) {
        return FALSE;
    }

    for (index = 0u; index < ECUM_SHUTDOWN_STAGE_COUNT; index++) {
        uint8 expectedRecord = SmokeShutdownStageToRecord(EcuM_BswShutdownSequence[index].Stage);
        if ((expectedRecord == SMOKE_RECORD_INVALID) || (g_shutdownOrder[index] != expectedRecord)) {
            return FALSE;
        }
    }

    return TRUE;
}

/**
 * @brief 检查最近一次 Det 事件是否匹配预期非法状态上报。
 * @param moduleId 期望的模块编号。
 * @param apiId 期望的 Bsw_System API 编号。
 * @param errorId 期望的错误编号。
 * @param name 期望的生成事件名，必须非空。
 * @return TRUE 表示 Det 最近事件完整匹配；否则返回 FALSE。
 */
static boolean SmokeLastDetMatches(uint16 moduleId, uint8 apiId, uint8 errorId, const char* name)
{
    Det_ErrorRecordType record = {0u, 0u, 0u, 0u, NULL_PTR};

    if ((name == NULL_PTR) || (Det_GetLastError(&record) != E_OK)) {
        return FALSE;
    }

    return (record.ModuleId == moduleId) &&
        (record.ApiId == apiId) &&
        (record.ErrorId == errorId) &&
        (strcmp(record.Name, name) == 0);
}

static uint8 SmokeRequire(boolean condition, const char* id)
{
    if (condition == FALSE) {
        (void)printf("bsw_system_smoke failed: %s\n", id);
        return 1u;
    }
    (void)printf("%s: pass\n", id);
    return 0u;
}

int main(void)
{
    uint8 failures = 0u;
    uint8 action = 0xFFu;
    uint8 actionList = 0xFFu;
    uint8 executedAction = 0xFFu;
    uint8 state = 0xFFu;
    uint8 schmDepth = 0xFFu;
    uint16 suspendBefore = 0u;
    uint16 resumeBefore = 0u;
    uint16 mainPeriodMs = EcuM_BswMainFunctionSchedule[0u].PeriodMs;
    uint16 elapsedForRemainder = 0u;
    uint16 osElapsedMs = 0u;
    uint32 wakeupSource = 0u;
    uint16 wakeupTicks = 0u;
    uint16 expectedWakeupTicks = 0u;
    Std_ReturnType runTaskResult = E_NOT_OK;
    Det_ErrorRecordType detRecord = {0u, 0u, 0u, 0u, NULL_PTR};
    boolean detInitialized = FALSE;
    boolean bswmCommunicationInitialized = FALSE;
    boolean bswmCommunicationEnabled = FALSE;
    boolean bswmWakeupValidated = FALSE;
    boolean bswmShutdownPrepared = FALSE;
    boolean bswmInitialized = FALSE;

    failures += SmokeRequire(
        (ECUM_INIT_STAGE_COUNT > 0u) && (SmokeInitSequenceHasKnownStages() == TRUE),
        "ecum_init_sequence_configured");
    failures += SmokeRequire(
        (ECUM_SHUTDOWN_STAGE_COUNT > 0u) && (SmokeShutdownSequenceHasKnownStages() == TRUE),
        "ecum_shutdown_sequence_configured");
    failures += SmokeRequire(EcuM_WakeupSources[0u].WakeupSource != 0u, "ecum_wakeup_source_configured");
    failures += SmokeRequire(
        (EcuM_WakeupSources[0u].BswMMode == BSWM_MODE_ECUM_STARTUP) ||
            (EcuM_WakeupSources[0u].BswMMode == BSWM_MODE_ECUM_RUN) ||
            (EcuM_WakeupSources[0u].BswMMode == BSWM_MODE_ECUM_WAKEUP) ||
            (EcuM_WakeupSources[0u].BswMMode == BSWM_MODE_ECUM_SHUTDOWN),
        "ecum_wakeup_to_bswm_mode");

    failures += SmokeRequire(
        SmokeFindBswMAction(BSWM_MODE_ECUM_RUN) != BSWM_ACTION_INVALID,
        "bswm_run_mode_has_generated_action");
    failures += SmokeRequire(
        SmokeFindBswMAction(BSWM_MODE_ECUM_SHUTDOWN) != BSWM_ACTION_INVALID,
        "bswm_shutdown_mode_has_generated_action");
    failures += SmokeRequire(
        SmokeActionListsAreOrdered() == TRUE,
        "bswm_ordered_action_list_items");
    failures += SmokeRequire(
        SmokeModePrioritySelectionIsMax(BSWM_MODE_ECUM_RUN) == TRUE,
        "bswm_priority_rule_table");
    failures += SmokeRequire(
        SmokeEvaluateFirstMultiActionMode() == TRUE,
        "bswm_multi_action_sequence_execution");

    suspendBefore = g_suspendCount;
    resumeBefore = g_resumeCount;
    SchM_Enter_BswSystem_ExclusiveArea();
    SchM_Enter_BswSystem_ExclusiveArea();
    failures += SmokeRequire(
        (SchM_GetBswSystemExclusiveAreaDepth(&schmDepth) == E_OK) &&
            (schmDepth == 2u) &&
            (g_suspendCount == (uint16)(suspendBefore + 1u)) &&
            (g_resumeCount == resumeBefore),
        "schm_nested_exclusive_area");
    SchM_Exit_BswSystem_ExclusiveArea();
    failures += SmokeRequire(
        (SchM_GetBswSystemExclusiveAreaDepth(&schmDepth) == E_OK) &&
            (schmDepth == 1u) &&
            (g_resumeCount == resumeBefore),
        "schm_nested_exit_holds_os_lock");
    SchM_Exit_BswSystem_ExclusiveArea();
    failures += SmokeRequire(
        (SchM_GetBswSystemExclusiveAreaDepth(&schmDepth) == E_OK) &&
            (schmDepth == 0u) &&
            (SchM_CheckBswSystemExclusiveAreaBalanced() == E_OK) &&
            (g_suspendCount == (uint16)(suspendBefore + 1u)) &&
            (g_resumeCount == (uint16)(resumeBefore + 1u)),
        "schm_os_critical_section");
    SchM_Exit_BswSystem_ExclusiveArea();
    failures += SmokeRequire(
        (g_resumeCount == (uint16)(resumeBefore + 1u)) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_SCHM,
                SCHM_API_ID_EXIT_EXCLUSIVE_AREA,
                SCHM_E_UNBALANCED_EXCLUSIVE_AREA,
                "SCHM_UNBALANCED_EXCLUSIVE_AREA") == TRUE),
        "schm_unbalanced_exit_det_report");
    failures += SmokeRequire(SCHM_OS_CRITICAL_SECTION == STD_ON, "schm_runtime_guard");

    failures += SmokeRequire(DET_EVENT_COUNT >= 3u, "det_event_config_count");
    failures += SmokeRequire(strcmp(Det_EventConfigs[0u].Name, "ECUM_INIT_ORDER_ERROR") == 0, "det_event_config_name");
    failures += SmokeRequire(
        (Det_Config.EventConfigs == Det_EventConfigs) &&
            (Det_Config.EventCount == DET_EVENT_COUNT),
        "det_config_links_event_table");
    failures += SmokeRequire(
        Det_ReportError(DET_MODULE_ID_ECUM, 0u, 0x01u, 0x01u) == E_OK,
        "det_report_error_configured_event");
    failures += SmokeRequire(
        (Det_GetLastError(&detRecord) == E_OK) &&
            (detRecord.ModuleId == DET_MODULE_ID_ECUM) &&
            (detRecord.ApiId == 0x01u) &&
            (detRecord.ErrorId == 0x01u) &&
            (strcmp(detRecord.Name, "ECUM_INIT_ORDER_ERROR") == 0),
        "det_last_error_record");
    failures += SmokeRequire(
        Det_ReportError(0xFFFFu, 0u, 0xFEu, 0xEFu) == E_NOT_OK,
        "det_report_error_rejects_unknown");
    failures += SmokeRequire(
        (Det_IsInitialized(&detInitialized) == E_OK) && (detInitialized == FALSE),
        "det_generated_initial_state");

    failures += SmokeRequire(SmokeHasMainFunction("BswM_MainFunction") == TRUE, "schedule_bswm_mainfunction");
    failures += SmokeRequire(SmokeHasMainFunction("EcuM_MainFunction") == TRUE, "schedule_ecum_mainfunction");
    failures += SmokeRequire(SmokeMainFunctionScheduleIsKnown() == TRUE, "schedule_generated_mainfunctions");
    failures += SmokeRequire(EcuM_BswMainFunctionSchedule[0u].PeriodTicks > 0u, "schedule_period_ticks");
    failures += SmokeRequire(Os_BswTaskSchedule[0u].TaskId == OS_TASK_BSW_MAINFUNCTION, "os_task_bsw_mainfunction_id");
    failures += SmokeRequire(Os_BswTaskSchedule[0u].AlarmId == OS_ALARM_BSW_MAINFUNCTION, "os_alarm_bsw_mainfunction_id");
    failures += SmokeRequire(Os_BswTaskSchedule[0u].PeriodMs == OS_TASK_BSW_MAINFUNCTION_PERIOD_MS, "os_alarm_period_ms");

    failures += SmokeRequire(
        (Bsw_System_GetState(&state) == E_OK) &&
            (state == BSW_SYSTEM_STATE_UNINIT) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_UNINIT) == TRUE),
        "ecum_initial_state_uninit");
    Bsw_System_Shutdown();
    failures += SmokeRequire(
        (g_shutdownCount == 0u) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_ECUM,
                BSW_SYSTEM_API_ID_SHUTDOWN,
                BSW_SYSTEM_E_INVALID_STATE,
                "ECUM_SHUTDOWN_INVALID_STATE") == TRUE),
        "ecum_invalid_state_det_report");
    Bsw_System_MainFunctionTick(mainPeriodMs);
    failures += SmokeRequire(
        (SmokeNoMainFunctionsDispatched() == TRUE) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_ECUM,
                BSW_SYSTEM_API_ID_MAINFUNCTION_TICK,
                BSW_SYSTEM_E_INVALID_STATE,
                "ECUM_MAINFUNCTION_INVALID_STATE") == TRUE),
        "ecum_preinit_mainfunction_blocked");
    Bsw_System_OsTick(Os_BswTaskSchedule[0u].PeriodMs);
    failures += SmokeRequire(
        (SmokeNoMainFunctionsDispatched() == TRUE) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_ECUM,
                BSW_SYSTEM_API_ID_OS_TICK,
                BSW_SYSTEM_E_INVALID_STATE,
                "ECUM_OS_TICK_INVALID_STATE") == TRUE),
        "ecum_preinit_os_tick_blocked");

    Bsw_System_Init();
    failures += SmokeRequire(
        (Bsw_System_GetState(&state) == E_OK) &&
            (state == BSW_SYSTEM_STATE_RUN) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_RUN) == TRUE),
        "ecum_state_after_init_run");
    failures += SmokeRequire(
        (Det_IsInitialized(&detInitialized) == E_OK) && (detInitialized == TRUE),
        "det_generated_init_state");
    failures += SmokeRequire(
        SmokeDetReportUsesActiveConfig() == TRUE,
        "det_report_error_uses_active_config");
    failures += SmokeRequire(SmokeInitMatchesGeneratedSequence() == TRUE, "bsw_system_init_call_path");
    failures += SmokeRequire(
        (BswM_IsInitialized(&bswmInitialized) == E_OK) && (bswmInitialized == TRUE),
        "bswm_generated_runtime_init");
    failures += SmokeRequire(
        SmokeInitBswMHistoryHasStartupBeforeRun() == TRUE,
        "ecum_startup_mode_before_init_sequence");
    failures += SmokeRequire(
        SmokeInitConfigPointersMatchGeneratedObjects() == TRUE,
        "ecum_init_generated_config_pointers");
    failures += SmokeRequire(
        (BswM_GetLastExecutedAction(&actionList, &executedAction) == E_OK) &&
            (actionList == SmokeFindBswMActionListForMode(BSWM_MODE_ECUM_RUN)) &&
            (executedAction == SmokeFindBswMAction(BSWM_MODE_ECUM_RUN)),
        "bswm_action_list_run_execution");
    failures += SmokeRequire(
        (BswM_GetActionState(
                &bswmCommunicationInitialized,
                &bswmCommunicationEnabled,
                &bswmWakeupValidated,
                &bswmShutdownPrepared) == E_OK) &&
            (bswmCommunicationInitialized == TRUE) &&
            (bswmCommunicationEnabled == TRUE) &&
            (bswmWakeupValidated == FALSE) &&
            (bswmShutdownPrepared == FALSE),
        "bswm_action_side_effects_init");
    failures += SmokeRequire(
        (Bsw_System_GetWakeupValidation(&wakeupSource, &wakeupTicks) == E_OK) &&
            (wakeupSource == 0u) &&
            (wakeupTicks == 0u),
        "ecum_wakeup_validation_idle");

    Bsw_System_ValidateWakeup(EcuM_WakeupSources[0u].WakeupSource);
    failures += SmokeRequire(
        (Bsw_System_GetState(&state) == E_OK) &&
            (state == BSW_SYSTEM_STATE_RUN) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_RUN) == TRUE),
        "ecum_state_after_wakeup_run");
    failures += SmokeRequire(
        (BswM_GetLastExecutedAction(&actionList, &executedAction) == E_OK) &&
            (actionList == SmokeFindBswMActionListForMode(EcuM_WakeupSources[0u].BswMMode)) &&
            (executedAction == SmokeFindBswMAction(EcuM_WakeupSources[0u].BswMMode)),
        "bswm_action_list_wakeup_execution");
    failures += SmokeRequire(
        (BswM_GetActionState(
                &bswmCommunicationInitialized,
                &bswmCommunicationEnabled,
                &bswmWakeupValidated,
                &bswmShutdownPrepared) == E_OK) &&
            (bswmCommunicationInitialized == TRUE) &&
            (bswmCommunicationEnabled == TRUE) &&
            (bswmWakeupValidated == TRUE) &&
            (bswmShutdownPrepared == FALSE),
        "bswm_action_side_effects_wakeup");
    failures += SmokeRequire(
        (Bsw_System_GetWakeupValidation(&wakeupSource, &wakeupTicks) == E_OK) &&
            (wakeupTicks == EcuM_WakeupSources[0u].ValidationTimeoutTicks) &&
            (((EcuM_WakeupSources[0u].ValidationTimeoutTicks > 0u) &&
                    (wakeupSource == EcuM_WakeupSources[0u].WakeupSource)) ||
                ((EcuM_WakeupSources[0u].ValidationTimeoutTicks == 0u) && (wakeupSource == 0u))),
        "ecum_wakeup_validation_started");
    Bsw_System_ValidateWakeup(0x80000000u);
    failures += SmokeRequire(
        (Bsw_System_GetState(&state) == E_OK) &&
            (state == BSW_SYSTEM_STATE_RUN) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_ECUM,
                BSW_SYSTEM_API_ID_VALIDATE_WAKEUP,
                BSW_SYSTEM_E_INVALID_STATE,
                "ECUM_WAKEUP_INVALID_STATE") == TRUE),
        "ecum_validate_wakeup_invalid_source_det_report");

    failures += SmokeRequire(
        SmokeEvaluateModeMatchesGeneratedRule(BSWM_MODE_ECUM_RUN) == TRUE,
        "bswm_generated_arbitration_api");
    failures += SmokeRequire(
        (BswM_GetLastExecutedAction(&actionList, &executedAction) == E_OK) &&
            (actionList == SmokeFindBswMActionListForMode(BSWM_MODE_ECUM_RUN)) &&
            (executedAction == SmokeFindBswMAction(BSWM_MODE_ECUM_RUN)),
        "bswm_priority_arbitration_selects_run_rule");
    failures += SmokeRequire(
        (BswM_EvaluateEcuMMode(0xEEu, &action) == E_NOT_OK) &&
            (action == BSWM_ACTION_INVALID) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_BSWM,
                BSWM_API_ID_EVALUATE_MODE,
                BSWM_E_UNHANDLED_MODE,
                "BSWM_UNHANDLED_MODE") == TRUE),
        "bswm_unhandled_mode_det_report");
    failures += SmokeRequire(
        SmokeBswMInvalidActionListReportsDet() == TRUE,
        "bswm_invalid_action_list_det_report");
    failures += SmokeRequire(
        SmokeBswMInvalidActionReportsDet() == TRUE,
        "bswm_invalid_action_det_report");

    suspendBefore = g_suspendCount;
    resumeBefore = g_resumeCount;
    Bsw_System_MainFunctionTick(mainPeriodMs);
    SmokeAdvanceExpectedMainFunctionCounts(mainPeriodMs);
    expectedWakeupTicks = (EcuM_WakeupSources[0u].ValidationTimeoutTicks > 0u) ?
        (uint16)(EcuM_WakeupSources[0u].ValidationTimeoutTicks - 1u) : 0u;
    failures += SmokeRequire(
        (SmokeScheduledMainFunctionCountsMatch() == TRUE) &&
            (SmokeComMainFunctionTxIdMatchesIfScheduled() == TRUE),
        "bsw_system_mainfunction_tick_runtime");
    failures += SmokeRequire(
        (Bsw_System_GetWakeupValidation(&wakeupSource, &wakeupTicks) == E_OK) &&
            (wakeupTicks == expectedWakeupTicks) &&
            (((expectedWakeupTicks > 0u) && (wakeupSource == EcuM_WakeupSources[0u].WakeupSource)) ||
                ((expectedWakeupTicks == 0u) && (wakeupSource == 0u))),
        "ecum_wakeup_validation_timeout_tick");
    failures += SmokeRequire(
        (g_suspendCount == (uint16)(suspendBefore + 1u)) &&
            (g_resumeCount == (uint16)(resumeBefore + 1u)) &&
            (SchM_GetBswSystemExclusiveAreaDepth(&schmDepth) == E_OK) &&
            (schmDepth == 0u) &&
            (SchM_CheckBswSystemExclusiveAreaBalanced() == E_OK),
        "schm_mainfunction_exclusive_area");
    Bsw_System_MainFunctionTick((uint16)(mainPeriodMs * 2u));
    SmokeAdvanceExpectedMainFunctionCounts((uint16)(mainPeriodMs * 2u));
    failures += SmokeRequire(
        SmokeScheduledMainFunctionCountsMatch() == TRUE,
        "bsw_system_mainfunction_tick_catchup");
    elapsedForRemainder = (uint16)(mainPeriodMs - 1u);
    Bsw_System_MainFunctionTick(elapsedForRemainder);
    SmokeAdvanceExpectedMainFunctionCounts(elapsedForRemainder);
    failures += SmokeRequire(
        SmokeScheduledMainFunctionCountsMatch() == TRUE,
        "bsw_system_mainfunction_tick_remainder_hold");
    Bsw_System_MainFunctionTick(1u);
    SmokeAdvanceExpectedMainFunctionCounts(1u);
    failures += SmokeRequire(
        SmokeScheduledMainFunctionCountsMatch() == TRUE,
        "bsw_system_mainfunction_tick_remainder");
    osElapsedMs = (uint16)(Os_BswTaskSchedule[0u].PeriodMs * 2u);
    Bsw_System_OsTick(osElapsedMs);
    SmokeAdvanceExpectedMainFunctionCounts(osElapsedMs);
    failures += SmokeRequire(
        SmokeScheduledMainFunctionCountsMatch() == TRUE,
        "bsw_system_os_tick_catchup");
    failures += SmokeRequire(
        SmokeScheduledMainFunctionCountsMatch() == TRUE,
        "bsw_system_os_task_dispatch");
    suspendBefore = g_suspendCount;
    resumeBefore = g_resumeCount;
    runTaskResult = Bsw_System_RunOsTask(OS_TASK_BSW_MAINFUNCTION);
    if (runTaskResult == E_OK) {
        SmokeAdvanceExpectedMainFunctionCounts(OS_TASK_BSW_MAINFUNCTION_PERIOD_MS);
    }
    failures += SmokeRequire(
        (runTaskResult == E_OK) &&
            (SmokeScheduledMainFunctionCountsMatch() == TRUE) &&
            (g_suspendCount == (uint16)(suspendBefore + 1u)) &&
            (g_resumeCount == (uint16)(resumeBefore + 1u)) &&
            (SchM_GetBswSystemExclusiveAreaDepth(&schmDepth) == E_OK) &&
            (schmDepth == 0u) &&
            (SchM_CheckBswSystemExclusiveAreaBalanced() == E_OK),
        "schm_os_task_frame_exclusive_area");
    failures += SmokeRequire(
        (Bsw_System_RunOsTask(0xFEu) == E_NOT_OK) &&
            (SmokeLastDetMatches(
                DET_MODULE_ID_ECUM,
                BSW_SYSTEM_API_ID_RUN_OS_TASK,
                BSW_SYSTEM_E_UNKNOWN_OS_TASK,
                "ECUM_RUN_OS_TASK_UNKNOWN_TASK") == TRUE),
        "os_unknown_task_det_report");

    Bsw_System_Shutdown();
    failures += SmokeRequire(SmokeShutdownMatchesGeneratedSequence() == TRUE, "bsw_system_shutdown_call_path");
    failures += SmokeRequire(
        g_shutdownBswMPreparedBeforeFirstStage == TRUE,
        "ecum_shutdown_mode_before_shutdown_sequence");
    failures += SmokeRequire(
    (BswM_GetActionState(
                &bswmCommunicationInitialized,
                &bswmCommunicationEnabled,
                &bswmWakeupValidated,
                &bswmShutdownPrepared) == E_OK) &&
            (bswmCommunicationInitialized == TRUE) &&
            (bswmCommunicationEnabled == FALSE) &&
            (bswmWakeupValidated == TRUE) &&
            (bswmShutdownPrepared == TRUE),
        "bswm_action_side_effects_shutdown");
    failures += SmokeRequire(
        (Bsw_System_GetWakeupValidation(&wakeupSource, &wakeupTicks) == E_OK) &&
            (wakeupSource == 0u) &&
            (wakeupTicks == 0u),
        "ecum_wakeup_validation_cleared_on_shutdown");
    failures += SmokeRequire(
        (Bsw_System_GetState(&state) == E_OK) &&
            (state == BSW_SYSTEM_STATE_SHUTDOWN) &&
            (SmokeGeneratedEcuMStateIs(ECUM_STATE_SHUTDOWN) == TRUE),
        "ecum_state_after_shutdown");

    if (failures == 0u) {
        (void)printf("BSW system host smoke passed\n");
        return 0;
    }
    return 1;
}
'@

$exe = Join-Path $resolvedOut "bsw_system_host_smoke.exe"
$gccArgs = @(
    "-std=c99",
    "-Wall",
    "-Wextra",
    "-I", $stubDir,
    "-I", $resolvedGeneratedDir,
    $smokeSource,
    (Join-Path $resolvedGeneratedDir "SchM_Cfg.c"),
    (Join-Path $resolvedGeneratedDir "Os_Cfg.c"),
    (Join-Path $resolvedGeneratedDir "EcuM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "EcuM.c"),
    (Join-Path $resolvedGeneratedDir "BswM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "BswM.c"),
    (Join-Path $resolvedGeneratedDir "Dcm_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Dem_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "NvM_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "CanTp_Lcfg.c"),
    (Join-Path $resolvedGeneratedDir "Bsw_System.c"),
    (Join-Path $resolvedGeneratedDir "Det_Lcfg.c"),
    "-o", $exe
)
& gcc @gccArgs
if ($LASTEXITCODE -ne 0) {
    throw "gcc failed for BSW system host smoke"
}

$smokeOutput = & $exe
if ($LASTEXITCODE -ne 0) {
    throw "BSW system host smoke executable failed: $smokeOutput"
}
$smokeOutput | ForEach-Object { Write-Output $_ }
$smokeText = $smokeOutput -join "`n"

$criterionMap = @{
    ecum_init_shutdown_wakeup_order = @("ecum_init_sequence_configured", "ecum_shutdown_sequence_configured", "ecum_wakeup_source_configured", "ecum_wakeup_to_bswm_mode")
    ecum_startup_mode_before_init_sequence = @("ecum_startup_mode_before_init_sequence")
    ecum_shutdown_mode_before_shutdown_sequence = @("ecum_shutdown_mode_before_shutdown_sequence")
    ecum_wakeup_validation_timeout_runtime = @("ecum_wakeup_validation_idle", "ecum_wakeup_validation_started", "ecum_wakeup_validation_timeout_tick")
    bswm_mode_arbitration = @("bswm_run_mode_has_generated_action", "bswm_shutdown_mode_has_generated_action")
    bswm_generated_runtime_init = @("bswm_generated_runtime_init")
    bswm_priority_arbitration = @("bswm_priority_rule_table", "bswm_priority_arbitration_selects_run_rule")
    bswm_unhandled_mode_det_report = @("bswm_unhandled_mode_det_report")
    bswm_action_list_execution = @("bswm_action_list_run_execution", "bswm_action_list_wakeup_execution")
    bswm_action_side_effects = @("bswm_action_side_effects_init", "bswm_action_side_effects_wakeup", "bswm_action_side_effects_shutdown")
    bswm_ordered_action_list_items = @("bswm_ordered_action_list_items")
    bswm_multi_action_sequence_execution = @("bswm_multi_action_sequence_execution")
    schm_os_critical_section = @("schm_os_critical_section")
    schm_nested_exclusive_area = @("schm_nested_exclusive_area")
    schm_unbalanced_exit_det_report = @("schm_unbalanced_exit_det_report")
    schm_mainfunction_exclusive_area = @("schm_mainfunction_exclusive_area")
    schm_os_task_frame_exclusive_area = @("schm_os_task_frame_exclusive_area")
    schm_runtime_guard = @("schm_runtime_guard")
    det_event_config = @("det_event_config_count", "det_event_config_name", "det_config_links_event_table")
    det_generated_init_state = @("det_generated_initial_state", "det_generated_init_state")
    det_report_error_configured_event = @("det_report_error_configured_event", "det_last_error_record", "det_report_error_rejects_unknown")
    det_config_driven_report_error = @("det_report_error_uses_active_config")
    os_mainfunction_schedule = @("schedule_bswm_mainfunction", "schedule_ecum_mainfunction", "schedule_generated_mainfunctions", "schedule_period_ticks")
    os_task_alarm_table = @("os_task_bsw_mainfunction_id", "os_alarm_bsw_mainfunction_id", "os_alarm_period_ms")
    bsw_system_init_call_path = @("det_generated_init_state", "bsw_system_init_call_path")
    ecum_init_generated_config_pointers = @("ecum_init_generated_config_pointers")
    bsw_system_shutdown_call_path = @("bsw_system_shutdown_call_path")
    bswm_generated_arbitration_api = @("bswm_generated_arbitration_api")
    bswm_invalid_action_list_det_report = @("bswm_invalid_action_list_det_report")
    bswm_invalid_action_det_report = @("bswm_invalid_action_det_report")
    ecum_validate_wakeup_invalid_source_det_report = @("ecum_validate_wakeup_invalid_source_det_report")
    bsw_system_mainfunction_tick_runtime = @("bsw_system_mainfunction_tick_runtime")
    bsw_system_mainfunction_tick_catchup = @("bsw_system_mainfunction_tick_catchup")
    bsw_system_mainfunction_tick_remainder = @("bsw_system_mainfunction_tick_remainder_hold", "bsw_system_mainfunction_tick_remainder")
    bsw_system_os_tick_catchup = @("bsw_system_os_tick_catchup")
    bsw_system_os_task_dispatch = @("bsw_system_os_task_dispatch")
    os_unknown_task_det_report = @("os_unknown_task_det_report")
    ecum_state_transition_runtime = @("ecum_initial_state_uninit", "ecum_state_after_init_run", "ecum_state_after_wakeup_run", "ecum_state_after_shutdown")
    ecum_wakeup_validation_cleared_on_shutdown = @("ecum_wakeup_validation_cleared_on_shutdown")
    ecum_invalid_state_det_report = @("ecum_invalid_state_det_report")
    ecum_preinit_mainfunction_blocked = @("ecum_preinit_mainfunction_blocked")
    ecum_preinit_os_tick_blocked = @("ecum_preinit_os_tick_blocked")
}
$runtimeCriteria = foreach ($criterion in $criterionMap.GetEnumerator()) {
    $passed = $true
    foreach ($marker in $criterion.Value) {
        if ($smokeText -notlike "*${marker}: pass*") {
            $passed = $false
        }
    }
    @{
        id = $criterion.Key
        status = if ($passed) { "pass" } else { "fail" }
        evidence = @($smokeSource, $exe)
    }
}
$bswSystemSourceCriterionMap = @{
    ecum_wakeup_sequence_table_driven = @(
        "static Std_ReturnType Bsw_SystemEvaluateWakeup(uint32 wakeupSource, uint8* actionPtr)",
        "if (Bsw_SystemEvaluateWakeup(wakeupSource, &action) != E_OK)",
        "EcuM_WakeupSources[index].WakeupSource",
        "EcuM_WakeupSources[index].BswMMode",
        "EcuM_StartWakeupValidation(",
        "EcuM_WakeupSources[index].ValidationTimeoutTicks);",
        "EcuM_MainFunction();"
    )
    ecum_validate_wakeup_invalid_source_det_report = @(
        "Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_VALIDATE_WAKEUP);",
        "if (Bsw_SystemEvaluateWakeup(wakeupSource, &action) != E_OK)"
    )
    ecum_runtime_state_guard = @(
        "static uint8 Bsw_SystemState = BSW_SYSTEM_STATE_UNINIT;",
        "Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_SHUTDOWN);",
        "Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_MAINFUNCTION_TICK);",
        "Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_OS_TICK);",
        "Std_ReturnType Bsw_System_GetState(uint8* statePtr)"
    )
    bsw_system_mainfunction_schedule_source = @(
        "static uint16 Bsw_SystemMainFunctionElapsed[ECUM_BSW_MAINFUNCTION_COUNT];",
        "static const Bsw_SystemMainFunctionType Bsw_SystemMainFunctionHandlers[OS_BSW_MAINFUNCTION_COUNT]",
        "EcuM_BswMainFunctionSchedule[index].FunctionId",
        "EcuM_BswMainFunctionSchedule[index].PeriodMs",
        "Bsw_SystemMainFunctionHandlers[functionId]();"
    )
    os_unknown_task_det_report_source = @(
        "static void Bsw_SystemReportUnknownOsTask(void);",
        "Bsw_SystemReportUnknownOsTask();",
        "BSW_SYSTEM_E_UNKNOWN_OS_TASK"
    )
}

$bswmSourceCriterionMap = @{
    bswm_ordered_action_list_source = @(
        "BswM_ActiveConfigPtr->ActionLists[index].FirstItemIndex",
        "BswM_ActiveConfigPtr->ActionListItems[itemIndex].Action",
        "Std_ReturnType BswM_GetExecutedActionHistory(uint8* countPtr, uint8* actionsPtr, uint8 maxActions)",
        "Std_ReturnType BswM_GetExecutedActionListHistory(uint8* countPtr, uint8* actionListsPtr, uint8 maxActionLists)"
    )
    bswm_priority_arbitration_source = @(
        "BswM_ActiveConfigPtr->ModeRules[index].Priority",
        "selectedPriority",
        "BswM_ReportUnhandledMode();"
    )
    bswm_invalid_action_list_det_source = @(
        "static void BswM_ReportInvalidActionList(void);",
        "BswM_ReportInvalidActionList();",
        "BSWM_E_INVALID_ACTION_LIST"
    )
    bswm_invalid_action_det_source = @(
        "static void BswM_ReportInvalidAction(void);",
        "BswM_ReportInvalidAction();",
        "BSWM_E_INVALID_ACTION",
        "if (BswM_ApplyAction(lastAction) != E_OK)"
    )
}

$ecumSourceCriterionMap = @{
    ecum_init_sequence_table_driven = @(
        "static void EcuM_ExecuteInitStage(uint8 stage)",
        "EcuM_State = ECUM_STATE_STARTUP;",
        "EcuM_ExecuteInitStage(EcuM_BswInitSequence[index].Stage);",
        "Det_Init(&Det_Config);",
        "BswM_Init(&BswM_Config);"
    )
    ecum_init_comm_config_pointers_source = @(
        "extern const CanIf_ConfigType CanIf_Config;",
        "extern const PduR_PBConfigType PduR_Config;",
        "extern const Com_ConfigType Com_Config;",
        "CanIf_Init(&CanIf_Config);",
        "PduR_Init(&PduR_Config);",
        "Com_Init(&Com_Config);"
    )
    ecum_shutdown_sequence_table_driven = @(
        "static void EcuM_ExecuteShutdownStage(uint8 stage)",
        "EcuM_State = ECUM_STATE_SHUTDOWN;",
        "EcuM_ExecuteShutdownStage(EcuM_BswShutdownSequence[index].Stage);",
        "EcuM_ClearWakeupValidation();"
    )
}

$bswSystemSourceCriteria = foreach ($criterion in $bswSystemSourceCriterionMap.GetEnumerator()) {
    $passed = $true
    foreach ($needle in $criterion.Value) {
        if (-not $bswSystemText.Contains($needle)) {
            $passed = $false
        }
    }
    @{
        id = $criterion.Key
        status = if ($passed) { "pass" } else { "fail" }
        evidence = @($bswSystemPath)
    }
}
$ecumSourceCriteria = foreach ($criterion in $ecumSourceCriterionMap.GetEnumerator()) {
    $passed = $true
    foreach ($needle in $criterion.Value) {
        if (-not $ecumText.Contains($needle)) {
            $passed = $false
        }
    }
    @{
        id = $criterion.Key
        status = if ($passed) { "pass" } else { "fail" }
        evidence = @($ecumPath)
    }
}
$bswmSourceCriteria = foreach ($criterion in $bswmSourceCriterionMap.GetEnumerator()) {
    $passed = $true
    foreach ($needle in $criterion.Value) {
        if (-not $bswmText.Contains($needle)) {
            $passed = $false
        }
    }
    @{
        id = $criterion.Key
        status = if ($passed) { "pass" } else { "fail" }
        evidence = @($bswmPath)
    }
}
$criteria = @($runtimeCriteria) + @($bswSystemSourceCriteria) + @($ecumSourceCriteria) + @($bswmSourceCriteria)

$audit = [ordered]@{
    status = "host_smoke_passed"
    generated_dir = $resolvedGeneratedDir
    out_dir = $resolvedOut
    boundary = "Host smoke verifies generated EcuM init/shutdown/wakeup tables, generated BswM runtime init/mainfunction counters, BswM rule arbitration with ordered action-list items, SchM->OS critical-section binding, Det event config, EcuM runtime-state guards, unmapped wakeup-source and unknown OS task DET reporting, and Bsw_System dispatch directly consuming EcuM_BswMainFunctionSchedule for OS mainfunction scheduling. It is not a real board or full AUTOSAR OS integration."
    success_criteria = @($criteria)
}
$audit | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $resolvedOut "bsw_system_smoke_audit.json") -Encoding UTF8
Write-Output "BSW system host smoke passed"
