"""面向 XMen 的 CanIf + PduR + Com 配置骨架生成器。"""

from __future__ import annotations

import json
from pathlib import Path

from .bit_layout import signal_bit_positions
from .model import (
    BswProject,
    BswMActionList,
    BswMModeRule,
    ConfigError,
    DcmSecurityLevel,
    DemEvent,
    DiagnosticDid,
    EcuMWakeupSource,
    NvMBlock,
    Pdu,
    Signal,
)


OUTPUT_FILES = (
    "Det_Cfg.h",
    "Det_Lcfg.h",
    "Os_Cfg.h",
    "SchM_Cfg.h",
    "EcuM_Cfg.h",
    "EcuM_Lcfg.h",
    "EcuM.h",
    "BswM_Cfg.h",
    "BswM_Lcfg.h",
    "BswM.h",
    "Bsw_System.h",
    "CanIf_Cfg.h",
    "CanIf_CfgTypes.h",
    "CanIf_PBcfg.h",
    "CanSM_Cfg.h",
    "CanSM_PBcfg.h",
    "CanNm_Cfg.h",
    "CanNm_PBcfg.h",
    "Nm_Cfg.h",
    "ComM_Cfg.h",
    "MemIf_Types.h",
    "MemIf_Cfg.h",
    "Fee_Cfg.h",
    "Fee_Lcfg.h",
    "NvM_Cfg.h",
    "NvM_Lcfg.h",
    "CanTp_Cfg.h",
    "CanTp_Lcfg.h",
    "Dcm_Cfg.h",
    "Dcm_Lcfg.h",
    "Dcm_SecurityAlgo.h",
    "Dem_Cfg.h",
    "Dem_Lcfg.h",
    "Dem.h",
    "PduR_Cfg.h",
    "PduR_Com.h",
    "PduR_CanTp.h",
    "PduR_Dcm.h",
    "Com_Cfg.h",
    "Com_PBcfg.h",
    "Det_Lcfg.c",
    "Os_Cfg.c",
    "SchM_Cfg.c",
    "EcuM_Lcfg.c",
    "EcuM.c",
    "BswM_Lcfg.c",
    "BswM.c",
    "Bsw_System.c",
    "CanIf_PBcfg.c",
    "CanSM_PBcfg.c",
    "CanNm_PBcfg.c",
    "Nm_Cfg.c",
    "ComM_PBcfg.c",
    "Fee_Lcfg.c",
    "NvM_Lcfg.c",
    "CanTp_Lcfg.c",
    "Dcm_Lcfg.c",
    "Dcm_SecurityAlgo.c",
    "Dem_Lcfg.c",
    "Dem.c",
    "PduR_PBcfg.c",
    "Com_PBcfg.c",
    "generation_report.md",
    "manifest.json",
)


def generate_project(project: BswProject, out_dir: Path) -> list[Path]:
    """生成 XMen BSW 配置骨架文件。"""

    out_dir.mkdir(parents=True, exist_ok=True)
    rendered = {
        "Det_Cfg.h": render_det_cfg(project),
        "Det_Lcfg.h": render_det_lcfg_h(project),
        "Os_Cfg.h": render_os_cfg(project),
        "SchM_Cfg.h": render_schm_cfg_h(project),
        "EcuM_Cfg.h": render_ecum_cfg(project),
        "EcuM_Lcfg.h": render_ecum_lcfg_h(project),
        "EcuM.h": render_ecum_h(project),
        "BswM_Cfg.h": render_bswm_cfg(project),
        "BswM_Lcfg.h": render_bswm_lcfg_h(project),
        "BswM.h": render_bswm_h(project),
        "Bsw_System.h": render_bsw_system_h(project),
        "CanIf_Cfg.h": render_canif_cfg(project),
        "CanIf_CfgTypes.h": render_canif_cfgtypes(project),
        "CanIf_PBcfg.h": render_canif_pbcfg_h(project),
        "CanSM_Cfg.h": render_cansm_cfg(project),
        "CanSM_PBcfg.h": render_cansm_pbcfg_h(project),
        "CanNm_Cfg.h": render_cannm_cfg(project),
        "CanNm_PBcfg.h": render_cannm_pbcfg_h(project),
        "Nm_Cfg.h": render_nm_cfg(project),
        "ComM_Cfg.h": render_comm_cfg(project),
        "MemIf_Types.h": render_memif_types(project),
        "MemIf_Cfg.h": render_memif_cfg(project),
        "Fee_Cfg.h": render_fee_cfg(project),
        "Fee_Lcfg.h": render_fee_lcfg_h(project),
        "NvM_Cfg.h": render_nvm_cfg(project),
        "NvM_Lcfg.h": render_nvm_lcfg_h(project),
        "CanTp_Cfg.h": render_cantp_cfg(project),
        "CanTp_Lcfg.h": render_cantp_lcfg_h(project),
        "Dcm_Cfg.h": render_dcm_cfg(project),
        "Dcm_Lcfg.h": render_dcm_lcfg_h(project),
        "Dcm_SecurityAlgo.h": render_dcm_security_algo_h(project),
        "Dem_Cfg.h": render_dem_cfg(project),
        "Dem_Lcfg.h": render_dem_lcfg_h(project),
        "Dem.h": render_dem_h(project),
        "PduR_Cfg.h": render_pdur_cfg(project),
        "PduR_Com.h": render_pdur_com_h(project),
        "PduR_CanTp.h": render_pdur_cantp_h(project),
        "PduR_Dcm.h": render_pdur_dcm_h(project),
        "Com_Cfg.h": render_com_cfg(project),
        "Com_PBcfg.h": render_com_pbcfg_h(project),
        "Det_Lcfg.c": render_det_lcfg(project),
        "Os_Cfg.c": render_os_cfg_c(project),
        "SchM_Cfg.c": render_schm_cfg(project),
        "EcuM_Lcfg.c": render_ecum_lcfg(project),
        "EcuM.c": render_ecum(project),
        "BswM_Lcfg.c": render_bswm_lcfg(project),
        "BswM.c": render_bswm(project),
        "Bsw_System.c": render_bsw_system(project),
        "CanIf_PBcfg.c": render_canif_pbcfg(project),
        "CanSM_PBcfg.c": render_cansm_pbcfg(project),
        "CanNm_PBcfg.c": render_cannm_pbcfg(project),
        "Nm_Cfg.c": render_nm_cfg_c(project),
        "ComM_PBcfg.c": render_comm_pbcfg(project),
        "Fee_Lcfg.c": render_fee_lcfg(project),
        "NvM_Lcfg.c": render_nvm_lcfg(project),
        "CanTp_Lcfg.c": render_cantp_lcfg(project),
        "Dcm_Lcfg.c": render_dcm_lcfg(project),
        "Dcm_SecurityAlgo.c": render_dcm_security_algo(project),
        "Dem_Lcfg.c": render_dem_lcfg(project),
        "Dem.c": render_dem_c(project),
        "PduR_PBcfg.c": render_pdur_pbcfg(project),
        "Com_PBcfg.c": render_com_pbcfg(project),
        "generation_report.md": render_generation_report(project),
    }
    rendered["manifest.json"] = render_manifest(project, list(OUTPUT_FILES))

    paths: list[Path] = []
    for filename in OUTPUT_FILES:
        path = out_dir / filename
        path.write_text(rendered[filename], encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def render_det_cfg(project: BswProject) -> str:
    """Det 模块配置头：XMen Det 静态代码需要 Det_ConfigType + DET_PARAM_UNUSED + Det_EndlessLoop。"""
    _ = project  # 当前 MVP 不依赖项目内容，预留为后续扩展
    lines = [
        *_header("Det_Cfg.h", "XMen Det MVP 配置类型、宏与钩子声明。"),
        "#ifndef DET_CFG_H_",
        "#define DET_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define DET_DEV_ERROR_DETECT       STD_ON",
        "#define DET_VERSION_INFO_API       STD_OFF",
        "#define DET_REPORT_RUNTIME_ERROR   STD_ON",
        "#define DET_REPORT_TRANSIENT_FAULT STD_ON",
        "",
        "/* DET_PARAM_UNUSED: XMen Det 在条件不开启时用来抑制 unused 警告。 */",
        "#define DET_PARAM_UNUSED(x) ((void)(x))",
        "",
        "typedef struct Det_EventConfigTypeTag",
        "{",
        "    uint16 ModuleId;",
        "    uint8 ApiId;",
        "    uint8 ErrorId;",
        "    const char* Name;",
        "} Det_EventConfigType;",
        "",
        "/* Det_ConfigType: XMen Det.h 用 const Det_ConfigType*。",
        " * 当前 host/system smoke 通过事件表指针证明 DET 使用生成配置对象。",
        " */",
        "typedef struct Det_ConfigTypeTag",
        "{",
        "    const Det_EventConfigType* EventConfigs;",
        "    uint8 EventCount;",
        "} Det_ConfigType;",
        "",
        "/* Det_EndlessLoop: XMen Det 在 fatal error 时调用的 halt 钩子。",
        " * 集成方需在 BSP/glue 中提供真实实现（停机/复位）。",
        " */",
        "extern void Det_EndlessLoop(void);",
        "",
        "#endif /* DET_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_det_lcfg_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("Det_Lcfg.h", "Det host/system smoke 使用的事件配置表声明。"),
        "#ifndef DET_LCFG_H_",
        "#define DET_LCFG_H_",
        "",
        '#include "Det_Cfg.h"',
        "",
        "#define DET_EVENT_COUNT 12u",
        "#define DET_MODULE_ID_ECUM 10u",
        "#define DET_MODULE_ID_BSWM 11u",
        "#define DET_MODULE_ID_SCHM 12u",
        "",
        "#define BSW_SYSTEM_API_ID_INIT 0x01u",
        "#define BSW_SYSTEM_API_ID_SHUTDOWN 0x02u",
        "#define BSW_SYSTEM_API_ID_VALIDATE_WAKEUP 0x03u",
        "#define BSW_SYSTEM_API_ID_MAINFUNCTION_TICK 0x04u",
        "#define BSW_SYSTEM_API_ID_OS_TICK 0x05u",
        "#define BSW_SYSTEM_API_ID_RUN_OS_TASK 0x06u",
        "#define BSWM_API_ID_EVALUATE_MODE 0x02u",
        "#define BSW_SYSTEM_E_INIT_ORDER 0x01u",
        "#define BSW_SYSTEM_E_INVALID_STATE 0x02u",
        "#define BSW_SYSTEM_E_UNKNOWN_OS_TASK 0x03u",
        "#define BSWM_E_UNHANDLED_MODE 0x01u",
        "#define BSWM_E_INVALID_ACTION_LIST 0x02u",
        "#define BSWM_E_INVALID_ACTION 0x03u",
        "#define SCHM_API_ID_EXIT_EXCLUSIVE_AREA 0x03u",
        "#define SCHM_E_UNBALANCED_EXCLUSIVE_AREA 0x01u",
        "",
        "typedef struct Det_ErrorRecordTypeTag",
        "{",
        "    uint16 ModuleId;",
        "    uint8 InstanceId;",
        "    uint8 ApiId;",
        "    uint8 ErrorId;",
        "    const char* Name;",
        "} Det_ErrorRecordType;",
        "",
        "extern const Det_ConfigType Det_Config;",
        "extern const Det_EventConfigType Det_EventConfigs[DET_EVENT_COUNT];",
        "",
        "void Det_Init(const Det_ConfigType* configPtr);",
        "Std_ReturnType Det_IsInitialized(boolean* initializedPtr);",
        "Std_ReturnType Det_ReportError(uint16 moduleId, uint8 instanceId, uint8 apiId, uint8 errorId);",
        "Std_ReturnType Det_GetLastError(Det_ErrorRecordType* recordPtr);",
        "",
        "#endif /* DET_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_det_lcfg(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("Det_Lcfg.c", "Det host/system smoke 使用的事件配置表。"),
        '#include "Det_Lcfg.h"',
        "",
        "const Det_EventConfigType Det_EventConfigs[DET_EVENT_COUNT] =",
        "{",
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_INIT, BSW_SYSTEM_E_INIT_ORDER, "ECUM_INIT_ORDER_ERROR"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_INIT, BSW_SYSTEM_E_INVALID_STATE, "ECUM_INIT_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_SHUTDOWN, BSW_SYSTEM_E_INVALID_STATE, "ECUM_SHUTDOWN_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_VALIDATE_WAKEUP, BSW_SYSTEM_E_INVALID_STATE, "ECUM_WAKEUP_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_MAINFUNCTION_TICK, BSW_SYSTEM_E_INVALID_STATE, "ECUM_MAINFUNCTION_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_OS_TICK, BSW_SYSTEM_E_INVALID_STATE, "ECUM_OS_TICK_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_RUN_OS_TASK, BSW_SYSTEM_E_INVALID_STATE, "ECUM_RUN_OS_TASK_INVALID_STATE"},',
        '    {DET_MODULE_ID_ECUM, BSW_SYSTEM_API_ID_RUN_OS_TASK, BSW_SYSTEM_E_UNKNOWN_OS_TASK, "ECUM_RUN_OS_TASK_UNKNOWN_TASK"},',
        '    {DET_MODULE_ID_BSWM, BSWM_API_ID_EVALUATE_MODE, BSWM_E_UNHANDLED_MODE, "BSWM_UNHANDLED_MODE"},',
        '    {DET_MODULE_ID_BSWM, BSWM_API_ID_EVALUATE_MODE, BSWM_E_INVALID_ACTION_LIST, "BSWM_INVALID_ACTION_LIST"},',
        '    {DET_MODULE_ID_BSWM, BSWM_API_ID_EVALUATE_MODE, BSWM_E_INVALID_ACTION, "BSWM_INVALID_ACTION"},',
        '    {DET_MODULE_ID_SCHM, 0x03u, 0x01u, "SCHM_UNBALANCED_EXCLUSIVE_AREA"}',
        "};",
        "",
        "const Det_ConfigType Det_Config =",
        "{",
        "    .EventConfigs = Det_EventConfigs,",
        "    .EventCount = DET_EVENT_COUNT",
        "};",
        "",
        "static boolean Det_Initialized = FALSE;",
        "static const Det_ConfigType* Det_ActiveConfigPtr = &Det_Config;",
        "static boolean Det_LastErrorValid = FALSE;",
        "static Det_ErrorRecordType Det_LastError = {0u, 0u, 0u, 0u, NULL_PTR};",
        "",
        "/**",
        " * @brief 初始化 host/system smoke 使用的 DET 运行态和 active event config。",
        " * @param configPtr 指向 Det_ConfigType，EventConfigs 必须非 NULL_PTR 且 EventCount > 0。",
        " * @note Det_ReportError 只扫描 active config 指向的事件表；启动前默认使用生成 Det_Config，便于捕获 pre-init guard 错误。",
        " */",
        "void Det_Init(const Det_ConfigType* configPtr)",
        "{",
        "    if ((configPtr != NULL_PTR) && (configPtr->EventConfigs != NULL_PTR) && (configPtr->EventCount > 0u)) {",
        "        Det_ActiveConfigPtr = configPtr;",
        "        Det_Initialized = TRUE;",
        "    }",
        "    else {",
        "        Det_ActiveConfigPtr = NULL_PTR;",
        "        Det_Initialized = FALSE;",
        "    }",
        "    Det_LastErrorValid = FALSE;",
        "}",
        "",
        "/**",
        " * @brief 读取生成 DET 运行态是否已用 Det_Config 初始化。",
        " * @param initializedPtr 输出初始化状态，必须非 NULL_PTR。",
        " * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效。",
        " */",
        "Std_ReturnType Det_IsInitialized(boolean* initializedPtr)",
        "{",
        "    if (initializedPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *initializedPtr = Det_Initialized;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 按 active Det_ConfigType 指向的事件表校验并记录 DET event。",
        " * @param moduleId AUTOSAR module id。",
        " * @param instanceId module instance id；当前 host smoke 只记录，不参与匹配。",
        " * @param apiId 触发错误的 API id。",
        " * @param errorId 生成配置中声明的错误 id。",
        " * @return E_OK 表示事件在生成表中存在并已记录；E_NOT_OK 表示事件未配置。",
        " * @note 这是无板 host/system smoke 的最小 DET 事件运行面，不替代量产 Det 存储或通知钩子。",
        " */",
        "Std_ReturnType Det_ReportError(uint16 moduleId, uint8 instanceId, uint8 apiId, uint8 errorId)",
        "{",
        "    uint8 index;",
        "",
        "    if ((Det_ActiveConfigPtr == NULL_PTR) || (Det_ActiveConfigPtr->EventConfigs == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    for (index = 0u; index < Det_ActiveConfigPtr->EventCount; index++) {",
        "        if ((Det_ActiveConfigPtr->EventConfigs[index].ModuleId == moduleId) &&",
        "            (Det_ActiveConfigPtr->EventConfigs[index].ApiId == apiId) &&",
        "            (Det_ActiveConfigPtr->EventConfigs[index].ErrorId == errorId)) {",
        "            Det_LastError.ModuleId = moduleId;",
        "            Det_LastError.InstanceId = instanceId;",
        "            Det_LastError.ApiId = apiId;",
        "            Det_LastError.ErrorId = errorId;",
        "            Det_LastError.Name = Det_ActiveConfigPtr->EventConfigs[index].Name;",
        "            Det_LastErrorValid = TRUE;",
        "            return E_OK;",
        "        }",
        "    }",
        "",
        "    return E_NOT_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取最近一次按配置表接受的 DET event 记录。",
        " * @param recordPtr 输出记录地址，必须非 NULL_PTR。",
        " * @return E_OK 表示存在已记录事件；E_NOT_OK 表示参数无效或尚无事件。",
        " */",
        "Std_ReturnType Det_GetLastError(Det_ErrorRecordType* recordPtr)",
        "{",
        "    if ((recordPtr == NULL_PTR) || (Det_LastErrorValid == FALSE)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *recordPtr = Det_LastError;",
        "    return E_OK;",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_os_cfg(project: BswProject) -> str:
    period_ms = project.com_main_tx_time_base_ms
    schedule = _bsw_main_function_schedule(project)
    lines = [
        *_header("Os_Cfg.h", "BSW mainfunction host 调度任务配置。"),
        "#ifndef OS_CFG_H_",
        "#define OS_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define OS_TASK_BSW_MAINFUNCTION 0u",
        "#define OS_ALARM_BSW_MAINFUNCTION 0u",
        "#define OS_BSW_TASK_COUNT 1u",
        "#define OS_ALARM_COUNT 1u",
        f"#define OS_TASK_BSW_MAINFUNCTION_PERIOD_MS {_u(period_ms)}",
        f"#define OS_BSW_MAINFUNCTION_COUNT {_u(len(schedule))}",
        "",
    ]
    for index, (name, _period) in enumerate(schedule):
        lines.append(f"#define OS_BSW_MAINFUNCTION_{_macro(name)} {_u(index)}")
    lines.extend(
        [
            "",
            "typedef struct Os_BswTaskScheduleConfigTypeTag",
            "{",
            "    uint8 TaskId;",
            "    uint8 AlarmId;",
            "    uint16 PeriodMs;",
            "    const char* Name;",
            "} Os_BswTaskScheduleConfigType;",
            "",
            "extern const Os_BswTaskScheduleConfigType Os_BswTaskSchedule[OS_BSW_TASK_COUNT];",
            "",
            "#endif /* OS_CFG_H_ */",
            "",
        ]
    )
    return "\n".join(lines)


def render_os_cfg_c(project: BswProject) -> str:
    period_ms = project.com_main_tx_time_base_ms
    lines = [
        *_header("Os_Cfg.c", "BSW mainfunction host task/alarm 调度表。"),
        '#include "Os_Cfg.h"',
        "",
        "const Os_BswTaskScheduleConfigType Os_BswTaskSchedule[OS_BSW_TASK_COUNT] =",
        "{",
        "    {",
        "        .TaskId = OS_TASK_BSW_MAINFUNCTION,",
        "        .AlarmId = OS_ALARM_BSW_MAINFUNCTION,",
        f"        .PeriodMs = {_u(period_ms)},",
        '        .Name = "BswMainFunctionTask"',
        "    }",
        "};",
        "",
    ]
    return "\n".join(lines)


def render_schm_cfg_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("SchM_Cfg.h", "SchM exclusive area 到 OS critical section 的绑定声明。"),
        "#ifndef SCHM_CFG_H_",
        "#define SCHM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define SCHM_OS_CRITICAL_SECTION STD_ON",
        "",
        "void SchM_Enter_BswSystem_ExclusiveArea(void);",
        "void SchM_Exit_BswSystem_ExclusiveArea(void);",
        "Std_ReturnType SchM_GetBswSystemExclusiveAreaDepth(uint8* depthPtr);",
        "Std_ReturnType SchM_CheckBswSystemExclusiveAreaBalanced(void);",
        "",
        "#endif /* SCHM_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_schm_cfg(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("SchM_Cfg.c", "SchM exclusive area 到 OS critical section 的绑定实现。"),
        '#include "SchM_Cfg.h"',
        '#include "Det_Lcfg.h"',
        '#include "Os.h"',
        "",
        "static uint8 SchM_BswSystemExclusiveAreaDepth;",
        "",
        "static void SchM_ReportUnbalancedExclusiveArea(void);",
        "",
        "/**",
        " * @brief 进入 BSW host/system smoke 的全局临界区。",
        " *",
        " * 只有最外层 enter 触发 SuspendAllInterrupts，嵌套 enter 只增加深度。",
        " * 当前无板验证不推断目标芯片中断优先级或真实 OS 资源锁策略。",
        " */",
        "void SchM_Enter_BswSystem_ExclusiveArea(void)",
        "{",
        "    if (SchM_BswSystemExclusiveAreaDepth == 0u) {",
        "        SuspendAllInterrupts();",
        "    }",
        "    if (SchM_BswSystemExclusiveAreaDepth < 0xFFu) {",
        "        SchM_BswSystemExclusiveAreaDepth++;",
        "    }",
        "}",
        "",
        "/**",
        " * @brief 退出 BSW host/system smoke 的全局临界区。",
        " *",
        " * 只有深度降到 0 时才触发 ResumeAllInterrupts；未配平 exit 会记录 Det 事件。",
        " */",
        "void SchM_Exit_BswSystem_ExclusiveArea(void)",
        "{",
        "    if (SchM_BswSystemExclusiveAreaDepth == 0u) {",
        "        SchM_ReportUnbalancedExclusiveArea();",
        "        return;",
        "    }",
        "",
        "    SchM_BswSystemExclusiveAreaDepth--;",
        "    if (SchM_BswSystemExclusiveAreaDepth == 0u) {",
        "        ResumeAllInterrupts();",
        "    }",
        "}",
        "",
        "/**",
        " * @brief 读取 BswSystem exclusive area 当前嵌套深度。",
        " * @param depthPtr 输出深度地址，必须非 NULL_PTR。",
        " * @return E_OK 表示输出参数有效；E_NOT_OK 表示参数为空。",
        " */",
        "Std_ReturnType SchM_GetBswSystemExclusiveAreaDepth(uint8* depthPtr)",
        "{",
        "    if (depthPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *depthPtr = SchM_BswSystemExclusiveAreaDepth;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 检查 BswSystem exclusive area 是否已经配平。",
        " * @return E_OK 表示深度为 0；E_NOT_OK 表示仍处于临界区并已记录 Det 事件。",
        " */",
        "Std_ReturnType SchM_CheckBswSystemExclusiveAreaBalanced(void)",
        "{",
        "    if (SchM_BswSystemExclusiveAreaDepth != 0u) {",
        "        SchM_ReportUnbalancedExclusiveArea();",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 上报 SchM exclusive area 未配平事件。",
        " * @note 该事件来自生成的 Det_EventConfigs，不推断真实 OS 错误恢复动作。",
        " */",
        "static void SchM_ReportUnbalancedExclusiveArea(void)",
        "{",
        "    (void)Det_ReportError(DET_MODULE_ID_SCHM, 0u, SCHM_API_ID_EXIT_EXCLUSIVE_AREA, SCHM_E_UNBALANCED_EXCLUSIVE_AREA);",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_ecum_cfg(project: BswProject) -> str:
    schedule = _bsw_main_function_schedule(project)
    init_sequence = _ecum_init_sequence(project)
    shutdown_sequence = _ecum_shutdown_sequence(project)
    wakeup_sources = _ecum_wakeup_sources(project)
    lines = [
        *_header("EcuM_Cfg.h", "EcuM init/shutdown/wakeup 与 BSW 调度配置宏。"),
        "#ifndef ECUM_CFG_H_",
        "#define ECUM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define ECUM_INIT_STAGE_DET 0u",
        "#define ECUM_INIT_STAGE_BSWM 1u",
        "#define ECUM_INIT_STAGE_CANIF 2u",
        "#define ECUM_INIT_STAGE_PDUR 3u",
        "#define ECUM_INIT_STAGE_COM 4u",
        "#define ECUM_INIT_STAGE_COMM 5u",
        "#define ECUM_INIT_STAGE_NVM 6u",
        "#define ECUM_INIT_STAGE_CANTP 7u",
        "#define ECUM_INIT_STAGE_DEM 8u",
        "#define ECUM_INIT_STAGE_DCM 9u",
        f"#define ECUM_INIT_STAGE_COUNT {_u(len(init_sequence))}",
        "",
        "#define ECUM_SHUTDOWN_STAGE_DCM 0u",
        "#define ECUM_SHUTDOWN_STAGE_DEM 1u",
        "#define ECUM_SHUTDOWN_STAGE_CANTP 2u",
        "#define ECUM_SHUTDOWN_STAGE_NVM 3u",
        "#define ECUM_SHUTDOWN_STAGE_COMM 4u",
        "#define ECUM_SHUTDOWN_STAGE_COM 5u",
        "#define ECUM_SHUTDOWN_STAGE_PDUR 6u",
        "#define ECUM_SHUTDOWN_STAGE_CANIF 7u",
        f"#define ECUM_SHUTDOWN_STAGE_COUNT {_u(len(shutdown_sequence))}",
        "",
        "#define ECUM_WKSOURCE_CAN 0x00000020u",
        f"#define ECUM_WAKEUP_SOURCE_COUNT {_u(len(wakeup_sources))}",
        f"#define ECUM_BSW_MAINFUNCTION_COUNT {_u(len(schedule))}",
        "",
        "#endif /* ECUM_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_ecum_lcfg_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("EcuM_Lcfg.h", "EcuM init/shutdown/wakeup 与 mainfunction 表声明。"),
        "#ifndef ECUM_LCFG_H_",
        "#define ECUM_LCFG_H_",
        "",
        '#include "EcuM_Cfg.h"',
        "",
        "typedef struct EcuM_BswInitStageTypeTag",
        "{",
        "    uint8 Stage;",
        "    const char* Name;",
        "} EcuM_BswInitStageType;",
        "",
        "typedef struct EcuM_BswShutdownStageTypeTag",
        "{",
        "    uint8 Stage;",
        "    const char* Name;",
        "} EcuM_BswShutdownStageType;",
        "",
        "typedef struct EcuM_WakeupSourceConfigTypeTag",
        "{",
        "    uint32 WakeupSource;",
        "    uint8 BswMMode;",
        "    uint16 ValidationTimeoutTicks;",
        "} EcuM_WakeupSourceConfigType;",
        "",
        "typedef struct EcuM_BswMainFunctionScheduleTypeTag",
        "{",
        "    uint8 FunctionId;",
        "    const char* Name;",
        "    uint16 PeriodMs;",
        "    uint16 PeriodTicks;",
        "} EcuM_BswMainFunctionScheduleType;",
        "",
        "extern const EcuM_BswInitStageType EcuM_BswInitSequence[ECUM_INIT_STAGE_COUNT];",
        "extern const EcuM_BswShutdownStageType EcuM_BswShutdownSequence[ECUM_SHUTDOWN_STAGE_COUNT];",
        "extern const EcuM_WakeupSourceConfigType EcuM_WakeupSources[ECUM_WAKEUP_SOURCE_COUNT];",
        "extern const EcuM_BswMainFunctionScheduleType EcuM_BswMainFunctionSchedule[ECUM_BSW_MAINFUNCTION_COUNT];",
        "",
        "#endif /* ECUM_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_ecum_lcfg(project: BswProject) -> str:
    schedule = _bsw_main_function_schedule(project)
    init_sequence = _ecum_init_sequence(project)
    shutdown_sequence = _ecum_shutdown_sequence(project)
    wakeup_sources = _ecum_wakeup_sources(project)
    lines = [
        *_header("EcuM_Lcfg.c", "EcuM init/shutdown/wakeup 与 mainfunction 表。"),
        '#include "BswM_Cfg.h"',
        '#include "EcuM_Lcfg.h"',
        '#include "Os_Cfg.h"',
        "",
        "const EcuM_BswInitStageType EcuM_BswInitSequence[ECUM_INIT_STAGE_COUNT] =",
        "{",
    ]
    for index, stage in enumerate(init_sequence):
        comma = "," if index < len(init_sequence) - 1 else ""
        lines.append(f'    {{{_ecum_init_stage_macro(stage)}, "{_ecum_init_stage_call_name(stage)}"}}{comma}')
    lines.extend(["};", "", "const EcuM_BswShutdownStageType EcuM_BswShutdownSequence[ECUM_SHUTDOWN_STAGE_COUNT] =", "{"])
    for index, stage in enumerate(shutdown_sequence):
        comma = "," if index < len(shutdown_sequence) - 1 else ""
        lines.append(f'    {{{_ecum_shutdown_stage_macro(stage)}, "{_ecum_shutdown_stage_call_name(stage)}"}}{comma}')
    lines.extend(["};", "", "const EcuM_WakeupSourceConfigType EcuM_WakeupSources[ECUM_WAKEUP_SOURCE_COUNT] =", "{"])
    for index, source in enumerate(wakeup_sources):
        comma = "," if index < len(wakeup_sources) - 1 else ""
        lines.append(
            f"    {{{_hex_u(source.wakeup_source)}, {_bswm_ecum_mode_macro(source.bswm_mode)}, {_u(source.validation_timeout_ticks)}}}{comma}"
        )
    lines.extend(["};", "", "const EcuM_BswMainFunctionScheduleType EcuM_BswMainFunctionSchedule[ECUM_BSW_MAINFUNCTION_COUNT] =", "{"])
    for index, (name, period_ms) in enumerate(schedule):
        comma = "," if index < len(schedule) - 1 else ""
        ticks = max(1, (period_ms + project.com_main_tx_time_base_ms - 1) // project.com_main_tx_time_base_ms)
        lines.append(
            f'    {{OS_BSW_MAINFUNCTION_{_macro(name)}, "{name}", {_u(period_ms)}, {_u(ticks)}}}{comma}'
        )
    lines.extend(["};", ""])
    return "\n".join(lines)


def render_ecum_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("EcuM.h", "EcuM host runtime 的 wakeup validation 与 mainfunction 接口。"),
        "#ifndef ECUM_H_",
        "#define ECUM_H_",
        "",
        '#include "EcuM_Lcfg.h"',
        "",
        "#define ECUM_STATE_UNINIT 0u",
        "#define ECUM_STATE_STARTUP 1u",
        "#define ECUM_STATE_RUN 2u",
        "#define ECUM_STATE_SHUTDOWN 3u",
        "#define ECUM_RESET_TYPE_NONE 0u",
        "#define ECUM_RESET_TYPE_HARD 1u",
        "",
        "void EcuM_Init(void);",
        "void EcuM_Shutdown(void);",
        "Std_ReturnType EcuM_RequestReset(uint8 resetType);",
        "Std_ReturnType EcuM_GetResetRequest(boolean* requestedPtr, uint8* resetTypePtr);",
        "void EcuM_ClearWakeupValidation(void);",
        "void EcuM_StartWakeupValidation(uint32 wakeupSource, uint16 validationTicks);",
        "Std_ReturnType EcuM_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr);",
        "void EcuM_MainFunction(void);",
        "Std_ReturnType EcuM_GetMainFunctionCount(uint16* countPtr);",
        "Std_ReturnType EcuM_GetState(uint8* statePtr);",
        "",
        "#endif /* ECUM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_ecum(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("EcuM.c", "EcuM host runtime 的 wakeup validation 与 mainfunction 实现。"),
        '#include "EcuM.h"',
        '#include "BswM.h"',
        '#include "Det_Lcfg.h"',
        *(['#include "NvM_Lcfg.h"'] if project.nvm_blocks else []),
        *(['#include "CanTp_Lcfg.h"'] if project.diagnostics is not None else []),
        *(['#include "Dem_Lcfg.h"'] if project.diagnostics is not None else []),
        *(['#include "Dcm_Lcfg.h"'] if project.diagnostics is not None else []),
        "",
        "typedef struct CanIf_ConfigTypeTag CanIf_ConfigType;",
        "typedef struct PduR_PBConfigTypeTag PduR_PBConfigType;",
        "typedef struct Com_ConfigTypeTag Com_ConfigType;",
        "typedef struct ComM_ConfigTypeTag ComM_ConfigType;",
        "",
        "extern const CanIf_ConfigType CanIf_Config;",
        "extern const PduR_PBConfigType PduR_Config;",
        "extern const Com_ConfigType Com_Config;",
        "extern const ComM_ConfigType ComM_Config;",
        "",
        "extern void CanIf_Init(const CanIf_ConfigType* configPtr);",
        "extern void PduR_Init(const PduR_PBConfigType* configPtr);",
        "extern void Com_Init(const Com_ConfigType* configPtr);",
        "extern void ComM_Init(const ComM_ConfigType* configPtr);",
        *(["extern void NvM_Init(const void* configPtr);", "extern void NvM_DeInit(void);"] if project.nvm_blocks else []),
        "extern void CanIf_DeInit(void);",
        "extern void PduR_DeInit(void);",
        "extern void Com_DeInit(void);",
        "extern void ComM_DeInit(void);",
        *(
            [
                "extern void CanTp_Init(const void* configPtr);",
                "extern void CanTp_DeInit(void);",
                "extern void Dem_Init(const Dem_ConfigType* configPtr);",
                "extern void Dem_DeInit(void);",
                "extern void Dcm_Init(const Dcm_ConfigType* configPtr);",
                "extern void Dcm_DeInit(void);",
            ]
            if project.diagnostics is not None
            else []
        ),
        "",
        "static uint8 EcuM_State = ECUM_STATE_UNINIT;",
        "static uint32 EcuM_WakeupValidationSource;",
        "static uint16 EcuM_WakeupValidationTicks;",
        "static uint16 EcuM_MainFunctionCallCount;",
        "static boolean EcuM_ResetRequested;",
        "static uint8 EcuM_ResetType = ECUM_RESET_TYPE_NONE;",
        "",
        "static void EcuM_ExecuteInitStage(uint8 stage);",
        "static void EcuM_ExecuteShutdownStage(uint8 stage);",
        "",
        "/**",
        " * @brief 按生成的 EcuM init 表执行 BSW 初始化序列。",
        " * @note 该入口把初始化顺序收束到 EcuM 模块状态机中，不再由 Bsw_System 直接驱动模块调用。",
        " */",
        "void EcuM_Init(void)",
        "{",
        "    uint8 index;",
        "",
        "    EcuM_ResetRequested = FALSE;",
        "    EcuM_ResetType = ECUM_RESET_TYPE_NONE;",
        "    EcuM_State = ECUM_STATE_STARTUP;",
        "    for (index = 0u; index < ECUM_INIT_STAGE_COUNT; index++) {",
        "        EcuM_ExecuteInitStage(EcuM_BswInitSequence[index].Stage);",
        "    }",
        "    EcuM_State = ECUM_STATE_RUN;",
        "}",
        "",
        "/**",
        " * @brief 按生成的 EcuM shutdown 表执行 BSW 关闭序列。",
        " * @note 该入口把关机顺序收束到 EcuM 模块状态机中，不再由 Bsw_System 直接驱动模块调用。",
        " */",
        "void EcuM_Shutdown(void)",
        "{",
        "    uint8 index;",
        "",
        "    EcuM_State = ECUM_STATE_SHUTDOWN;",
        "    for (index = 0u; index < ECUM_SHUTDOWN_STAGE_COUNT; index++) {",
        "        EcuM_ExecuteShutdownStage(EcuM_BswShutdownSequence[index].Stage);",
        "    }",
        "    EcuM_ClearWakeupValidation();",
        "}",
        "",
        "/**",
        " * @brief 清除当前 wakeup validation 窗口。",
        " * @note 该 host runtime 只维护生成配置可观察的 source/tick 预算，不模拟完整 EcuM 状态机。",
        " */",
        "void EcuM_ClearWakeupValidation(void)",
        "{",
        "    EcuM_WakeupValidationSource = 0u;",
        "    EcuM_WakeupValidationTicks = 0u;",
        "}",
        "",
        "/**",
        " * @brief 启动由生成 EcuM wakeup source 表给出的 validation 窗口。",
        " * @param wakeupSource EcuM_WakeupSources 表中的唤醒源位图；0 表示无活动窗口。",
        " * @param validationTicks 由 ValidationTimeoutTicks 生成的 EcuM_MainFunction tick 预算。",
        " *",
        " * validationTicks 为 0 时立即保持 idle，避免把零超时配置误当成无限窗口。",
        " */",
        "void EcuM_StartWakeupValidation(uint32 wakeupSource, uint16 validationTicks)",
        "{",
        "    if (EcuM_State != ECUM_STATE_RUN) {",
        "        EcuM_ClearWakeupValidation();",
        "        return;",
        "    }",
        "",
        "    if ((wakeupSource == 0u) || (validationTicks == 0u)) {",
        "        EcuM_ClearWakeupValidation();",
        "        return;",
        "    }",
        "",
        "    EcuM_WakeupValidationSource = wakeupSource;",
        "    EcuM_WakeupValidationTicks = validationTicks;",
        "}",
        "",
        "/**",
        " * @brief 推进 EcuM host mainfunction，并消耗 wakeup validation 预算。",
        " *",
        " * 每次调用代表一个由生成 OS/mainfunction 调度表触发的 EcuM tick；计数器用于",
        " * smoke 验证真实调度调用到了生成 EcuM runtime，而不是本地空桩。",
        " */",
        "void EcuM_MainFunction(void)",
        "{",
        "    if ((EcuM_State == ECUM_STATE_UNINIT) || (EcuM_State == ECUM_STATE_SHUTDOWN)) {",
        "        return;",
        "    }",
        "",
        "    if (EcuM_MainFunctionCallCount < 0xFFFFu) {",
        "        EcuM_MainFunctionCallCount++;",
        "    }",
        "    if (EcuM_WakeupValidationTicks > 0u) {",
        "        EcuM_WakeupValidationTicks--;",
        "        if (EcuM_WakeupValidationTicks == 0u) {",
        "            EcuM_WakeupValidationSource = 0u;",
        "        }",
        "    }",
        "}",
        "",
        "/**",
        " * @brief 读取当前 wakeup validation 预算状态。",
        " * @param wakeupSourcePtr 输出活动唤醒源；无活动窗口时为 0，必须非 NULL_PTR。",
        " * @param ticksRemainingPtr 输出剩余 EcuM_MainFunction tick 数，必须非 NULL_PTR。",
        " * @return E_OK 表示输出参数有效；E_NOT_OK 表示任一参数为空。",
        " */",
        "Std_ReturnType EcuM_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr)",
        "{",
        "    if ((wakeupSourcePtr == NULL_PTR) || (ticksRemainingPtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *wakeupSourcePtr = EcuM_WakeupValidationSource;",
        "    *ticksRemainingPtr = EcuM_WakeupValidationTicks;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取 EcuM_MainFunction 被生成调度链调用的次数。",
        " * @param countPtr 输出调用计数，必须非 NULL_PTR。",
        " * @return E_OK 表示输出参数有效；E_NOT_OK 表示参数为空。",
        " * @note 该计数只用于 host smoke 证明调度链真实进入生成 EcuM runtime。",
        " */",
        "Std_ReturnType EcuM_GetMainFunctionCount(uint16* countPtr)",
        "{",
        "    if (countPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *countPtr = EcuM_MainFunctionCallCount;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取 EcuM host runtime 的当前状态。",
        " * @param statePtr 输出状态地址，必须非 NULL_PTR。",
        " * @return E_OK 表示输出参数有效；E_NOT_OK 表示参数为空。",
        " */",
        "Std_ReturnType EcuM_GetState(uint8* statePtr)",
        "{",
        "    if (statePtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *statePtr = EcuM_State;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 接收诊断或系统管理触发的 ECU reset 请求。",
        " * @param resetType Reset 类型；当前 host runtime 只接受 ECUM_RESET_TYPE_HARD。",
        " * @return E_OK 表示 reset 请求已锁存；E_NOT_OK 表示状态或类型无效。",
        " * @note 该接口只记录请求并清理 wakeup validation，真正 shutdown 由 Bsw_System 调度帧统一执行。",
        " */",
        "Std_ReturnType EcuM_RequestReset(uint8 resetType)",
        "{",
        "    if ((EcuM_State != ECUM_STATE_RUN) || (resetType != ECUM_RESET_TYPE_HARD)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    EcuM_ResetRequested = TRUE;",
        "    EcuM_ResetType = resetType;",
        "    EcuM_ClearWakeupValidation();",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取当前是否存在已锁存的 ECU reset 请求。",
        " * @param requestedPtr 输出 reset 请求状态，必须非 NULL_PTR。",
        " * @param resetTypePtr 输出 reset 类型；无请求时为 ECUM_RESET_TYPE_NONE，必须非 NULL_PTR。",
        " * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效。",
        " */",
        "Std_ReturnType EcuM_GetResetRequest(boolean* requestedPtr, uint8* resetTypePtr)",
        "{",
        "    if ((requestedPtr == NULL_PTR) || (resetTypePtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *requestedPtr = EcuM_ResetRequested;",
        "    *resetTypePtr = EcuM_ResetRequested ? EcuM_ResetType : ECUM_RESET_TYPE_NONE;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 根据生成的 EcuM init stage 分发到对应 BSW init API。",
        " * @param stage EcuM_BswInitSequence 中的 stage 编号。",
        " * @note 通信基础模块传入生成 PB 配置对象；未配置模块的 stage 保持 no-op，避免无板 smoke 伪造不存在的模块接入。",
        " */",
        "static void EcuM_ExecuteInitStage(uint8 stage)",
        "{",
        "    switch (stage) {",
        "    case ECUM_INIT_STAGE_DET:",
        "        Det_Init(&Det_Config);",
        "        break;",
        "    case ECUM_INIT_STAGE_BSWM:",
        "        BswM_Init(&BswM_Config);",
        "        break;",
        "    case ECUM_INIT_STAGE_CANIF:",
        "        CanIf_Init(&CanIf_Config);",
        "        break;",
        "    case ECUM_INIT_STAGE_PDUR:",
        "        PduR_Init(&PduR_Config);",
        "        break;",
        "    case ECUM_INIT_STAGE_COM:",
        "        Com_Init(&Com_Config);",
        "        break;",
        "    case ECUM_INIT_STAGE_COMM:",
        "        ComM_Init(&ComM_Config);",
        "        break;",
    ]
    if project.nvm_blocks:
        lines.extend(
            [
                "    case ECUM_INIT_STAGE_NVM:",
                "        NvM_Init((const void*)&NvM_Config);",
                "        break;",
            ]
        )
    else:
        lines.extend(
            [
                "    case ECUM_INIT_STAGE_NVM:",
                "        break;",
            ]
        )
    if project.diagnostics is not None:
        lines.extend(
            [
                "    case ECUM_INIT_STAGE_CANTP:",
                "        CanTp_Init((const void*)CanTp_ChannelConfig);",
                "        break;",
                "    case ECUM_INIT_STAGE_DEM:",
                "        Dem_Init(&Dem_Config);",
                "        break;",
                "    case ECUM_INIT_STAGE_DCM:",
                "        Dcm_Init(&Dcm_Config);",
                "        break;",
            ]
        )
    lines.extend(
        [
            "    default:",
            "        break;",
            "    }",
            "}",
            "",
            "/**",
            " * @brief 根据生成的 EcuM shutdown stage 分发到对应 BSW deinit API。",
            " * @param stage EcuM_BswShutdownSequence 中的 stage 编号。",
            " * @note shutdown 仅覆盖已接入配置生成与 smoke 的通信模块边界。",
            " */",
            "static void EcuM_ExecuteShutdownStage(uint8 stage)",
            "{",
            "    switch (stage) {",
            "    case ECUM_SHUTDOWN_STAGE_DCM:",
        ]
    )
    if project.diagnostics is not None:
        lines.append("        Dcm_DeInit();")
    lines.extend(
        [
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_DEM:",
        ]
    )
    if project.diagnostics is not None:
        lines.append("        Dem_DeInit();")
    lines.extend(
        [
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_CANTP:",
        ]
    )
    if project.diagnostics is not None:
        lines.append("        CanTp_DeInit();")
    lines.extend(
        [
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_NVM:",
        ]
    )
    if project.nvm_blocks:
        lines.append("        NvM_DeInit();")
    lines.extend(
        [
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_COMM:",
        ]
    )
    if project.network_management is not None:
        lines.append("        ComM_DeInit();")
    lines.extend(
        [
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_COM:",
            "        Com_DeInit();",
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_PDUR:",
            "        PduR_DeInit();",
            "        break;",
            "    case ECUM_SHUTDOWN_STAGE_CANIF:",
            "        CanIf_DeInit();",
            "        break;",
            "    default:",
            "        break;",
            "    }",
            "}",
            "",
        ]
    )
    return "\n".join(lines)


def render_bswm_cfg(project: BswProject) -> str:
    action_lists = _bswm_action_lists(project)
    mode_rules = _bswm_mode_rules(project)
    action_item_count = sum(len(action_list.actions) for action_list in action_lists)
    action_list_history_capacity = _bswm_action_list_history_capacity(project)
    lines = [
        *_header("BswM_Cfg.h", "BswM mode arbitration 最小配置宏。"),
        "#ifndef BSWM_CFG_H_",
        "#define BSWM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define BSWM_MODE_SOURCE_ECUM 0u",
        "#define BSWM_MODE_ECUM_STARTUP 0u",
        "#define BSWM_MODE_ECUM_RUN 1u",
        "#define BSWM_MODE_ECUM_WAKEUP 2u",
        "#define BSWM_MODE_ECUM_SHUTDOWN 3u",
        "",
        "#define BSWM_ACTION_INIT_COMMUNICATION 0u",
        "#define BSWM_ACTION_ENABLE_COMMUNICATION 1u",
        "#define BSWM_ACTION_VALIDATE_WAKEUP 2u",
        "#define BSWM_ACTION_PREPARE_SHUTDOWN 3u",
        "",
    ]
    for index, action_list in enumerate(action_lists):
        lines.append(f"#define {_bswm_action_list_macro(action_list.name)} {_u(index)}")
    lines.extend(
        [
            f"#define BSWM_ACTION_LIST_COUNT {_u(len(action_lists))}",
            f"#define BSWM_ACTION_LIST_ITEM_COUNT {_u(action_item_count)}",
            "#define BSWM_ACTION_INVALID 0xFFu",
            "#define BSWM_ACTION_LIST_INVALID 0xFFu",
            f"#define BSWM_ACTION_LIST_HISTORY_CAPACITY {_u(action_list_history_capacity)}",
            "",
            f"#define BSWM_MODE_RULE_COUNT {_u(len(mode_rules))}",
            "",
            "#endif /* BSWM_CFG_H_ */",
            "",
        ]
    )
    return "\n".join(lines)


def render_bswm_lcfg_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("BswM_Lcfg.h", "BswM mode arbitration 规则表声明。"),
        "#ifndef BSWM_LCFG_H_",
        "#define BSWM_LCFG_H_",
        "",
        '#include "BswM_Cfg.h"',
        "",
        "typedef struct BswM_ActionListTypeTag",
        "{",
        "    uint8 ActionListId;",
        "    uint8 FirstItemIndex;",
        "    uint8 ItemCount;",
        "    const char* Name;",
        "} BswM_ActionListType;",
        "",
        "typedef struct BswM_ActionListItemTypeTag",
        "{",
        "    uint8 Action;",
        "    const char* Name;",
        "} BswM_ActionListItemType;",
        "",
        "typedef struct BswM_ModeRuleTypeTag",
        "{",
        "    uint8 ModeSource;",
        "    uint8 RequestedMode;",
        "    uint8 ActionListId;",
        "    uint8 Priority;",
        "} BswM_ModeRuleType;",
        "",
        "typedef struct BswM_ConfigTypeTag",
        "{",
        "    const BswM_ActionListType* ActionLists;",
        "    uint8 ActionListCount;",
        "    const BswM_ActionListItemType* ActionListItems;",
        "    uint8 ActionListItemCount;",
        "    const BswM_ModeRuleType* ModeRules;",
        "    uint8 ModeRuleCount;",
        "} BswM_ConfigType;",
        "",
        "extern const BswM_ActionListType BswM_ActionLists[BSWM_ACTION_LIST_COUNT];",
        "extern const BswM_ActionListItemType BswM_ActionListItems[BSWM_ACTION_LIST_ITEM_COUNT];",
        "extern const BswM_ModeRuleType BswM_ModeRules[BSWM_MODE_RULE_COUNT];",
        "extern const BswM_ConfigType BswM_Config;",
        "",
        "#endif /* BSWM_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_bswm_lcfg(project: BswProject) -> str:
    action_lists = _bswm_action_lists(project)
    mode_rules = _bswm_mode_rules(project)
    lines = [
        *_header("BswM_Lcfg.c", "BswM mode arbitration 规则表。"),
        '#include "BswM_Lcfg.h"',
        "",
        "const BswM_ActionListItemType BswM_ActionListItems[BSWM_ACTION_LIST_ITEM_COUNT] =",
        "{",
    ]
    flattened_actions = [action for action_list in action_lists for action in action_list.actions]
    for index, action in enumerate(flattened_actions):
        comma = "," if index < len(flattened_actions) - 1 else ""
        lines.append(f'    {{.Action = {_bswm_action_macro(action)}, .Name = "{action}"}}{comma}')
    lines.extend(["};", "", "const BswM_ActionListType BswM_ActionLists[BSWM_ACTION_LIST_COUNT] =", "{"])
    first_item_index = 0
    for index, action_list in enumerate(action_lists):
        comma = "," if index < len(action_lists) - 1 else ""
        lines.append(
            f'    {{.ActionListId = {_bswm_action_list_macro(action_list.name)}, .FirstItemIndex = {_u(first_item_index)}, '
            f'.ItemCount = {_u(len(action_list.actions))}, .Name = "{action_list.name}ActionList"}}{comma}'
        )
        first_item_index += len(action_list.actions)
    lines.extend(["};", "", "const BswM_ModeRuleType BswM_ModeRules[BSWM_MODE_RULE_COUNT] =", "{"])
    for index, rule in enumerate(mode_rules):
        comma = "," if index < len(mode_rules) - 1 else ""
        lines.append(
            f"    {{.ModeSource = BSWM_MODE_SOURCE_ECUM, .RequestedMode = {_bswm_ecum_mode_macro(rule.requested_mode)}, "
            f".ActionListId = {_bswm_action_list_macro(rule.action_list)}, .Priority = {_u(rule.priority)}}}{comma}"
        )
    lines.extend(
        [
            "};",
            "",
            "const BswM_ConfigType BswM_Config =",
            "{",
            "    .ActionLists = BswM_ActionLists,",
            "    .ActionListCount = BSWM_ACTION_LIST_COUNT,",
            "    .ActionListItems = BswM_ActionListItems,",
            "    .ActionListItemCount = BSWM_ACTION_LIST_ITEM_COUNT,",
            "    .ModeRules = BswM_ModeRules,",
            "    .ModeRuleCount = BSWM_MODE_RULE_COUNT",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_bswm_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("BswM.h", "BswM host runtime 初始化与 mainfunction 接口。"),
        "#ifndef BSWM_H_",
        "#define BSWM_H_",
        "",
        '#include "BswM_Lcfg.h"',
        "",
        "void BswM_Init(const BswM_ConfigType* configPtr);",
        "void BswM_MainFunction(void);",
        "void BswM_ResetRuntime(void);",
        "Std_ReturnType BswM_IsInitialized(boolean* initializedPtr);",
        "Std_ReturnType BswM_GetMainFunctionCount(uint16* countPtr);",
        "Std_ReturnType BswM_EvaluateEcuMMode(uint8 requestedMode, uint8* actionPtr);",
        "Std_ReturnType BswM_GetLastExecutedAction(uint8* actionListPtr, uint8* actionPtr);",
        "Std_ReturnType BswM_GetActionState(boolean* communicationInitializedPtr, boolean* communicationEnabledPtr, boolean* wakeupValidatedPtr, boolean* shutdownPreparedPtr);",
        "Std_ReturnType BswM_GetExecutedActionHistory(uint8* countPtr, uint8* actionsPtr, uint8 maxActions);",
        "Std_ReturnType BswM_GetExecutedActionListHistory(uint8* countPtr, uint8* actionListsPtr, uint8 maxActionLists);",
        "",
        "#endif /* BSWM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_bswm(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("BswM.c", "BswM host runtime 初始化与 mainfunction 计数实现。"),
        '#include "BswM.h"',
        '#include "Det_Lcfg.h"',
        "",
        "static const BswM_ConfigType* BswM_ActiveConfigPtr = &BswM_Config;",
        "static boolean BswM_Initialized;",
        "static uint16 BswM_MainFunctionCallCount;",
        "static uint8 BswM_LastExecutedActionList = BSWM_ACTION_LIST_INVALID;",
        "static uint8 BswM_LastExecutedAction = BSWM_ACTION_INVALID;",
        "static uint8 BswM_ExecutedActionHistory[BSWM_ACTION_LIST_ITEM_COUNT];",
        "static uint8 BswM_ExecutedActionCount;",
        "static uint8 BswM_ExecutedActionListHistory[BSWM_ACTION_LIST_HISTORY_CAPACITY];",
        "static uint8 BswM_ExecutedActionListCount;",
        "static boolean BswM_CommunicationInitialized;",
        "static boolean BswM_CommunicationEnabled;",
        "static boolean BswM_WakeupValidated;",
        "static boolean BswM_ShutdownPrepared;",
        "",
        "static void BswM_ReportUnhandledMode(void);",
        "static void BswM_ReportInvalidActionList(void);",
        "static void BswM_ReportInvalidAction(void);",
        "static Std_ReturnType BswM_ApplyAction(uint8 action);",
        "static Std_ReturnType BswM_ExecuteActionList(uint8 actionListId, uint8* actionPtr);",
        "",
        "/**",
        " * @brief 使用生成的 BswM_Config 初始化 BswM host runtime。",
        " * @param configPtr 必须指向本工程生成的 BswM_Config。",
        " * @note action arbitration 由本文件的 active config runtime 执行，不再放在 Bsw_System 胶水层。",
        " */",
        "void BswM_Init(const BswM_ConfigType* configPtr)",
        "{",
        "    BswM_ActiveConfigPtr = configPtr;",
        "    BswM_Initialized = (configPtr == &BswM_Config) ? TRUE : FALSE;",
        "    BswM_MainFunctionCallCount = 0u;",
        "}",
        "",
        "/**",
        " * @brief 复位 BswM action-list 历史与可观察 action 状态。",
        " *",
        " * Bsw_System 在 startup arbitration 前调用该入口，保证 startup/run/shutdown",
        " * 历史来自本次系统生命周期；BswM_Init 只标记配置已完成初始化，不清掉 startup 证据。",
        " */",
        "void BswM_ResetRuntime(void)",
        "{",
        "    BswM_ActiveConfigPtr = &BswM_Config;",
        "    BswM_Initialized = FALSE;",
        "    BswM_LastExecutedActionList = BSWM_ACTION_LIST_INVALID;",
        "    BswM_LastExecutedAction = BSWM_ACTION_INVALID;",
        "    BswM_ExecutedActionCount = 0u;",
        "    BswM_ExecutedActionListCount = 0u;",
        "    BswM_CommunicationInitialized = FALSE;",
        "    BswM_CommunicationEnabled = FALSE;",
        "    BswM_WakeupValidated = FALSE;",
        "    BswM_ShutdownPrepared = FALSE;",
        "}",
        "",
        "/**",
        " * @brief 推进 BswM host mainfunction 调用计数。",
        " *",
        " * 只有使用生成 BswM_Config 完成初始化后才累计，用于 smoke 区分",
        " * OS/mainfunction 调度链是否真正进入生成 BswM runtime。",
        " */",
        "void BswM_MainFunction(void)",
        "{",
        "    if (BswM_Initialized == TRUE) {",
        "        if (BswM_MainFunctionCallCount < 0xFFFFu) {",
        "            BswM_MainFunctionCallCount++;",
        "        }",
        "    }",
        "}",
        "",
        "/**",
        " * @brief 读取 BswM runtime 是否已绑定生成配置。",
        " * @param initializedPtr 输出初始化状态，必须非 NULL_PTR。",
        " * @return E_OK 表示输出有效；E_NOT_OK 表示参数为空。",
        " */",
        "Std_ReturnType BswM_IsInitialized(boolean* initializedPtr)",
        "{",
        "    if (initializedPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *initializedPtr = ((BswM_Initialized == TRUE) &&",
        "        (BswM_ActiveConfigPtr == &BswM_Config)) ? TRUE : FALSE;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取 BswM_MainFunction 被生成调度链调用的次数。",
        " * @param countPtr 输出调用计数，必须非 NULL_PTR。",
        " * @return E_OK 表示输出有效；E_NOT_OK 表示参数为空。",
        " */",
        "Std_ReturnType BswM_GetMainFunctionCount(uint16* countPtr)",
        "{",
        "    if (countPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *countPtr = BswM_MainFunctionCallCount;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 执行 EcuM mode 到 BswM action 的优先级仲裁。",
        " * @param requestedMode EcuM 请求模式。",
        " * @param actionPtr 输出匹配到的 BswM action，必须非 NULL_PTR。",
        " * @return E_OK 表示匹配到规则；E_NOT_OK 表示参数无效或没有匹配规则。",
        " * @note 生成表允许同一 mode 存在多条候选规则，数值更大的 Priority 胜出。",
        " */",
        "Std_ReturnType BswM_EvaluateEcuMMode(uint8 requestedMode, uint8* actionPtr)",
        "{",
        "    uint8 index;",
        "    uint8 selectedActionList = BSWM_ACTION_LIST_INVALID;",
        "    uint8 selectedPriority = 0u;",
        "    boolean matched = FALSE;",
        "",
        "    if ((actionPtr == NULL_PTR) || (BswM_ActiveConfigPtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *actionPtr = BSWM_ACTION_INVALID;",
        "    for (index = 0u; index < BswM_ActiveConfigPtr->ModeRuleCount; index++) {",
        "        if ((BswM_ActiveConfigPtr->ModeRules[index].ModeSource == BSWM_MODE_SOURCE_ECUM) &&",
        "            (BswM_ActiveConfigPtr->ModeRules[index].RequestedMode == requestedMode)) {",
        "            if ((matched == FALSE) || (BswM_ActiveConfigPtr->ModeRules[index].Priority > selectedPriority)) {",
        "                selectedActionList = BswM_ActiveConfigPtr->ModeRules[index].ActionListId;",
        "                selectedPriority = BswM_ActiveConfigPtr->ModeRules[index].Priority;",
        "                matched = TRUE;",
        "            }",
        "        }",
        "    }",
        "",
        "    if (matched == TRUE) {",
        "        return BswM_ExecuteActionList(selectedActionList, actionPtr);",
        "    }",
        "",
        "    BswM_ReportUnhandledMode();",
        "    return E_NOT_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取 host smoke 中最近一次 BswM action list 执行结果。",
        " * @param actionListPtr 输出 action list id，必须非 NULL_PTR。",
        " * @param actionPtr 输出 action id，必须非 NULL_PTR。",
        " * @return E_OK 表示输出参数有效；E_NOT_OK 表示参数无效。",
        " */",
        "Std_ReturnType BswM_GetLastExecutedAction(uint8* actionListPtr, uint8* actionPtr)",
        "{",
        "    if ((actionListPtr == NULL_PTR) || (actionPtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *actionListPtr = BswM_LastExecutedActionList;",
        "    *actionPtr = BswM_LastExecutedAction;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取 BswM action list 产生的可观察动作状态。",
        " * @param communicationInitializedPtr 输出 InitCommunication 是否已执行，必须非 NULL_PTR。",
        " * @param communicationEnabledPtr 输出 EnableCommunication 是否已执行且未被 PrepareShutdown 清除，必须非 NULL_PTR。",
        " * @param wakeupValidatedPtr 输出 ValidateWakeup 是否已执行，必须非 NULL_PTR。",
        " * @param shutdownPreparedPtr 输出 PrepareShutdown 是否已执行，必须非 NULL_PTR。",
        " * @return E_OK 表示全部输出有效；E_NOT_OK 表示任一输出参数无效。",
        " * @note 该状态只把生成 action 语义推进到可验证边界，不替代真实 ComM/CanSM mode switch。",
        " */",
        "Std_ReturnType BswM_GetActionState(boolean* communicationInitializedPtr, boolean* communicationEnabledPtr, boolean* wakeupValidatedPtr, boolean* shutdownPreparedPtr)",
        "{",
        "    if ((communicationInitializedPtr == NULL_PTR) ||",
        "        (communicationEnabledPtr == NULL_PTR) ||",
        "        (wakeupValidatedPtr == NULL_PTR) ||",
        "        (shutdownPreparedPtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *communicationInitializedPtr = BswM_CommunicationInitialized;",
        "    *communicationEnabledPtr = BswM_CommunicationEnabled;",
        "    *wakeupValidatedPtr = BswM_WakeupValidated;",
        "    *shutdownPreparedPtr = BswM_ShutdownPrepared;",
        "    return E_OK;",
        "}",
        "",
        "/**",
        " * @brief 读取最近一次 BswM action list 的有序 action 执行历史。",
        " * @param countPtr 输出实际执行 action 数量，必须非 NULL_PTR。",
        " * @param actionsPtr 输出 action 数组；当 count 非 0 时必须非 NULL_PTR。",
        " * @param maxActions actionsPtr 可接收的 action 数量。",
        " * @return E_OK 表示全部历史已复制；E_NOT_OK 表示参数无效或输出容量不足。",
        " */",
        "Std_ReturnType BswM_GetExecutedActionHistory(uint8* countPtr, uint8* actionsPtr, uint8 maxActions)",
        "{",
        "    uint8 index;",
        "    uint8 copyCount;",
        "    Std_ReturnType result = E_OK;",
        "",
        "    if (countPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *countPtr = BswM_ExecutedActionCount;",
        "    if (BswM_ExecutedActionCount == 0u) {",
        "        return E_OK;",
        "    }",
        "",
        "    if (actionsPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    copyCount = BswM_ExecutedActionCount;",
        "    if (copyCount > maxActions) {",
        "        copyCount = maxActions;",
        "        result = E_NOT_OK;",
        "    }",
        "",
        "    for (index = 0u; index < copyCount; index++) {",
        "        actionsPtr[index] = BswM_ExecutedActionHistory[index];",
        "    }",
        "",
        "    return result;",
        "}",
        "",
        "/**",
        " * @brief 读取当前 BswM action list 执行历史。",
        " * @param countPtr 输出已记录 action list 数量，必须非 NULL_PTR。",
        " * @param actionListsPtr 输出 action list id 数组；当 count 非 0 时必须非 NULL_PTR。",
        " * @param maxActionLists actionListsPtr 可接收的 action list 数量。",
        " * @return E_OK 表示全部历史已复制；E_NOT_OK 表示参数无效或输出容量不足。",
        " */",
        "Std_ReturnType BswM_GetExecutedActionListHistory(uint8* countPtr, uint8* actionListsPtr, uint8 maxActionLists)",
        "{",
        "    uint8 index;",
        "    uint8 copyCount;",
        "    Std_ReturnType result = E_OK;",
        "",
        "    if (countPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    *countPtr = BswM_ExecutedActionListCount;",
        "    if (BswM_ExecutedActionListCount == 0u) {",
        "        return E_OK;",
        "    }",
        "",
        "    if (actionListsPtr == NULL_PTR) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    copyCount = BswM_ExecutedActionListCount;",
        "    if (copyCount > maxActionLists) {",
        "        copyCount = maxActionLists;",
        "        result = E_NOT_OK;",
        "    }",
        "",
        "    for (index = 0u; index < copyCount; index++) {",
        "        actionListsPtr[index] = BswM_ExecutedActionListHistory[index];",
        "    }",
        "",
        "    return result;",
        "}",
        "",
        "/**",
        " * @brief 将未被生成规则处理的 BswM mode 映射成 DET event。",
        " * @note 该事件只证明仲裁失败路径可观测，不推断真实 BswM recovery action。",
        " */",
        "static void BswM_ReportUnhandledMode(void)",
        "{",
        "    (void)Det_ReportError(DET_MODULE_ID_BSWM, 0u, BSWM_API_ID_EVALUATE_MODE, BSWM_E_UNHANDLED_MODE);",
        "}",
        "",
        "/**",
        " * @brief 将匹配到但无法执行的 BswM action list 映射成 DET event。",
        " * @note 该路径覆盖 mode rule 指向缺失、空表或越界 action item 的配置错误。",
        " */",
        "static void BswM_ReportInvalidActionList(void)",
        "{",
        "    (void)Det_ReportError(DET_MODULE_ID_BSWM, 0u, BSWM_API_ID_EVALUATE_MODE, BSWM_E_INVALID_ACTION_LIST);",
        "}",
        "",
        "/**",
        " * @brief 将 action list item 中未知的 BswM action 映射成 DET event。",
        " * @note 该路径覆盖 active config 被破坏或外部集成传入非生成 action 表的场景。",
        " */",
        "static void BswM_ReportInvalidAction(void)",
        "{",
        "    (void)Det_ReportError(DET_MODULE_ID_BSWM, 0u, BSWM_API_ID_EVALUATE_MODE, BSWM_E_INVALID_ACTION);",
        "}",
        "",
        "/**",
        " * @brief 执行生成的 BswM action list 并记录可观测结果。",
        " * @param actionListId 待执行的 action list id。",
        " * @param actionPtr 输出 action list 内的 action id，必须非 NULL_PTR。",
        " * @return E_OK 表示 action list 存在且所有 action 已执行；E_NOT_OK 表示参数、id 或 action item 无效。",
        " */",
        "static Std_ReturnType BswM_ExecuteActionList(uint8 actionListId, uint8* actionPtr)",
        "{",
        "    uint8 index;",
        "    uint8 itemOffset;",
        "    uint8 lastAction = BSWM_ACTION_INVALID;",
        "",
        "    if ((actionPtr == NULL_PTR) || (BswM_ActiveConfigPtr == NULL_PTR)) {",
        "        return E_NOT_OK;",
        "    }",
        "",
        "    for (index = 0u; index < BswM_ActiveConfigPtr->ActionListCount; index++) {",
        "        if (BswM_ActiveConfigPtr->ActionLists[index].ActionListId == actionListId) {",
        "            BswM_ExecutedActionCount = 0u;",
        "            if (BswM_ActiveConfigPtr->ActionLists[index].ItemCount == 0u) {",
        "                BswM_ReportInvalidActionList();",
        "                return E_NOT_OK;",
        "            }",
        "            for (itemOffset = 0u; itemOffset < BswM_ActiveConfigPtr->ActionLists[index].ItemCount; itemOffset++) {",
        "                uint8 itemIndex = (uint8)(BswM_ActiveConfigPtr->ActionLists[index].FirstItemIndex + itemOffset);",
        "                if (itemIndex >= BswM_ActiveConfigPtr->ActionListItemCount) {",
        "                    BswM_ReportInvalidActionList();",
        "                    return E_NOT_OK;",
        "                }",
        "                lastAction = BswM_ActiveConfigPtr->ActionListItems[itemIndex].Action;",
        "                if (BswM_ApplyAction(lastAction) != E_OK) {",
        "                    *actionPtr = BSWM_ACTION_INVALID;",
        "                    return E_NOT_OK;",
        "                }",
        "                BswM_ExecutedActionHistory[BswM_ExecutedActionCount] = lastAction;",
        "                BswM_ExecutedActionCount++;",
        "            }",
        "            BswM_LastExecutedActionList = actionListId;",
        "            BswM_LastExecutedAction = lastAction;",
        "            if (BswM_ExecutedActionListCount < BSWM_ACTION_LIST_HISTORY_CAPACITY) {",
        "                BswM_ExecutedActionListHistory[BswM_ExecutedActionListCount] = actionListId;",
        "                BswM_ExecutedActionListCount++;",
        "            }",
        "            *actionPtr = lastAction;",
        "            return E_OK;",
        "        }",
        "    }",
        "",
        "    BswM_ReportInvalidActionList();",
        "    return E_NOT_OK;",
        "}",
        "",
        "/**",
        " * @brief 将生成的 BswM action 映射为无板可观察的动作状态。",
        " * @param action BSWM_ACTION_* 编号，来自 BswM_ActionListItems。",
        " * @return E_OK 表示 action 已映射；E_NOT_OK 表示 action 不在当前生成枚举内。",
        " * @note 真实总线模式切换仍需要后续接入 ECU/BSW 实现。",
        " */",
        "static Std_ReturnType BswM_ApplyAction(uint8 action)",
        "{",
        "    Std_ReturnType result = E_OK;",
        "",
        "    switch (action) {",
        "    case BSWM_ACTION_INIT_COMMUNICATION:",
        "        BswM_CommunicationInitialized = TRUE;",
        "        break;",
        "    case BSWM_ACTION_ENABLE_COMMUNICATION:",
        "        if (BswM_CommunicationInitialized == TRUE) {",
        "            BswM_CommunicationEnabled = TRUE;",
        "        }",
        "        break;",
        "    case BSWM_ACTION_VALIDATE_WAKEUP:",
        "        BswM_WakeupValidated = TRUE;",
        "        break;",
        "    case BSWM_ACTION_PREPARE_SHUTDOWN:",
        "        BswM_CommunicationEnabled = FALSE;",
        "        BswM_ShutdownPrepared = TRUE;",
        "        break;",
        "    default:",
        "        BswM_ReportInvalidAction();",
        "        result = E_NOT_OK;",
        "        break;",
        "    }",
        "",
        "    return result;",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_bsw_system_h(project: BswProject) -> str:
    lines = [
        *_header("Bsw_System.h", "BswM/EcuM/SchM/OS 无板执行层接口。"),
        "#ifndef BSW_SYSTEM_H_",
        "#define BSW_SYSTEM_H_",
        "",
        '#include "BswM_Lcfg.h"',
        '#include "Std_Types.h"',
        "",
        "#define BSW_SYSTEM_STATE_UNINIT 0u",
        "#define BSW_SYSTEM_STATE_STARTUP 1u",
        "#define BSW_SYSTEM_STATE_RUN 2u",
        "#define BSW_SYSTEM_STATE_WAKEUP 3u",
        "#define BSW_SYSTEM_STATE_SHUTDOWN 4u",
        "",
        "void Bsw_System_Init(void);",
        "void Bsw_System_Shutdown(void);",
        "void Bsw_System_ValidateWakeup(uint32 wakeupSource);",
        "void Bsw_System_MainFunctionTick(uint16 elapsedMs);",
        "void Bsw_System_OsTick(uint16 elapsedMs);",
        "Std_ReturnType Bsw_System_GetState(uint8* statePtr);",
        "Std_ReturnType Bsw_System_RunOsTask(uint8 taskId);",
        "Std_ReturnType Bsw_System_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr);",
        "",
        "#endif /* BSW_SYSTEM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_bsw_system(project: BswProject) -> str:
    schedule = _bsw_main_function_schedule(project)
    lines = [
        *_header("Bsw_System.c", "BswM/EcuM/SchM/OS 无板执行层实现。"),
        '#include "Bsw_System.h"',
        '#include "BswM.h"',
        '#include "Det_Lcfg.h"',
        '#include "EcuM.h"',
        '#include "EcuM_Lcfg.h"',
        '#include "Os_Cfg.h"',
        '#include "SchM_Cfg.h"',
        *(['#include "NvM_Lcfg.h"'] if project.nvm_blocks else []),
        *(['#include "CanTp_Lcfg.h"'] if project.diagnostics is not None else []),
        *(['#include "Dem_Lcfg.h"'] if project.diagnostics is not None else []),
        *(['#include "Dcm_Lcfg.h"'] if project.diagnostics is not None else []),
        "",
        "typedef void (*Bsw_SystemMainFunctionType)(void);",
        "",
        "extern void Det_Init(const Det_ConfigType* configPtr);",
        "extern void CanIf_Init(const void* configPtr);",
        "extern void PduR_Init(const void* configPtr);",
        "extern void Com_Init(const void* configPtr);",
        "extern void Com_DeInit(void);",
        "extern void PduR_DeInit(void);",
        "extern void CanIf_DeInit(void);",
        "extern void Com_MainFunctionTx(uint8 mainFunctionId);",
    ]
    if project.network_management is not None:
        lines.extend(
            [
                "extern void ComM_Init(const void* configPtr);",
                "extern void ComM_DeInit(void);",
                "extern void CanNm_MainFunction(uint8 channel);",
                "extern void ComM_MainFunction(uint8 channel);",
            ]
        )
    if project.nvm_blocks:
        lines.extend(
            [
                "extern void NvM_Init(const void* configPtr);",
                "extern void NvM_DeInit(void);",
                "extern void NvM_MainFunction(void);",
            ]
        )
    if project.diagnostics is not None:
        lines.extend(
            [
                "extern void CanTp_Init(const void* configPtr);",
                "extern void CanTp_DeInit(void);",
                "extern void CanTp_MainFunction(void);",
                "extern void Dem_Init(const Dem_ConfigType* configPtr);",
                "extern void Dem_DeInit(void);",
                "extern void Dcm_Init(const Dcm_ConfigType* configPtr);",
                "extern void Dcm_DeInit(void);",
                "extern void Dcm_MainFunction(void);",
            ]
        )
    lines.extend(
        [
            "",
            "static Std_ReturnType Bsw_SystemEvaluateWakeup(uint32 wakeupSource, uint8* actionPtr);",
            "static void Bsw_SystemDispatchDueMainFunctions(uint16 elapsedMs);",
            "static void Bsw_SystemReportInvalidState(uint8 apiId);",
            "static void Bsw_SystemReportUnknownOsTask(void);",
            "static boolean Bsw_SystemShouldShutdownForReset(void);",
            "static void Bsw_SystemCall_BswM_MainFunction(void);",
        ]
    )
    lines.append("static void Bsw_SystemCall_EcuM_MainFunction(void);")
    if project.com_tx_pdus:
        lines.append("static void Bsw_SystemCall_Com_MainFunctionTx(void);")
    if project.network_management is not None:
        lines.append("static void Bsw_SystemCall_CanNm_MainFunction(void);")
        lines.append("static void Bsw_SystemCall_ComM_MainFunction(void);")
    if project.nvm_blocks:
        lines.append("static void Bsw_SystemCall_NvM_MainFunction(void);")
    if project.diagnostics is not None:
        lines.append("static void Bsw_SystemCall_CanTp_MainFunction(void);")
        lines.append("static void Bsw_SystemCall_Dcm_MainFunction(void);")
    lines.extend(["", "static const Bsw_SystemMainFunctionType Bsw_SystemMainFunctionHandlers[OS_BSW_MAINFUNCTION_COUNT] =", "{"])
    for index, (name, _period_ms) in enumerate(schedule):
        comma = "," if index < len(schedule) - 1 else ""
        lines.append(f"    Bsw_SystemCall_{name}{comma}")
    lines.extend(
        [
            "};",
            "",
            "static uint16 Bsw_SystemMainFunctionElapsed[ECUM_BSW_MAINFUNCTION_COUNT];",
            "static uint16 Bsw_SystemOsTaskElapsed[OS_BSW_TASK_COUNT];",
            "static uint8 Bsw_SystemState = BSW_SYSTEM_STATE_UNINIT;",
            "",
            "/**",
            " * @brief 按生成的 EcuM init 顺序执行 BSW 初始化调用链。",
            " * @note 当前无板阶段通过 EcuM 生成表驱动 init stage，并由 EcuM 传入已生成的 PB 配置对象。",
            " */",
            "void Bsw_System_Init(void)",
            "{",
            "    uint8 action = 0u;",
            "    uint8 index;",
            "",
            "    if ((Bsw_SystemState != BSW_SYSTEM_STATE_UNINIT) && (Bsw_SystemState != BSW_SYSTEM_STATE_SHUTDOWN)) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_INIT);",
            "        return;",
            "    }",
            "",
            "    Bsw_SystemState = BSW_SYSTEM_STATE_STARTUP;",
            "    BswM_ResetRuntime();",
            "    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {",
            "        Bsw_SystemMainFunctionElapsed[index] = 0u;",
            "    }",
            "    EcuM_ClearWakeupValidation();",
            "    (void)BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_STARTUP, &action);",
            "    EcuM_Init();",
            "    (void)BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_RUN, &action);",
            "    Bsw_SystemState = BSW_SYSTEM_STATE_RUN;",
            "}",
            "",
            "/**",
            " * @brief 按生成的 EcuM shutdown 顺序执行通信相关 BSW 关闭调用链。",
            " * @note 这里只覆盖已接入 smoke 的模块边界，不推断未配置模块或硬件掉电动作。",
            " */",
            "void Bsw_System_Shutdown(void)",
            "{",
            "    uint8 action = 0u;",
            "",
            "    if (Bsw_SystemState != BSW_SYSTEM_STATE_RUN) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_SHUTDOWN);",
            "        return;",
            "    }",
            "",
            "    (void)BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_SHUTDOWN, &action);",
            "    EcuM_Shutdown();",
            "    EcuM_ClearWakeupValidation();",
            "    Bsw_SystemState = BSW_SYSTEM_STATE_SHUTDOWN;",
            "}",
            "",
            "/**",
            " * @brief 将 EcuM wakeup source 映射到生成的 BswM mode arbitration。",
            " * @param wakeupSource EcuM 唤醒源位图，必须匹配 EcuM_WakeupSources 表中的配置项。",
            " * @note 匹配成功后记录 ValidationTimeoutTicks，并由 EcuM_MainFunction 调度逐 tick 消耗；未映射 source 会记录生成的 DET event。",
            " */",
            "void Bsw_System_ValidateWakeup(uint32 wakeupSource)",
            "{",
            "    uint8 action = 0u;",
            "",
            "    if (Bsw_SystemState != BSW_SYSTEM_STATE_RUN) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_VALIDATE_WAKEUP);",
            "        return;",
            "    }",
            "",
            "    Bsw_SystemState = BSW_SYSTEM_STATE_WAKEUP;",
            "    if (Bsw_SystemEvaluateWakeup(wakeupSource, &action) != E_OK) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_VALIDATE_WAKEUP);",
            "    }",
            "    Bsw_SystemState = BSW_SYSTEM_STATE_RUN;",
            "}",
            "",
            "/**",
            " * @brief 按 elapsedMs 推进生成的 mainfunction 周期调度模型。",
            " * @param elapsedMs 距上次调度的时间增量，单位 ms；0 不触发调度。",
            " *",
            " * elapsedMs 可能大于单个周期，因此保留周期余量并补调所有已到期周期，",
            " * 避免 host smoke 把真实 OS tick 抖动压成一次性占位调用。",
            " * @note 该模型验证 OS task 到 BSW mainfunction 的周期关系，不替代真实 AUTOSAR OS alarm/schedule table。",
            " */",
            "void Bsw_System_MainFunctionTick(uint16 elapsedMs)",
            "{",
            "    if (elapsedMs == 0u) {",
            "        return;",
            "    }",
            "",
            "    if (Bsw_SystemState != BSW_SYSTEM_STATE_RUN) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_MAINFUNCTION_TICK);",
            "        return;",
            "    }",
            "",
            "    SchM_Enter_BswSystem_ExclusiveArea();",
            "    Bsw_SystemDispatchDueMainFunctions(elapsedMs);",
            "    SchM_Exit_BswSystem_ExclusiveArea();",
            "}",
            "",
            "/**",
            " * @brief 按生成的 OS alarm/task 表推进 host 侧 BSW task 调度。",
            " * @param elapsedMs 距上次 OS tick 的时间增量，单位 ms；0 不触发调度。",
            " *",
            " * 与 mainfunction 调度一致，OS alarm 层保留余量并补调所有到期 task，",
            " * 让 host 侧能观察周期表在大 tick 输入下的行为。",
            " * @note 该入口验证 Alarm 周期到 Task 激活再到 BSW mainfunction 的配置链，不替代真实 OS counter/alarm 内核。",
            " */",
            "void Bsw_System_OsTick(uint16 elapsedMs)",
            "{",
            "    uint8 index;",
            "",
            "    if (elapsedMs == 0u) {",
            "        return;",
            "    }",
            "",
            "    if (Bsw_SystemState != BSW_SYSTEM_STATE_RUN) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_OS_TICK);",
            "        return;",
            "    }",
            "",
            "    for (index = 0u; index < OS_BSW_TASK_COUNT; index++) {",
            "        if (Os_BswTaskSchedule[index].PeriodMs == 0u) {",
            "            continue;",
            "        }",
            "        Bsw_SystemOsTaskElapsed[index] = (uint16)(Bsw_SystemOsTaskElapsed[index] + elapsedMs);",
            "        while (Bsw_SystemOsTaskElapsed[index] >= Os_BswTaskSchedule[index].PeriodMs) {",
            "            Bsw_SystemOsTaskElapsed[index] = (uint16)(Bsw_SystemOsTaskElapsed[index] - Os_BswTaskSchedule[index].PeriodMs);",
            "            (void)Bsw_System_RunOsTask(Os_BswTaskSchedule[index].TaskId);",
            "        }",
            "    }",
            "}",
            "",
            "/**",
            " * @brief 执行生成的 OS task 到 BSW mainfunction 调度入口。",
            " * @param taskId OS task id，当前配置验证 OS_TASK_BSW_MAINFUNCTION。",
            " * @return E_OK 表示 task id 已调度；E_NOT_OK 表示 task id 未配置。",
            " */",
            "Std_ReturnType Bsw_System_RunOsTask(uint8 taskId)",
            "{",
            "    if (Bsw_SystemState != BSW_SYSTEM_STATE_RUN) {",
            "        Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_RUN_OS_TASK);",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    switch (taskId) {",
            "    case OS_TASK_BSW_MAINFUNCTION:",
            "        SchM_Enter_BswSystem_ExclusiveArea();",
            "        Bsw_SystemDispatchDueMainFunctions(OS_TASK_BSW_MAINFUNCTION_PERIOD_MS);",
            "        SchM_Exit_BswSystem_ExclusiveArea();",
            "        return E_OK;",
            "    default:",
            "        Bsw_SystemReportUnknownOsTask();",
            "        break;",
            "    }",
            "",
            "    return E_NOT_OK;",
            "}",
            "",
            "/**",
            " * @brief 在一个 BSW 调度帧内执行所有到期 mainfunction。",
            " * @param elapsedMs 本次调度帧覆盖的时间增量，单位 ms。",
            " *",
            " * 调用方负责进入/退出 SchM exclusive area，使同一个 OS task 帧内的",
            " * 多个 BSW mainfunction 共用一次 OS 临界区，而不是每个函数各自抢占锁。",
            " */",
            "static void Bsw_SystemDispatchDueMainFunctions(uint16 elapsedMs)",
            "{",
            "    uint8 index;",
            "",
            "    for (index = 0u; index < ECUM_BSW_MAINFUNCTION_COUNT; index++) {",
            "        uint8 functionId = EcuM_BswMainFunctionSchedule[index].FunctionId;",
            "",
            "        if ((EcuM_BswMainFunctionSchedule[index].PeriodMs == 0u) ||",
            "            (functionId >= OS_BSW_MAINFUNCTION_COUNT)) {",
            "            continue;",
            "        }",
            "        Bsw_SystemMainFunctionElapsed[index] = (uint16)(Bsw_SystemMainFunctionElapsed[index] + elapsedMs);",
            "        while (Bsw_SystemMainFunctionElapsed[index] >= EcuM_BswMainFunctionSchedule[index].PeriodMs) {",
            "            Bsw_SystemMainFunctionElapsed[index] =",
            "                (uint16)(Bsw_SystemMainFunctionElapsed[index] - EcuM_BswMainFunctionSchedule[index].PeriodMs);",
            "            Bsw_SystemMainFunctionHandlers[functionId]();",
            "            if (Bsw_SystemShouldShutdownForReset() == TRUE) {",
            "                Bsw_System_Shutdown();",
            "                return;",
            "            }",
            "        }",
            "    }",
            "}",
            "",
            "/**",
            " * @brief 检查 EcuM 是否已经锁存 ECU reset 请求。",
            " * @return TRUE 表示 Bsw_System 应在当前调度帧收束到 shutdown；否则返回 FALSE。",
            " * @note reset 请求由 Dcm 等上层模块写入 EcuM，shutdown 顺序仍由 Bsw_System/EcuM 生成表执行。",
            " */",
            "static boolean Bsw_SystemShouldShutdownForReset(void)",
            "{",
            "    boolean resetRequested = FALSE;",
            "    uint8 resetType = ECUM_RESET_TYPE_NONE;",
            "",
            "    if (EcuM_GetResetRequest(&resetRequested, &resetType) != E_OK) {",
            "        return FALSE;",
            "    }",
            "",
            "    return ((resetRequested == TRUE) && (resetType == ECUM_RESET_TYPE_HARD)) ? TRUE : FALSE;",
            "}",
            "",
            "/**",
            " * @brief 读取 Bsw_System 当前 host 运行态。",
            " * @param statePtr 输出状态地址，必须非 NULL_PTR；取值见 BSW_SYSTEM_STATE_*。",
            " * @return E_OK 表示输出参数有效；E_NOT_OK 表示参数无效。",
            " */",
            "Std_ReturnType Bsw_System_GetState(uint8* statePtr)",
            "{",
            "    if (statePtr == NULL_PTR) {",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    *statePtr = Bsw_SystemState;",
            "    return E_OK;",
            "}",
            "",
            "/**",
            " * @brief 读取当前 EcuM wakeup validation host 预算状态。",
            " * @param wakeupSourcePtr 输出仍在 validation 窗口内的唤醒源；无活动窗口时为 0。",
            " * @param ticksRemainingPtr 输出剩余 EcuM_MainFunction tick 数；无活动窗口时为 0。",
            " * @return E_OK 表示输出参数有效；E_NOT_OK 表示任一输出参数无效。",
            " * @note 该接口只用于无板 smoke 观察生成的 ValidationTimeoutTicks 是否接入调度，不替代真实 EcuM wakeup validation 状态机。",
            " */",
            "Std_ReturnType Bsw_System_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr)",
            "{",
            "    if ((wakeupSourcePtr == NULL_PTR) || (ticksRemainingPtr == NULL_PTR)) {",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    return EcuM_GetWakeupValidation(wakeupSourcePtr, ticksRemainingPtr);",
            "}",
            "",
            "/**",
            " * @brief 将 Bsw_System 运行态非法调用映射成生成的 Det event。",
            " * @param apiId 触发非法状态的 Bsw_System API id，必须在 Det_EventConfigs 中声明。",
            " * @note 无板阶段只记录已配置事件，不推断真实 EcuM 错误恢复策略。",
            " */",
            "static void Bsw_SystemReportInvalidState(uint8 apiId)",
            "{",
            "    (void)Det_ReportError(DET_MODULE_ID_ECUM, 0u, apiId, BSW_SYSTEM_E_INVALID_STATE);",
            "}",
            "",
            "/**",
            " * @brief 将未知 OS task id 调度映射成生成的 Det event。",
            " * @note 该路径覆盖调度表损坏或外部误调用，不替代真实 OS 的 task id 校验。",
            " */",
            "static void Bsw_SystemReportUnknownOsTask(void)",
            "{",
            "    (void)Det_ReportError(DET_MODULE_ID_ECUM, 0u, BSW_SYSTEM_API_ID_RUN_OS_TASK, BSW_SYSTEM_E_UNKNOWN_OS_TASK);",
            "}",
            "",
            "static void Bsw_SystemCall_BswM_MainFunction(void)",
            "{",
            "    BswM_MainFunction();",
            "}",
            "",
            "static void Bsw_SystemCall_EcuM_MainFunction(void)",
            "{",
            "    EcuM_MainFunction();",
            "}",
        ]
    )
    if project.com_tx_pdus:
        lines.extend(
            [
                "",
                "static void Bsw_SystemCall_Com_MainFunctionTx(void)",
                "{",
                "    Com_MainFunctionTx(0u);",
                "}",
            ]
        )
    if project.network_management is not None:
        lines.extend(
            [
                "",
                "static void Bsw_SystemCall_CanNm_MainFunction(void)",
                "{",
                "    CanNm_MainFunction(0u);",
                "}",
                "",
                "static void Bsw_SystemCall_ComM_MainFunction(void)",
                "{",
                "    ComM_MainFunction(0u);",
                "}",
            ]
        )
    if project.nvm_blocks:
        lines.extend(["", "static void Bsw_SystemCall_NvM_MainFunction(void)", "{", "    NvM_MainFunction();", "}"])
    if project.diagnostics is not None:
        lines.extend(
            [
                "",
                "static void Bsw_SystemCall_CanTp_MainFunction(void)",
                "{",
                "    CanTp_MainFunction();",
                "}",
                "",
                "static void Bsw_SystemCall_Dcm_MainFunction(void)",
                "{",
                "    Dcm_MainFunction();",
                "}",
            ]
        )
    lines.extend(
        [
            "",
            "/**",
            " * @brief 使用生成的 EcuM wakeup 表查找 BswM mode 并执行仲裁。",
            " * @param wakeupSource EcuM 唤醒源位图。",
            " * @param actionPtr 输出匹配到的 BswM action，必须非 NULL_PTR。",
            " * @return E_OK 表示找到 wakeup source 且 BswM 仲裁成功；否则返回 E_NOT_OK。",
            " *",
            " * 匹配成功后记录该 source 的 ValidationTimeoutTicks。后续由 EcuM mainfunction",
            " * 调度逐 tick 消耗，避免配置字段只停留在 Lcfg 表中而无运行态证据。",
            " */",
            "static Std_ReturnType Bsw_SystemEvaluateWakeup(uint32 wakeupSource, uint8* actionPtr)",
            "{",
            "    uint8 index;",
            "",
            "    if (actionPtr == NULL_PTR) {",
            "        return E_NOT_OK;",
            "    }",
            "",
            "    for (index = 0u; index < ECUM_WAKEUP_SOURCE_COUNT; index++) {",
            "        if ((wakeupSource & EcuM_WakeupSources[index].WakeupSource) != 0u) {",
            "            Std_ReturnType result = BswM_EvaluateEcuMMode(EcuM_WakeupSources[index].BswMMode, actionPtr);",
            "            if (result == E_OK) {",
            "                EcuM_StartWakeupValidation(",
            "                    EcuM_WakeupSources[index].WakeupSource,",
            "                    EcuM_WakeupSources[index].ValidationTimeoutTicks);",
            "            }",
            "            return result;",
            "        }",
            "    }",
            "",
            "    return E_NOT_OK;",
            "}",
        ]
    )
    lines.append("")
    return "\n".join(lines)


def render_canif_cfg(project: BswProject) -> str:
    tx_ordered = _canif_ordered_tx_pdus(project)
    rx_ordered = _canif_ordered_rx_pdus(project)
    tx_count = len(tx_ordered)
    rx_count = len(rx_ordered)
    upper_api_count = 1 + (1 if project.diagnostics else 0) + (1 if project.network_management else 0)
    controller_count = len(project.controllers)
    pdu_id_invalid = _pdu_id_invalid_literal(project)
    tx_hardware_objects = _pdu_hardware_objects(tx_ordered)
    rx_hardware_objects = _pdu_hardware_objects(rx_ordered)
    can_ctrl_id_count = _can_ctrl_id_count(project)
    lines = [
        *_header("CanIf_Cfg.h", "XMen CanIf MVP 配置宏。"),
        "#ifndef CANIF_CFG_H_",
        "#define CANIF_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define CANIF_VARIANT_NUMBER 1u",
        "#define CANIF_PARTITION_USED STD_OFF",
        f"#define CANIF_CANCONTROLLER_NUMBER {_u(controller_count)}",
        "#define CANIF_CANDRIVER_NUMBER 1u",
        "#define CANIF_PARTITION_NUMBER 1u",
        "#define CANIF_TRCV_NUMBER 0u",
        f"#define CANIF_HTH_NUMBER {_u(len(tx_hardware_objects))}",
        f"#define CANIF_HRH_NUMBER {_u(len(rx_hardware_objects))}",
        f"#define CANIF_TXPDU_NUMBER {_u(tx_count)}",
        f"#define CANIF_RXPDU_NUMBER {_u(rx_count)}",
        f"#define CANIF_MAX_TXPDU_NUMBER {_u(tx_count)}",
        f"#define CANIF_MAX_RXPDU_NUMBER {_u(rx_count)}",
        f"#define CANIF_CANCTRLID2INDEX_NUMBER {_u(can_ctrl_id_count)}",
        "#define CANIF_CANTRCVID2INDEX_NUMBER 0u",
        "#define CANIF_HOHID_INVALID 0xFFFFu",
        f"#define CANIF_PDUID_INVALID {pdu_id_invalid}",
        "#define CANIF_CAN_IDTYPE_UINT16 0u",
        "#define CANIF_CAN_IDTYPE_UINT32 1u",
        "#define CANIF_CAN_IDTYPE CANIF_CAN_IDTYPE_UINT32",
        "#define CANIF_CAN_AUTOSAR_R431 431u",
        "#define CANIF_CAN_AUTOSAR_VERSION CANIF_CAN_AUTOSAR_R431",
        "#define CANIF_TXBYTEBUFFER_MAX_NUMBER 0u",
        "#define CANIF_TXPDUBUFFER_MAX_NUMBER 0u",
        "#define CANIF_RXBYTEBUFFER_MAX_NUMBER 0u",
        f"#define CANIF_TXBUFFER_MAX_NUMBER {_u(len(tx_hardware_objects))}",
        "#define CANIF_RXBUFFER_MAX_NUMBER 0u",
        "#define CANIF_DYNAMICTXPDU_MAX_NUMBER 0u",
        f"#define CANIF_UPCONFIRMTXPDU_MAX_NUMBER {_u(tx_count)}",
        "#define CANIF_TXNOTIFSTATUS_MAX_NUMBER 0u",
        "#define CANIF_RXNOTIFSTATUS_MAX_NUMBER 0u",
        f"#define CANIF_UPTXCONFIRMATION_API_NUMBER {_u(upper_api_count)}",
        f"#define CANIF_UPRXINDICATION_API_NUMBER {_u(upper_api_count)}",
        "#define CANIF_UPTRIGGERTRANSMIT_API_NUMBER 0u",
        "#define CANIF_HRHCANIDRANGE_NUMBER 0u",
        "#define CANIF_RXPDUCANIDRANGE_NUMBER 0u",
        "#define CANIF_SOFTWARE_FILTER_LINEAR 0u",
        "#define CANIF_SOFTWARE_FILTER_BINARY 1u",
        "#define CANIF_SOFTWARE_FILTER_TYPE CANIF_SOFTWARE_FILTER_LINEAR",
        "",
        f"#define CANIF_TX_EXTENDED_CAN_SUPPORT {_std_on_off(_has_can_id_type(tx_ordered, 'extended'))}",
        f"#define CANIF_TX_EXTENDED_FD_CAN_SUPPORT {_std_on_off(_has_fd_can_id_type(tx_ordered, 'extended'))}",
        f"#define CANIF_TX_STANDARD_CAN_SUPPORT {_std_on_off(not tx_ordered or _has_can_id_type(tx_ordered, 'standard'))}",
        f"#define CANIF_TX_STANDARD_FD_CAN_SUPPORT {_std_on_off(_has_fd_can_id_type(tx_ordered, 'standard'))}",
        f"#define CANIF_RX_EXTENDED_CAN_SUPPORT {_std_on_off(_has_can_id_type(rx_ordered, 'extended'))}",
        f"#define CANIF_RX_EXTENDED_FD_CAN_SUPPORT {_std_on_off(_has_fd_can_id_type(rx_ordered, 'extended'))}",
        "#define CANIF_RX_EXTENDED_NO_FD_CAN_SUPPORT STD_OFF",
        f"#define CANIF_RX_STANDARD_CAN_SUPPORT {_std_on_off(not rx_ordered or _has_can_id_type(rx_ordered, 'standard'))}",
        f"#define CANIF_RX_STANDARD_FD_CAN_SUPPORT {_std_on_off(_has_fd_can_id_type(rx_ordered, 'standard'))}",
        "#define CANIF_RX_STANDARD_NO_FD_CAN_SUPPORT STD_OFF",
        "",
        "#define CANIF_PUBLIC_TX_BUFFERING STD_OFF",
        "#define CANIF_PUBLIC_READ_RX_PDU_DATA_API STD_OFF",
        "#define CANIF_PUBLIC_READ_TX_PDU_NOTIFY_STATUS_API STD_OFF",
        "#define CANIF_PUBLIC_READ_RX_PDU_NOTIFY_STATUS_API STD_OFF",
        "#define CANIF_PUBLIC_SET_DYNAMIC_TX_ID_API STD_OFF",
        "#define CANIF_PUBLIC_PN_SUPPORT STD_OFF",
        "#define CANIF_PUBLIC_TRCV_PN_SUPPORT STD_OFF",
        "#define CANIF_WAKEUP_SUPPORT STD_OFF",
        "#define CANIF_PUBLIC_WAKEUP_CHECK_VALID_SUPPORT STD_OFF",
        "#define CANIF_PUBLIC_TX_CONFIRM_POLLING_SUPPORT STD_OFF",
        "#define CANIF_SET_BAUDRATE_API STD_OFF",
        "#define CANIF_PUBLIC_VERSION_INFO_API STD_OFF",
        "#define CANIF_PUBLIC_DEV_ERROR_DETECT STD_OFF",
        "#define CANIF_TRIGGER_TRANSMIT_SUPPORT STD_OFF",
        "#define CANIF_UP_TRIGGER_TRANSMIT_ENABLE STD_OFF",
        "#define CANIF_META_DATA_SUPPORT STD_OFF",
        "#define CANIF_PRIVATE_DLC_CHECK STD_OFF",
        "#define CANIF_CANDRV_WAKE_UP_SUPPORT STD_OFF",
        "#define CANIF_CANTRCV_WAKE_UP_SUPPORT STD_OFF",
        "#define CANIF_HRH_CANID_RANGE_SUPPORT STD_OFF",
        "#define CANIF_RXPDU_CANID_RANGE_SUPPORT STD_OFF",
        "#define CANIF_CDD_CANIDS_MODULE_ENABLE STD_OFF",
        "#define CANIF_TX_OFFLINE_ACTIVE_SUPPORT STD_OFF",
        "",
        "/* Tx PDU 索引：Com -> PduR -> CanIf -> Can */",
    ]
    lines.extend(_index_macros("CANIF_TXPDU", tx_ordered))
    lines.append("")
    lines.append("/* Rx PDU 索引：Can -> CanIf -> PduR -> Com */")
    lines.extend(_index_macros("CANIF_RXPDU", rx_ordered))
    lines.extend(["", "#endif /* CANIF_CFG_H_ */", ""])
    return "\n".join(lines)


def render_canif_cfgtypes(project: BswProject) -> str:
    lines = [
        *_header("CanIf_CfgTypes.h", "XMen CanIf 生成类型与外部表声明。"),
        "#ifndef CANIF_CFGTYPES_H_",
        "#define CANIF_CFGTYPES_H_",
        "",
        '#include "Std_Types.h"',
        '#include "ComStack_Types.h"',
        '#include "CanIf_Cfg.h"   /* CANIF_*_NUMBER 宏 */',
        '#include "CanIf_Types.h" /* CanIf_UpConfirmTxPduType 等 XMen 静态类型 */',
        "",
        "/*",
        " * XMen 的 CanIf 源码会直接包含本文件，并访问控制器、分发回调和索引映射表。",
        " * 当前 MVP 只声明单分区、无唤醒、无收发器路径需要的最小集合。",
        " */",
        "",
        "typedef struct CanIf_CtrlConfigTypeTag",
        "{",
        "    uint8 CanDriverId;",
        "    uint8 CanCtrlId;",
        "#if (STD_ON == CANIF_PUBLIC_PN_SUPPORT)",
        "    boolean CanIfPnFilter;",
        "#endif",
        "#if (STD_ON == CANIF_WAKEUP_SUPPORT)",
        "    EcuM_WakeupSourceType CanIfWakeUpSource;",
        "    boolean CanIfCtrlWakeupSupport;",
        "#endif",
        "} CanIf_CtrlConfigType;",
        "",
        "typedef void (*CanIf_DispatchUserCtrlBusOffApiType)(uint8 ControllerId);",
        "typedef void (*CanIf_DispatchUserCtrlModeIndicationApiType)(",
        "    uint8 ControllerId,",
        "    Can_ControllerStateType ControllerMode);",
        "",
        "typedef struct CanIf_DispatchConfigTypeTag",
        "{",
        "    void* CanIfDispatchUserValidateWakeupEventName;",
        "    CanIf_DispatchUserCtrlBusOffApiType CanIfDispatchUserCtrlBusOffName;",
        "    void* CanIfDispatchUserConfirmPnAvailabilityName;",
        "    void* CanIfDispatchUserClearTrcvWufFlagIndicationName;",
        "    void* CanIfDispatchUserCheckTrcvWakeFlagIndicationName;",
        "    CanIf_DispatchUserCtrlModeIndicationApiType CanIfDispatchUserCtrlModeIndicationName;",
        "    void* CanIfDispatchUserTrcvModeIndicationName;",
        "} CanIf_DispatchConfigType;",
        "",
        "typedef void (*CanIf_UpTxConfirmationApiType)(PduIdType TxPduId, Std_ReturnType result);",
        "typedef void (*CanIf_UpRxIndicationApiType)(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
        "",
        "extern Std_ReturnType Can_Write(Can_HwHandleType Hth, const Can_PduType* PduInfo);",
        "extern Std_ReturnType Can_SetControllerMode(uint8 Controller, Can_ControllerStateType Transition);",
        "",
        "typedef Std_ReturnType (*CanIf_CanWriteApiType)(Can_HwHandleType Hth, const Can_PduType* PduInfo);",
        "typedef Std_ReturnType (*CanIf_CanCheckWakeupApiType)(uint8 Controller);",
        "typedef Std_ReturnType (*CanIf_CanSetBaudrateApiType)(uint8 Controller, uint16 BaudRateConfigID);",
        "typedef Std_ReturnType (*CanIf_CanGetControllerErrorStateApiType)(",
        "    uint8 Controller,",
        "    Can_ErrorStateType* ErrorStatePtr);",
        "typedef Std_ReturnType (*CanIf_CanGetControllerErrorCounterApiType)(uint8 Controller, uint8* CounterPtr);",
        "typedef Std_ReturnType (*CanIf_CanSetControllerModeApiType)(",
        "    uint8 Controller,",
        "    Can_ControllerStateType Transition);",
        "",
        "typedef struct CanIf_CanDriverApiTypeTag",
        "{",
        "    CanIf_CanWriteApiType CanWriteApi;",
        "    CanIf_CanCheckWakeupApiType CanCheckWakeupApi;",
        "    CanIf_CanSetBaudrateApiType CanSetBaudrateApi;",
        "    CanIf_CanGetControllerErrorStateApiType CanGetControllerErrorStateApi;",
        "    CanIf_CanGetControllerErrorCounterApiType CanGetControllerRxErrorCounterApi;",
        "    CanIf_CanGetControllerErrorCounterApiType CanGetControllerTxErrorCounterApi;",
        "    CanIf_CanSetControllerModeApiType CanSetControllerModeApi;",
        "} CanIf_CanDriverApiType;",
        "",
        "typedef enum CanIf_InitStatusTypeTag",
        "{",
        "    CANIF_UNINIT = 0u,",
        "    CANIF_INITED = 1u",
        "} CanIf_InitStatusType;",
        "",
        "typedef struct CanIf_RuntimeTypeTag",
        "{",
        "    CanIf_InitStatusType InitStatus;",
        "} CanIf_RuntimeType;",
        "",
        "#define CANIF_CONTROLLER_DRV_ID(ctrlIndex) (CanIf_CtrlCfgData[(ctrlIndex)].CanDriverId)",
        "",
        "extern const CanIf_CtrlConfigType CanIf_CtrlCfgData[CANIF_CANCONTROLLER_NUMBER];",
        "extern const CanIf_CanDriverApiType Can_DriverApi[CANIF_CANDRIVER_NUMBER];",
        "extern const CanIf_DispatchConfigType CanIf_DispatchConfigData;",
        "extern const uint8 CanIf_CanCtrlId2Index[CANIF_CANCTRLID2INDEX_NUMBER];",
        "extern const CanIf_UpTxConfirmationApiType CanIf_UpTxConfirmationArray[CANIF_UPTXCONFIRMATION_API_NUMBER];",
        "extern const CanIf_UpRxIndicationApiType CanIf_UpRxIndicationArray[CANIF_UPRXINDICATION_API_NUMBER];",
        "extern const PduIdType CanIf_UpConfirmTxPduNumber[CANIF_PARTITION_NUMBER];",
        "extern CanIf_UpConfirmTxPduType* const CanIf_UpConfirmTxPduRefs[CANIF_PARTITION_NUMBER];",
        "extern CanIf_RuntimeType CanIf_RuntimeData[CANIF_PARTITION_NUMBER];",
        "extern CanIf_RuntimeType* CanIf_Runtime[CANIF_PARTITION_NUMBER];",
        "",
        "#define CANIF_UPCONFIRMTXPDU_NUMBER(partitionIndex) (CanIf_UpConfirmTxPduNumber[(partitionIndex)])",
        "#define CANIF_UPCONFIRMTXPDU(partitionIndex, upCfmTxPduIndex) \\",
        "    (CanIf_UpConfirmTxPduRefs[(partitionIndex)][(upCfmTxPduIndex)])",
        "",
        "/* 当前输入控制器列表：",
    ]
    for controller in project.controllers:
        lines.append(
            f" * {controller.name}: controller_id={controller.controller_id}, "
            f"can_driver_id={controller.can_driver_id}"
        )
    lines.extend([" */", "", "#endif /* CANIF_CFGTYPES_H_ */", ""])
    return "\n".join(lines)


def render_canif_pbcfg_h(project: BswProject) -> str:
    tx_ordered = _canif_ordered_tx_pdus(project)
    rx_ordered = _canif_ordered_rx_pdus(project)
    tx_buffer_count = len(_pdu_hardware_objects(tx_ordered))
    lines = [
        *_header("CanIf_PBcfg.h", "XMen CanIf post-build 生成宏。"),
        "#ifndef CANIF_PBCFG_H_",
        "#define CANIF_PBCFG_H_",
        "",
        "/* CanIf_Types.h 在定义 CanIf_ConfigType 前包含本文件，因此这里只放不依赖该类型的宏。 */",
        f"#define CANIF_CANCTRLID2INDEX_NUMBER {_u(_can_ctrl_id_count(project))}",
        "#define CANIF_CANTRCVID2INDEX_NUMBER 0u",
        "#define CANIF_HOHID_INVALID 0xFFFFu",
        f"#define CANIF_TXBUFFER_MAX_NUMBER {_u(tx_buffer_count)}",
        "#define CANIF_RXBUFFER_MAX_NUMBER 0u",
        "#define CANIF_DYNAMICTXPDU_MAX_NUMBER 0u",
        f"#define CANIF_UPCONFIRMTXPDU_MAX_NUMBER {_u(len(tx_ordered))}",
        "",
        "/* RxIndication 路径需要 HOH 到 HRH 的映射，当前 MVP 每个 controller 保留一个 HRH。 */",
    ]
    for controller in project.controllers:
        lines.append(f"#define CANIF_HOH2HRH_{controller.name}_HRH {_u(controller.hrh)}")
    lines.extend(["", "/* Tx PDU 到 HTH(CanObjectId) 的映射。 */"])
    lines.extend(_pdu_hardware_object_macros("CANIF_TXPDU", "HTH", tx_ordered))
    lines.extend(["", "/* Rx PDU 到 HRH(CanObjectId) 的映射。 */"])
    lines.extend(_pdu_hardware_object_macros("CANIF_RXPDU", "HRH", rx_ordered))
    lines.extend(["", "#endif /* CANIF_PBCFG_H_ */", ""])
    return "\n".join(lines)


def render_cansm_cfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("CanSM_Cfg.h", "XMen CanSM MVP 配置宏。"),
        "#ifndef CANSM_CFG_H_",
        "#define CANSM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define CANSM_LOCAL static",
        "#define CANSM_LOCAL_INLINE static inline",
        "",
        "#define CANSM_MULTIPLE_PARTITION_USED STD_OFF",
        "#define CANSM_PARTITION_NUM 1u",
        f"#define CANSM_NETWORK_NUM {_u(1 if nm else 0)}",
        "#define CANSM_TRCV_ENABLED STD_OFF",
        "#define CANSM_PNC_SUPPORT STD_OFF",
        "#define CANSM_CANNM_CONF_PN_AVA STD_OFF",
        "#define CANSM_DEM_SUPPORT STD_OFF",
        "#define CANSM_DEV_ERROR_DETECT STD_OFF",
        "#define CANSM_VERSION_INFO_API STD_OFF",
        "#define CANSM_SET_BAUDRATE_API STD_OFF",
        "#define CANSM_TX_OFFLINE_ACTIVE_SUPPORT STD_OFF",
        "#define CANSM_BOR_TIME_TX_ENSURED_ENABLED STD_OFF",
        "#define CANSM_BOR_TX_CONFIRMATION_POLLING_ENABLED STD_OFF",
        "#define CANSM_GET_BUSOFF_DELAY_FUNCTION_USED STD_OFF",
        "",
        "#endif /* CANSM_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_cansm_pbcfg_h(project: BswProject) -> str:
    lines = [
        *_header("CanSM_PBcfg.h", "XMen CanSM post-build 类型和声明。"),
        "#ifndef CANSM_PBCFG_H_",
        "#define CANSM_PBCFG_H_",
        "",
        '#include "CanSM_Cfg.h"',
        "",
        "typedef struct CanSM_ManagerNetworkTypeTag CanSM_ManagerNetworkType;",
        "",
        "typedef struct",
        "{",
        "    uint16 CanSMModeRequestRepetitionTime;",
        "    uint8 CanSMModeRequestRepetitionMax;",
        "    const CanSM_ManagerNetworkType* CanSMManagerNetworkRef;",
        "} CanSM_ConfigType;",
        "",
        "extern const CanSM_ConfigType CanSM_Config;",
        "",
        "#endif /* CANSM_PBCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_cansm_pbcfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("CanSM_PBcfg.c", "XMen CanSM network/controller post-build 配置。"),
        '#include "CanSM.h"',
        "",
    ]
    if nm is None:
        lines.extend(
            [
                "const CanSM_ConfigType CanSM_Config =",
                "{",
                "    .CanSMModeRequestRepetitionTime = 5u,",
                "    .CanSMModeRequestRepetitionMax = 3u,",
                "    .CanSMManagerNetworkRef = NULL_PTR",
                "};",
                "",
            ]
        )
        return "\n".join(lines)

    tx_pdu = _pdu_by_name(project, nm.tx_pdu)
    controller = _controller_by_name(project, tx_pdu.controller)
    lines.extend(
        [
            "static Can_ControllerStateType CanSM_ControllerRuntimeModes[1u];",
            "static CanSM_NetWorkRunTimeType CanSM_NetworkRuntime;",
            "",
            "static const uint8 CanSM_ControllerIds[] =",
            "{",
            f"    {_u(controller.controller_id)}",
            "};",
            "",
            "static const CanSM_ControllerRefType CanSM_ControllerRef =",
            "{",
            "    .NetWorkRefControllerNumber = 1u,",
            "    .ControllerId = CanSM_ControllerIds,",
            "    .RuntimeControlModePtr = CanSM_ControllerRuntimeModes",
            "};",
            "",
            "static const CanSM_ManagerNetworkType CanSM_ManagerNetworkConfigs[CANSM_NETWORK_NUM] =",
            "{",
            "    {",
            "        .BorCounterL1ToL2 = 5u,",
            "        .BorTimeL1 = 100u,",
            "        .BorTimeL2 = 1000u,",
            "        .EnableBusOffDelay = FALSE,",
            f"        .ComMNetworkHandleRef = {_u(nm.network_handle)},",
            "        .TrcvRef = NULL_PTR,",
            "        .ControllerRef = &CanSM_ControllerRef,",
            "        .RuntimeNetPtr = &CanSM_NetworkRuntime",
            "    }",
            "};",
            "",
            "const CanSM_ConfigType CanSM_Config =",
            "{",
            "    .CanSMModeRequestRepetitionTime = 5u,",
            "    .CanSMModeRequestRepetitionMax = 3u,",
            "    .CanSMManagerNetworkRef = CanSM_ManagerNetworkConfigs",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_cannm_cfg(project: BswProject) -> str:
    nm = project.network_management
    nm_tx_pdus = project.nm_tx_pdus
    nm_rx_pdus = project.nm_rx_pdus
    max_dlc = max((pdu.dlc for pdu in project.nm_pdus), default=0)
    lines = [
        *_header("CanNm_Cfg.h", "XMen CanNm MVP 配置宏。"),
        "#ifndef CANNM_CFG_H_",
        "#define CANNM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        '#include "ComStack_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define CANNM_LOCAL static",
        "#define CANNM_LOCAL_INLINE static inline",
        "",
        "#define CANNM_MULTIPLE_PARTITION_USED STD_OFF",
        "#define CANNM_NUMBER_OF_PARTITION 1u",
        f"#define CANNM_NUMBER_OF_CHANNEL {_u(1 if nm else 0)}",
        f"#define CANNM_NUMBER_OF_CHANNELS {_u(1 if nm else 0)}",
        f"#define CANNM_TX_PDU_NUMBER {_u(len(nm_tx_pdus))}",
        f"#define CANNM_RX_PDU_NUMBER {_u(len(nm_rx_pdus))}",
        "#define CANNM_USERDATA_TX_PDU_NUM 0u",
        f"#define CANNM_PDU_MAX_LENGTH {_u(max_dlc)}",
        "#define CANNM_USER_DATA_MAX_LENGTH 0u",
        f"#define CANNM_MAIN_FUNCTION_PERIOD {_u(nm.main_function_period_ms if nm else 5)}",
        "",
        "#define CANNM_BUSLOAD_REDUCTION_ENABLED STD_OFF",
        "#define CANNM_BUS_LOAD_REDUCTION_ENABLED CANNM_BUSLOAD_REDUCTION_ENABLED",
        "#define CANNM_BUS_SYNCHRONIZATION_ENABLED STD_OFF",
        "#define CANNM_CAR_WAKEUP_RX_ENABLED STD_OFF",
        "#define CANNM_CAR_WAKEUP_FILTER_ENABLED STD_OFF",
        "#define CANNM_COM_CONTROL_ENABLED STD_OFF",
        "#define CANNM_COM_USERDATA_SUPPORT STD_OFF",
        "#define CANNM_COM_USER_DATA_SUPPORT CANNM_COM_USERDATA_SUPPORT",
        "#define CANNM_COORDINATOR_SYNC_SUPPORT STD_OFF",
        "#define CANNM_DEV_ERROR_DETECT STD_OFF",
        "#define CANNM_GLOBAL_PN_SUPPORT STD_OFF",
        "#define CANNM_PN_ENABLED STD_OFF",
        "#define CANNM_IMMEDIATE_RESTART_ENABLED STD_OFF",
        "#define CANNM_IMMEDIATE_TRANSMIT_ENABLED STD_OFF",
        "#define CANNM_IMMEDIATE_TXCONF_ENABLED STD_OFF",
        "#define CANNM_NODE_DETECTION_ENABLED STD_ON",
        "#define CANNM_NODE_ID_ENABLED STD_ON",
        "#define CANNM_PASSIVE_MODE_ENABLED STD_OFF",
        "#define CANNM_PDU_RX_INDICATION_ENABLED STD_ON",
        "#define CANNM_REMOTE_SLEEP_IND_ENABLED STD_OFF",
        "#define CANNM_REPEAT_MSG_IND_ENABLED STD_OFF",
        "#define CANNM_RETRY_FIRST_MESSAGE_REQUEST STD_OFF",
        "#define CANNM_STATE_CHANGE_IND_ENABLED STD_OFF",
        "#define CANNM_TRIGGER_TRANSMIT_API STD_OFF",
        "#define CANNM_USER_DATA_ENABLED STD_OFF",
        "#define CANNM_VERSION_INFO_API STD_OFF",
        "",
    ]
    for index, pdu in enumerate(nm_rx_pdus):
        lines.append(f"#define CanNm_Cfg_Rx_{pdu.name} {_u(index)}")
    if nm_rx_pdus:
        lines.append("")
    for index, pdu in enumerate(nm_tx_pdus):
        lines.append(f"#define CanNm_CanIf_Cfg_Tx_{pdu.name} {_u(index)}")
    lines.extend(["", "#endif /* CANNM_CFG_H_ */", ""])
    return "\n".join(lines)


def render_cannm_pbcfg_h(project: BswProject) -> str:
    lines = [
        *_header("CanNm_PBcfg.h", "XMen CanNm post-build 声明。"),
        "#ifndef CANNM_PBCFG_H_",
        "#define CANNM_PBCFG_H_",
        "",
        '#include "CanNm_Types.h"',
        "",
        "extern const CanNm_ConfigType CanNm_Config;",
        "",
        "#endif /* CANNM_PBCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_cannm_pbcfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("CanNm_PBcfg.c", "XMen CanNm post-build 配置。"),
        '#include "CanNm_PBcfg.h"',
        '#include "CanIf_Cfg.h"',
        "",
    ]
    if nm is None:
        lines.extend(
            [
                "const CanNm_ConfigType CanNm_Config =",
                "{",
                "    .ChlPBCfgPtr = NULL_PTR",
                "};",
                "",
            ]
        )
        return "\n".join(lines)

    tx_pdu = _pdu_by_name(project, nm.tx_pdu)
    rx_pdus = tuple(_pdu_by_name(project, name) for name in nm.rx_pdus)
    lines.extend(
        [
            "static CanNm_InnerChannelType CanNm_ChannelRuntimeData[CANNM_NUMBER_OF_CHANNEL];",
            "",
            "static const CanNm_RxPduType CanNm_RxPduData[] =",
            "{",
        ]
    )
    for pdu in rx_pdus:
        lines.extend(
            [
                "    {",
                f"        .RxPduId = CanNm_Cfg_Rx_{pdu.name}",
                "    },",
            ]
        )
    lines.extend(
        [
            "};",
            "",
            "static const CanNm_TxPduType CanNm_TxPduData =",
            "{",
            f"    .TxConfirmationPduId = CanNm_CanIf_Cfg_Tx_{tx_pdu.name},",
            f"    .LowerLayerPduId = CANIF_TXPDU_{tx_pdu.name},",
            "    .TxPduIsTriggerTrans = FALSE",
            "};",
            "",
            "const CanNm_ChannelLConfigType CanNm_ChannelLCfgData[CANNM_NUMBER_OF_CHANNEL] =",
            "{",
            "    {",
            "        .ActiveWakeupBitEnabled = FALSE,",
            f"        .ImmediateNmTransmissions = {_u(nm.immediate_nm_transmissions)},",
            f"        .MsgCycleTime = {_u(nm.msg_cycle_time_ms)},",
            "        .NodeDetectionEnabled = TRUE,",
            "        .NodeIdEnabled = TRUE,",
            f"        .PduCbvPosition = {_cannm_pdu_position(nm.cbv_position)},",
            f"        .PduNidPosition = {_cannm_pdu_position(nm.nid_position)},",
            f"        .RepeatMessageTime = {_u(nm.repeat_message_time_ms)},",
            "        .StayInPbsEnabled = FALSE,",
            f"        .TimeoutTime = {_u(nm.timeout_time_ms)},",
            f"        .WaitBusSleepTime = {_u(nm.wait_bus_sleep_time_ms)},",
            f"        .ComMNetworkHandleRef = {_u(nm.network_handle)},",
            "        .RuntimePrt = &CanNm_ChannelRuntimeData[0u]",
            "    }",
            "};",
            "",
            "static const CanNm_ChannelPBConfigType CanNm_ChannelPBCfgData[] =",
            "{",
            "    {",
            f"        .MsgCycleOffset = {_u(nm.msg_cycle_offset_ms)},",
            f"        .MsgTimeoutTime = {_u(nm.msg_timeout_time_ms)},",
            f"        .NodeId = {_u(nm.node_id)},",
            f"        .ChannelPduLength = {_u(tx_pdu.dlc)},",
            "        .RxPdu = CanNm_RxPduData,",
            f"        .RxPduNum = {_u(len(rx_pdus))},",
            "        .TxPdu = &CanNm_TxPduData",
            "    }",
            "};",
            "",
            "const CanNm_ConfigType CanNm_Config =",
            "{",
            "    .ChlPBCfgPtr = CanNm_ChannelPBCfgData",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_nm_cfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("Nm_Cfg.h", "XMen Nm Interface MVP 配置宏。"),
        "#ifndef NM_CFG_H_",
        "#define NM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define NM_LOCAL static",
        "#define NM_LOCAL_INLINE static inline",
        "",
        "#define NM_MULTIPLE_PARTITION_USED STD_OFF",
        "#define NM_PARTITION_NUMBER 1u",
        f"#define NM_NUMBER_OF_CHANNELS {_u(1 if nm else 0)}",
        "#define NM_NUMBER_OF_CLUSTERS 0u",
        "#define NM_IF_ALL_CHANNEL_PASSIVE_MODE_ENABLED STD_OFF",
        "#define NM_PASSIVE_MODE_ENABLED STD_OFF",
        "#define NM_COORDINATOR_SUPPORT_ENABLED STD_OFF",
        "#define NM_COORDINATOR_SYNC_SUPPORT STD_OFF",
        "#define NM_BUS_SYNCHRONIZATION_ENABLED STD_OFF",
        "#define NM_COM_CONTROL_ENABLED STD_OFF",
        "#define NM_COM_USER_DATA_SUPPORT STD_OFF",
        "#define NM_USER_DATA_ENABLED STD_OFF",
        "#define NM_REMOTE_SLEEP_IND_ENABLED STD_OFF",
        "#define NM_CAR_WAKE_UP_RX_ENABLED STD_OFF",
        "#define NM_STATE_CHANGE_IND_ENABLED STD_OFF",
        "#define NM_SUPPORT_COM_SENDSIGNAL STD_OFF",
        "#define NM_PARTIAL_NETWORK_SUPPORT_ENABLED STD_OFF",
        "#define NM_PN_ERA_CALC_ENABLED STD_OFF",
        "#define NM_PN_EIRA_CALC_ENABLED STD_OFF",
        "#define NM_PN_EIRA_INFO_LENGTH 0u",
        "#define NM_DEV_ERROR_DETECT STD_OFF",
        "#define NM_VERSION_INFO_API STD_OFF",
        "",
        "#endif /* NM_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_nm_cfg_c(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("Nm_Cfg.c", "XMen Nm Interface 到 CanNm 的 BusNm 桥接配置。"),
        '#include "Nm.h"',
        '#include "CanNm.h"',
        "",
    ]
    if nm is None:
        lines.extend(
            [
                "const Nm_ConfigType Nm_Config =",
                "{",
                "    .dummy = 0u",
                "};",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            "static const Nm_SpecificLowLayerApiType Nm_CanNmApi =",
            "{",
            "    .BusNm_NetworkRequest = CanNm_NetworkRequest,",
            "    .BusNm_NetworkRelease = CanNm_NetworkRelease,",
            "    .BusNm_PassiveStartUp = CanNm_PassiveStartUp,",
            "    .BusNm_GetPduData = CanNm_GetPduData,",
            "    .BusNm_RepeatMessageRequest = CanNm_RepeatMessageRequest,",
            "    .BusNm_GetNodeIdentifier = CanNm_GetNodeIdentifier,",
            "    .BusNm_GetLocalNodeIdentifier = CanNm_GetLocalNodeIdentifier,",
            "    .BusNm_GetState = CanNm_GetState",
            "};",
            "",
            "const Nm_ChannelLConfigType Nm_ChLConfig[NM_NUMBER_OF_CHANNELS] =",
            "{",
            "    {",
            "        .BusNmType = NM_BUSNM_CANNM,",
            f"        .ComMChannelRef = {_u(nm.network_handle)},",
            "        .BusNmApi = &Nm_CanNmApi,",
            "        .PassiveModeEnabled = FALSE",
            "    }",
            "};",
            "",
            "const Nm_ConfigType Nm_Config =",
            "{",
            "    .dummy = 0u",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_comm_cfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("ComM_Cfg.h", "XMen ComM MVP 配置宏。"),
        "#ifndef COMM_CFG_H_",
        "#define COMM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        '#include "ComStack_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "typedef uint8 ComM_UserHandleType;",
        "typedef uint8 ComM_ModeType;",
        "typedef uint8 ComM_InhibitionStatusType;",
        "",
        "#define COMM_NO_COMMUNICATION 0u",
        "#define COMM_SILENT_COMMUNICATION 1u",
        "#define COMM_FULL_COMMUNICATION 2u",
        "#define COMM_FULL_COMMUNICATION_WITH_WAKEUP_REQUEST 3u",
        "",
        "#define COMM_LOCAL static",
        "#define COMM_LOCAL_INLINE static inline",
        "",
        "#define COMM_MULTIPLE_PARTITION_ENABLED STD_OFF",
        "#define COMM_PARTITION_NUMBER 1u",
        f"#define COMM_CHANNEL_NUMBER {_u(1 if nm else 0)}",
        f"#define COMM_USER_NUMBER {_u(1 if nm else 0)}",
        "#define COMM_NOT_USED_USER_ID 255u",
        f"#define COMM_NM_ENABLED {'STD_ON' if nm else 'STD_OFF'}",
        "#define COMM_PNC_SUPPORT STD_OFF",
        "#define COMM_PNC_NUMBER 0u",
        "#define COMM_MAX_PNC_BIT_VECTOR_LENGTH 0u",
        "#define COMM_MODE_LIMITATION_ENABLED STD_OFF",
        "#define COMM_WAKEUP_INHIBITION_ENABLED STD_OFF",
        "#define COMM_GLOBAL_NVM_BLOCK_DESCRIPTOR STD_OFF",
        "#define COMM_CURRENT_MODE_NOTIFICATION_ENABLED STD_OFF",
        "#define COMM_CURRENT_CHANNEL_REQUEST_NOTIFICATION_ENABLED STD_OFF",
        "#define COMM_RESET_AFTER_FORCING_NO_COMM STD_OFF",
        "#define COMM_SYNCHRONOUS_WAKE_UP STD_OFF",
        "#define COMM_DEV_ERROR_DETECT STD_OFF",
        "#define COMM_VERSION_INFO_API STD_OFF",
        "",
    ]
    if nm:
        lines.extend(
            [
                f"#define COMM_USER_{project.name} 0u",
                "",
            ]
        )
    lines.extend(
        [
            "typedef struct ComM_ChannelConfigTypeTag ComM_ChannelConfigType;",
            "typedef struct ComM_UserConfigTypeTag ComM_UserConfigType;",
            "",
            "typedef struct",
            "{",
            "    const ComM_ChannelConfigType* ChannelConfigs;",
            "    const ComM_UserConfigType* UserConfigs;",
            "} ComM_ConfigType;",
            "",
            "extern const ComM_ConfigType ComM_Config;",
            "",
            "#endif /* COMM_CFG_H_ */",
            "",
        ]
    )
    return "\n".join(lines)


def render_comm_pbcfg(project: BswProject) -> str:
    nm = project.network_management
    lines = [
        *_header("ComM_PBcfg.c", "XMen ComM user/channel post-build 配置。"),
        '#include "ComM.h"',
        '#include "ComM_Channel.h"',
        '#include "ComM_User.h"',
        "",
        "extern Std_ReturnType CanSM_RequestComMode(NetworkHandleType Channel, ComM_ModeType ComMode);",
        "",
    ]
    if nm is None:
        lines.extend(
            [
                "const ComM_ConfigType ComM_Config =",
                "{",
                "    .ChannelConfigs = NULL_PTR,",
                "    .UserConfigs = NULL_PTR",
                "};",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            "static ComM_ChannelLocalVarType ComM_ChannelLocalVars[COMM_CHANNEL_NUMBER];",
            "",
            "ComM_ChannelLocalVarType* const ComM_ChannelLocalVarPtrs[COMM_CHANNEL_NUMBER] =",
            "{",
            "    &ComM_ChannelLocalVars[0u]",
            "};",
            "",
            "static const NetworkHandleType ComM_User0Channels[] =",
            "{",
            f"    {_u(nm.network_handle)}",
            "};",
            "",
            "static const ComM_UserHandleType ComM_Channel0Users[] =",
            "{",
            f"    COMM_USER_{project.name}",
            "};",
            "",
            "static const ComM_ChannelConfigType ComM_ChannelConfigs[COMM_CHANNEL_NUMBER] =",
            "{",
            "    {",
            "        .BusSMRequestComMode = CanSM_RequestComMode,",
            "        .NmLightTimeout = 0u,",
            "        .NmVariant = COMM_NM_VARIANT_FULL,",
            "        .ManagingChannel = COMM_NOT_USED_CHANNEL_ID,",
            "        .Users = ComM_Channel0Users,",
            "        .NumberOfUsers = 1u",
            "    }",
            "};",
            "",
            "static const ComM_UserConfigType ComM_UserConfigs[COMM_USER_NUMBER] =",
            "{",
            "    {",
            "        .Channels = ComM_User0Channels,",
            "        .NumberOfChannels = 1u",
            "    }",
            "};",
            "",
            "const ComM_ConfigType ComM_Config =",
            "{",
            "    .ChannelConfigs = ComM_ChannelConfigs,",
            "    .UserConfigs = ComM_UserConfigs",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_memif_types(project: BswProject) -> str:
    lines = [
        *_header("MemIf_Types.h", "XMen MemIf host 抽象层公共类型。"),
        "#ifndef MEMIF_TYPES_H_",
        "#define MEMIF_TYPES_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "typedef uint8 MemIf_DeviceIndexType;",
        "",
        "typedef enum MemIf_StatusTypeTag",
        "{",
        "    MEMIF_UNINIT = 0u,",
        "    MEMIF_IDLE = 1u,",
        "    MEMIF_BUSY = 2u,",
        "    MEMIF_BUSY_INTERNAL = 3u",
        "} MemIf_StatusType;",
        "",
        "typedef enum MemIf_JobResultTypeTag",
        "{",
        "    MEMIF_JOB_OK = 0u,",
        "    MEMIF_JOB_FAILED = 1u,",
        "    MEMIF_JOB_PENDING = 2u,",
        "    MEMIF_JOB_CANCELED = 3u,",
        "    MEMIF_BLOCK_INCONSISTENT = 4u,",
        "    MEMIF_BLOCK_INVALID = 5u",
        "} MemIf_JobResultType;",
        "",
        "#endif /* MEMIF_TYPES_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_memif_cfg(project: BswProject) -> str:
    lines = [
        *_header("MemIf_Cfg.h", "XMen MemIf MVP 设备抽象配置宏。"),
        "#ifndef MEMIF_CFG_H_",
        "#define MEMIF_CFG_H_",
        "",
        '#include "MemIf_Types.h"',
        "",
        "#define MEMIF_DEVICE_INDEX_FEE 0u",
        "#define MEMIF_BROADCAST_ID 0xFFu",
        f"#define MEMIF_NUMBER_OF_DEVICES {_u(1 if project.nvm_blocks else 0)}",
        "#define MEMIF_DEV_ERROR_DETECT STD_OFF",
        "#define MEMIF_VERSION_INFO_API STD_OFF",
        "",
        "#endif /* MEMIF_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_fee_cfg(project: BswProject) -> str:
    lines = [
        *_header("Fee_Cfg.h", "XMen Fee mock 配置宏。"),
        "#ifndef FEE_CFG_H_",
        "#define FEE_CFG_H_",
        "",
        '#include "NvM_Cfg.h"',
        '#include "MemIf_Cfg.h"',
        "",
        "#define FEE_DEVICE_INDEX MEMIF_DEVICE_INDEX_FEE",
        f"#define FEE_BLOCK_COUNT {_u(len(project.nvm_blocks))}",
        f"#define FEE_BLOCK_CONFIG_ARRAY_SIZE {_u(max(len(project.nvm_blocks), 1))}",
        f"#define FEE_MAX_BLOCK_LENGTH {_u(_nvm_max_block_length(project))}",
        "",
    ]
    if project.nvm_blocks:
        for block in project.nvm_blocks:
            lines.append(f"#define FEE_BLOCK_{block.name} NVM_BLOCK_{block.name}")
    else:
        lines.append("/* FEE_BLOCK: no item */")
    lines.extend(["", "#endif /* FEE_CFG_H_ */", ""])
    return "\n".join(lines)


def render_fee_lcfg_h(project: BswProject) -> str:
    lines = [
        *_header("Fee_Lcfg.h", "XMen Fee mock block 链接时配置类型与外部声明。"),
        "#ifndef FEE_LCFG_H_",
        "#define FEE_LCFG_H_",
        "",
        '#include "Fee_Cfg.h"',
        '#include "MemIf_Cfg.h"',
        "",
        "typedef struct Fee_BlockConfigTypeTag",
        "{",
        "    uint16 BlockNumber;",
        "    uint16 BlockSize;",
        "    uint8* NvBlockDataAddress;",
        "} Fee_BlockConfigType;",
        "",
        "typedef struct Fee_ConfigTypeTag",
        "{",
        "    uint16 BlockCount;",
        "} Fee_ConfigType;",
        "",
        "extern const Fee_BlockConfigType Fee_BlockConfigs[FEE_BLOCK_CONFIG_ARRAY_SIZE];",
        "extern const Fee_ConfigType Fee_Config;",
        "",
        "#endif /* FEE_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_fee_lcfg(project: BswProject) -> str:
    lines = [
        *_header("Fee_Lcfg.c", "XMen Fee mock block 描述符配置。"),
        '#include "Fee_Lcfg.h"',
        '#include "NvM_Lcfg.h"',
        "",
        "const Fee_BlockConfigType Fee_BlockConfigs[FEE_BLOCK_CONFIG_ARRAY_SIZE] =",
        "{",
    ]
    if project.nvm_blocks:
        for index, block in enumerate(project.nvm_blocks):
            comma = "," if index < len(project.nvm_blocks) - 1 else ""
            lines.extend(
                [
                    "    {",
                    f"        .BlockNumber = FEE_BLOCK_{block.name},",
                    f"        .BlockSize = {_u(block.length)},",
                    f"        .NvBlockDataAddress = {block.nv_block_symbol}",
                    f"    }}{comma}",
                ]
            )
    else:
        lines.append("    {0u, 0u, NULL_PTR}")
    lines.extend(
        [
            "};",
            "",
            "const Fee_ConfigType Fee_Config =",
            "{",
            f"    .BlockCount = {_u(len(project.nvm_blocks))}",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_nvm_cfg(project: BswProject) -> str:
    lines = [
        *_header("NvM_Cfg.h", "XMen NvM MVP 配置宏。"),
        "#ifndef NVM_CFG_H_",
        "#define NVM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define NVM_API_CONFIG_CLASS_1 1u",
        "#define NVM_API_CONFIG_CLASS_2 2u",
        "#define NVM_API_CONFIG_CLASS_3 3u",
        "#define NVM_API_CONFIG_CLASS NVM_API_CONFIG_CLASS_2",
        "#define NVM_VERSION_INFO_API STD_OFF",
        "#define NVM_SET_RAM_BLOCK_STATUS_API STD_ON",
        "#define NVM_JOB_PRIORITIZATION STD_ON",
        "#define NVM_SELECT_BLOCK_FOR_FIRST_INIT_ALL STD_OFF",
        "#define NVM_DEV_ERROR_DETECT STD_OFF",
        "#define NVM_BLOCK_MANAGEMENT_NATIVE 0u",
        "#define NVM_CRC_TYPE_NONE 0u",
        "#define NVM_CRC_TYPE_CRC8 1u",
        "#define NVM_CRC_TYPE_CRC16 2u",
        "#define NVM_CRC_TYPE_CRC32 3u",
        f"#define NVM_BLOCK_NUM_ALL {_u(len(project.nvm_blocks))}",
        f"#define NVM_MAX_BLOCK_LENGTH {_u(_nvm_max_block_length(project))}",
        "#define NVM_MAX_LENGTH_CONFIGED_RAM_MIRROR 0u",
        "",
        "/* NvM Block ID 与属性宏。 */",
    ]
    if project.nvm_blocks:
        for block in project.nvm_blocks:
            lines.extend(
                [
                    f"#define NVM_BLOCK_{block.name} {_u(block.block_id)}",
                    f"#define NVM_BLOCK_LENGTH_{block.name} {_u(block.length)}",
                    f"#define NVM_BLOCK_{block.name}_MANAGEMENT_TYPE {_nvm_management_macro(block)}",
                    f"#define NVM_BLOCK_{block.name}_CRC {_std_on_off(block.crc)}",
                    f"#define NVM_BLOCK_{block.name}_CRC_TYPE {_nvm_crc_type_macro(block)}",
                    f"#define NVM_BLOCK_{block.name}_WRITE_PROTECTED {_std_on_off(block.write_protected)}",
                    f"#define NVM_BLOCK_{block.name}_WRITE_ONCE {_std_on_off(block.write_once)}",
                    f"#define NVM_BLOCK_{block.name}_SELECT_READALL {_std_on_off(block.select_block_for_readall)}",
                    f"#define NVM_BLOCK_{block.name}_SELECT_WRITEALL {_std_on_off(block.select_block_for_writeall)}",
                    f"#define NVM_BLOCK_{block.name}_IMMEDIATE_WRITE {_std_on_off(block.immediate_write)}",
                    f"#define NVM_BLOCK_{block.name}_JOB_PRIORITY {_u(block.job_priority)}",
                ]
            )
    else:
        lines.append("/* NVM_BLOCK: no item */")
    lines.extend(["", "#endif /* NVM_CFG_H_ */", ""])
    return "\n".join(lines)


def render_nvm_lcfg_h(project: BswProject) -> str:
    lines = [
        *_header("NvM_Lcfg.h", "XMen NvM MVP 链接时配置类型与外部声明。"),
        "#ifndef NVM_LCFG_H_",
        "#define NVM_LCFG_H_",
        "",
        '#include "NvM_Cfg.h"',
        '#include "MemIf_Cfg.h"',
        '#include "Fee_Cfg.h"',
        "",
        "typedef uint16 NvM_BlockIdType;",
        "",
        "typedef enum NvM_RequestResultTypeTag",
        "{",
        "    NVM_REQ_OK = 0u,",
        "    NVM_REQ_NOT_OK = 1u,",
        "    NVM_REQ_PENDING = 2u,",
        "    NVM_REQ_INTEGRITY_FAILED = 3u,",
        "    NVM_REQ_RESTORED_FROM_ROM = 4u",
        "} NvM_RequestResultType;",
        "",
        "typedef struct NvM_ConfigTypeTag",
        "{",
        "    uint16 BlockCount;",
        "} NvM_ConfigType;",
        "",
        "typedef struct NvM_BlockDescriptorTypeTag",
        "{",
        "    NvM_BlockIdType BlockId;",
        "    uint16 BlockLength;",
        "    uint8 ManagementType;",
        "    uint8* NvmRamBlockDataAddress;",
        "    const uint8* NvmRomBlockDataAddress;",
        "    uint8* NvBlockDataAddress;",
        "    MemIf_DeviceIndexType MemIfDeviceIndex;",
        "    uint16 MemIfBlockNumber;",
        "    boolean UseCrc;",
        "    uint8 CrcType;",
        "    boolean WriteProtected;",
        "    boolean WriteOnce;",
        "    boolean SelectBlockForReadAll;",
        "    boolean SelectBlockForWriteAll;",
        "    boolean ImmediateWrite;",
        "    uint8 JobPriority;",
        "} NvM_BlockDescriptorType;",
        "",
    ]
    for block in project.nvm_blocks:
        lines.append(f"extern uint8 {block.ram_block_symbol}[{_u(block.length)}];")
        lines.append(f"extern const uint8 {block.rom_block_symbol}[{_u(block.length)}];")
        lines.append(f"extern uint8 {block.nv_block_symbol}[{_u(block.length)}];")
    if project.nvm_blocks:
        lines.append("")
    lines.extend(
        [
            "extern const NvM_BlockDescriptorType NvM_BlockDescriptor[NVM_BLOCK_NUM_ALL];",
            "extern const NvM_ConfigType NvM_Config;",
            "",
            "#endif /* NVM_LCFG_H_ */",
            "",
        ]
    )
    return "\n".join(lines)


def render_nvm_lcfg(project: BswProject) -> str:
    lines = [
        *_header("NvM_Lcfg.c", "XMen NvM MVP block descriptor 配置。"),
        '#include "NvM_Lcfg.h"',
        "",
    ]
    for block in project.nvm_blocks:
        lines.extend(
            [
                f"uint8 {block.ram_block_symbol}[{_u(block.length)}];",
                f"const uint8 {block.rom_block_symbol}[{_u(block.length)}] =",
                "{",
                f"    {_nvm_byte_initializer(block.rom_default)}",
                "};",
                f"uint8 {block.nv_block_symbol}[{_u(block.length)}];",
                "",
            ]
        )

    lines.extend(["const NvM_BlockDescriptorType NvM_BlockDescriptor[NVM_BLOCK_NUM_ALL] =", "{"])
    if project.nvm_blocks:
        for index, block in enumerate(project.nvm_blocks):
            comma = "," if index < len(project.nvm_blocks) - 1 else ""
            lines.extend(
                [
                    "    {",
                    f"        .BlockId = NVM_BLOCK_{block.name},",
                    f"        .BlockLength = {_u(block.length)},",
                    f"        .ManagementType = NVM_BLOCK_{block.name}_MANAGEMENT_TYPE,",
                    f"        .NvmRamBlockDataAddress = {block.ram_block_symbol},",
                    f"        .NvmRomBlockDataAddress = {block.rom_block_symbol},",
                    f"        .NvBlockDataAddress = {block.nv_block_symbol},",
                    "        .MemIfDeviceIndex = MEMIF_DEVICE_INDEX_FEE,",
                    f"        .MemIfBlockNumber = FEE_BLOCK_{block.name},",
                    f"        .UseCrc = {_true_false(block.crc)},",
                    f"        .CrcType = NVM_BLOCK_{block.name}_CRC_TYPE,",
                    f"        .WriteProtected = {_true_false(block.write_protected)},",
                    f"        .WriteOnce = {_true_false(block.write_once)},",
                    f"        .SelectBlockForReadAll = {_true_false(block.select_block_for_readall)},",
                    f"        .SelectBlockForWriteAll = {_true_false(block.select_block_for_writeall)},",
                    f"        .ImmediateWrite = {_true_false(block.immediate_write)},",
                    f"        .JobPriority = {_u(block.job_priority)}",
                    f"    }}{comma}",
                ]
            )
    lines.extend(["};", "", "const NvM_ConfigType NvM_Config =", "{", f"    .BlockCount = {_u(len(project.nvm_blocks))}", "};", ""])
    return "\n".join(lines)


def render_cantp_cfg(project: BswProject) -> str:
    diag = project.diagnostics
    tp_bridge = project.pdur_tp_bridge
    main_function_period_ms = diag.main_function_period_ms if diag else 0
    n_cr_ticks = (
        max(1, (diag.cantp.n_cr_ms + main_function_period_ms - 1) // main_function_period_ms) if diag else 0
    )
    n_as_ticks = (
        max(1, (diag.cantp.n_as_ms + main_function_period_ms - 1) // main_function_period_ms) if diag else 0
    )
    n_bs_ticks = (
        max(1, (diag.cantp.n_bs_ms + main_function_period_ms - 1) // main_function_period_ms) if diag else 0
    )
    n_cs_ticks = (
        max(1, (diag.cantp.n_cs_ms + main_function_period_ms - 1) // main_function_period_ms) if diag else 0
    )
    lines = [
        *_header("CanTp_Cfg.h", "XMen CanTp MVP 诊断通道配置宏。"),
        "#ifndef CANTP_CFG_H_",
        "#define CANTP_CFG_H_",
        "",
        '#include "CanIf_Cfg.h"',
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        f"#define CANTP_CHANNEL_COUNT {_u(1 if diag else 0)}",
        f"#define CANTP_CHANNEL_CONFIG_ARRAY_SIZE {_u(1)}",
        f"#define CANTP_MAX_PAYLOAD_LENGTH {_u(diag.max_payload_length if diag else 0)}",
        "#define CANTP_ADDRESSING_FORMAT_NORMAL 0u",
        "#define CANTP_SINGLE_FRAME_MAX_PAYLOAD 7u",
        "#define CANTP_FIRST_FRAME_PAYLOAD 6u",
        "#define CANTP_CONSECUTIVE_FRAME_PAYLOAD 7u",
        "#define CANTP_FLOW_CONTROL_CTS 0x30u",
        "#define CANTP_FLOW_CONTROL_WAIT 0x31u",
        "#define CANTP_FLOW_CONTROL_OVFLW 0x32u",
        f"#define CANTP_BLOCK_SIZE {_u(diag.cantp.block_size if diag else 0)}",
        f"#define CANTP_STMIN_MS {_u(diag.cantp.stmin_ms if diag else 0)}",
        f"#define CANTP_MAIN_FUNCTION_PERIOD_MS {_u(main_function_period_ms)}",
        f"#define CANTP_N_AS_MS {_u(diag.cantp.n_as_ms if diag else 0)}",
        f"#define CANTP_N_AR_MS {_u(diag.cantp.n_ar_ms if diag else 0)}",
        f"#define CANTP_N_BS_MS {_u(diag.cantp.n_bs_ms if diag else 0)}",
        f"#define CANTP_N_BR_MS {_u(diag.cantp.n_br_ms if diag else 0)}",
        f"#define CANTP_N_CS_MS {_u(diag.cantp.n_cs_ms if diag else 0)}",
        f"#define CANTP_N_CR_MS {_u(diag.cantp.n_cr_ms if diag else 0)}",
        f"#define CANTP_N_AS_TICKS {_u(n_as_ticks)}",
        f"#define CANTP_N_BS_TICKS {_u(n_bs_ticks)}",
        f"#define CANTP_N_CS_TICKS {_u(n_cs_ticks)}",
        f"#define CANTP_N_CR_TICKS {_u(n_cr_ticks)}",
        "",
    ]
    if diag:
        lines.extend(
            [
                f"#define CANTP_RX_NSDU_{diag.rx_pdu} 0u",
                f"#define CANTP_TX_NSDU_{diag.tx_pdu} 0u",
                f"#define CANTP_RX_CANIF_PDU_{diag.rx_pdu} CANIF_RXPDU_{diag.rx_pdu}",
                f"#define CANTP_TX_CANIF_PDU_{diag.tx_pdu} CANIF_TXPDU_{diag.tx_pdu}",
                "",
            ]
        )
    elif tp_bridge:
        lines.extend(
            [
                f"#define CANTP_RX_NSDU_{tp_bridge.nsdu_name} 0u",
                f"#define CANTP_TX_NSDU_{tp_bridge.nsdu_name} 0u",
                "",
            ]
        )
    else:
        lines.append("/* CANTP_CHANNEL: no item */")
    lines.extend(["#endif /* CANTP_CFG_H_ */", ""])
    return "\n".join(lines)


def render_cantp_lcfg_h(project: BswProject) -> str:
    lines = [
        *_header("CanTp_Lcfg.h", "XMen CanTp MVP 链接时配置类型与外部声明。"),
        "#ifndef CANTP_LCFG_H_",
        "#define CANTP_LCFG_H_",
        "",
        '#include "CanTp_Cfg.h"',
        '#include "ComStack_Types.h"',
        "",
        "typedef struct CanTp_ChannelConfigTypeTag",
        "{",
        "    PduIdType RxCanIfPduId;",
        "    PduIdType TxCanIfPduId;",
        "    PduIdType RxNSduId;",
        "    PduIdType TxNSduId;",
        "    PduLengthType MaxPayloadLength;",
        "    uint8 AddressingFormat;",
        "    uint8 BlockSize;",
        "    uint8 STminMs;",
        "    uint16 NAsMs;",
        "    uint16 NArMs;",
        "    uint16 NBsMs;",
        "    uint16 NBrMs;",
        "    uint16 NCsMs;",
        "    uint16 NCrMs;",
        "} CanTp_ChannelConfigType;",
        "",
        "extern const CanTp_ChannelConfigType CanTp_ChannelConfig[CANTP_CHANNEL_CONFIG_ARRAY_SIZE];",
        "",
        "#endif /* CANTP_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_cantp_lcfg(project: BswProject) -> str:
    diag = project.diagnostics
    lines = [
        *_header("CanTp_Lcfg.c", "XMen CanTp MVP 诊断通道描述符。"),
        '#include "CanTp_Lcfg.h"',
        "",
        "const CanTp_ChannelConfigType CanTp_ChannelConfig[CANTP_CHANNEL_CONFIG_ARRAY_SIZE] =",
        "{",
    ]
    if diag:
        lines.extend(
            [
                "    {",
                f"        .RxCanIfPduId = CANTP_RX_CANIF_PDU_{diag.rx_pdu},",
                f"        .TxCanIfPduId = CANTP_TX_CANIF_PDU_{diag.tx_pdu},",
                f"        .RxNSduId = CANTP_RX_NSDU_{diag.rx_pdu},",
                f"        .TxNSduId = CANTP_TX_NSDU_{diag.tx_pdu},",
                f"        .MaxPayloadLength = {_u(diag.max_payload_length)},",
                "        .AddressingFormat = CANTP_ADDRESSING_FORMAT_NORMAL,",
                f"        .BlockSize = {_u(diag.cantp.block_size)},",
                f"        .STminMs = {_u(diag.cantp.stmin_ms)},",
                f"        .NAsMs = {_u(diag.cantp.n_as_ms)},",
                f"        .NArMs = {_u(diag.cantp.n_ar_ms)},",
                f"        .NBsMs = {_u(diag.cantp.n_bs_ms)},",
                f"        .NBrMs = {_u(diag.cantp.n_br_ms)},",
                f"        .NCsMs = {_u(diag.cantp.n_cs_ms)},",
                f"        .NCrMs = {_u(diag.cantp.n_cr_ms)}",
                "    }",
            ]
        )
    else:
        lines.extend(
            [
                "    {",
                "        .RxCanIfPduId = 0u,",
                "        .TxCanIfPduId = 0u,",
                "        .RxNSduId = 0u,",
                "        .TxNSduId = 0u,",
                "        .MaxPayloadLength = 0u,",
                "        .AddressingFormat = CANTP_ADDRESSING_FORMAT_NORMAL,",
                "        .BlockSize = 0u,",
                "        .STminMs = 0u,",
                "        .NAsMs = 0u,",
                "        .NArMs = 0u,",
                "        .NBsMs = 0u,",
                "        .NBrMs = 0u,",
                "        .NCsMs = 0u,",
                "        .NCrMs = 0u",
                "    }",
            ]
        )
    lines.extend(["};", ""])
    return "\n".join(lines)


def render_dcm_cfg(project: BswProject) -> str:
    diag = project.diagnostics
    dem_events = diag.dem_events if diag else ()
    main_period_ms = diag.main_function_period_ms if diag else 10
    p2_server_ms = diag.p2_server_ms if diag else 50
    p2_star_server_ms = diag.p2_star_server_ms if diag else 500
    s3_server_ms = diag.s3_server_ms if diag else 5000
    p2_ticks = max(1, (p2_server_ms + main_period_ms - 1) // main_period_ms)
    p2_star_ticks = max(1, (p2_star_server_ms + main_period_ms - 1) // main_period_ms)
    s3_ticks = max(1, (s3_server_ms + main_period_ms - 1) // main_period_ms)
    default_dtc = dem_events[0].dtc if dem_events else 0
    default_status = dem_events[0].status if dem_events else 0
    lines = [
        *_header("Dcm_Cfg.h", "XMen Dcm MVP DID 与 UDS 服务配置宏。"),
        "#ifndef DCM_CFG_H_",
        "#define DCM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define DCM_UDS_SID_DIAGNOSTIC_SESSION_CONTROL 0x10u",
        "#define DCM_UDS_SID_ECU_RESET 0x11u",
        "#define DCM_UDS_SID_CLEAR_DIAGNOSTIC_INFORMATION 0x14u",
        "#define DCM_UDS_SID_READ_DTC_INFORMATION 0x19u",
        "#define DCM_UDS_SID_SECURITY_ACCESS 0x27u",
        "#define DCM_UDS_SID_READ_DATA_BY_IDENTIFIER 0x22u",
        "#define DCM_UDS_SID_WRITE_DATA_BY_IDENTIFIER 0x2Eu",
        "#define DCM_UDS_SID_ROUTINE_CONTROL 0x31u",
        "#define DCM_UDS_SID_TESTER_PRESENT 0x3Eu",
        "#define DCM_UDS_SID_CONTROL_DTC_SETTING 0x85u",
        "#define DCM_NRC_SERVICE_NOT_SUPPORTED 0x11u",
        "#define DCM_NRC_SUBFUNCTION_NOT_SUPPORTED 0x12u",
        "#define DCM_NRC_INCORRECT_MESSAGE_LENGTH 0x13u",
        "#define DCM_NRC_CONDITIONS_NOT_CORRECT 0x22u",
        "#define DCM_NRC_REQUEST_SEQUENCE_ERROR 0x24u",
        "#define DCM_NRC_REQUEST_OUT_OF_RANGE 0x31u",
        "#define DCM_NRC_SECURITY_ACCESS_DENIED 0x33u",
        "#define DCM_NRC_INVALID_KEY 0x35u",
        "#define DCM_NRC_EXCEEDED_NUMBER_OF_ATTEMPTS 0x36u",
        "#define DCM_NRC_REQUIRED_TIME_DELAY_NOT_EXPIRED 0x37u",
        "#define DCM_NRC_RESPONSE_PENDING 0x78u",
        "#define DCM_SESSION_DEFAULT 0x01u",
        "#define DCM_SECURITY_LEVEL_LOCKED 0u",
        "#define DCM_SECURITY_ALGO_XOR32 1u",
        "#define DCM_SECURITY_ALGO_EXTERNAL 2u",
        f"#define DCM_MAIN_FUNCTION_PERIOD_MS {_u(main_period_ms)}",
        f"#define DCM_P2_SERVER_MAX_MS {_u(p2_server_ms)}",
        f"#define DCM_P2_STAR_SERVER_MAX_MS {_u(p2_star_server_ms)}",
        f"#define DCM_P2_SERVER_TICKS {_u(p2_ticks)}",
        f"#define DCM_P2_STAR_SERVER_TICKS {_u(p2_star_ticks)}",
        f"#define DCM_S3_SERVER_TIMEOUT_MS {_u(s3_server_ms)}",
        f"#define DCM_S3_SERVER_TICKS {_u(s3_ticks)}",
        "#define DCM_SESSION_ANY 0x00u",
        "#define DCM_DEM_STATUS_AVAILABILITY_MASK 0xFFu",
        "#define DCM_DTC_FORMAT_IDENTIFIER 0x01u",
        f"#define DCM_DEM_DEFAULT_DTC {_hex_u(default_dtc)}",
        f"#define DCM_DEM_DEFAULT_DTC_STATUS {_hex_u(default_status)}",
        f"#define DCM_DID_COUNT {_u(len(diag.dids) if diag else 0)}",
        f"#define DCM_DID_ARRAY_SIZE {_u(max(len(diag.dids) if diag else 0, 1))}",
        f"#define DCM_SESSION_COUNT {_u(len(diag.sessions) if diag else 0)}",
        f"#define DCM_SESSION_ARRAY_SIZE {_u(max(len(diag.sessions) if diag else 0, 1))}",
        f"#define DCM_SECURITY_LEVEL_COUNT {_u(len(diag.security_levels) if diag else 0)}",
        f"#define DCM_SECURITY_LEVEL_ARRAY_SIZE {_u(max(len(diag.security_levels) if diag else 0, 1))}",
        f"#define DCM_ROUTINE_COUNT {_u(len(diag.routines) if diag else 0)}",
        f"#define DCM_ROUTINE_ARRAY_SIZE {_u(max(len(diag.routines) if diag else 0, 1))}",
        "",
    ]
    if diag:
        block_by_name = _nvm_block_by_name(project)
        for session in diag.sessions:
            lines.append(f"#define DCM_SESSION_{session.name} 0x{session.id:02X}u")
        for level in diag.security_levels:
            lines.extend(
                [
                    f"#define DCM_SECURITY_LEVEL_{level.name} {_u(level.level)}",
                    f"#define DCM_SECURITY_{level.name}_REQUEST_SEED 0x{level.request_seed_subfunction:02X}u",
                    f"#define DCM_SECURITY_{level.name}_SEND_KEY 0x{level.send_key_subfunction:02X}u",
                ]
            )
            if level.algorithm == "external":
                lines.extend(
                    [
                        f"#define DCM_SECURITY_{level.name}_GENERATE_SEED {level.generate_seed_function}",
                        f"#define DCM_SECURITY_{level.name}_COMPARE_KEY {level.compare_key_function}",
                    ]
                )
        for routine in diag.routines:
            lines.append(f"#define DCM_ROUTINE_{routine.name} 0x{routine.routine_id:04X}u")
        if diag.sessions or diag.security_levels or diag.routines:
            lines.append("")
        for did in diag.dids:
            block = block_by_name[did.nvm_block]
            lines.extend(
                [
                    f"#define DCM_DID_{did.name} {_hex_u(did.did)}",
                    f"#define DCM_DID_LENGTH_{did.name} {_u(block.length)}",
                    f"#define DCM_DID_{did.name}_READ {_std_on_off(did.read)}",
                    f"#define DCM_DID_{did.name}_WRITE {_std_on_off(did.write)}",
                ]
            )
    else:
        lines.append("/* DCM_DID: no item */")
    lines.extend(["", "#endif /* DCM_CFG_H_ */", ""])
    return "\n".join(lines)


def render_dcm_lcfg_h(project: BswProject) -> str:
    lines = [
        *_header("Dcm_Lcfg.h", "XMen Dcm MVP DID 链接时配置类型与外部声明。"),
        "#ifndef DCM_LCFG_H_",
        "#define DCM_LCFG_H_",
        "",
        '#include "Dcm_Cfg.h"',
        '#include "NvM_Lcfg.h"',
        "",
        "typedef struct Dcm_SessionConfigTypeTag",
        "{",
        "    uint8 SessionId;",
        "} Dcm_SessionConfigType;",
        "",
        "typedef struct Dcm_SecurityLevelConfigTypeTag Dcm_SecurityLevelConfigType;",
        "typedef Std_ReturnType (*Dcm_SecurityGenerateSeedFct)(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32* seedPtr",
        ");",
        "typedef Std_ReturnType (*Dcm_SecurityCompareKeyFct)(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32 seed,",
        "    uint32 key",
        ");",
        "",
        "struct Dcm_SecurityLevelConfigTypeTag",
        "{",
        "    uint8 Level;",
        "    uint8 RequestSeedSubFunction;",
        "    uint8 SendKeySubFunction;",
        "    uint32 Seed;",
        "    uint8 Algorithm;",
        "    uint32 AlgorithmMask;",
        "    uint8 MaxAttempts;",
        "    uint16 DelayTicks;",
        "    Dcm_SecurityGenerateSeedFct GenerateSeedFct;",
        "    Dcm_SecurityCompareKeyFct CompareKeyFct;",
        "};",
        "",
        "typedef struct Dcm_RoutineConfigTypeTag",
        "{",
        "    uint16 RoutineId;",
        "    uint8 StartSession;",
        "    uint8 RequiredSecurityLevel;",
        "    uint16 Result;",
        "    boolean HasBoundNvmBlock;",
        "    NvM_BlockIdType BoundNvmBlockId;",
        "    uint16 ResponsePendingTicks;",
        "} Dcm_RoutineConfigType;",
        "",
        "typedef struct Dcm_DidDescriptorTypeTag",
        "{",
        "    uint16 Did;",
        "    NvM_BlockIdType NvmBlockId;",
        "    uint16 Length;",
        "    uint8* RamBlockDataAddress;",
        "    boolean ReadEnabled;",
        "    boolean WriteEnabled;",
        "    uint8 ReadSession;",
        "    uint8 WriteSession;",
        "    uint8 ReadSecurityLevel;",
        "    uint8 WriteSecurityLevel;",
        "} Dcm_DidDescriptorType;",
        "",
        "typedef struct Dcm_TimingConfigTypeTag",
        "{",
        "    uint16 P2ServerMaxMs;",
        "    uint16 P2StarServerMaxMs;",
        "    uint16 P2ServerTicks;",
        "    uint16 P2StarServerTicks;",
        "    uint16 S3ServerTicks;",
        "} Dcm_TimingConfigType;",
        "",
        "typedef struct Dcm_ConfigTypeTag",
        "{",
        "    Dcm_TimingConfigType Timing;",
        "    const Dcm_DidDescriptorType* DidDescriptors;",
        "    uint16 DidCount;",
        "    const Dcm_SessionConfigType* Sessions;",
        "    uint8 SessionCount;",
        "    const Dcm_SecurityLevelConfigType* SecurityLevels;",
        "    uint8 SecurityLevelCount;",
        "    const Dcm_RoutineConfigType* Routines;",
        "    uint8 RoutineCount;",
        "} Dcm_ConfigType;",
        "",
        "extern const Dcm_DidDescriptorType Dcm_DidDescriptors[DCM_DID_ARRAY_SIZE];",
        "extern const Dcm_SessionConfigType Dcm_Sessions[DCM_SESSION_ARRAY_SIZE];",
        "extern const Dcm_SecurityLevelConfigType Dcm_SecurityLevels[DCM_SECURITY_LEVEL_ARRAY_SIZE];",
        "extern const Dcm_RoutineConfigType Dcm_Routines[DCM_ROUTINE_ARRAY_SIZE];",
        "extern const Dcm_ConfigType Dcm_Config;",
        "",
        "#endif /* DCM_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_dcm_lcfg(project: BswProject) -> str:
    diag = project.diagnostics
    block_by_name = _nvm_block_by_name(project)
    lines = [
        *_header("Dcm_Lcfg.c", "XMen Dcm MVP DID 到 NvM block 的绑定。"),
        '#include "Dcm_Lcfg.h"',
        "",
    ]
    if diag:
        external_functions: list[tuple[str, str]] = []
        for level in diag.security_levels:
            if level.algorithm == "external":
                assert level.generate_seed_function is not None
                assert level.compare_key_function is not None
                external_functions.append((level.generate_seed_function, "seed"))
                external_functions.append((level.compare_key_function, "key"))
        for function_name, function_kind in sorted(set(external_functions)):
            if function_kind == "seed":
                lines.extend(
                    [
                        f"extern Std_ReturnType {function_name}(",
                        "    const Dcm_SecurityLevelConfigType* securityConfig,",
                        "    uint32* seedPtr",
                        ");",
                        "",
                    ]
                )
            else:
                lines.extend(
                    [
                        f"extern Std_ReturnType {function_name}(",
                        "    const Dcm_SecurityLevelConfigType* securityConfig,",
                        "    uint32 seed,",
                        "    uint32 key",
                        ");",
                        "",
                    ]
                )
    lines.extend(
        [
            "const Dcm_DidDescriptorType Dcm_DidDescriptors[DCM_DID_ARRAY_SIZE] =",
            "{",
        ]
    )
    if diag:
        session_macro_by_name = {session.name: f"DCM_SESSION_{session.name}" for session in diag.sessions}
        level_macro_by_name = {level.name: f"DCM_SECURITY_LEVEL_{level.name}" for level in diag.security_levels}
        for index, did in enumerate(diag.dids):
            block = block_by_name[did.nvm_block]
            comma = "," if index < len(diag.dids) - 1 else ""
            read_session = session_macro_by_name[did.read_session] if did.read_session else "DCM_SESSION_ANY"
            write_session = session_macro_by_name[did.write_session] if did.write_session else "DCM_SESSION_ANY"
            read_security = level_macro_by_name[did.read_security_level] if did.read_security_level else "DCM_SECURITY_LEVEL_LOCKED"
            write_security = level_macro_by_name[did.write_security_level] if did.write_security_level else "DCM_SECURITY_LEVEL_LOCKED"
            lines.extend(
                [
                    "    {",
                    f"        .Did = DCM_DID_{did.name},",
                    f"        .NvmBlockId = NVM_BLOCK_{block.name},",
                    f"        .Length = {_u(block.length)},",
                    f"        .RamBlockDataAddress = {block.ram_block_symbol},",
                    f"        .ReadEnabled = {_true_false(did.read)},",
                    f"        .WriteEnabled = {_true_false(did.write)},",
                    f"        .ReadSession = {read_session},",
                    f"        .WriteSession = {write_session},",
                    f"        .ReadSecurityLevel = {read_security},",
                    f"        .WriteSecurityLevel = {write_security}",
                    f"    }}{comma}",
                ]
            )
    else:
        lines.extend(["    {0u, 0u, 0u, NULL_PTR, FALSE, FALSE, 0u, 0u, 0u, 0u}"])
    lines.extend(["};", ""])
    lines.extend(
        [
            "const Dcm_SessionConfigType Dcm_Sessions[DCM_SESSION_ARRAY_SIZE] =",
            "{",
        ]
    )
    if diag:
        for index, session in enumerate(diag.sessions):
            comma = "," if index < len(diag.sessions) - 1 else ""
            lines.append(f"    {{ .SessionId = DCM_SESSION_{session.name} }}{comma}")
    else:
        lines.append("    {0u}")
    lines.extend(["};", ""])

    lines.extend(
        [
            "const Dcm_SecurityLevelConfigType Dcm_SecurityLevels[DCM_SECURITY_LEVEL_ARRAY_SIZE] =",
            "{",
        ]
    )
    if diag and diag.security_levels:
        for index, level in enumerate(diag.security_levels):
            comma = "," if index < len(diag.security_levels) - 1 else ""
            lines.extend(
                [
                    "    {",
                    f"        .Level = DCM_SECURITY_LEVEL_{level.name},",
                    f"        .RequestSeedSubFunction = DCM_SECURITY_{level.name}_REQUEST_SEED,",
                    f"        .SendKeySubFunction = DCM_SECURITY_{level.name}_SEND_KEY,",
                    f"        .Seed = {_hex_u(level.seed)},",
                    f"        .Algorithm = DCM_SECURITY_ALGO_{_macro(level.algorithm)},",
                    f"        .AlgorithmMask = {_hex_u(level.algorithm_mask)},",
                    f"        .MaxAttempts = {_u(level.max_attempts)},",
                    f"        .DelayTicks = {_u(level.delay_ticks)},",
                    f"        .GenerateSeedFct = {_dcm_security_function_ref(level, 'generate_seed')},",
                    f"        .CompareKeyFct = {_dcm_security_function_ref(level, 'compare_key')}",
                    f"    }}{comma}",
                ]
            )
    else:
        lines.append("    {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, NULL_PTR, NULL_PTR}")
    lines.extend(["};", ""])

    session_macro_by_name = {session.name: f"DCM_SESSION_{session.name}" for session in diag.sessions} if diag else {}
    level_macro_by_name = {level.name: f"DCM_SECURITY_LEVEL_{level.name}" for level in diag.security_levels} if diag else {}
    lines.extend(
        [
            "const Dcm_RoutineConfigType Dcm_Routines[DCM_ROUTINE_ARRAY_SIZE] =",
            "{",
        ]
    )
    if diag and diag.routines:
        for index, routine in enumerate(diag.routines):
            comma = "," if index < len(diag.routines) - 1 else ""
            lines.extend(
                [
                    "    {",
                    f"        .RoutineId = DCM_ROUTINE_{routine.name},",
                    f"        .StartSession = {session_macro_by_name[routine.start_session]},",
                    f"        .RequiredSecurityLevel = {level_macro_by_name[routine.security_level]},",
                    f"        .Result = {_hex_u(routine.result)},",
                    f"        .HasBoundNvmBlock = {_true_false(routine.bind_nvm_block is not None)},",
                    f"        .BoundNvmBlockId = {f'NVM_BLOCK_{routine.bind_nvm_block}' if routine.bind_nvm_block is not None else '0u'},",
                    f"        .ResponsePendingTicks = {_u(routine.response_pending_ticks)}",
                    f"    }}{comma}",
                ]
            )
    else:
        lines.append("    {0u, 0u, 0u, 0u, FALSE, 0u, 0u}")
    lines.extend(
        [
            "};",
            "",
            "const Dcm_ConfigType Dcm_Config =",
            "{",
            "    .Timing =",
            "    {",
            "        .P2ServerMaxMs = DCM_P2_SERVER_MAX_MS,",
            "        .P2StarServerMaxMs = DCM_P2_STAR_SERVER_MAX_MS,",
            "        .P2ServerTicks = DCM_P2_SERVER_TICKS,",
            "        .P2StarServerTicks = DCM_P2_STAR_SERVER_TICKS,",
            "        .S3ServerTicks = DCM_S3_SERVER_TICKS",
            "    },",
            "    .DidDescriptors = Dcm_DidDescriptors,",
            "    .DidCount = DCM_DID_COUNT,",
            "    .Sessions = Dcm_Sessions,",
            "    .SessionCount = DCM_SESSION_COUNT,",
            "    .SecurityLevels = Dcm_SecurityLevels,",
            "    .SecurityLevelCount = DCM_SECURITY_LEVEL_COUNT,",
            "    .Routines = Dcm_Routines,",
            "    .RoutineCount = DCM_ROUTINE_COUNT",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_dcm_security_algo_h(project: BswProject) -> str:
    lines = [
        *_header("Dcm_SecurityAlgo.h", "Dcm SecurityAccess 可替换算法适配器接口。"),
        "#ifndef DCM_SECURITYALGO_H_",
        "#define DCM_SECURITYALGO_H_",
        "",
        '#include "Dcm_Lcfg.h"',
        "",
        "Std_ReturnType Dcm_SecurityGenerateSeed(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32* seedPtr",
        ");",
        "Std_ReturnType Dcm_SecurityCompareKey(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32 seed,",
        "    uint32 key",
        ");",
        "",
        "#endif /* DCM_SECURITYALGO_H_ */",
        "",
    ]
    return "\n".join(lines)


def _dcm_security_function_ref(level: DcmSecurityLevel, field: str) -> str:
    if level.algorithm == "external":
        if field == "generate_seed":
            return f"DCM_SECURITY_{level.name}_GENERATE_SEED"
        if field == "compare_key":
            return f"DCM_SECURITY_{level.name}_COMPARE_KEY"
    return "NULL_PTR"


def render_dcm_security_algo(project: BswProject) -> str:
    lines = [
        *_header("Dcm_SecurityAlgo.c", "Dcm SecurityAccess host smoke 算法适配器。"),
        '#include "Dcm_SecurityAlgo.h"',
        "",
        "static uint32 Dcm_SecurityApplyXor32(uint32 seed, uint32 mask);",
        "",
        "/**",
        " * @brief 按安全等级配置生成 SecurityAccess seed。",
        " * @param securityConfig 指向生成的安全等级配置，必须非 NULL_PTR。",
        " * @param seedPtr 输出 seed 的地址，必须非 NULL_PTR。",
        " * @return E_OK 表示 seed 生成成功；E_NOT_OK 表示输入无效或算法未配置。",
        " * @note 当前实现验证 Dcm 到安全算法适配器的接口边界，量产算法应替换本文件实现。",
        " */",
        "Std_ReturnType Dcm_SecurityGenerateSeed(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32* seedPtr",
        ")",
        "{",
        "    Std_ReturnType result = E_NOT_OK;",
        "",
        "    if ((securityConfig != NULL_PTR) && (seedPtr != NULL_PTR)) {",
        "        if (securityConfig->Algorithm == DCM_SECURITY_ALGO_XOR32) {",
        "            *seedPtr = securityConfig->Seed;",
        "            result = E_OK;",
        "        }",
        "        else if ((securityConfig->Algorithm == DCM_SECURITY_ALGO_EXTERNAL) &&",
        "                 (securityConfig->GenerateSeedFct != NULL_PTR)) {",
        "            result = securityConfig->GenerateSeedFct(securityConfig, seedPtr);",
        "        }",
        "        else {",
        "            /* Unsupported algorithm or missing external hook. */",
        "        }",
        "    }",
        "",
        "    return result;",
        "}",
        "",
        "/**",
        " * @brief 使用生成配置中的算法参数校验 SecurityAccess key。",
        " * @param securityConfig 指向生成的安全等级配置，必须非 NULL_PTR。",
        " * @param seed 本次 requestSeed 返回给 tester 的 seed。",
        " * @param key tester 在 sendKey 子功能中提交的 key。",
        " * @return E_OK 表示 key 与算法结果一致；E_NOT_OK 表示输入无效、算法未配置或 key 错误。",
        " * @note 该函数只承载可替换算法调用面，不声明任何 OEM 安全算法强度或硬件事实。",
        " */",
        "Std_ReturnType Dcm_SecurityCompareKey(",
        "    const Dcm_SecurityLevelConfigType* securityConfig,",
        "    uint32 seed,",
        "    uint32 key",
        ")",
        "{",
        "    Std_ReturnType result = E_NOT_OK;",
        "",
        "    if (securityConfig != NULL_PTR) {",
        "        if (securityConfig->Algorithm == DCM_SECURITY_ALGO_XOR32) {",
        "            uint32 expectedKey = Dcm_SecurityApplyXor32(seed, securityConfig->AlgorithmMask);",
        "            result = (expectedKey == key) ? E_OK : E_NOT_OK;",
        "        }",
        "        else if ((securityConfig->Algorithm == DCM_SECURITY_ALGO_EXTERNAL) &&",
        "                 (securityConfig->CompareKeyFct != NULL_PTR)) {",
        "            result = securityConfig->CompareKeyFct(securityConfig, seed, key);",
        "        }",
        "        else {",
        "            /* Unsupported algorithm or missing external hook. */",
        "        }",
        "    }",
        "",
        "    return result;",
        "}",
        "",
        "static uint32 Dcm_SecurityApplyXor32(uint32 seed, uint32 mask)",
        "{",
        "    return seed ^ mask;",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_dem_cfg(project: BswProject) -> str:
    diag = project.diagnostics
    events = diag.dem_events if diag else ()
    max_snapshot_length = max((len(event.snapshot_data) for event in events), default=0)
    max_extended_length = max((len(event.extended_data) for event in events), default=0)
    lines = [
        *_header("Dem_Cfg.h", "Dcm host smoke 使用的 Dem DTC 事件配置宏。"),
        "#ifndef DEM_CFG_H_",
        "#define DEM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        f"#define DEM_DTC_EVENT_COUNT {_u(len(events))}",
        f"#define DEM_DTC_EVENT_ARRAY_SIZE {_u(max(len(events), 1))}",
        f"#define DEM_MAX_SNAPSHOT_RECORD_LENGTH {_u(max_snapshot_length)}",
        f"#define DEM_MAX_EXTENDED_RECORD_LENGTH {_u(max_extended_length)}",
        f"#define DEM_SNAPSHOT_RECORD_ARRAY_SIZE {_u(max(max_snapshot_length, 1))}",
        f"#define DEM_EXTENDED_RECORD_ARRAY_SIZE {_u(max(max_extended_length, 1))}",
        f"#define DEM_EVENT_CONFIGURATION_EXPLICIT {_std_on_off(bool(diag and diag.dem_events_explicit))}",
        "#define DEM_STATUS_AVAILABILITY_MASK 0xFFu",
        "#define DEM_STATUS_TEST_FAILED 0x01u",
        "#define DEM_STATUS_PENDING_DTC 0x04u",
        "#define DEM_STATUS_CONFIRMED_DTC 0x08u",
        "#define DEM_STATUS_TEST_FAILED_SINCE_LAST_CLEAR 0x20u",
        "",
    ]
    for event in events:
        lines.extend(
            [
                f"#define DEM_EVENT_{event.name} {_u(event.event_id)}",
                f"#define DEM_DTC_{event.name} {_hex_u(event.dtc)}",
                f"#define DEM_DTC_STATUS_{event.name} {_hex_u(event.status)}",
            ]
        )
    lines.extend(["", "#endif /* DEM_CFG_H_ */", ""])
    return "\n".join(lines)


def render_dem_lcfg_h(project: BswProject) -> str:
    lines = [
        *_header("Dem_Lcfg.h", "Dcm host smoke 使用的 Dem DTC 事件链接时配置。"),
        "#ifndef DEM_LCFG_H_",
        "#define DEM_LCFG_H_",
        "",
        '#include "Dem_Cfg.h"',
        '#include "NvM_Lcfg.h"',
        "",
        "typedef struct Dem_DtcEventTypeTag",
        "{",
        "    uint16 EventId;",
        "    uint32 Dtc;",
        "    uint8 Status;",
        "    uint8 Severity;",
        "    uint8 FunctionalUnit;",
        "    uint8 ConfirmationThreshold;",
        "    uint8 FailedDebounceThreshold;",
        "    uint8 AgingThreshold;",
        "    boolean EventMemoryEnabled;",
        "    NvM_BlockIdType EventMemoryBlockId;",
        "    const uint8* SnapshotData;",
        "    uint8 SnapshotRecordNumber;",
        "    uint8 SnapshotLength;",
        "    const uint8* ExtendedData;",
        "    uint8 ExtendedRecordNumber;",
        "    uint8 ExtendedLength;",
        "    boolean Active;",
        "} Dem_DtcEventType;",
        "",
        "typedef struct Dem_ConfigTypeTag",
        "{",
        "    const Dem_DtcEventType* DtcEvents;",
        "    uint16 DtcEventCount;",
        "    uint8 StatusAvailabilityMask;",
        "} Dem_ConfigType;",
        "",
        "extern const Dem_DtcEventType Dem_DtcEvents[DEM_DTC_EVENT_ARRAY_SIZE];",
        "extern const Dem_ConfigType Dem_Config;",
        "",
        "#endif /* DEM_LCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_dem_lcfg(project: BswProject) -> str:
    diag = project.diagnostics
    events = diag.dem_events if diag else ()
    lines = [
        *_header("Dem_Lcfg.c", "Dcm host smoke 使用的 Dem DTC 事件表。"),
        '#include "Dem_Lcfg.h"',
        "",
    ]
    for event in events:
        if event.snapshot_data:
            lines.extend(
                [
                    f"static const uint8 Dem_Snapshot_{event.name}[] =",
                    "{",
                    f"    {_byte_initializer(event.snapshot_data)}",
                    "};",
                    "",
                ]
            )
        if event.extended_data:
            lines.extend(
                [
                    f"static const uint8 Dem_Extended_{event.name}[] =",
                    "{",
                    f"    {_byte_initializer(event.extended_data)}",
                    "};",
                    "",
                ]
            )
    lines.extend(["const Dem_DtcEventType Dem_DtcEvents[DEM_DTC_EVENT_ARRAY_SIZE] =", "{"])
    if events:
        for index, event in enumerate(events):
            comma = "," if index < len(events) - 1 else ""
            snapshot_ptr = f"Dem_Snapshot_{event.name}" if event.snapshot_data else "NULL_PTR"
            extended_ptr = f"Dem_Extended_{event.name}" if event.extended_data else "NULL_PTR"
            event_memory_enabled = event.event_memory_nvm_block is not None
            event_memory_block = (
                f"NVM_BLOCK_{event.event_memory_nvm_block}"
                if event.event_memory_nvm_block is not None
                else "0u"
            )
            lines.extend(
                [
                    "    {",
                    f"        .EventId = DEM_EVENT_{event.name},",
                    f"        .Dtc = {_hex_u(event.dtc)},",
                    f"        .Status = {_hex_u(event.status)},",
                    f"        .Severity = {_hex_u(event.severity)},",
                    f"        .FunctionalUnit = {_hex_u(event.functional_unit)},",
                    f"        .ConfirmationThreshold = {_u(event.confirmation_threshold)},",
                    f"        .FailedDebounceThreshold = {_u(event.failed_debounce_threshold)},",
                    f"        .AgingThreshold = {_u(event.aging_threshold)},",
                    f"        .EventMemoryEnabled = {_true_false(event_memory_enabled)},",
                    f"        .EventMemoryBlockId = {event_memory_block},",
                    f"        .SnapshotData = {snapshot_ptr},",
                    f"        .SnapshotRecordNumber = {_u(event.snapshot_record_number)},",
                    f"        .SnapshotLength = {_u(len(event.snapshot_data))},",
                    f"        .ExtendedData = {extended_ptr},",
                    f"        .ExtendedRecordNumber = {_u(event.extended_record_number)},",
                    f"        .ExtendedLength = {_u(len(event.extended_data))},",
                    f"        .Active = {_true_false(event.active)}",
                    f"    }}{comma}",
                ]
            )
    else:
        lines.append("    {0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, FALSE, 0u, NULL_PTR, 0u, 0u, NULL_PTR, 0u, 0u, FALSE}")
    lines.extend(
        [
            "};",
            "",
            "const Dem_ConfigType Dem_Config =",
            "{",
            "    .DtcEvents = Dem_DtcEvents,",
            "    .DtcEventCount = DEM_DTC_EVENT_COUNT,",
            "    .StatusAvailabilityMask = DEM_STATUS_AVAILABILITY_MASK",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_dem_h(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("Dem.h", "Dcm host smoke 使用的标准 Dem 接口声明。"),
        "#ifndef DEM_H_",
        "#define DEM_H_",
        "",
        '#include "Dem_Lcfg.h"',
        "",
        "extern const Dem_ConfigType Dem_Config;",
        "",
        "void Dem_Init(const Dem_ConfigType* configPtr);",
        "void Dem_DeInit(void);",
        "Std_ReturnType Dem_GetDTCStatusAvailabilityMask(uint8* statusMaskPtr);",
        "Std_ReturnType Dem_SetDTCFilter(uint8 statusMask, boolean reportSupportedDtc);",
        "Std_ReturnType Dem_GetNextFilteredDTC(uint32* dtcPtr, uint8* statusPtr);",
        "Std_ReturnType Dem_GetFirstDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr);",
        "Std_ReturnType Dem_GetMostRecentDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr);",
        "Std_ReturnType Dem_GetDTCSeverity(uint32 dtc, uint8* severityPtr, uint8* functionalUnitPtr, uint8* statusPtr);",
        "Std_ReturnType Dem_ClearDTCGroup(uint32 groupOfDtc);",
        "Std_ReturnType Dem_SetEventStatus(uint16 eventId, uint8 status, boolean active);",
        "Std_ReturnType Dem_ReportEventFailed(uint16 eventId);",
        "Std_ReturnType Dem_ReportEventPassed(uint16 eventId);",
        "Std_ReturnType Dem_StartOperationCycle(void);",
        "Std_ReturnType Dem_GetEventStatus(uint16 eventId, uint8* statusPtr, boolean* activePtr);",
        "Std_ReturnType Dem_EnableDTCSetting(void);",
        "Std_ReturnType Dem_DisableDTCSetting(void);",
        "Std_ReturnType Dem_SelectDTC(uint32 dtc);",
        "Std_ReturnType Dem_GetDTCRecord(",
        "    uint8 recordKind,",
        "    uint8 recordNumber,",
        "    uint32* dtcPtr,",
        "    uint8* statusPtr,",
        "    const uint8** dataPtr,",
        "    uint8* dataLengthPtr);",
        "",
        "#endif /* DEM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_dem_c(project: BswProject) -> str:
    _ = project
    lines = [
        *_header("Dem.c", "Dcm host smoke 使用的标准 Dem 接口包装实现。"),
        '#include "Dem.h"',
        '#include "Dem_Host.h"',
        "",
        "/**",
        " * @brief 使用生成 Dem_Config 初始化 host Dem facade。",
        " * @param configPtr 生成的 Dem_ConfigType 配置对象，必须指向有效 DTC 事件表。",
        " * @note 该入口只把生成配置传入 host facade，不模拟完整 AUTOSAR Dem init 状态机。",
        " */",
        "void Dem_Init(const Dem_ConfigType* configPtr)",
        "{",
        "    Dem_HostInit(configPtr);",
        "}",
        "",
        "/**",
        " * @brief 释放 Dem host 的瞬态运行态，不清除生成事件表中的可见状态。",
        " * @note 真实事件状态和 NvM 关联缓存由生成配置和 host facade 保留，下一次 Init 重新装载。",
        " */",
        "void Dem_DeInit(void)",
        "{",
        "    Dem_HostDeInit();",
        "}",
        "",
        "Std_ReturnType Dem_GetDTCStatusAvailabilityMask(uint8* statusMaskPtr)",
        "{",
        "    return Dem_HostGetDTCStatusAvailabilityMask(statusMaskPtr);",
        "}",
        "",
        "Std_ReturnType Dem_SetDTCFilter(uint8 statusMask, boolean reportSupportedDtc)",
        "{",
        "    return Dem_HostSetDTCFilter(statusMask, reportSupportedDtc);",
        "}",
        "",
        "Std_ReturnType Dem_GetNextFilteredDTC(uint32* dtcPtr, uint8* statusPtr)",
        "{",
        "    return Dem_HostGetNextFilteredDTC(dtcPtr, statusPtr);",
        "}",
        "",
        "Std_ReturnType Dem_GetFirstDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr)",
        "{",
        "    return Dem_HostGetFirstDTCByStatusMask(statusMask, dtcPtr, statusPtr);",
        "}",
        "",
        "Std_ReturnType Dem_GetMostRecentDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr)",
        "{",
        "    return Dem_HostGetMostRecentDTCByStatusMask(statusMask, dtcPtr, statusPtr);",
        "}",
        "",
        "Std_ReturnType Dem_GetDTCSeverity(",
        "    uint32 dtc,",
        "    uint8* severityPtr,",
        "    uint8* functionalUnitPtr,",
        "    uint8* statusPtr)",
        "{",
        "    return Dem_HostGetDTCSeverity(dtc, severityPtr, functionalUnitPtr, statusPtr);",
        "}",
        "",
        "Std_ReturnType Dem_ClearDTCGroup(uint32 groupOfDtc)",
        "{",
        "    return Dem_HostClearDTCGroup(groupOfDtc);",
        "}",
        "",
        "Std_ReturnType Dem_SetEventStatus(uint16 eventId, uint8 status, boolean active)",
        "{",
        "    return Dem_HostSetEventStatus(eventId, status, active);",
        "}",
        "",
        "Std_ReturnType Dem_ReportEventFailed(uint16 eventId)",
        "{",
        "    return Dem_HostReportEventFailed(eventId);",
        "}",
        "",
        "Std_ReturnType Dem_ReportEventPassed(uint16 eventId)",
        "{",
        "    return Dem_HostReportEventPassed(eventId);",
        "}",
        "",
        "Std_ReturnType Dem_StartOperationCycle(void)",
        "{",
        "    return Dem_HostStartOperationCycle();",
        "}",
        "",
        "Std_ReturnType Dem_GetEventStatus(uint16 eventId, uint8* statusPtr, boolean* activePtr)",
        "{",
        "    return Dem_HostGetEventStatus(eventId, statusPtr, activePtr);",
        "}",
        "",
        "Std_ReturnType Dem_EnableDTCSetting(void)",
        "{",
        "    return Dem_HostEnableDTCSetting();",
        "}",
        "",
        "Std_ReturnType Dem_DisableDTCSetting(void)",
        "{",
        "    return Dem_HostDisableDTCSetting();",
        "}",
        "",
        "Std_ReturnType Dem_SelectDTC(uint32 dtc)",
        "{",
        "    return Dem_HostSelectDTC(dtc);",
        "}",
        "",
        "Std_ReturnType Dem_GetDTCRecord(",
        "    uint8 recordKind,",
        "    uint8 recordNumber,",
        "    uint32* dtcPtr,",
        "    uint8* statusPtr,",
        "    const uint8** dataPtr,",
        "    uint8* dataLengthPtr)",
        "{",
        "    return Dem_HostGetDTCRecord(",
        "        recordKind,",
        "        recordNumber,",
        "        dtcPtr,",
        "        statusPtr,",
        "        dataPtr,",
        "        dataLengthPtr);",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_pdur_cfg(project: BswProject) -> str:
    route_pdus = _pdur_if_route_pdus(project)
    route_count = len(route_pdus)
    tp_enabled = _pdur_tp_bridge_enabled(project)
    tp_route_count = 2 if tp_enabled else 0
    total_route_count = route_count + tp_route_count
    route_group_count = 1 if total_route_count > 0 else 0
    bsw_module_sum = 4 if tp_enabled else 2
    pdu_id_invalid = _pdu_id_invalid_literal(project)
    lines = [
        *_header("PduR_Cfg.h", "XMen PduR MVP 路由配置宏。"),
        "#ifndef PDUR_CFG_H_",
        "#define PDUR_CFG_H_",
        "",
        '#include "ComStack_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        "#define PDUR_ZERO_COST_OPERATION STD_OFF",
        "#define PDUR_DEV_ERROR_DETECT STD_OFF",
        "#define PDUR_VERSION_INFO_API STD_OFF",
        "#define PDUR_MULITIVARIANT_SUPPORT STD_OFF",
        "#define PDUR_MULITIPARTITION_SUPPORT STD_OFF",
        "#define PDUR_META_DATA_SUPPORT STD_OFF",
        "#define PDUR_COMMUNICATION_INTERFACE_FORWARDING_ENABLED STD_ON",
        "#define PDUR_COMMUNICATION_INTERFACE_GATEWAYING_ENABLED STD_OFF",
        f"#define PDUR_TRANSPORT_PROTOCOL_FORWARDING_NOBUFFERED_ENABLED {_std_on_off(tp_enabled)}",
        "#define PDUR_TRANSPORT_PROTOCOL_FORWARDING_BUFFERED_ENABLED STD_OFF",
        "#define PDUR_TRANSPORT_PROTOCOL_GATEWAYING_ENABLED STD_OFF",
        "#define PDUR_TRANSMIT_SUPPORT STD_ON",
        "#define PDUR_CANCEL_TRANSMIT STD_OFF",
        "#define PDUR_CANCEL_RECEIVE STD_OFF",
        "#define PDUR_RX_INDICATION STD_ON",
        "#define PDUR_TX_CONFIRMATION STD_ON",
        "#define PDUR_TRIGGER_TRANSMIT STD_ON",
        f"#define PDUR_TP_COPYRXDATA {_std_on_off(tp_enabled)}",
        f"#define PDUR_TP_RXINDICATION {_std_on_off(tp_enabled)}",
        f"#define PDUR_TP_STARTOFRECEPTION_TRANSMIT {_std_on_off(tp_enabled)}",
        f"#define PDUR_TP_COPYTXDATA {_std_on_off(tp_enabled)}",
        f"#define PDUR_TP_TXCONFIRMATION {_std_on_off(tp_enabled)}",
        "",
        f"#define PDUR_ROUTINGPATH_MAX {_u(total_route_count)}",
        f"#define PDUR_ROUTINGPATH_MAX_ALL_V {_u(total_route_count)}",
        f"#define PDUR_ROUTING_PATH_GROUP_MAX {_u(route_group_count)}",
        f"#define PDUR_ROUTING_PATH_GROUP_MAX_ALL_V {_u(route_group_count)}",
        "#define PDUR_NUMBER_OF_QUEUES_MAX 0u",
        "#define PDUR_NUMBER_OF_BUFFERS 0u",
        "#define PDUR_NUM_OF_QUEUES_DEPTH_SUM_MAX 0u",
        "#define PDUR_DEFAULT_VALUE_PDU_ENABLE STD_OFF",
        "#define PDUR_DEFAULT_VALUE_PDU 0u",
        f"#define PDUR_BSW_MODULE_SUM {_u(bsw_module_sum)}",
        f"#define PDUR_PDU_ID_INVALID {pdu_id_invalid}",
        "",
        "#define PDUR_BSW_MODULE_COM 0u",
        "#define PDUR_BSW_MODULE_CANIF 1u",
        "#define PDUR_BSW_MODULE_CANTP 2u",
        "#define PDUR_BSW_MODULE_DCM 3u",
        "",
        "/* PduR 源 PDU 索引，与 Com Tx 和 CanIf Rx 入口一一对应。 */",
    ]
    lines.extend(_index_macros("PDUR_SRCPDU", route_pdus))
    if tp_enabled:
        lines.extend(
            [
                f"#define PDUR_TP_SRCPDU_CanTpToDcm {_u(route_count)}",
                f"#define PDUR_TP_SRCPDU_DcmToCanTp {_u(route_count + 1)}",
            ]
        )
    lines.append("")
    lines.append("/* PduR 目标 PDU 索引，与 CanIf Tx 和 Com Rx 入口一一对应。 */")
    lines.extend(_index_macros("PDUR_DESTPDU", route_pdus))
    if tp_enabled:
        lines.extend(
            [
                f"#define PDUR_TP_DESTPDU_DcmRx {_u(route_count)}",
                f"#define PDUR_TP_DESTPDU_CanTpTx {_u(route_count + 1)}",
            ]
        )
    lines.extend(["", "#endif /* PDUR_CFG_H_ */", ""])
    return "\n".join(lines)


def render_pdur_com_h(project: BswProject) -> str:
    lines = [
        *_header("PduR_Com.h", "XMen Com 到 PduR 的接口适配。"),
        "#ifndef PDUR_COM_H_",
        "#define PDUR_COM_H_",
        "",
        '#include "ComStack_Types.h"',
        '#include "PduR.h"',
        "",
        "/* XMen Com 源码调用 PduR_ComTransmit，PduR 公共 API 实体名为 PduR_Transmit。 */",
        "#define PduR_ComTransmit PduR_Transmit",
        "#define PduR_ComCancelTransmit PduR_CancelTransmit",
        "",
        "#endif /* PDUR_COM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_pdur_cantp_h(project: BswProject) -> str:
    tp_enabled = _pdur_tp_bridge_enabled(project)
    lines = [
        *_header("PduR_CanTp.h", "XMen PduR 到 CanTp/Dcm TP 接收接口适配。"),
        "#ifndef PDUR_CANTP_H_",
        "#define PDUR_CANTP_H_",
        "",
        '#include "ComStack_Types.h"',
        '#include "PduR_Cfg.h"',
        "",
    ]
    if tp_enabled:
        lines.extend(
            [
                "#ifndef PDUR_HOST_RUNTIME_OWNS_TP_BRIDGE",
                '#include "PduR.h"',
                "#define PduR_CanTpStartOfReception(id, info, TpSduLength, bufferSizePtr) \\",
                "    PduR_TpStartOfReception(PDUR_TP_SRCPDU_CanTpToDcm, (info), (TpSduLength), (bufferSizePtr))",
                "#define PduR_CanTpCopyRxData(id, info, bufferSizePtr) \\",
                "    PduR_TpCopyRxData(PDUR_TP_SRCPDU_CanTpToDcm, (info), (bufferSizePtr))",
                "#define PduR_CanTpRxIndication(id, result) \\",
                "    PduR_TpRxIndication(PDUR_TP_SRCPDU_CanTpToDcm, (result))",
                "#define PduR_CanTpCopyTxData(id, info, retry, availableDataPtr) \\",
                "    PduR_TpCopyTxData(PDUR_TP_DESTPDU_CanTpTx, (info), (retry), (availableDataPtr))",
                "#define PduR_CanTpTxConfirmation(id, result) \\",
                "    PduR_TpTxConfirmation(PDUR_TP_DESTPDU_CanTpTx, (result))",
                "#else",
            ]
        )
    lines.extend(
        [
            "BufReq_ReturnType PduR_CanTpStartOfReception(",
            "    PduIdType id,",
            "    const PduInfoType* info,",
            "    PduLengthType TpSduLength,",
            "    PduLengthType* bufferSizePtr);",
            "BufReq_ReturnType PduR_CanTpCopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr);",
            "void PduR_CanTpRxIndication(PduIdType id, Std_ReturnType result);",
            "BufReq_ReturnType PduR_CanTpCopyTxData(",
            "    PduIdType id,",
            "    const PduInfoType* info,",
            "    const RetryInfoType* retry,",
            "    PduLengthType* availableDataPtr);",
            "void PduR_CanTpTxConfirmation(PduIdType id, Std_ReturnType result);",
        ]
    )
    if tp_enabled:
        lines.append("#endif /* PDUR_HOST_RUNTIME_OWNS_TP_BRIDGE */")
    lines.extend(["", "#endif /* PDUR_CANTP_H_ */", ""])
    return "\n".join(lines)


def render_pdur_dcm_h(project: BswProject) -> str:
    tp_enabled = _pdur_tp_bridge_enabled(project)
    lines = [
        *_header("PduR_Dcm.h", "XMen Dcm 到 PduR TP 发送接口适配。"),
        "#ifndef PDUR_DCM_H_",
        "#define PDUR_DCM_H_",
        "",
        '#include "ComStack_Types.h"',
        '#include "PduR_Cfg.h"',
        "",
    ]
    if tp_enabled:
        lines.extend(
            [
                "#ifndef PDUR_HOST_RUNTIME_OWNS_TP_BRIDGE",
                '#include "PduR.h"',
                "#define PduR_DcmTransmit(id, info) PduR_Transmit(PDUR_TP_SRCPDU_DcmToCanTp, (info))",
                "#else",
                "Std_ReturnType PduR_DcmTransmit(PduIdType id, const PduInfoType* info);",
                "#endif /* PDUR_HOST_RUNTIME_OWNS_TP_BRIDGE */",
            ]
        )
    else:
        lines.append("Std_ReturnType PduR_DcmTransmit(PduIdType id, const PduInfoType* info);")
    lines.extend(["", "#endif /* PDUR_DCM_H_ */", ""])
    return "\n".join(lines)


def render_com_cfg(project: BswProject) -> str:
    periodic_tx_pdus = _periodic_tx_pdus(project)
    tx_pdus = project.com_tx_pdus
    rx_pdus = project.com_rx_pdus
    lines = [
        *_header("Com_Cfg.h", "XMen Com MVP 配置宏。"),
        "#ifndef COM_CFG_H_",
        "#define COM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#ifndef STD_OFF",
        "#define STD_OFF 0u",
        "#endif",
        "#ifndef STD_ON",
        "#define STD_ON  1u",
        "#endif",
        "",
        f"#define COM_MAX_TXIPDU_NUMBER {_u(len(tx_pdus))}",
        f"#define COM_MAX_RXIPDU_NUMBER {_u(len(rx_pdus))}",
        f"#define COM_MAX_TXSIGNAL_NUMBER {_u(len(project.tx_signals))}",
        f"#define COM_MAX_RXSIGNAL_NUMBER {_u(len(project.rx_signals))}",
        "#define COM_MAX_PARTITION_NUMBER 1u",
        "#define COM_MAX_IPDUGROUP_NUMBER 0u",
        "#define COM_MAX_TXIPDUGROUP_NUMBER 0u",
        "#define COM_MAX_RXIPDUGROUP_NUMBER 0u",
        "#define COM_MAX_TXSIGNALGROUP_NUMBER 0u",
        "#define COM_MAX_RXSIGNALGROUP_NUMBER 0u",
        "#define COM_MAX_TXGRPSIGNAL_NUMBER 0u",
        "#define COM_MAX_RXGRPSIGNAL_NUMBER 0u",
        "#define COM_MAX_GWMAPPING_NUMBER 0u",
        "#define COM_MAX_GW_SOURCE_DESCRIPTION_NUMBER 0u",
        "#define COM_MAX_GW_DESTINATION_DESCRIPTION_NUMBER 0u",
        "#define COM_MAX_RXSIGNAL_INVALID_NUMBER 0u",
        "#define COM_MAX_RXSIGNAL_FILTERTYPE_MAX_NUMBER 0u",
        "#define COM_MAX_TXSIGNAL_INVALID_NUMBER 0u",
        "#define COM_MAX_TXSIGNAL_FILTERTYPE_MAX_NUMBER 0u",
        "#define COM_MAX_TXSIG_ERROR_AND_NOTIFY_NUMBER 0u",
        "#define COM_MAX_TXSIGNAL_TIMEOUT_NUMBER 0u",
        "#define COM_MAX_TXSIGGRP_ERROR_AND_NOTIFY_NUMBER 0u",
        "#define COM_MAX_TXSIGGRP_TIMEOUT_NUMBER 0u",
        "#define COM_MAX_RXGRPSIG_FILTERTYPE_MAX_NUMBER 0u",
        "#define COM_MAX_TXGRPSIG_FILTERTYPE_MAX_NUMBER 0u",
        "#define COM_MAX_DESTSIG_FILTERTYPE_MAX_NUMBER 0u",
        "#define COM_MAX_SIGNALGROUPARRY_NUMBER 0u",
        "",
        "#define COM_DEV_ERROR_DETECT STD_OFF",
        "#define COM_MULTIPLE_PARTITION_USED STD_OFF",
        "#define COM_MULITIVARIANT_SUPPORT STD_OFF",
        f"#define COM_SIGNAL_INITVALUE_SUPPORT {_std_on_off(_has_signal_runtime_buffers(project))}",
        "#define COM_SIGNAL_INVALID_VALUE_SUPPORT STD_OFF",
        "#define COM_SIGNAL_SUBSTITUE_VALUE_SUPPORT STD_OFF",
        f"#define COM_TXMODE_AND_FILTER_SUPPORT {_std_on_off(bool(periodic_tx_pdus))}",
        "#define COM_ENABLE_SIGNAL_GROUP_ARRAY_API STD_OFF",
        "#define COM_SIGNAL_TIMEOUT_SUPPORT STD_OFF",
        "#define COM_METADATA_SUPPORT STD_OFF",
        "#define COM_MDT_ENABLE STD_OFF",
        "#define COM_TXTPPDU_SUPPORT STD_OFF",
        "#define COM_RXTPPDU_SUPPORT STD_OFF",
        "#define COM_RETRY_FAILED_TRANSMIT_REQUESTS STD_OFF",
        "#define COM_RX_IPDU_CALLOUT_ENABLE STD_OFF",
        "#define COM_TX_IPDU_CALLOUT_ENABLE STD_OFF",
        "#define COM_TXIPDU_TIGGERTRANSMIT_CALLOUT_ENABLE 0u",
        "#define COM_CANCELLATION_SUPPORT STD_OFF",
        "#define COM_RX_SIGNAL_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_INVALID_DATA_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_INVALID_DATA_ACTION_NOTIFY_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TIMEOUT_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TIMEOUT_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TIMEOUT_ACTION_REPLACE_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TIMEOUT_ACTION_SUBSTITUTE_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_TIMEOUT_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_TIMEOUT_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_TIMEOUT_ACTION_REPLACE_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_TIMEOUT_ACTION_SUBSTITUTE_ENABLE STD_OFF",
        "#define COM_RX_GRP_SIGNAL_INVALID_DATA_ENABLE STD_OFF",
        "#define COM_RX_SIG_GROUP_INVALID_DATA_ACTION_NOTIFY_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_ERROR_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_INVALID_DATA_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_TIMEOUT_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_TIMEOUT_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_SIG_GROUP_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_SIG_GROUP_ERROR_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_SIG_GROUP_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_TX_SIG_GROUP_TIMEOUT_ENABLE STD_OFF",
        "#define COM_TX_SIG_GROUP_TIMEOUT_NOTIFICATION_ENABLE STD_OFF",
        "#define COM_TX_GRP_SIGNAL_INVALID_DATA_ENABLE STD_OFF",
        "#define COM_GW_SRC_SIG_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_GW_DEST_SIG_UPDATE_BIT_ENABLE STD_OFF",
        "#define COM_TX_IPDU_SIGNAL_PROCESS_IMMEDIATE_ENABLE STD_ON",
        "#define COM_RX_IPDU_SIGNAL_PROCESS_IMMEDIATE_ENABLE STD_ON",
        "#define COM_TX_SIGNAL_TYPE_UINT8_DYN_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TYPE_UINT8_DYN_ENABLE STD_OFF",
        "#define COM_TX_SIGNAL_TYPE_UINT8_N_ENABLE STD_OFF",
        "#define COM_RX_SIGNAL_TYPE_UINT8_N_ENABLE STD_OFF",
        "#define COM_TX_GRP_SIGNAL_TYPE_UINT8_DYN_ENABLE STD_OFF",
        "#define COM_RX_GRP_SIGNAL_TYPE_UINT8_DYN_ENABLE STD_OFF",
        "#define COM_TX_GRP_SIGNAL_TYPE_UINT8_N_ENABLE STD_OFF",
        "#define COM_RX_GRP_SIGNAL_TYPE_UINT8_N_ENABLE STD_OFF",
        "",
        "#define PduR_ComTransmit PduR_Transmit",
        "#define PduR_ComCancelTransmit PduR_CancelTransmit",
        "",
        "/* Com Tx I-PDU 索引。 */",
    ]
    lines.extend(_index_macros("COM_TXIPDU", tx_pdus))
    lines.append("")
    lines.append("/* Com Rx I-PDU 索引。 */")
    lines.extend(_index_macros("COM_RXIPDU", rx_pdus))
    lines.append("")
    lines.append("/* Com Tx Signal 索引。 */")
    lines.extend(_signal_index_macros("COM_TXSIGNAL", tx_pdus))
    lines.append("")
    lines.append("/* Com Rx Signal 索引。 */")
    lines.extend(_signal_index_macros("COM_RXSIGNAL", rx_pdus))
    lines.extend(["", "#endif /* COM_CFG_H_ */", ""])
    return "\n".join(lines)


def render_com_pbcfg_h(project: BswProject) -> str:
    tx_pdus = project.com_tx_pdus
    rx_pdus = project.com_rx_pdus
    tx_buf_size = sum(pdu.dlc for pdu in tx_pdus)
    rx_buf_size = sum(pdu.dlc for pdu in rx_pdus)
    tx_runtime_buf_size = max(tx_buf_size, 1)
    rx_runtime_buf_size = max(rx_buf_size, 1)
    periodic_tx_pdus = _periodic_tx_pdus(project)
    lines = [
        *_header("Com_PBcfg.h", "XMen Com post-build 生成宏。"),
        "#ifndef COM_PBCFG_H_",
        "#define COM_PBCFG_H_",
        "",
        "/* Com_Types.h 在类型定义前包含本文件，因此这里只放编译期数量和缓冲尺寸宏。 */",
        "#define COM_MAX_PARTITION_NUMBER 1u",
        "#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX 1u",
        "#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX 1u",
        "#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_ROUTES 0u",
        f"#define COM_MAX_TXIPDUBUFF_SIZE {_u(tx_runtime_buf_size)}",
        f"#define COM_MAX_RXIPDUBUFF_SIZE {_u(rx_runtime_buf_size)}",
        f"#define COM_MAX_SIGNAL_BOOLBUFF_SIZE {_u(_signal_type_count(project, 'boolean'))}",
        f"#define COM_MAX_SIGNAL_8BITBUFF_SIZE {_u(_signal_width_bucket_count(project, 8))}",
        f"#define COM_MAX_SIGNAL_16BITBUFF_SIZE {_u(_signal_width_bucket_count(project, 16))}",
        f"#define COM_MAX_SIGNAL_32BITBUFF_SIZE {_u(_signal_width_bucket_count(project, 32))}",
        f"#define COM_MAX_SIGNAL_64BITBUFF_SIZE {_u(_signal_width_bucket_count(project, 64))}",
        "#define COM_MAX_RXGROUPSIGNAL_BOOLBUFF_SIZE 0u",
        "#define COM_MAX_RXGROUPSIGNAL_8BITBUFF_SIZE 0u",
        "#define COM_MAX_RXGROUPSIGNAL_16BITBUFF_SIZE 0u",
        "#define COM_MAX_RXGROUPSIGNAL_32BITBUFF_SIZE 0u",
        "#define COM_MAX_RXGROUPSIGNAL_64BITBUFF_SIZE 0u",
        "#define COM_MAX_GWSIGNAL_BOOLBUFF_SIZE 0u",
        "#define COM_MAX_GWSIGNAL_8BITBUFF_SIZE 0u",
        "#define COM_MAX_GWSIGNAL_16BITBUFF_SIZE 0u",
        "#define COM_MAX_GWSIGNAL_32BITBUFF_SIZE 0u",
        "#define COM_MAX_GWSIGNAL_64BITBUFF_SIZE 0u",
        "#define COM_MAX_TMC_TX_ALL_TYPE_SIGNAL_NUMBER 0u",
        f"#define COM_MAX_TX_MODE_TRUE_PERIOD_NUMBER {_u(len(periodic_tx_pdus))}",
        "#define COM_MAX_TX_MODE_TRUE_MIXED_NOREPETITION_NUMBER 0u",
        "#define COM_MAX_TX_MODE_FALSE_PERIOD_NUMBER 0u",
        "#define COM_MAX_TX_MODE_FALSE_MIXED_NOREPETITION_NUMBER 0u",
        "#define COM_MAX_TX_MODE_TRUE_DIRECT_NUMBER 0u",
        "#define COM_MAX_TX_MODE_FALSE_DIRECT_NUMBER 0u",
        "#define COM_MAX_TX_MODE_TRUE_MIXED_NUMBER 0u",
        "#define COM_MAX_TX_MODE_FALSE_MIXED_NUMBER 0u",
        "#define COM_MAX_TXMASKNEWDIFFERMASKOLD_NUMBER 0u",
        "#define COM_MAX_TXMASKNEWDIFFERX_NUMBER 0u",
        "#define COM_MAX_TXMASKNEWEQUALSX_NUMBER 0u",
        "#define COM_MAX_TXNEWISOUTSIDE_NUMBER 0u",
        "#define COM_MAX_TXNEWISWITHIN_NUMBER 0u",
        "#define COM_MAX_ONEEVERYNFILTERSIGNAL_NUMBER 0u",
        "#define COM_MAX_RXMASKNEWDIFFERMASKOLD_NUMBER 0u",
        "#define COM_MAX_RXMASKNEWDIFFERX_NUMBER 0u",
        "#define COM_MAX_RXMASKNEWEQUALSX_NUMBER 0u",
        "#define COM_MAX_RXNEWISOUTSIDE_NUMBER 0u",
        "#define COM_MAX_RXNEWISWITHIN_NUMBER 0u",
        "#define COM_MAX_RXSIG_TIMEOUT_NUMBER 0u",
        "#define COM_MAX_RXSIGGRP_TIMEOUT_NUMBER 0u",
        "",
        "#endif /* COM_PBCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_canif_pbcfg(project: BswProject) -> str:
    controller_index = _controller_index(project)
    tx_ordered = _canif_ordered_tx_pdus(project)
    rx_ordered = _canif_ordered_rx_pdus(project)
    tx_hardware_objects = _pdu_hardware_objects(tx_ordered)
    rx_hardware_objects = _pdu_hardware_objects(rx_ordered)
    hth_index = _hardware_object_index(tx_hardware_objects)
    hrh_index = _hardware_object_index(rx_hardware_objects)
    hoh_to_hrh = _hoh_to_hrh_map(rx_hardware_objects, hrh_index)
    tx_buffer_lengths = _tx_buffer_lengths(tx_ordered, tx_hardware_objects)

    lines = [
        *_header("CanIf_PBcfg.c", "XMen CanIf post-build 配置。"),
        '#include "CanIf_Types.h"',
        '#include "CanIf_CfgTypes.h"',
        '#include "PduR.h"',
        '#include "PduR_Cfg.h"',
        *(['#include "CanTp_Cfg.h"'] if project.diagnostics else []),
        *(['#include "CanNm_Cfg.h"'] if project.network_management else []),
        "",
        *(
            [
                "extern void CanTp_TxConfirmation(PduIdType TxPduId, Std_ReturnType result);",
                "extern void CanTp_RxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
                "",
            ]
            if project.diagnostics
            else []
        ),
        *(
            [
                "extern void CanNm_TxConfirmation(PduIdType TxPduId, Std_ReturnType result);",
                "extern void CanNm_RxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
                "",
            ]
            if project.network_management
            else []
        ),
        "/*",
        " * MVP 边界：Classical CAN、标准帧、无 metadata、无 PN、单分区。",
        " * Tx buffering 关闭时仍保留 size 0 的 Tx buffer 配置关系，便于追踪 TxPdu 到 HTH。",
        " * HTH/HRH 表索引是 CanIf 内部索引，CanObjectId 保留 EB tresos Can.epc 的硬件对象 ID。",
        " */",
        "",
        "const CanIf_CanDriverApiType Can_DriverApi[CANIF_CANDRIVER_NUMBER] =",
        "{",
        "    {",
        "        .CanWriteApi = Can_Write,",
        "        .CanCheckWakeupApi = NULL_PTR,",
        "        .CanSetBaudrateApi = NULL_PTR,",
        "        .CanGetControllerErrorStateApi = NULL_PTR,",
        "        .CanGetControllerRxErrorCounterApi = NULL_PTR,",
        "        .CanGetControllerTxErrorCounterApi = NULL_PTR,",
        "        .CanSetControllerModeApi = Can_SetControllerMode",
        "    }",
        "};",
        "",
        "CanIf_RuntimeType CanIf_RuntimeData[CANIF_PARTITION_NUMBER] =",
        "{",
        "    {",
        "        .InitStatus = CANIF_UNINIT",
        "    }",
        "};",
        "",
        "CanIf_RuntimeType* CanIf_Runtime[CANIF_PARTITION_NUMBER] =",
        "{",
        "    &CanIf_RuntimeData[0u]",
        "};",
        "",
        "static CanIf_CtrlRuntimeType CanIf_CtrlRuntimeData[CANIF_CANCONTROLLER_NUMBER];",
        "",
    ]
    if tx_ordered:
        lines.extend(
            [
                "static CanIf_UpConfirmTxPduType CanIf_UpConfirmTxPduData[CANIF_UPCONFIRMTXPDU_MAX_NUMBER];",
                "",
            ]
        )
    lines.extend(
        [
            "const PduIdType CanIf_UpConfirmTxPduNumber[CANIF_PARTITION_NUMBER] =",
            "{",
            f"    {_u(len(tx_ordered))}",
            "};",
            "",
            "CanIf_UpConfirmTxPduType* const CanIf_UpConfirmTxPduRefs[CANIF_PARTITION_NUMBER] =",
            "{",
            f"    {'CanIf_UpConfirmTxPduData' if tx_ordered else 'NULL_PTR'}",
            "};",
            "",
            "const CanIf_UpTxConfirmationApiType CanIf_UpTxConfirmationArray[CANIF_UPTXCONFIRMATION_API_NUMBER] =",
            "{",
            "    PduR_IfTxConfirmation" + ("," if (project.diagnostics or project.network_management) else ""),
            *(["    CanTp_TxConfirmation" + ("," if project.network_management else "")] if project.diagnostics else []),
            *(["    CanNm_TxConfirmation"] if project.network_management else []),
            "};",
            "",
            "const CanIf_UpRxIndicationApiType CanIf_UpRxIndicationArray[CANIF_UPRXINDICATION_API_NUMBER] =",
            "{",
            "    PduR_IfRxIndication" + ("," if (project.diagnostics or project.network_management) else ""),
            *(["    CanTp_RxIndication" + ("," if project.network_management else "")] if project.diagnostics else []),
            *(["    CanNm_RxIndication"] if project.network_management else []),
            "};",
            "",
            "const CanIf_DispatchConfigType CanIf_DispatchConfigData =",
            "{",
            "    .CanIfDispatchUserValidateWakeupEventName = NULL_PTR,",
            "    .CanIfDispatchUserCtrlBusOffName = NULL_PTR,",
            "    .CanIfDispatchUserConfirmPnAvailabilityName = NULL_PTR,",
            "    .CanIfDispatchUserClearTrcvWufFlagIndicationName = NULL_PTR,",
            "    .CanIfDispatchUserCheckTrcvWakeFlagIndicationName = NULL_PTR,",
            "    .CanIfDispatchUserCtrlModeIndicationName = NULL_PTR,",
            "    .CanIfDispatchUserTrcvModeIndicationName = NULL_PTR",
            "};",
            "",
            "const CanIf_CtrlConfigType CanIf_CtrlCfgData[CANIF_CANCONTROLLER_NUMBER] =",
            "{",
        ]
    )
    for controller in project.controllers:
        lines.extend(
            [
                "    {",
                f"        .CanDriverId = {_u(controller.can_driver_id)},",
                f"        .CanCtrlId = {_u(controller.controller_id)}",
                "    },",
            ]
        )
    lines.extend(["};", "", "const uint8 CanIf_CanCtrlId2Index[CANIF_CANCTRLID2INDEX_NUMBER] =", "{"])
    for value in _can_ctrl_id_to_index(project):
        lines.append(f"    {_u(value)},")
    lines.extend(["};", "", "static const CanIf_HthConfigType CanIf_HthConfigData[] =", "{"])
    for object_id, controller_name in tx_hardware_objects:
        lines.extend(
            [
                "    {",
                f"        .CanIfHthCanCtrlId = {_u(controller_index[controller_name])},",
                f"        .CanObjectId = {_u(object_id)},",
                "        .CanIfHthType = CANIF_BASIC_CAN",
                "    },",
            ]
        )
    lines.extend(["};", "", "static const CanIf_HrhConfigType CanIf_HrhConfigData[] =", "{"])
    for object_id, controller_name in rx_hardware_objects:
        # SWS_CANIF_00030/00211：每个 HRH 软件过滤只在其绑定的 RxPdu 子集中进行。
        rx_min, rx_max = _hrh_rx_pdu_range(rx_ordered, object_id)
        lines.extend(
            [
                "    {",
                f"        .CanIfHrhCanCtrlId = {_u(controller_index[controller_name])},",
                f"        .CanObjectId = {_u(object_id)},",
                f"        .RxPduIndexMin = {_u(rx_min)},",
                f"        .RxPduIndexMaxExcluded = {_u(rx_max)},",
                "        .CanIfHrhType = CANIF_BASIC_CAN",
                "    },",
            ]
        )
    lines.extend(["};", ""])
    if hoh_to_hrh:
        lines.extend(["static const Can_HwHandleType CanIf_CanHoh2HrhMap_0[] =", "{"])
        lines.extend(f"    {value}," for value in hoh_to_hrh)
        lines.extend(["};", ""])
    lines.extend(
        [
            "static const CanIf_CanHoh2HrhType CanIf_CanHoh2HrhData[CANIF_CANDRIVER_NUMBER] =",
            "{",
            "    {",
            f"        .CanHrhIdNumber = {_u(len(hoh_to_hrh))},",
            "        .CanHrhIdRef = CanIf_CanHoh2HrhMap_0",
            "    }",
            "};",
            "",
        ]
    )
    if tx_hardware_objects:
        lines.extend(
            [
                "static const CanIf_BufferConfigType CanIf_TxBufferConfigData[] =",
                "{",
            ]
        )
        for length in tx_buffer_lengths:
            lines.extend(
                [
                    "    {",
                    f"        .PduLength = {_u(length)},",
                    "        .BufferSize = 0u",
                    "    },",
                ]
            )
        lines.extend(["};", ""])

    lines.extend(
        [
            "static const CanIf_BufferConfigPartitionType CanIf_TxBufferConfigPartitions[CANIF_PARTITION_NUMBER] =",
            "{",
            "    {",
            f"        .BufferConfigNumber = {_u(len(tx_hardware_objects))},",
            f"        .BufferConfigRef = {'CanIf_TxBufferConfigData' if tx_hardware_objects else 'NULL_PTR'}",
            "    }",
            "};",
            "",
            "static const CanIf_BufferConfigPartitionType CanIf_RxBufferConfigPartitions[CANIF_PARTITION_NUMBER] =",
            "{",
            "    {",
            "        .BufferConfigNumber = 0u,",
            "        .BufferConfigRef = NULL_PTR",
            "    }",
            "};",
            "",
            "static const CanIf_CtrlPbConfigType CanIf_CtrlPbConfigData[CANIF_CANCONTROLLER_NUMBER] =",
            "{",
        ]
    )
    for controller in project.controllers:
        index = controller_index[controller.name]
        rx_min, rx_max = _controller_pdu_range(rx_ordered, controller.name)
        tx_min, tx_max = _controller_pdu_range(tx_ordered, controller.name)
        lines.extend(
            [
                "    {",
                f"        .RxPduIndexMin = {_u(rx_min)},",
                f"        .RxPduIndexMaxExcluded = {_u(rx_max)},",
                f"        .TxPduIndexMin = {_u(tx_min)},",
                f"        .TxPduIndexMaxExcluded = {_u(tx_max)},",
                "        .PartitionIndex = 0u,",
                f"        .RuntimePtr = &CanIf_CtrlRuntimeData[{_u(index)}]",
                "    },",
            ]
        )
    lines.extend(["};", "", "static const CanIf_TxPduConfigType CanIf_TxPduConfigData[] =", "{"])
    for index, pdu in enumerate(tx_ordered):
        lines.extend(
            [
                "    {",
                "        .TxMetaDataEnable = FALSE,",
                "        .CanIfTxPduTruncation = FALSE,",
                "        .UpConfirmTxPduMask = 1u,",
                f"        .UpTxConfirmationApiIndex = {_u(_canif_tx_confirmation_api_index(project, pdu))},",
                f"        .TxBufferIndex = {_u(hth_index[pdu.hardware_object])},",
                f"        .CanIfTxPduHthId = {_u(hth_index[pdu.hardware_object])},",
                f"        .CanIfUpPduId = {_canif_tx_upper_pdu_id(project, pdu)},",
                f"        .CanIfTxPduDlc = {_u(pdu.dlc)},",
                f"        .CanIfTxPduCanId = {_hex_u(_canif_tx_can_id_value(pdu))},",
                f"        .CanIfTxPduCanIdMask = {_canif_can_id_mask(pdu)},",
                f"        .CanIfTxPduCanIdType = {_canif_tx_can_id_type(pdu)},",
                "        .DynamicTxPduPtr = NULL_PTR,",
                f"        .UpConfirmTxPduPtr = &CanIf_UpConfirmTxPduData[{_u(index)}]",
                "    },",
                "",
                f"/* CanIfTxPdu_{pdu.name}",
                f" * index: {index}",
                f" * controller: {pdu.controller}",
                f" * hardware_object: {pdu.hardware_object}",
                f" * can_id: 0x{pdu.can_id:X}",
                f" * dlc: {pdu.dlc}",
                " */",
            ]
        )
    lines.extend(["};", "", "static const CanIf_RxPduConfigType CanIf_RxPduConfigData[] =", "{"])
    for index, pdu in enumerate(rx_ordered):
        lines.extend(
            [
                "    {",
                f"        .CanIfRxPduForNM = {_true_false(pdu.is_nm)},",
                "        .RxMetaDataEnable = FALSE,",
                f"        .UpRxIndicationApiIndex = {_u(_canif_rx_indication_api_index(project, pdu))},",
                f"        .CanIfRxPduHrhId = {_u(hrh_index[pdu.hardware_object])},",
                f"        .CanIfUpPduId = {_canif_rx_upper_pdu_id(project, pdu)},",
                f"        .CanIfRxPduCanIdMasked = {_hex_u(_canif_rx_can_id_masked_value(pdu))},",
                f"        .CanIfRxPduCanIdMask = {_canif_can_id_mask(pdu)},",
                f"        .CanIfRxPduCanIdType = {_canif_rx_can_id_type(pdu)}",
                "    },",
                "",
                f"/* CanIfRxPdu_{pdu.name}",
                f" * index: {index}",
                f" * controller: {pdu.controller}",
                f" * hardware_object: {pdu.hardware_object}",
                f" * can_id: 0x{pdu.can_id:X}",
                f" * dlc: {pdu.dlc}",
                " */",
            ]
        )
    lines.extend(
        [
            "};",
            "",
            "const CanIf_ConfigType CanIf_Config =",
            "{",
            f"    .HthConfigNumber = {_u(len(tx_hardware_objects))},",
            f"    .HrhConfigNumber = {_u(len(rx_hardware_objects))},",
            f"    .TxPduConfigNumber = {_u(len(tx_ordered))},",
            f"    .RxPduConfigNumber = {_u(len(rx_ordered))},",
            "    .HthConfigRef = CanIf_HthConfigData,",
            "    .HrhConfigRef = CanIf_HrhConfigData,",
            "    .TxPduConfigRef = CanIf_TxPduConfigData,",
            "    .RxPduConfigRef = CanIf_RxPduConfigData,",
            "    .TxBufferConfigRef = CanIf_TxBufferConfigPartitions,",
            "    .RxBufferConfigRef = CanIf_RxBufferConfigPartitions,",
            "    .CtrlPbConfigRef = CanIf_CtrlPbConfigData,",
            "    .CanHoh2HrhRef = CanIf_CanHoh2HrhData",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_pdur_pbcfg(project: BswProject) -> str:
    route_pdus = _pdur_if_route_pdus(project)
    route_count = len(route_pdus)
    tp_enabled = _pdur_tp_bridge_enabled(project)
    tp_rx_nsdu = _pdur_tp_rx_nsdu_macro(project) if tp_enabled else ""
    tp_tx_nsdu = _pdur_tp_tx_nsdu_macro(project) if tp_enabled else ""
    tp_route_count = 2 if tp_enabled else 0
    total_route_count = route_count + tp_route_count
    route_group_count = 1 if total_route_count > 0 else 0

    lines = [
        *_header("PduR_PBcfg.c", "XMen PduR post-build 路由骨架。"),
        '#include "ComStack_Types.h"',
        '#include "CanIf_Cfg.h"',
        '#include "Com_Cfg.h"',
        '#include "PduR_Types.h"',
        *(['#include "CanTp_Cfg.h"'] if tp_enabled else []),
        "",
        "extern Std_ReturnType CanIf_Transmit(PduIdType TxPduId, const PduInfoType* PduInfoPtr);",
        "extern void Com_RxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
        "extern void Com_TxConfirmation(PduIdType TxPduId, Std_ReturnType result);",
        *(
            [
                "extern Std_ReturnType CanTp_Transmit(PduIdType TxPduId, const PduInfoType* PduInfoPtr);",
                "extern BufReq_ReturnType Dcm_StartOfReception(",
                "    PduIdType id,",
                "    const PduInfoType* info,",
                "    PduLengthType TpSduLength,",
                "    PduLengthType* bufferSizePtr);",
                "extern BufReq_ReturnType Dcm_CopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr);",
                "extern void Dcm_TpRxIndication(PduIdType id, Std_ReturnType result);",
                "extern BufReq_ReturnType Dcm_CopyTxData(",
                "    PduIdType id,",
                "    const PduInfoType* info,",
                "    const RetryInfoType* retry,",
                "    PduLengthType* availableDataPtr);",
                "extern void Dcm_TpTxConfirmation(PduIdType id, Std_ReturnType result);",
            ]
            if tp_enabled
            else []
        ),
        "",
        "/*",
        " * MVP 路由约定：",
        " * 1. Tx: Com Tx I-PDU -> PduR SrcPdu -> CanIf Tx PDU。",
        " * 2. Rx: CanIf Rx PDU -> PduR SrcPdu -> Com Rx I-PDU。",
        " * 3. 诊断 MVP 启用 CanTp <-> Dcm 的 TP 直连路由，不启用网关、队列、多分区和多变体。",
        " * 4. 当前表已按 XMen PduR_Types.h 字段生成，Com/CanIf 完整可编译表仍需后续补齐。",
        " * 5. Com_TxConfirmation 入参使用 Com 外部 I-PDU ID，Tx 源模块 PDU 号需包含 Rx I-PDU 偏移。",
        " */",
        "",
    ]

    if project.diagnostics:
        lines.extend(
            [
                "/* PduR_TpRoute_CanTpToDcm",
                " * src: CanTp",
                " * dest: Dcm",
                " * src_pdu: PDUR_TP_SRCPDU_CanTpToDcm",
                " * dest_pdu: PDUR_TP_DESTPDU_DcmRx",
                " */",
                "/* PduR_TpRoute_DcmToCanTp",
                " * src: Dcm",
                " * dest: CanTp",
                " * src_pdu: PDUR_TP_SRCPDU_DcmToCanTp",
                " * dest_pdu: PDUR_TP_DESTPDU_CanTpTx",
                " */",
                "",
            ]
        )

    for index, pdu in enumerate(route_pdus):
        if pdu.direction == "tx":
            source = f"ComTxIPdu_{pdu.name}"
            destination = f"CanIfTxPdu_{pdu.name}"
            route_type = "PDUR_ROUTE_IF_TX_NOBUFFERED"
        else:
            source = f"CanIfRxPdu_{pdu.name}"
            destination = f"ComRxIPdu_{pdu.name}"
            route_type = "PDUR_ROUTE_IF_RX_NOBUFFERED"
        lines.extend(
            [
                f"/* Route_{pdu.name}",
                f" * src_index: {index}",
                f" * dest_index: {index}",
                f" * source: {source}",
                f" * destination: {destination}",
                f" * route_type: {route_type}",
                f" * length: {pdu.dlc}",
                " */",
            ]
        )

    for pdu in route_pdus:
        lines.extend(
            [
                "",
                f"static const PduIdType PduR_DestPduRefs_{pdu.name}[] =",
                "{",
                f"    PDUR_DESTPDU_{pdu.name}",
                "};",
            ]
        )
    if tp_enabled:
        lines.extend(
            [
                "",
                "static const PduIdType PduR_DestPduRefs_CanTpToDcm[] =",
                "{",
                "    PDUR_TP_DESTPDU_DcmRx",
                "};",
                "",
                "static const PduIdType PduR_DestPduRefs_DcmToCanTp[] =",
                "{",
                "    PDUR_TP_DESTPDU_CanTpTx",
                "};",
            ]
        )

    if total_route_count > 0:
        lines.extend(
            [
                "",
                "static const PduIdType PduR_DefaultRouteGroupDestPdus[] =",
                "{",
            ]
        )
        for pdu in route_pdus:
            lines.append(f"    PDUR_DESTPDU_{pdu.name},")
        if tp_enabled:
            lines.extend(
                [
                    "    PDUR_TP_DESTPDU_DcmRx,",
                    "    PDUR_TP_DESTPDU_CanTpTx,",
                ]
            )
        lines.extend(
            [
                "};",
                "",
                "static const PduR_RoutingPathGroupType PduR_RoutingPathGroups[] =",
                "{",
                "    {",
                "        .PduRIsEnabledAtInit = TRUE,",
                "        .PduRRoutingPathGroupId = 0u,",
                f"        .PduRDestPduRefNumber = {_u(total_route_count)},",
                "        .PduRDestPduIdRef = PduR_DefaultRouteGroupDestPdus",
                "    }",
                "};",
            ]
        )

    lines.extend(["", "static const PduR_RoutingPathType PduR_RoutingPaths[] =", "{"])
    for pdu in route_pdus:
        lines.extend(
            [
                "    {",
                "        .PduDestSum = 1u,",
                "        .TpRoute = FALSE,",
                f"        .PduRDestPduIdRef = PduR_DestPduRefs_{pdu.name}",
                "    },",
            ]
        )
    if tp_enabled:
        lines.extend(
            [
                "    {",
                "        .PduDestSum = 1u,",
                "        .TpRoute = TRUE,",
                "        .PduRDestPduIdRef = PduR_DestPduRefs_CanTpToDcm",
                "    },",
                "    {",
                "        .PduDestSum = 1u,",
                "        .TpRoute = TRUE,",
                "        .PduRDestPduIdRef = PduR_DestPduRefs_DcmToCanTp",
                "    },",
            ]
        )
    lines.extend(["};", ""])

    lines.extend(
        [
            "static const PduR_RoutingTableType PduR_RoutingTables[] =",
            "{",
            "    {",
            "        .PduRRoutingPathRef = PduR_RoutingPaths",
            "    }",
            "};",
            "",
            "static const PduR_SrcPduType PduR_SrcPdus[] =",
            "{",
        ]
    )
    for pdu in route_pdus:
        if pdu.direction == "tx" and pdu.pdur_source_module != "canif":
            src_module = "PDUR_BSW_MODULE_COM"
            module_pdu = f"(PduIdType)(COM_MAX_RXIPDU_NUMBER + COM_TXIPDU_{pdu.name})"
            up_tx_conf = "TRUE"
        elif pdu.direction == "tx":
            src_module = "PDUR_BSW_MODULE_CANIF"
            module_pdu = f"CANIF_TXPDU_{pdu.name}"
            up_tx_conf = "FALSE"
        else:
            src_module = "PDUR_BSW_MODULE_CANIF"
            module_pdu = f"CANIF_RXPDU_{pdu.name}"
            up_tx_conf = "FALSE"
        lines.extend(
            [
                "    {",
                f"        .PduRSrcPduUpTxConf = {up_tx_conf},",
                f"        .BswModuleIndex = {src_module},",
                f"        .PduRSrcModulePduIndex = {module_pdu}",
                "    },",
            ]
        )
    if tp_enabled:
        lines.extend(
            [
                "    {",
                "        .PduRSrcPduUpTxConf = FALSE,",
                "        .BswModuleIndex = PDUR_BSW_MODULE_CANTP,",
                f"        .PduRSrcModulePduIndex = {tp_rx_nsdu}",
                "    },",
                "    {",
                "        .PduRSrcPduUpTxConf = TRUE,",
                "        .BswModuleIndex = PDUR_BSW_MODULE_DCM,",
                f"        .PduRSrcModulePduIndex = {tp_tx_nsdu}",
                "    },",
            ]
        )
    lines.extend(["};", "", "static const PduR_DestPduType PduR_DestPdus[] =", "{"])

    for pdu in route_pdus:
        if pdu.direction == "tx":
            dest_module = "PDUR_BSW_MODULE_CANIF"
            module_pdu = f"CANIF_TXPDU_{pdu.name}"
            transmission_confirmation = "TRUE"
            route_type = "PDUR_ROUTE_IF_TX_NOBUFFERED"
        else:
            dest_module = "PDUR_BSW_MODULE_COM"
            module_pdu = f"COM_RXIPDU_{pdu.name}"
            transmission_confirmation = "FALSE"
            route_type = "PDUR_ROUTE_IF_RX_NOBUFFERED"
        lines.extend(
            [
                "    {",
                f"        .BswModuleIndex = {dest_module},",
                f"        .TransmissionConfirmation = {transmission_confirmation},",
                f"        .PduRSrcPduRef = PDUR_SRCPDU_{pdu.name},",
                f"        .PduRDestModulePduIndex = {module_pdu},",
                f"        .ConfiguredLength = {_u(pdu.dlc)},",
                f"        .RouteType = {route_type},",
                "        .PduRDestPduDataProvision = PDUR_DIRECT",
                "    },",
            ]
        )
    if tp_enabled:
        lines.extend(
            [
                "    {",
                "        .BswModuleIndex = PDUR_BSW_MODULE_DCM,",
                "        .TransmissionConfirmation = FALSE,",
                "        .PduRSrcPduRef = PDUR_TP_SRCPDU_CanTpToDcm,",
                f"        .PduRDestModulePduIndex = {tp_rx_nsdu},",
                "        .ConfiguredLength = CANTP_MAX_PAYLOAD_LENGTH,",
                "        .RouteType = PDUR_ROUTE_TP_RX_NOBUFFERED,",
                "        .PduRDestPduDataProvision = PDUR_DIRECT",
                "    },",
                "    {",
                "        .BswModuleIndex = PDUR_BSW_MODULE_CANTP,",
                "        .TransmissionConfirmation = TRUE,",
                "        .PduRSrcPduRef = PDUR_TP_SRCPDU_DcmToCanTp,",
                f"        .PduRDestModulePduIndex = {tp_tx_nsdu},",
                "        .ConfiguredLength = CANTP_MAX_PAYLOAD_LENGTH,",
                "        .RouteType = PDUR_ROUTE_TP_TX_NOBUFFERED,",
                "        .PduRDestPduDataProvision = PDUR_DIRECT",
                "    },",
            ]
        )
    lines.extend(
        [
            "};",
            "",
            "const PduR_BswModuleType PduR_BswModuleConfigData[PDUR_BSW_MODULE_SUM] =",
            "{",
            "    [PDUR_BSW_MODULE_COM] =",
            "    {",
            "        .IfTransmitApi = (PduR_ModuleIfTransmitApiType)NULL_PTR,",
            "        .TriggertransmitApi = (PduR_ModuleTriggertransmitApiType)NULL_PTR,",
            "        .TxConfirmationApi = Com_TxConfirmation,",
            "        .IfRxIndicationApi = Com_RxIndication,",
            "        .TpTransmitApi = (PduR_ModuleTpTransmitApiType)NULL_PTR",
            "    },",
            "    [PDUR_BSW_MODULE_CANIF] =",
            "    {",
            "        .IfTransmitApi = CanIf_Transmit,",
            "        .TriggertransmitApi = (PduR_ModuleTriggertransmitApiType)NULL_PTR,",
            "        .TxConfirmationApi = (PduR_ModuleTxConfirmationApiType)NULL_PTR,",
            "        .IfRxIndicationApi = (PduR_ModuleIfRxIndicationApiType)NULL_PTR,",
            "        .TpTransmitApi = (PduR_ModuleTpTransmitApiType)NULL_PTR",
            f"    }}{',' if tp_enabled else ''}",
            *(
                [
                    "    [PDUR_BSW_MODULE_CANTP] =",
                    "    {",
                    "        .IfTransmitApi = (PduR_ModuleIfTransmitApiType)NULL_PTR,",
                    "        .TriggertransmitApi = (PduR_ModuleTriggertransmitApiType)NULL_PTR,",
                    "        .TxConfirmationApi = (PduR_ModuleTxConfirmationApiType)NULL_PTR,",
                    "        .IfRxIndicationApi = (PduR_ModuleIfRxIndicationApiType)NULL_PTR,",
                    "        .TpTransmitApi = CanTp_Transmit,",
                    "        .CopyTxDataApi = (PduR_ModuleCopyTxDataApiType)NULL_PTR,",
                    "        .TpTxConfirmationApi = (PduR_ModuleTpTxConfirmationApiType)NULL_PTR,",
                    "        .StartOfReceptionApi = (PduR_ModuleStartOfReceptionApiType)NULL_PTR,",
                    "        .CopyRxDataApi = (PduR_ModuleCopyRxDataApiType)NULL_PTR,",
                    "        .TpRxIndicationApi = (PduR_ModuleTpRxIndicationApiType)NULL_PTR",
                    "    },",
                    "    [PDUR_BSW_MODULE_DCM] =",
                    "    {",
                    "        .IfTransmitApi = (PduR_ModuleIfTransmitApiType)NULL_PTR,",
                    "        .TriggertransmitApi = (PduR_ModuleTriggertransmitApiType)NULL_PTR,",
                    "        .TxConfirmationApi = (PduR_ModuleTxConfirmationApiType)NULL_PTR,",
                    "        .IfRxIndicationApi = (PduR_ModuleIfRxIndicationApiType)NULL_PTR,",
                    "        .TpTransmitApi = (PduR_ModuleTpTransmitApiType)NULL_PTR,",
                    "        .CopyTxDataApi = Dcm_CopyTxData,",
                    "        .TpTxConfirmationApi = Dcm_TpTxConfirmation,",
                    "        .StartOfReceptionApi = Dcm_StartOfReception,",
                    "        .CopyRxDataApi = Dcm_CopyRxData,",
                    "        .TpRxIndicationApi = Dcm_TpRxIndication",
                    "    }",
                ]
                if tp_enabled
                else []
            ),
            "};",
            "",
            "const PduR_PBConfigType PduR_Config =",
            "{",
            "    .PduRConfigId = 0u,",
            f"    .RoutingPathGroupCnt = {_u(route_group_count)},",
            f"    .PduRSrcPduNum = {_u(total_route_count)},",
            f"    .PduRRoutingPathNum = {_u(total_route_count)},",
            *(
                ["    .PduRRoutingPathGroupRef = PduR_RoutingPathGroups,"]
                if total_route_count > 0
                else []
            ),
            "    .PduRRoutingTableRef = PduR_RoutingTables,",
            "    .PduRSrcPduRef = PduR_SrcPdus,",
            "    .PduRDestPduRef = PduR_DestPdus",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_com_pbcfg(project: BswProject) -> str:
    tx_pdus = project.com_tx_pdus
    rx_pdus = project.com_rx_pdus
    tx_signal_ranges = _pdu_signal_ranges(tx_pdus)
    rx_signal_ranges = _pdu_signal_ranges(rx_pdus)
    tx_buffer_offsets = _pdu_buffer_offsets(tx_pdus)
    rx_buffer_offsets = _pdu_buffer_offsets(rx_pdus)
    tx_buf_size = sum(pdu.dlc for pdu in tx_pdus)
    rx_buf_size = sum(pdu.dlc for pdu in rx_pdus)
    signal_buffer_ids = _signal_buffer_ids(project)
    has_signal_init_values = _has_signal_runtime_buffers(project)
    periodic_tx_pdu_indices = _periodic_tx_pdu_indices(project)

    lines = [
        *_header("Com_PBcfg.c", "XMen Com post-build 配置。"),
        '#include "Com_Types.h"',
        '#include "PduR_Cfg.h"',
        "",
        "/*",
        " * MVP 边界：普通 I-PDU、普通 signal、Classical CAN、无 group、无 gateway、无 TP、无 metadata。",
        " * ComPduIdRef 使用 PduR 源 PDU ID，保证 Com_SendSignal/Com_TriggerIPDUSend 进入 PduR Tx 路由。",
        " */",
        "",
        "const uint16 Com_PartitionList[COM_MAX_PARTITION_NUMBER] =",
        "{",
        "    0u",
        "};",
        "",
    ]

    if tx_pdus:
        lines.extend(["static const Com_TxIPduType Com_TxIPduConfigData[] =", "{"])
        for pdu in tx_pdus:
            start, end = tx_signal_ranges[pdu.name]
            periodic_index = periodic_tx_pdu_indices.get(pdu.name)
            tx_mode = "COM_TX_MODE_PERIODIC" if periodic_index is not None else "COM_TX_MODE_NONE"
            lines.extend(
                [
                    "    {",
                    f"        .IPduNoDynSignalLength = {_u(pdu.dlc)},",
                    "        .IPduMaxDynSignalLength = 0u,",
                    "        .TxIpduDM = 0u,",
                    "        .ComMinimumDelayTime = 0u,",
                    "        .IpduPartitionId = 0u,",
                    "        .TxMainfunctionId = 0u,",
                    f"        .TxIPduBufIndex = {_u(tx_buffer_offsets[pdu.name])},",
                    f"        .ComPduIdRef = PDUR_SRCPDU_{pdu.name},",
                    f"        .TxModeTrueRefId = {_u(periodic_index or 0)},",
                    "        .TxModeFalseRefId = 0u,",
                    f"        .IpduSignalRefStartId = {_u(start)},",
                    f"        .IPduSignalsRefEndId = {_u(end)},",
                    "        .IPduSignalGroupsRefStartId = 0u,",
                    "        .IPduSignalGroupsRefEndId = 0u,",
                    "        .IPduGroupsRefStartId = 0u,",
                    "        .IPduGroupsRefEndId = 0u,",
                    f"        .TxTrueModeMode = {tx_mode},",
                    "        .TxFalseModeMode = COM_TX_MODE_NONE,",
                    "        .MetaDataLength = 0u,",
                    "        .ComIPduSignalProcessing = COM_IMMEDIATE,",
                    "        .ComIPduType = COM_PDU_NORMAL",
                    "    },",
                ]
            )
        lines.extend(["};", ""])

    if rx_pdus:
        lines.extend(["static const Com_RxIPduType Com_RxIPduConfigData[] =", "{"])
        for pdu in rx_pdus:
            start, end = rx_signal_ranges[pdu.name]
            lines.extend(
                [
                    "    {",
                    f"        .IPduNoDynSignalLength = {_u(pdu.dlc)},",
                    "        .IPduMaxDynSignalLength = 0u,",
                    "        .RxIPduDMFirstTimeout = 0u,",
                    "        .RxIPduDMTimeout = 0u,",
                    "        .IpduPartitionId = 0u,",
                    "        .RxMainfunctionId = 0u,",
                    f"        .RxIPduBufIndex = {_u(rx_buffer_offsets[pdu.name])},",
                    f"        .IpduSignalRefStartId = {_u(start)},",
                    f"        .IPduSignalsRefEndId = {_u(end)},",
                    "        .IPduGroupsRefStartId = 0u,",
                    "        .IPduGroupsRefEndId = 0u,",
                    "        .IPduSignalGroupsRefStartId = 0u,",
                    "        .IPduSignalGroupsRefEndId = 0u,",
                    "        .MetaDataLength = 0u,",
                    "        .ComIPduSignalProcessing = COM_IMMEDIATE,",
                    "        .ComIPduType = COM_PDU_NORMAL",
                    "    },",
                ]
            )
        lines.extend(["};", ""])

    if project.tx_signals:
        lines.extend(["static const Com_TxSignalType Com_TxSignalConfigData[] =", "{"])
        tx_signal_index = 0
        for pdu in tx_pdus:
            for signal in pdu.signals:
                lines.extend(_com_signal_comment("ComTxSignal", tx_signal_index, signal, pdu))
                lines.extend(
                    [
                        "    {",
                        f"        .SignalInitValueId = {_u(signal_buffer_ids[(pdu.name, signal.name)])},",
                        f"        .ComSignalLength = {_u(signal.bit_length)},",
                        "        .SignalDataInitValueLength = 0u,",
                        "        .TxMainfunctionId = 0u,",
                        f"        .SigLsbBytePos = {_u(_signal_lsb_byte_pos(signal))},",
                        f"        .IpduRefIndex = COM_TXIPDU_{pdu.name},",
                        f"        .SignalPosInByte = {_u(_signal_lsb_pos_in_byte(signal))},",
                        f"        .ComBitSize = {_u(signal.bit_length)},",
                        f"        .ComSignalByteLength = {_u(_signal_byte_length(signal))},",
                        "        .ComInitialValueOnly = FALSE,",
                        f"        .ComSignalEndianness = {_com_endianness(signal)},",
                        f"        .ComSignalType = {_com_signal_type(signal)},",
                        f"        .ComTransferProperty = {_com_transfer_property(signal)}",
                        "    },",
                    ]
                )
                tx_signal_index += 1
        lines.extend(["};", ""])

    if project.rx_signals:
        lines.extend(["static const Com_RxSignalType Com_RxSignalConfigData[] =", "{"])
        rx_signal_index = 0
        for pdu in rx_pdus:
            for signal in pdu.signals:
                lines.extend(_com_signal_comment("ComRxSignal", rx_signal_index, signal, pdu))
                lines.extend(
                    [
                        "    {",
                        f"        .SignalInitValueId = {_u(signal_buffer_ids[(pdu.name, signal.name)])},",
                        f"        .ComSignalLength = {_u(signal.bit_length)},",
                        "        .SignalDataInitValueLength = 0u,",
                        "        .GWSignalBufferId = 0xFFFFu,",
                        "        .RxMainfunctionId = 0u,",
                        f"        .SigLsbBytePos = {_u(_signal_lsb_byte_pos(signal))},",
                        f"        .IpduRefIndex = COM_RXIPDU_{pdu.name},",
                        f"        .SignalPosInByte = {_u(_signal_lsb_pos_in_byte(signal))},",
                        f"        .ComBitSize = {_u(signal.bit_length)},",
                        f"        .ComSignalByteLength = {_u(_signal_byte_length(signal))},",
                        f"        .ComSignalType = {_com_signal_type(signal)},",
                        f"        .ComSignalEndianness = {_com_endianness(signal)}",
                        "    },",
                    ]
                )
                rx_signal_index += 1
        lines.extend(["};", ""])

    if tx_pdus:
        lines.extend(["static const Com_TxIPduRunTimeStateType Com_TxIPduInitStateData[] =", "{"])
        for pdu in tx_pdus:
            tx_mode = "COM_TX_MODE_PERIODIC" if pdu.name in periodic_tx_pdu_indices else "COM_TX_MODE_NONE"
            lines.extend(
                [
                    "    {",
                    f"        .TxIpduLength = {_u(pdu.dlc)},",
                    "        .RptNum = 0u,",
                    "        .NTimeCnt = 0u,",
                    "        .DMCnt = 0u,",
                    "        .PeriodCnt = 0u,",
                    "        .TxOffset = 0u,",
                    "        .TxIpduRTStFlag = 0x1u,",
                    f"        .IpduTxMode = {tx_mode}",
                    "    },",
                ]
            )
        lines.extend(
            [
                "};",
                "",
                "static Com_TxIPduRunTimeStateType Com_TxIPduRunTimeStateData[COM_MAX_TXIPDU_NUMBER];",
                "",
                "Com_TxIPduRunTimeStateType* const Com_TxIPduRunTimeState[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                "{",
                "    Com_TxIPduRunTimeStateData",
                "};",
                "",
                "static const Com_TxIPduRunTimeStateType* const Com_TxIPduInitStateRefs[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                "{",
                "    Com_TxIPduInitStateData",
                "};",
                "",
                f"static const Com_TxIpduBufIdType Com_TxIPduBufferSizePerPartition[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                "{",
                f"    {_u(tx_buf_size)}",
                "};",
                "",
            ]
        )
        if tx_buf_size > 0:
            lines.extend(
                [
                    "static uint8 Com_TxIPduRuntimeBuffData[COM_MAX_TXIPDUBUFF_SIZE];",
                    "",
                    "uint8* Com_TxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                    "{",
                    "    Com_TxIPduRuntimeBuffData",
                    "};",
                    "",
                    "static const uint8 Com_TxIPduInitValueData[COM_MAX_TXIPDUBUFF_SIZE] = {0u};",
                    "",
                    "static const uint8* const Com_TxIPduInitValueRefs[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                    "{",
                    "    Com_TxIPduInitValueData",
                    "};",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "/* XMen Com 源码零 Tx I-PDU 时仍会引用 Tx runtime buffer 符号。 */",
                "static uint8 Com_TxIPduRuntimeBuffData[COM_MAX_TXIPDUBUFF_SIZE];",
                "",
                "uint8* Com_TxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                "{",
                "    Com_TxIPduRuntimeBuffData",
                "};",
                "",
            ]
        )

    if rx_pdus:
        lines.extend(["static const Com_RxIPduRunTimeStateType Com_RxIPduInitStateData[] =", "{"])
        for pdu in rx_pdus:
            lines.extend(
                [
                    "    {",
                    f"        .RxIpduLength = {_u(pdu.dlc)},",
                    "        .RxIpduBaseDMTimeout = 0u,",
                    "        .RxOffset = 0u,",
                    "        .RxIpduRTStFlag = 0x1u,",
                    "        .RxIpduDMFlag = 0u",
                    "    },",
                ]
            )
        lines.extend(
            [
                "};",
                "",
                "static Com_RxIPduRunTimeStateType Com_RxIPduRunTimeStateData[COM_MAX_RXIPDU_NUMBER];",
                "",
                "Com_RxIPduRunTimeStateType* const Com_RxIPduRunTimeState[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                "{",
                "    Com_RxIPduRunTimeStateData",
                "};",
                "",
                "static const Com_RxIPduRunTimeStateType* const Com_RxIPduInitStateRefs[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                "{",
                "    Com_RxIPduInitStateData",
                "};",
                "",
                "static const Com_RxIpduBufIdType Com_RxIPduBufferSizePerPartition[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                "{",
                f"    {_u(rx_buf_size)}",
                "};",
                "",
            ]
        )
        if rx_buf_size > 0:
            lines.extend(
                [
                    "static uint8 Com_RxIPduRuntimeBuffData[COM_MAX_RXIPDUBUFF_SIZE];",
                    "",
                    "uint8* Com_RxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                    "{",
                    "    Com_RxIPduRuntimeBuffData",
                    "};",
                    "",
                    "static const uint8 Com_RxIPduInitValueData[COM_MAX_RXIPDUBUFF_SIZE] = {0u};",
                    "",
                    "static const uint8* const Com_RxIPduInitValueRefs[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                    "{",
                    "    Com_RxIPduInitValueData",
                    "};",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "/* XMen Com 源码零 Rx I-PDU 时仍会引用 Rx runtime buffer 符号。 */",
                "static uint8 Com_RxIPduRuntimeBuffData[COM_MAX_RXIPDUBUFF_SIZE];",
                "",
                "uint8* Com_RxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                "{",
                "    Com_RxIPduRuntimeBuffData",
                "};",
                "",
            ]
        )

    if has_signal_init_values:
        lines.extend(_render_com_signal_buffers(project))

    if periodic_tx_pdu_indices:
        lines.extend(
            [
                "static const Com_TxModePeriodType Com_TxModeTruePeriodData[] =",
                "{",
            ]
        )
        for pdu in tx_pdus:
            if pdu.name not in periodic_tx_pdu_indices:
                continue
            lines.extend(
                [
                    "    {",
                    "        .TxModeTimeOffset = 0u,",
                    f"        .TxModeTimePeriod = {_u(_tx_period_ticks(pdu, project.com_main_tx_time_base_ms))}",
                    "    },",
                ]
            )
        lines.extend(
            [
                "};",
                "",
                "static const Com_TxModeAndSignalFilterPtrType Com_TxModeAndSignalFilterConfig =",
                "{",
                "    .TxModeTruePeriod = Com_TxModeTruePeriodData",
                "};",
                "",
            ]
        )

    if rx_pdus:
        lines.extend(
            [
                "static const PduIdType Com_MainFunctionRxRange[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX] =",
                "{",
                f"    {_u(len(rx_pdus))}",
                "};",
                "",
            ]
        )
    if tx_pdus:
        lines.extend(
            [
                "static const PduIdType Com_MainFunctionTxRange[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX] =",
                "{",
                f"    {_u(len(tx_pdus))}",
                "};",
                "",
            ]
        )

    lines.extend(["const Com_ConfigType Com_Config =", "{"])
    if rx_pdus:
        lines.extend(
            [
                "    .RxIPduPtr = Com_RxIPduConfigData,",
                "    .RxIpduInitStatePtr = Com_RxIPduInitStateRefs,",
                f"    .RxIpduInitValuePtr = {'Com_RxIPduInitValueRefs' if rx_buf_size > 0 else 'NULL_PTR'},",
                "    .RxIpduBufferSizePerPartition = Com_RxIPduBufferSizePerPartition,",
            ]
        )
    if tx_pdus:
        lines.extend(
            [
                "    .TxIPduPtr = Com_TxIPduConfigData,",
                "    .TxIpduInitStatePtr = Com_TxIPduInitStateRefs,",
                f"    .TxIpduInitValuePtr = {'Com_TxIPduInitValueRefs' if tx_buf_size > 0 else 'NULL_PTR'},",
                "    .TxIpduBufferSizePerPartition = Com_TxIPduBufferSizePerPartition,",
            ]
        )
    lines.extend(
        [
            f"    .RxSignalPtr = {'Com_RxSignalConfigData' if project.rx_signals else 'NULL_PTR'},",
            f"    .TxSignalPtr = {'Com_TxSignalConfigData' if project.tx_signals else 'NULL_PTR'},",
            "    .RxSignalGroupPtr = NULL_PTR,",
            "    .TxSignalGroupPtr = NULL_PTR,",
            "    .RxGroupSignalPtr = NULL_PTR,",
            "    .TxGroupSignalPtr = NULL_PTR,",
            f"    .MainFunctionRxRangePtr = {'Com_MainFunctionRxRange' if rx_pdus else 'NULL_PTR'},",
            f"    .MainFunctionTxRangePtr = {'Com_MainFunctionTxRange' if tx_pdus else 'NULL_PTR'},",
        ]
    )
    if has_signal_init_values:
        lines.extend(
            [
                "    .SignalInitValuePtr = &Com_SignalInitValueData,",
                "    .SignalInitValueSizePtr = &Com_SignalInitValueSizeData,",
            ]
        )
    if periodic_tx_pdu_indices:
        lines.append("    .TxModeAndSignalFilterPtr = &Com_TxModeAndSignalFilterConfig,")
    lines.extend(
        [
            f"    .TxSignalNum = {_u(len(project.tx_signals))},",
            f"    .RxSignalNum = {_u(len(project.rx_signals))},",
            f"    .TxPduNum = {_u(len(tx_pdus))},",
            f"    .RxPduNum = {_u(len(rx_pdus))},",
            "    .TxGroupSignalNum = 0u,",
            "    .RxGroupSignalNum = 0u,",
            "    .TxSignalGroupNum = 0u,",
            "    .RxSignalGroupNum = 0u,",
            "    .IpduGroupNum = 0u,",
            "    .MainFunctionRouteSignalsNum = 0u,",
            f"    .MainFunctionRxNum = {_u(1 if rx_pdus else 0)},",
            f"    .MainFunctionTxNum = {_u(1 if tx_pdus else 0)}",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_manifest(project: BswProject, files: list[str]) -> str:
    tp_enabled = _pdur_tp_bridge_enabled(project)
    target_modules = ["Det", "Os", "SchM", "EcuM", "BswM", "CanIf", "PduR", "Com"]
    if project.network_management:
        target_modules.extend(["CanNm", "Nm", "ComM", "CanSM"])
    if project.nvm_blocks:
        target_modules.extend(["MemIf", "Fee", "NvM"])
    if tp_enabled:
        target_modules.extend(["CanTp", "Dcm", "Dem"])
    data = {
        "project": project.name,
        "generator": "bsw_config_tool",
        "target_stack": "XMen",
        "target_modules": target_modules,
        "counts": {
            "controllers": len(project.controllers),
            "pdus": len(project.pdus),
            "tx_pdus": len(project.tx_pdus),
            "rx_pdus": len(project.rx_pdus),
            "com_pdus": len(project.com_pdus),
            "nm_pdus": len(project.nm_pdus),
            "tx_signals": len(project.tx_signals),
            "rx_signals": len(project.rx_signals),
            "nvm_blocks": len(project.nvm_blocks),
            "memif_devices": 1 if project.nvm_blocks else 0,
            "fee_blocks": len(project.nvm_blocks),
            "diagnostic_dids": len(project.diagnostics.dids) if project.diagnostics else 0,
            "dcm_security_levels": len(project.diagnostics.security_levels) if project.diagnostics else 0,
            "dcm_routines": len(project.diagnostics.routines) if project.diagnostics else 0,
            "bsw_mainfunctions": len(_bsw_main_function_schedule(project)),
        },
        "files": files,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render_generation_report(project: BswProject) -> str:
    lines = [
        "# XMen BSW 配置生成报告",
        "",
        "## 输入摘要",
        "",
        "| 项目 | 数量 |",
        "| --- | --- |",
        f"| CanController | {len(project.controllers)} |",
        f"| PDU | {len(project.pdus)} |",
        f"| Tx PDU | {len(project.tx_pdus)} |",
        f"| Rx PDU | {len(project.rx_pdus)} |",
        f"| Tx Signal | {len(project.tx_signals)} |",
        f"| Rx Signal | {len(project.rx_signals)} |",
        f"| NvM Block | {len(project.nvm_blocks)} |",
        f"| Diagnostic DID | {len(project.diagnostics.dids) if project.diagnostics else 0} |",
        f"| Dcm SecurityLevel | {len(project.diagnostics.security_levels) if project.diagnostics else 0} |",
        f"| Dcm Routine | {len(project.diagnostics.routines) if project.diagnostics else 0} |",
        "",
        "## 生成文件",
        "",
        "| 序号 | 文件 |",
        "| --- | --- |",
    ]
    for index, filename in enumerate(OUTPUT_FILES, start=1):
        lines.append(f"| {index} | `{filename}` |")

    lines.extend(
        [
            "",
            "## PDU 清单",
            "",
            "| PDU | 方向 | CAN ID | DLC | Cycle | Controller | 硬件对象 | Signal 数 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for pdu in project.pdus:
        cycle = f"{pdu.cycle_time_ms}ms" if pdu.cycle_time_ms is not None else "未配置"
        lines.append(
            f"| {pdu.name} | {pdu.direction} | 0x{pdu.can_id:X} | {pdu.dlc} | {cycle} | "
            f"{pdu.controller} | {pdu.hardware_object} | {len(pdu.signals)} |"
        )

    lines.extend(
        [
            "",
            "## NvM Block 清单",
            "",
            "| Block | Block ID | Length | RAM Symbol | CRC | WriteProtected | ImmediateWrite |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    if project.nvm_blocks:
        for block in project.nvm_blocks:
            lines.append(
                f"| {block.name} | {block.block_id} | {block.length} | {block.ram_block_symbol} | "
                f"{_std_on_off(block.crc)} | {_std_on_off(block.write_protected)} | "
                f"{_std_on_off(block.immediate_write)} |"
            )
    else:
        lines.append("| 无 | - | - | - | - | - | - |")

    lines.extend(
        [
            "",
            "## 信号清单",
            "",
            "| PDU | Signal | 方向 | StartBit | BitLength | Endianness | Type | TransferProperty |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for pdu in project.pdus:
        for signal in pdu.signals:
            lines.append(
                f"| {pdu.name} | {signal.name} | {pdu.direction} | {signal.start_bit} | "
                f"{signal.bit_length} | {signal.endianness} | {signal.type} | {signal.transfer_property} |"
            )

    lines.extend(
        [
            "",
            "## 路由与硬件对象映射",
            "",
            "| 序号 | 路由 |",
            "| --- | --- |",
        ]
    )
    route_index = 1
    pdu_by_name = {pdu.name: pdu for pdu in project.pdus}
    for pdu in project.com_tx_pdus:
        lines.append(
            f"| {route_index} | ComTxIPdu_{pdu.name} -> PduR -> "
            f"CanIfTxPdu_{pdu.name} -> HTH {pdu.hardware_object} |"
        )
        route_index += 1
    for pdu in project.com_rx_pdus:
        lines.append(
            f"| {route_index} | HRH {pdu.hardware_object} -> CanIfRxPdu_{pdu.name} -> "
            f"PduR -> ComRxIPdu_{pdu.name} |"
        )
        route_index += 1
    for pdu in project.nm_tx_pdus:
        lines.append(
            f"| {route_index} | ComM/Nm -> CanNmTxPdu_{pdu.name} -> "
            f"CanIfTxPdu_{pdu.name} -> HTH {pdu.hardware_object} |"
        )
        route_index += 1
    for pdu in project.nm_rx_pdus:
        lines.append(
            f"| {route_index} | HRH {pdu.hardware_object} -> CanIfRxPdu_{pdu.name} -> "
            f"CanNmRxPdu_{pdu.name} |"
        )
        route_index += 1
    if project.diagnostics:
        lines.append(
            f"| {route_index} | HRH {pdu_by_name[project.diagnostics.rx_pdu].hardware_object} -> "
            f"CanIfRxPdu_{project.diagnostics.rx_pdu} -> PduR TP -> CanTp -> PduR TP -> Dcm |"
        )
        route_index += 1
        lines.append(
            f"| {route_index} | Dcm -> PduR TP -> CanTp -> "
            f"CanIfTxPdu_{project.diagnostics.tx_pdu} -> HTH {pdu_by_name[project.diagnostics.tx_pdu].hardware_object} |"
        )
        route_index += 1
    if route_index == 1:
        lines.append("| 1 | 无 |")

    if project.nvm_blocks:
        lines.extend(
            [
                "",
                "## 存储抽象映射",
                "",
                "| NvM Block | 路径 | Fee Block |",
                "| --- | --- | --- |",
            ]
        )
        for block in project.nvm_blocks:
            lines.append(f"| {block.name} | NvM -> MemIf -> Fee mock | FEE_BLOCK_{block.name} |")

    if project.diagnostics:
        lines.extend(
            [
                "",
                "## Dcm 诊断权限矩阵",
                "",
                "| 服务 | 会话 | 安全等级 | 例程/DID |",
                "| --- | --- | --- | --- |",
            ]
        )
        lines.append("| 0x10 DiagnosticSessionControl | 任意已配置 session | Locked | Session 切换 |")
        for did in project.diagnostics.dids:
            read_session = did.read_session if did.read_session else "任意 session"
            write_session = did.write_session if did.write_session else "任意 session"
            read_security = did.read_security_level if did.read_security_level else "Locked"
            write_security = did.write_security_level if did.write_security_level else "Locked"
            lines.append(f"| 0x22 ReadDataByIdentifier | {read_session} | {read_security} | {did.name} |")
            lines.append(f"| 0x2E WriteDataByIdentifier | {write_session} | {write_security} | {did.name} |")
        if project.diagnostics.routines:
            for routine in project.diagnostics.routines:
                lines.append(
                    f"| 0x31 RoutineControl | {routine.start_session} | {routine.security_level} | {routine.name} |"
                )
        else:
            lines.append("| 0x31 RoutineControl | 未配置 | 未配置 | 未生成 routine |")
        if project.diagnostics.security_levels:
            for level in project.diagnostics.security_levels:
                lines.append(
                    f"| 0x27 SecurityAccess | 当前 session | {level.name} | "
                    f"{level.algorithm} SecurityAccess 算法适配器，MaxAttempts={level.max_attempts}，DelayTicks={level.delay_ticks} |"
                )

    periodic_tx_pdus = _periodic_tx_pdus(project)
    lines.extend(["", "## 生成假设", "", "| 项目 | 说明 |", "| --- | --- |"])
    if periodic_tx_pdus:
        lines.append(
            f"| Com TxMode 周期 | 已生成 {len(periodic_tx_pdus)} 个 Tx PDU；"
            f"ComMainTxTimeBase={project.com_main_tx_time_base_ms}ms；"
            "TxModeTimePeriod 使用 cycle_time_ms / com_main_tx_time_base_ms 的 tick 数 |"
        )
    else:
        lines.append("| Com TxMode 周期 | 未发现带 cycle_time_ms 的 Tx PDU，未生成周期 TxMode 表 |")

    lines.extend(["", "## 未支持项", "", "| 项目 | 说明 |", "| --- | --- |"])
    unsupported_items = _generation_unsupported_items(project)
    if unsupported_items:
        for item, detail in unsupported_items:
            lines.append(f"| {item} | {detail} |")
    else:
        lines.append("| 生成器未支持项 | 无。生成器输入已是统一内部模型；DBC/EPC 导入未支持项见 `import_report.md`。 |")
    return "\n".join(lines) + "\n"


def _generation_unsupported_items(project: BswProject) -> list[tuple[str, str]]:
    tp_enabled = _pdur_tp_bridge_enabled(project)
    items: list[tuple[str, str]] = []
    items.append(
        (
            "EcuM/BswM/SchM/OS 完整系统集成",
            "当前生成 host/system smoke 用可配置 EcuM init/shutdown/wakeup 表、EcuM init 的 ECUM_STARTUP->init stages->ECUM_RUN 仲裁历史、EcuM shutdown 的 ECUM_SHUTDOWN->shutdown stages 首阶段门禁、EcuM init stage 对 CanIf/PduR/Com/ComM/NvM/CanTp 传入生成配置对象、生成 EcuM_MainFunction 对 wakeup validation 预算的 tick 消耗、生成 BswM_Config 到 BswM runtime 的 init/mainfunction 计数、BswM 显式优先级 arbitration 规则、有序 action-list item 表、BswM action-list 与未知 action item 配置错误 DET 上报、Det_Config 挂载事件表并作为 Det_ReportError active config、SchM->OS critical section 嵌套计数/未配平 Det 上报，以及 Bsw_System 直接消费 EcuM_BswMainFunctionSchedule 的 mainfunction 周期表；host 调度已验证 OS task 帧级 SchM 临界区、未知 OS task Det 上报、大 tick 多周期补调、余量保留与 EcuM runtime state guard，仍未替代真实 AUTOSAR OS task、EcuM/BswM 上板集成。",
        )
    )
    if project.nvm_blocks:
        items.append(("NvM Dataset/Redundant Block", "MVP 仅支持 Native 风格单 NV 副本 block。"))
        items.append(("真实 Fls/MemAcc", "当前仅生成 MemIf + Fee host mock，不直接验证真实 Flash 擦写。"))
        items.append(("NvM WriteAll/ReadAll", "MVP 只验证单 block ReadBlock/WriteBlock/RestoreBlockDefaults。"))
    if tp_enabled:
        items.append(("CanTp 完整参数", "MVP 覆盖 Normal Addressing、SF、FF/CF 接收、CTS FlowControl、BlockSize/STmin 配置一致性、FF 后等待 CF 的 N_Cr 超时由生成 CanTp_MainFunction 调度推进；多帧响应发送侧已从直接完成推进到 FF 后等待 tester FlowControl，CTS 后通过 PduR_CanTpCopyTxData 分段拉取 DCM 响应并发送 CF，WAIT 保持 pending，OVFLW 中止 Tx，等待 FC 的 N_Bs 超时、STmin 后等待下一帧 CF 的 N_Cs 超时、以及 FF/CF 下层 TxConfirmation 缺失时的 N_As 超时均由生成 tick 推进；DCM CopyTxData 已支持 RetryInfo offset 回退重读，且 host smoke 可验证一次 CF 失败后的 TP_DATARETRY 重读重发，但仍未覆盖完整 AUTOSAR CanTp 重传和真实总线仲裁。"))
        items.append(("Dcm 完整服务集", "host MVP 覆盖 0x10、0x11、0x14、0x19、0x22、0x27、0x2E、0x31、0x3E、0x85、P2/P2* timing、0x31 ResponsePending、S3 超时与基础 NRC；P2/P2*/S3 timing 已生成到 Dcm_Config active config 并由 host runtime 读取；0x22/0x2E DID 访问已由生成 Read/Write session 与 security level 门槛控制；0x19 通过 Dem API 读取 DTC 运行态，已覆盖 reportNumber/reportDTC/reportSupportedDTC/reportSeverityInformation/firstTestFailed/firstConfirmed/mostRecentTestFailed/mostRecentConfirmed/snapshot/extended data，first DTC 类子功能按生成 Dem 事件表顺序取首个匹配 status 的 DTC，most recent 类子功能按 host 运行态 occurrence order 取最近匹配 DTC，severity 与 functional unit 从生成 Dem_Lcfg 读取，snapshot/extended data 只在 event failure 后进入 host 缓存，显式 event_memory_nvm_block 可通过 NvM facade 恢复 status/active 及简化 debounce/failed/aging 计数并继续推进生命周期，0x27 已走 SecurityAccess 算法适配器，支持配置 seed/mask、MaxAttempts/DelayTicks 和 external 回调接入，delay 释放由 Dcm_MainFunction tick 推进，session control 会让 pending seed/key 状态失效，0x10/0x11/0x3E/0x85 subfunction suppress positive response 不产生 Tx、收束服务 timing 且保留正响应侧效，0x31 可用 response_pending_ticks 证明跨 P2 且落入 P2* 的 host tick 调度，但仍不是完整 AUTOSAR Dcm/Dem 运行时或真实 DCM DSL 调度。"))
    return items


def _periodic_tx_pdus(project: BswProject) -> tuple[Pdu, ...]:
    return tuple(pdu for pdu in project.com_tx_pdus if pdu.cycle_time_ms is not None and pdu.cycle_time_ms > 0)


def _periodic_tx_pdu_indices(project: BswProject) -> dict[str, int]:
    return {pdu.name: index for index, pdu in enumerate(_periodic_tx_pdus(project))}


def _tx_period_ticks(pdu: Pdu, time_base_ms: int) -> int:
    if pdu.cycle_time_ms is None or pdu.cycle_time_ms <= 0:
        return 0
    if pdu.cycle_time_ms % time_base_ms != 0:
        raise ConfigError(
            f"{pdu.name}.cycle_time_ms {pdu.cycle_time_ms}ms cannot be represented by "
            f"com_main_tx_time_base_ms {time_base_ms}ms"
        )
    return pdu.cycle_time_ms // time_base_ms


def _header(filename: str, brief: str) -> list[str]:
    return [
        "/**",
        f" * @file {filename}",
        f" * @brief {brief}",
        " * @version 0.1.0",
        " * @note 由 bsw_config_tool 自动生成，当前阶段用于 XMen 配置生成闭环验证。",
        " */",
        "",
    ]


def _index_macros(prefix: str, pdus: tuple[Pdu, ...]) -> list[str]:
    if not pdus:
        return [f"/* {prefix}: no item */"]
    return [f"#define {prefix}_{pdu.name} {_u(index)}" for index, pdu in enumerate(pdus)]


def _pdu_hardware_objects(pdus: tuple[Pdu, ...]) -> tuple[tuple[int, str], ...]:
    objects: list[tuple[int, str]] = []
    seen: set[int] = set()
    for pdu in pdus:
        if pdu.hardware_object in seen:
            continue
        objects.append((pdu.hardware_object, pdu.controller))
        seen.add(pdu.hardware_object)
    return tuple(objects)


def _hardware_object_index(hardware_objects: tuple[tuple[int, str], ...]) -> dict[int, int]:
    return {object_id: index for index, (object_id, _) in enumerate(hardware_objects)}


def _tx_buffer_lengths(pdus: tuple[Pdu, ...], hardware_objects: tuple[tuple[int, str], ...]) -> tuple[int, ...]:
    lengths: list[int] = []
    for object_id, _ in hardware_objects:
        lengths.append(max((pdu.dlc for pdu in pdus if pdu.hardware_object == object_id), default=0))
    return tuple(lengths)


def _controller_index(project: BswProject) -> dict[str, int]:
    return {controller.name: index for index, controller in enumerate(project.controllers)}


def _can_ctrl_id_count(project: BswProject) -> int:
    if not project.controllers:
        return 0
    return max(controller.controller_id for controller in project.controllers) + 1


def _can_ctrl_id_to_index(project: BswProject) -> list[int]:
    values = [0xFF for _ in range(_can_ctrl_id_count(project))]
    for index, controller in enumerate(project.controllers):
        values[controller.controller_id] = index
    return values


def _hoh_to_hrh_map(
    rx_hardware_objects: tuple[tuple[int, str], ...],
    hrh_index: dict[int, int],
) -> list[str]:
    if not rx_hardware_objects:
        return []
    max_object_id = max(object_id for object_id, _ in rx_hardware_objects)
    values = ["CANIF_HOHID_INVALID" for _ in range(max_object_id + 1)]
    for object_id, _ in rx_hardware_objects:
        values[object_id] = _u(hrh_index[object_id])
    return values


def _pdu_hardware_object_macros(prefix: str, suffix: str, pdus: tuple[Pdu, ...]) -> list[str]:
    if not pdus:
        return [f"/* {prefix}_{suffix}: no item */"]
    return [f"#define {prefix}_{pdu.name}_{suffix} {_u(pdu.hardware_object)}" for pdu in pdus]


def _signal_index_macros(prefix: str, pdus: tuple[Pdu, ...]) -> list[str]:
    lines: list[str] = []
    index = 0
    for pdu in pdus:
        for signal in pdu.signals:
            lines.append(f"#define {prefix}_{signal.name} {_u(index)}")
            index += 1
    return lines if lines else [f"/* {prefix}: no item */"]


def _com_signal_comment(prefix: str, index: int, signal: Signal, pdu: Pdu) -> list[str]:
    return [
        f"/* {prefix}_{signal.name}",
        f" * index: {index}",
        f" * pdu: {pdu.name}",
        f" * start_bit: {signal.start_bit}",
        f" * bit_length: {signal.bit_length}",
        f" * endianness: {signal.endianness}",
        f" * type: {signal.type}",
        f" * transfer_property: {signal.transfer_property}",
        " */",
    ]


def _render_com_signal_buffers(project: BswProject) -> list[str]:
    category_data = {
        "boolean": {
            "count": _signal_type_count(project, "boolean"),
            "ctype": "boolean",
            "runtime": "Com_SignalBoolRuntimeBuff",
            "runtime_data": "Com_SignalBoolRuntimeBuffData",
            "init": "Com_SignalBoolInitValueData",
            "init_refs": "Com_SignalBoolInitValueRefs",
            "init_field": "SignalBoolInitValue",
            "size": "Com_SignalBoolInitValueSizeData",
            "size_field": "SignalBoolInitValueSize",
            "init_value": "FALSE",
            "bytes_per_item": 1,
            "macro": "COM_MAX_SIGNAL_BOOLBUFF_SIZE",
        },
        "8": {
            "count": _signal_width_bucket_count(project, 8),
            "ctype": "uint8",
            "runtime": "Com_Signal8BitRuntimeBuff",
            "runtime_data": "Com_Signal8BitRuntimeBuffData",
            "init": "Com_Signal8BitInitValueData",
            "init_refs": "Com_Signal8BitInitValueRefs",
            "init_field": "Signal8BitInitValue",
            "size": "Com_Signal8BitInitValueSizeData",
            "size_field": "Signal8BitInitValueSize",
            "init_value": "0u",
            "bytes_per_item": 1,
            "macro": "COM_MAX_SIGNAL_8BITBUFF_SIZE",
        },
        "16": {
            "count": _signal_width_bucket_count(project, 16),
            "ctype": "uint16",
            "runtime": "Com_SignalBit16RuntimeBuff",
            "runtime_data": "Com_SignalBit16RuntimeBuffData",
            "init": "Com_SignalBit16InitValueData",
            "init_refs": "Com_SignalBit16InitValueRefs",
            "init_field": "SignalBit16InitValue",
            "size": "Com_SignalBit16InitValueSizeData",
            "size_field": "SignalBit16InitValueSize",
            "init_value": "0u",
            "bytes_per_item": 2,
            "macro": "COM_MAX_SIGNAL_16BITBUFF_SIZE",
        },
        "32": {
            "count": _signal_width_bucket_count(project, 32),
            "ctype": "uint32",
            "runtime": "Com_Signal32BitRuntimeBuff",
            "runtime_data": "Com_Signal32BitRuntimeBuffData",
            "init": "Com_Signal32BitInitValueData",
            "init_refs": "Com_Signal32BitInitValueRefs",
            "init_field": "Signal32BitInitValue",
            "size": "Com_Signal32BitInitValueSizeData",
            "size_field": "Signal32BitInitValueSize",
            "init_value": "0u",
            "bytes_per_item": 4,
            "macro": "COM_MAX_SIGNAL_32BITBUFF_SIZE",
        },
        "64": {
            "count": _signal_width_bucket_count(project, 64),
            "ctype": "uint64",
            "runtime": "Com_Signal64BitRuntimeBuff",
            "runtime_data": "Com_Signal64BitRuntimeBuffData",
            "init": "Com_Signal64BitInitValueData",
            "init_refs": "Com_Signal64BitInitValueRefs",
            "init_field": "Signal64BitInitValue",
            "size": "Com_Signal64BitInitValueSizeData",
            "size_field": "Signal64BitInitValueSize",
            "init_value": "0u",
            "bytes_per_item": 8,
            "macro": "COM_MAX_SIGNAL_64BITBUFF_SIZE",
        },
    }
    active = [data for data in category_data.values() if data["count"] > 0]
    lines: list[str] = []
    for data in active:
        count = int(data["count"])
        byte_size = count * int(data["bytes_per_item"])
        lines.extend(
            [
                f"static {data['ctype']} {data['runtime_data']}[{data['macro']}];",
                "",
                f"{data['ctype']}* {data['runtime']}[COM_MAX_PARTITION_NUMBER] =",
                "{",
                f"    {data['runtime_data']}",
                "};",
                "",
                f"static const {data['ctype']} {data['init']}[{data['macro']}] = {{{data['init_value']}}};",
                "",
                f"static const {data['ctype']}* const {data['init_refs']}[COM_MAX_PARTITION_NUMBER] =",
                "{",
                f"    {data['init']}",
                "};",
                "",
                f"static const Com_InitValueSignalIdType {data['size']}[COM_MAX_PARTITION_NUMBER] =",
                "{",
                "    {",
                f"        .bufferSize = {_u(byte_size)},",
                "        .rxGroupSignalEndId = 0xFFFFu",
                "    }",
                "};",
                "",
            ]
        )

    lines.extend(["static const Com_SignalInitValueType Com_SignalInitValueData =", "{"])
    for index, data in enumerate(active):
        comma = "," if index < len(active) - 1 else ""
        lines.append(f"    .{data['init_field']} = {data['init_refs']}{comma}")
    lines.extend(["};", "", "static const Com_SigInitValueSizePerPartitionType Com_SignalInitValueSizeData =", "{"])
    for index, data in enumerate(active):
        comma = "," if index < len(active) - 1 else ""
        lines.append(f"    .{data['size_field']} = {data['size']}{comma}")
    lines.extend(["};", ""])
    return lines


def _pdu_signal_ranges(pdus: tuple[Pdu, ...]) -> dict[str, tuple[int, int]]:
    ranges: dict[str, tuple[int, int]] = {}
    index = 0
    for pdu in pdus:
        ranges[pdu.name] = (index, index + len(pdu.signals))
        index += len(pdu.signals)
    return ranges


def _pdu_buffer_offsets(pdus: tuple[Pdu, ...]) -> dict[str, int]:
    offsets: dict[str, int] = {}
    offset = 0
    for pdu in pdus:
        offsets[pdu.name] = offset
        offset += pdu.dlc
    return offsets


def _signal_buffer_ids(project: BswProject) -> dict[tuple[str, str], int]:
    ids: dict[tuple[str, str], int] = {}
    counters = {"boolean": 0, "8": 0, "16": 0, "32": 0, "64": 0}
    for pdu in project.pdus:
        for signal in pdu.signals:
            category = _signal_buffer_category(signal)
            ids[(pdu.name, signal.name)] = counters[category]
            counters[category] += 1
    return ids


def _signal_buffer_category(signal: Signal) -> str:
    if signal.type == "boolean":
        return "boolean"
    return str(_signal_storage_width(signal.type))


def _has_signal_runtime_buffers(project: BswProject) -> bool:
    return bool(project.tx_signals or project.rx_signals)


def _com_endianness(signal: Signal) -> str:
    return "COM_LITTLE_ENDIAN" if signal.endianness == "little" else "COM_BIG_ENDIAN"


def _com_signal_type(signal: Signal) -> str:
    return f"COM_{signal.type.upper()}"


def _com_transfer_property(signal: Signal) -> str:
    mapping = {
        "pending": "COM_PENDING",
        "triggered": "COM_TRIGGERED",
        "triggered_on_change": "COM_TRIGGERED_ON_CHANGE",
    }
    return mapping[signal.transfer_property]


def _canif_cantp_api_index(project: BswProject) -> int:
    return 1 if project.diagnostics else 0


def _canif_nm_api_index(project: BswProject) -> int:
    return 1 + (1 if project.diagnostics else 0)


def _canif_tx_confirmation_api_index(project: BswProject, pdu: Pdu) -> int:
    if project.diagnostics and pdu.name == project.diagnostics.tx_pdu:
        return _canif_cantp_api_index(project)
    if pdu.is_nm:
        return _canif_nm_api_index(project)
    return 0


def _canif_rx_indication_api_index(project: BswProject, pdu: Pdu) -> int:
    if project.diagnostics and pdu.name == project.diagnostics.rx_pdu:
        return _canif_cantp_api_index(project)
    if pdu.is_nm:
        return _canif_nm_api_index(project)
    return 0


def _canif_tx_upper_pdu_id(project: BswProject, pdu: Pdu) -> str:
    if project.diagnostics and pdu.name == project.diagnostics.tx_pdu:
        return f"CANTP_TX_NSDU_{pdu.name}"
    return f"CanNm_CanIf_Cfg_Tx_{pdu.name}" if pdu.is_nm else f"PDUR_DESTPDU_{pdu.name}"


def _canif_rx_upper_pdu_id(project: BswProject, pdu: Pdu) -> str:
    if pdu.canif_rx_route_pdu is not None:
        return f"PDUR_SRCPDU_{pdu.canif_rx_route_pdu}"
    if project.diagnostics and pdu.name == project.diagnostics.rx_pdu:
        return f"CANTP_RX_CANIF_PDU_{pdu.name}"
    return f"CanNm_Cfg_Rx_{pdu.name}" if pdu.is_nm else f"PDUR_SRCPDU_{pdu.name}"


def _cannm_pdu_position(position: int) -> str:
    if position == 0:
        return "CANNM_PDU_BYTE_0"
    if position == 1:
        return "CANNM_PDU_BYTE_1"
    return "CANNM_PDU_OFF"


def _pdu_by_name(project: BswProject, name: str) -> Pdu:
    for pdu in project.pdus:
        if pdu.name == name:
            return pdu
    raise ConfigError(f"unknown PDU: {name}")


def _pdur_if_route_pdus(project: BswProject) -> tuple[Pdu, ...]:
    diagnostic_pdu_names = set()
    if project.diagnostics is not None:
        diagnostic_pdu_names = {project.diagnostics.rx_pdu, project.diagnostics.tx_pdu}
    return tuple(
        pdu
        for pdu in project.pdus
        if pdu.pdur_route_enabled and (not pdu.is_nm) and (pdu.name not in diagnostic_pdu_names)
    )


def _pdur_tp_bridge_enabled(project: BswProject) -> bool:
    return (project.diagnostics is not None) or (project.pdur_tp_bridge is not None)


def _pdur_tp_rx_nsdu_macro(project: BswProject) -> str:
    if project.diagnostics is not None:
        return f"CANTP_RX_NSDU_{project.diagnostics.rx_pdu}"
    assert project.pdur_tp_bridge is not None
    return f"CANTP_RX_NSDU_{project.pdur_tp_bridge.nsdu_name}"


def _pdur_tp_tx_nsdu_macro(project: BswProject) -> str:
    if project.diagnostics is not None:
        return f"CANTP_TX_NSDU_{project.diagnostics.tx_pdu}"
    assert project.pdur_tp_bridge is not None
    return f"CANTP_TX_NSDU_{project.pdur_tp_bridge.nsdu_name}"


def _controller_by_name(project: BswProject, name: str):
    for controller in project.controllers:
        if controller.name == name:
            return controller
    raise ConfigError(f"unknown controller: {name}")


def _signal_byte_length(signal: Signal) -> int:
    byte_positions = {bit // 8 for bit in signal_bit_positions(signal.start_bit, signal.bit_length, signal.endianness)}
    return max(1, len(byte_positions))


def _signal_lsb_byte_pos(signal: Signal) -> int:
    return _signal_lsb_bit(signal) // 8


def _signal_lsb_pos_in_byte(signal: Signal) -> int:
    return _signal_lsb_bit(signal) % 8


def _signal_lsb_bit(signal: Signal) -> int:
    if signal.endianness == "little":
        return signal.start_bit
    return signal_bit_positions(signal.start_bit, signal.bit_length, signal.endianness)[-1]


def _std_on_off(enabled: bool) -> str:
    return "STD_ON" if enabled else "STD_OFF"


def _true_false(enabled: bool) -> str:
    return "TRUE" if enabled else "FALSE"


def _macro(name: str) -> str:
    macro = "".join(ch.upper() if ch.isalnum() else "_" for ch in name)
    return macro.strip("_") or "ITEM"


def _u(value: int) -> str:
    return f"{value}u"


def _bsw_main_function_schedule(project: BswProject) -> list[tuple[str, int]]:
    base_period = project.com_main_tx_time_base_ms
    schedule: list[tuple[str, int]] = [
        ("BswM_MainFunction", base_period),
        ("EcuM_MainFunction", base_period),
    ]
    if project.com_tx_pdus:
        schedule.append(("Com_MainFunctionTx", base_period))
    if project.network_management is not None:
        schedule.append(("CanNm_MainFunction", project.network_management.main_function_period_ms))
        schedule.append(("ComM_MainFunction", project.network_management.main_function_period_ms))
    if project.nvm_blocks:
        schedule.append(("NvM_MainFunction", base_period))
    if project.diagnostics is not None:
        schedule.append(("CanTp_MainFunction", project.diagnostics.main_function_period_ms))
        schedule.append(("Dcm_MainFunction", project.diagnostics.main_function_period_ms))
    return schedule


def _ecum_init_sequence(project: BswProject) -> tuple[str, ...]:
    if project.system is not None:
        return project.system.ecum_init_sequence
    sequence = ["Det", "BswM", "CanIf", "PduR", "Com"]
    if project.network_management is not None:
        sequence.append("ComM")
    if project.nvm_blocks:
        sequence.append("NvM")
    if project.diagnostics is not None:
        sequence.extend(["CanTp", "Dcm"])
    return tuple(sequence)


def _ecum_shutdown_sequence(project: BswProject) -> tuple[str, ...]:
    if project.system is not None:
        return project.system.ecum_shutdown_sequence
    sequence: list[str] = []
    if project.network_management is not None:
        sequence.append("ComM")
    sequence.extend(["Com", "PduR", "CanIf"])
    return tuple(sequence)


def _ecum_wakeup_sources(project: BswProject) -> tuple[EcuMWakeupSource, ...]:
    if project.system is not None:
        return project.system.ecum_wakeup_sources
    return (EcuMWakeupSource(0x00000020, "ECUM_WAKEUP", 10),)


def _bswm_action_lists(project: BswProject) -> tuple[BswMActionList, ...]:
    if project.system is not None:
        return project.system.bswm_action_lists
    return (
        BswMActionList("Startup", ("InitCommunication", "EnableCommunication")),
        BswMActionList("Run", ("EnableCommunication",)),
        BswMActionList("Wakeup", ("ValidateWakeup",)),
        BswMActionList("Shutdown", ("PrepareShutdown",)),
    )


def _bswm_mode_rules(project: BswProject) -> tuple[BswMModeRule, ...]:
    if project.system is not None:
        return project.system.bswm_mode_rules
    return (
        BswMModeRule("ECUM_RUN", "Shutdown", 1),
        BswMModeRule("ECUM_STARTUP", "Startup", 20),
        BswMModeRule("ECUM_RUN", "Run", 30),
        BswMModeRule("ECUM_WAKEUP", "Wakeup", 40),
        BswMModeRule("ECUM_SHUTDOWN", "Shutdown", 50),
    )


def _bswm_action_list_history_capacity(project: BswProject) -> int:
    return len(_bswm_mode_rules(project)) + len(_ecum_wakeup_sources(project)) + 4


def _ecum_init_stage_macro(stage: str) -> str:
    return f"ECUM_INIT_STAGE_{_macro(stage)}"


def _ecum_shutdown_stage_macro(stage: str) -> str:
    return f"ECUM_SHUTDOWN_STAGE_{_macro(stage)}"


def _ecum_init_stage_call_name(stage: str) -> str:
    if stage == "ComM":
        return "ComM_Init"
    if stage == "CanTp":
        return "CanTp_Init"
    return f"{stage}_Init"


def _ecum_shutdown_stage_call_name(stage: str) -> str:
    if stage == "ComM":
        return "ComM_DeInit"
    return f"{stage}_DeInit"


def _bswm_ecum_mode_macro(mode: str) -> str:
    return f"BSWM_MODE_{mode}"


def _bswm_action_macro(action: str) -> str:
    mapping = {
        "InitCommunication": "BSWM_ACTION_INIT_COMMUNICATION",
        "EnableCommunication": "BSWM_ACTION_ENABLE_COMMUNICATION",
        "ValidateWakeup": "BSWM_ACTION_VALIDATE_WAKEUP",
        "PrepareShutdown": "BSWM_ACTION_PREPARE_SHUTDOWN",
    }
    try:
        return mapping[action]
    except KeyError as exc:
        raise ConfigError(f"unsupported BswM action: {action}") from exc


def _bswm_action_list_macro(action_list: str) -> str:
    return f"BSWM_ACTION_LIST_{_macro_with_camel_split(action_list)}"


def _macro_with_camel_split(name: str) -> str:
    parts: list[str] = []
    for index, char in enumerate(name):
        if index > 0 and char.isupper() and (name[index - 1].islower() or name[index - 1].isdigit()):
            parts.append("_")
        parts.append(char)
    return _macro("".join(parts))


def _nvm_max_block_length(project: BswProject) -> int:
    return max((block.length for block in project.nvm_blocks), default=0)


def _nvm_block_by_name(project: BswProject) -> dict[str, NvMBlock]:
    return {block.name: block for block in project.nvm_blocks}


def _nvm_management_macro(block: NvMBlock) -> str:
    if block.management_type == "native":
        return "NVM_BLOCK_MANAGEMENT_NATIVE"
    raise ConfigError(f"unsupported NvM management_type: {block.management_type}")


def _nvm_crc_type_macro(block: NvMBlock) -> str:
    mapping = {
        "none": "NVM_CRC_TYPE_NONE",
        "crc8": "NVM_CRC_TYPE_CRC8",
        "crc16": "NVM_CRC_TYPE_CRC16",
        "crc32": "NVM_CRC_TYPE_CRC32",
    }
    try:
        return mapping[block.crc_type]
    except KeyError as exc:
        raise ConfigError(f"unsupported NvM crc_type: {block.crc_type}") from exc


def _nvm_byte_initializer(values: tuple[int, ...]) -> str:
    return ", ".join(_hex_u(value) for value in values)


def _byte_initializer(values: tuple[int, ...]) -> str:
    return ", ".join(_hex_u(value) for value in values)


def _can_id_filter_mask_int(pdu: Pdu) -> int:
    # 与 AUTOSAR CanIf SWS R25-11 默认对齐：
    # CanIfRxPduCanIdMask 在 EXTENDED_CAN 下取 0x1FFFFFFF（29 位），STANDARD 下取 0x7FF（11 位）。
    return 0x1FFFFFFF if pdu.can_id_type == "extended" else 0x7FF


def _canif_can_id_mask(pdu: Pdu) -> str:
    return _hex_u(_can_id_filter_mask_int(pdu))


# XMen CanIf 发送路径会按 CanIfTxPduCanIdType 补 CAN FD 标志；配置侧保留
# 0x40000000 兼容既有 Tx 生成契约。Rx 路径先做 CanIfRxPduCanIdMask 过滤，
# 再按 CanIfRxPduCanIdType 判断 FD 标志，所以 Rx masked base id 不能带该位。
_CANIF_CANID32_CANFD_MASK = 0x40000000


def _canif_tx_can_id_type(pdu: Pdu) -> str:
    if pdu.is_canfd:
        return "CANIF_TX_EXTENDED_FD_CAN" if pdu.can_id_type == "extended" else "CANIF_TX_STANDARD_FD_CAN"
    return "CANIF_TX_EXTENDED_CAN" if pdu.can_id_type == "extended" else "CANIF_TX_STANDARD_CAN"


def _canif_rx_can_id_type(pdu: Pdu) -> str:
    if pdu.is_canfd:
        return "CANIF_RX_EXTENDED_FD_CAN" if pdu.can_id_type == "extended" else "CANIF_RX_STANDARD_FD_CAN"
    return "CANIF_RX_EXTENDED_CAN" if pdu.can_id_type == "extended" else "CANIF_RX_STANDARD_CAN"


def _canif_tx_can_id_value(pdu: Pdu) -> int:
    # CAN FD 报文的 PDU CanId 需携带 0x40000000 标志，CanIf 转发时会提取该位
    # 并补发到底层 CanDrv 。
    value = pdu.can_id
    if pdu.is_canfd:
        value |= _CANIF_CANID32_CANFD_MASK
    return value


def _canif_rx_can_id_masked_value(pdu: Pdu) -> int:
    return pdu.can_id & _can_id_filter_mask_int(pdu)


def _has_can_id_type(pdus: tuple[Pdu, ...], can_id_type: str) -> bool:
    # 仅针对 Classical CAN 计数，CAN FD 走专用 _has_fd_can_id_type。
    return any(pdu.can_id_type == can_id_type and not pdu.is_canfd for pdu in pdus)


def _has_fd_can_id_type(pdus: tuple[Pdu, ...], can_id_type: str) -> bool:
    return any(pdu.can_id_type == can_id_type and pdu.is_canfd for pdu in pdus)


def _canif_render_order_key(pdu: Pdu, controller_index: dict[str, int]) -> tuple[int, int, str]:
    # AUTOSAR CanIf SWS R25-11 要求每个 HRH/Controller 关联的 PDU 在 RxPdu/TxPdu 配置
    # 数组中是连续区间，由 RxPduIndexMin/RxPduIndexMaxExcluded 表达。这里按
    # (controller_index, hardware_object, name) 排序，让同一 HRH/HTH 的 PDU 聚在一起，
    # 同一 Controller 的所有 PDU 也连续。
    return (
        controller_index.get(pdu.controller, 0),
        pdu.hardware_object,
        pdu.name,
    )


def _canif_ordered_rx_pdus(project: BswProject) -> tuple[Pdu, ...]:
    ctrl_idx = _controller_index(project)
    return tuple(sorted(project.rx_pdus, key=lambda pdu: _canif_render_order_key(pdu, ctrl_idx)))


def _canif_ordered_tx_pdus(project: BswProject) -> tuple[Pdu, ...]:
    ctrl_idx = _controller_index(project)
    return tuple(sorted(project.tx_pdus, key=lambda pdu: _canif_render_order_key(pdu, ctrl_idx)))


def _pdu_range_for_predicate(pdus: tuple[Pdu, ...], predicate) -> tuple[int, int]:
    indices = [index for index, pdu in enumerate(pdus) if predicate(pdu)]
    if not indices:
        return 0, 0
    return indices[0], indices[-1] + 1


def _hrh_rx_pdu_range(rx_ordered: tuple[Pdu, ...], object_id: int) -> tuple[int, int]:
    return _pdu_range_for_predicate(rx_ordered, lambda pdu: pdu.hardware_object == object_id)


def _controller_pdu_range(ordered: tuple[Pdu, ...], controller_name: str) -> tuple[int, int]:
    return _pdu_range_for_predicate(ordered, lambda pdu: pdu.controller == controller_name)


def _pdu_id_invalid_literal(project: BswProject) -> str:
    # POT 工程 ComStack_Types_Cfg.h 将 PduIdType 配成 uint8；
    # 当前生成 ID 未超过 255 时使用 0xFF，避免真实工程编译时产生截断 warning。
    return "0xFFu" if len(project.pdus) <= 0xFF else "0xFFFFu"


def _hex_u(value: int) -> str:
    return f"0x{value:X}u"


def _signal_type_count(project: BswProject, signal_type: str) -> int:
    return sum(1 for pdu in project.pdus for signal in pdu.signals if signal.type == signal_type)


def _signal_width_bucket_count(project: BswProject, width: int) -> int:
    count = 0
    for pdu in project.pdus:
        for signal in pdu.signals:
            if signal.type == "boolean":
                continue
            if signal.bit_length <= width and _signal_storage_width(signal.type) == width:
                count += 1
    return count


def _signal_storage_width(signal_type: str) -> int:
    if signal_type.endswith("8"):
        return 8
    if signal_type.endswith("16"):
        return 16
    if signal_type.endswith("32"):
        return 32
    if signal_type.endswith("64"):
        return 64
    return 8
