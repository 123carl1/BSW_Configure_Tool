"""面向 XMen LinIf/LinSM 的 LIN 配置生成器。"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .importers.ldf import LdfFrame, LdfImport, LdfScheduleEntry, LdfScheduleTable, LdfSignal
from .importers.lin_epc import EpcLinChannel, LinEpcImport
from .model import ConfigError


@dataclass(frozen=True)
class RteLiteSignal:
    signal: str
    direction: str
    value_type: str
    is_array: bool
    byte_length: int
    com_signal_id: int


LIN_OUTPUT_FILES = (
    "ComM_Cfg.h",
    "ComM_PBcfg.c",
    "BswM_LinSM.h",
    "BswM_LinTp.h",
    "LinIf_Cfg.h",
    "LinIf_PBcfg.h",
    "LinIf_PBcfg.c",
    "LinIf_PartitionVar.h",
    "LinTp_Cfg.h",
    "LinTp_PBcfg.h",
    "LinTp_PBcfg.c",
    "LinTp_PartitionVar.h",
    "LinSM_Cfg.h",
    "LinSM_PBcfg.h",
    "LinSM_PBcfg.c",
    "PduR_LinIf.h",
    "PduR_LinIf.c",
    "PduR_LinTp.h",
    "PduR_LinTp.c",
    "Rte_Cfg.h",
    "Rte_Lin.h",
    "Rte_Lin.c",
    "lin_generation_report.md",
    "lin_manifest.json",
)


def generate_lin_project(
    ldf: LdfImport,
    epc: LinEpcImport,
    out_dir: Path,
    *,
    project: str,
    master_node: str | None = None,
    schedule_name: str | None = None,
    epc_channel_name: str | None = None,
) -> list[Path]:
    """生成 XMen LinIf/LinSM 最小配置与导入审计件。"""

    out_dir.mkdir(parents=True, exist_ok=True)
    master = master_node or ldf.master_node().name
    schedule = _select_schedule(ldf, schedule_name)
    channel = _select_channel(epc, epc_channel_name)
    _validate_inputs(ldf, channel, master, schedule)

    rendered = {
        "ComM_Cfg.h": render_comm_cfg(project),
        "ComM_PBcfg.c": render_comm_pbcfg(project),
        "BswM_LinSM.h": render_bswm_linsm_h(),
        "BswM_LinTp.h": render_bswm_lintp_h(),
        "LinIf_Cfg.h": render_linif_cfg(ldf, schedule),
        "LinIf_PBcfg.h": render_linif_pbcfg_h(ldf, schedule),
        "LinIf_PBcfg.c": render_linif_pbcfg_c(ldf, channel, master, schedule),
        "LinIf_PartitionVar.h": render_linif_partition_var_h(),
        "LinTp_Cfg.h": render_lintp_cfg(ldf),
        "LinTp_PBcfg.h": render_lintp_pbcfg_h(ldf),
        "LinTp_PBcfg.c": render_lintp_pbcfg_c(ldf),
        "LinTp_PartitionVar.h": render_lintp_partition_var_h(ldf),
        "LinSM_Cfg.h": render_linsm_cfg(),
        "LinSM_PBcfg.h": render_linsm_pbcfg_h(),
        "LinSM_PBcfg.c": render_linsm_pbcfg_c(channel, ldf, schedule),
        "PduR_LinIf.h": render_pdur_linif_h(),
        "PduR_LinIf.c": render_pdur_linif_c(),
        "PduR_LinTp.h": render_pdur_lintp_h(),
        "PduR_LinTp.c": render_pdur_lintp_c(),
        "Rte_Cfg.h": render_rte_cfg_h(ldf, master, schedule),
        "Rte_Lin.h": render_rte_lin_h(ldf, master, schedule),
        "Rte_Lin.c": render_rte_lin_c(ldf, master, schedule),
        "lin_generation_report.md": render_lin_generation_report(ldf, channel, master, schedule, project),
        "lin_manifest.json": render_lin_manifest(project, ldf, channel, master, schedule),
    }

    paths: list[Path] = []
    for filename in LIN_OUTPUT_FILES:
        path = out_dir / filename
        path.write_text(rendered[filename], encoding="utf-8", newline="\n")
        paths.append(path)
    return paths


def render_comm_cfg(project: str) -> str:
    lines = [
        *_header("ComM_Cfg.h", "XMen ComM LIN 通道最小配置宏。"),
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
        "#define COMM_CHANNEL_NUMBER 1u",
        "#define COMM_USER_NUMBER 1u",
        "#define COMM_NOT_USED_USER_ID 255u",
        "#define COMM_NM_ENABLED STD_OFF",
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
        f"#define COMM_USER_{_macro(project)} 0u",
        "",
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
    return "\n".join(lines)


def render_comm_pbcfg(project: str) -> str:
    lines = [
        *_header("ComM_PBcfg.c", "XMen ComM LIN user/channel post-build 配置。"),
        '#include "ComM.h"',
        '#include "ComM_Channel.h"',
        '#include "ComM_User.h"',
        '#include "LinSM.h"',
        "",
        "static ComM_ChannelLocalVarType ComM_ChannelLocalVars[COMM_CHANNEL_NUMBER];",
        "",
        "ComM_ChannelLocalVarType* const ComM_ChannelLocalVarPtrs[COMM_CHANNEL_NUMBER] =",
        "{",
        "    &ComM_ChannelLocalVars[0u]",
        "};",
        "",
        "static const NetworkHandleType ComM_User0Channels[] =",
        "{",
        "    0u",
        "};",
        "",
        "static const ComM_UserHandleType ComM_Channel0Users[] =",
        "{",
        f"    COMM_USER_{_macro(project)}",
        "};",
        "",
        "static const ComM_ChannelConfigType ComM_ChannelConfigs[COMM_CHANNEL_NUMBER] =",
        "{",
        "    {",
        "        .BusSMRequestComMode = LinSM_RequestComMode,",
        "        .NmLightTimeout = 0u,",
        "        .NmVariant = COMM_NM_VARIANT_NONE,",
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
    return "\n".join(lines)


def render_bswm_linsm_h() -> str:
    lines = [
        *_header("BswM_LinSM.h", "XMen LinSM 到 BswM 的最小接口声明。"),
        "#ifndef BSWM_LINSM_H_",
        "#define BSWM_LINSM_H_",
        "",
        '#include "ComStack_Types.h"',
        '#include "LinSM.h"',
        "",
        "void BswM_LinSM_CurrentState(NetworkHandleType Network, LinSM_ModeType CurrentState);",
        "void BswM_LinSM_CurrentSchedule(NetworkHandleType Network, LinIf_SchHandleType CurrentSchedule);",
        "",
        "#endif /* BSWM_LINSM_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_bswm_lintp_h() -> str:
    lines = [
        *_header("BswM_LinTp.h", "XMen LinTp 到 BswM 的最小接口声明。"),
        "#ifndef BSWM_LINTP_H_",
        "#define BSWM_LINTP_H_",
        "",
        '#include "LinIf_Cfg.h"',
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        '#include "ComStack_Types.h"',
        '#include "LinTp_Types.h"',
        "",
        "void BswM_LinTp_RequestMode(NetworkHandleType Network, LinTp_Mode LinTpRequestedMode);",
        "",
        "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
        "#endif /* BSWM_LINTP_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_linif_cfg(ldf: LdfImport, schedule: LdfScheduleTable) -> str:
    frames = _generated_frames(ldf, schedule)
    tp_enabled = _has_lintp(ldf)
    lines = [
        *_header("LinIf_Cfg.h", "XMen LinIf 最小主节点配置宏。"),
        "#ifndef LINIF_CFG_H_",
        "#define LINIF_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define LINIF_DEV_ERROR_DETECT STD_OFF",
        "#define LINIF_VERSION_INFO_API STD_OFF",
        "#define LINIF_TRCV_DRIVER_SUPPORTED STD_OFF",
        "#define LINIF_WAKEUP_SUPPORT STD_OFF",
        "#define LINIF_MASTER_SUPPORT STD_ON",
        "#define LINIF_SLAVE_SUPPORT STD_OFF",
        f"#define LINIF_TP_SUPPORTED {'STD_ON' if tp_enabled else 'STD_OFF'}",
        f"#define LINTP_MASTER_SUPPORT {'STD_ON' if tp_enabled else 'STD_OFF'}",
        "#define LINTP_SLAVE_SUPPORT STD_OFF",
        "#define LINIF_MULTIPLE_PARTITION_USED STD_OFF",
        "",
        "#define LINIF_NUMBER_OF_CHANNELS 1u",
        "#define LINIF_MASTER_CHANNEL_NUMBER 1u",
        "#define LINIF_SLAVE_CHANNEL_NUMBER 0u",
        f"#define LINIF_MASTER_FRAME_NUMBER {_u(len(frames))}",
        "#define LINIF_SLAVE_FRAME_MAX_OF_DIFFER_VARIANTS 0u",
        "#define LINIF_NULL_SCHEDULE_INDEX 0xFFu",
        "",
        "#define LINIF_MASTER_SPORADIC_FRAME_SUPPORT STD_OFF",
        "#define LINIF_MASTER_EVENT_TRIGGER_FRAME_SUPPORT STD_OFF",
        "#define LINIF_MASTER_NODE_CONFIG_FRAME_SUPPORT STD_OFF",
        "#define LINIF_SLAVE_EVENT_TRIGGER_FRAME_SUPPORT STD_OFF",
        "#define LINIF_SLAVE_MRF_FRAME_SUPPORT STD_OFF",
        "#define LINIF_SLAVE_SRF_FRAME_SUPPORT STD_OFF",
        "#define LINIF_NC_OPTIONAL_REQUEST_SUPPORTED STD_OFF",
        "#define LINIF_SUPPORT_RESPONSE_ERROR_SIGNAL STD_OFF",
        "#define LINIF_SCHEDULE_CHANGE_NEXT_TIME_BASE_SUPPORT STD_OFF",
        "#define LINIF_LIN_CHANNEL_WAKEUP_SUPPORT STD_OFF",
        "#define LINIF_LIN_TRCV_WAKEUP_SUPPORT STD_OFF",
        "",
        "#define LINIF_LIN_AUTOSAR_431 431u",
        "#define LINIF_LIN_AUTOSAR_440 440u",
        "#define LINIF_LIN_AUTOSAR_VERSION LINIF_LIN_AUTOSAR_440",
        "",
        "#endif /* LINIF_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_linif_pbcfg_h(ldf: LdfImport, schedule: LdfScheduleTable) -> str:
    frames = _generated_frames(ldf, schedule)
    schedules = _generated_schedules(ldf, schedule)
    lines = [
        *_header("LinIf_PBcfg.h", "XMen LinIf post-build 配置声明。"),
        "#ifndef LINIF_PBCFG_H_",
        "#define LINIF_PBCFG_H_",
        "",
        '#include "LinIf_Types.h"',
        "",
        "#define LINIF_CHANNEL_VIU3_LIN1 0u",
    ]
    for index, generated_schedule in enumerate(schedules):
        lines.append(f"#define LINIF_SCH_{_macro(generated_schedule.name)} {_u(index)}")
    for index, frame in enumerate(frames):
        lines.append(f"#define LINIF_FRAME_{_macro(frame.name)} {_u(index)}")
    master_node = ldf.master_node().name
    for index, frame in enumerate(frame for frame in frames if frame.publisher == master_node):
        lines.append(f"#define LINIF_TXPDU_{_macro(frame.name)} {_u(index)}")
    for index, frame in enumerate(frame for frame in frames if frame.publisher != master_node):
        lines.append(f"#define LINIF_RXPDU_{_macro(frame.name)} {_u(index)}")
    lines.extend(
        [
            "",
            "extern const LinIf_ConfigType LinIf_Config;",
            "extern const Lin_DriverApiType Lin_DriverApi[1u];",
            "",
            "#endif /* LINIF_PBCFG_H_ */",
            "",
        ]
    )
    return "\n".join(lines)


def render_linif_partition_var_h() -> str:
    lines = [
        *_header("LinIf_PartitionVar.h", "XMen LinIf 单分区运行时变量声明。"),
        "#ifndef LINIF_PARTITIONVAR_H_",
        "#define LINIF_PARTITIONVAR_H_",
        "",
        '#include "LinIf_Types.h"',
        "",
        "extern LinIf_StatusType LinIf_StatusValue;",
        "extern LinIf_StatusType* const LinIf_Status[1u];",
        "extern LinIf_MasterRuntimeType LinIf_MasterRuntime[LINIF_MASTER_CHANNEL_NUMBER];",
        "extern LinIf_MasterRuntimeType* const LinIf_MasterRtPartitionData[LINIF_MASTER_CHANNEL_NUMBER];",
        "",
        "#endif /* LINIF_PARTITIONVAR_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_lintp_cfg(ldf: LdfImport) -> str:
    tp_enabled = _has_lintp(ldf)
    lines = [
        *_header("LinTp_Cfg.h", "XMen LinTp 主节点诊断配置宏。"),
        "#ifndef LINTP_CFG_H_",
        "#define LINTP_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define LINTP_VERSION_INFO_API STD_OFF",
        f"#define LINTP_MASTER_SUPPORT {'STD_ON' if tp_enabled else 'STD_OFF'}",
        "#define LINTP_SLAVE_SUPPORT STD_OFF",
        f"#define LINTP_SCHEDULE_CHANGE_DIAG_SUPPORT {'STD_ON' if tp_enabled else 'STD_OFF'}",
        "#define LINTP_PADDING_VALUE 0xFFu",
        "",
        "#endif /* LINTP_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_lintp_partition_var_h(ldf: LdfImport) -> str:
    lines = [
        *_header("LinTp_PartitionVar.h", "XMen LinTp 单分区运行时变量声明。"),
        "#ifndef LINTP_PARTITIONVAR_H_",
        "#define LINTP_PARTITIONVAR_H_",
        "",
        '#include "LinIf_Cfg.h"',
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        '#include "LinTp_Types.h"',
        "",
        "extern LinTp_StateType LinTp_StatusValue;",
        "extern LinTp_StateType* const LinTp_Status[1u];",
        "",
        "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
        "#endif /* LINTP_PARTITIONVAR_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_lintp_pbcfg_h(ldf: LdfImport) -> str:
    lines = [
        *_header("LinTp_PBcfg.h", "XMen LinTp post-build 配置声明。"),
        "#ifndef LINTP_PBCFG_H_",
        "#define LINTP_PBCFG_H_",
        "",
        '#include "LinIf_Cfg.h"',
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        '#include "LinTp_Types.h"',
        "",
        "#define LINTP_TXNSDU_DIAG_REQ 0u",
        "#define LINTP_RXNSDU_DIAG_RESP 0u",
        "",
        "extern const LinTp_ConfigType LinTp_Config;",
        "",
        "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
        "#endif /* LINTP_PBCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_lintp_pbcfg_c(ldf: LdfImport) -> str:
    lines = [
        *_header("LinTp_PBcfg.c", "由 LDF 诊断帧生成的 XMen LinTp post-build 配置。"),
        '#include "LinTp_PBcfg.h"',
        '#include "LinTp_PartitionVar.h"',
        '#include "LinIf_PBcfg.h"',
        "",
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        "",
        "LinTp_StateType LinTp_StatusValue = LINTP_UNINIT;",
        "LinTp_StateType* const LinTp_Status[1u] =",
        "{",
        "    &LinTp_StatusValue",
        "};",
        "",
    ]
    if not _has_lintp(ldf):
        lines.extend(["#endif /* LINIF_TP_SUPPORTED == STD_ON */", ""])
        return "\n".join(lines)

    nad = _configured_nad(ldf)
    n_as = _n_as_timeout_ms(ldf)
    n_cr = _n_cr_timeout_ms(ldf)
    p2 = _p2_min_ms(ldf)
    lines.extend(
        [
            "static LinTp_MasterRuntimeType LinTp_MasterRuntime[1u];",
            "static LinTp_MasterRuntimeType LinTp_BackupMasterRuntime[1u];",
            "",
            "static LinTp_MasterRuntimeType* const LinTp_MasterRuntimePtrs[1u] =",
            "{",
            "    &LinTp_MasterRuntime[0u]",
            "};",
            "",
            "static LinTp_MasterRuntimeType* const LinTp_BackupMasterRuntimePtrs[1u] =",
            "{",
            "    &LinTp_BackupMasterRuntime[0u]",
            "};",
            "",
            "static const LinTp_ChannelConfigType LinTp_ChannelConfigs[1u] =",
            "{",
            "    {",
            "        .MaxNumberOfRespPendingFrames = 0u,",
            f"        .P2MaxCnt = {_u(max(p2, 1))},",
            f"        .P2TimingCnt = {_u(max(p2, 1))},",
            "        .ChannelRef = 0u,",
            "        .LinIfChannelRef = LINIF_CHANNEL_VIU3_LIN1,",
            "        .DropNotRequestedNad = FALSE,",
            "        .ScheduleChangeDiag = TRUE",
            "    }",
            "};",
            "",
            "static const LinTp_RxNSduType LinTp_RxNSdus[1u] =",
            "{",
            "    {",
            "        .RxNSduId = LINTP_RXNSDU_DIAG_RESP,",
            "        .RxNSduPduRef = LINTP_RXNSDU_DIAG_RESP,",
            f"        .NcrCnt = {_u(max(n_cr, 1))},",
            "        .RxNSduChannelRef = 0u,",
            "        .LinIfChannelRef = LINIF_CHANNEL_VIU3_LIN1,",
            f"        .RxNSduNad = 0x{nad:02X}u",
            "    }",
            "};",
            "",
            "static const LinTp_TxNSduType LinTp_TxNSdus[1u] =",
            "{",
            "    {",
            "        .TxNSduId = LINTP_TXNSDU_DIAG_REQ,",
            "        .TxNSduPduRef = LINTP_TXNSDU_DIAG_REQ,",
            f"        .NasCnt = {_u(max(n_as, 1))},",
            f"        .NcsCnt = {_u(max(n_as, 1))},",
            "        .TxNSduChannelRef = 0u,",
            "        .LinIfChannelRef = LINIF_CHANNEL_VIU3_LIN1,",
            "        .MaxBufReq = 1u,",
            f"        .TxNSduNad = 0x{nad:02X}u",
            "    }",
            "};",
            "",
            "static const uint16 LinTp_RxNSduMap[1u] =",
            "{",
            "    LINTP_RXNSDU_DIAG_RESP",
            "};",
            "",
            "static const uint16 LinTp_TxNSduMap[1u] =",
            "{",
            "    LINTP_TXNSDU_DIAG_REQ",
            "};",
            "",
            "static const LinTp_PbsMapType LinTp_PbsMap =",
            "{",
            "    .RxNSduHandlerIdMap = LinTp_RxNSduMap,",
            "    .TxNSduHandlerIdMap = LinTp_TxNSduMap,",
            "    .RxNSduMapLen = 1u,",
            "    .TxNSduMapLen = 1u",
            "};",
            "",
            "static const LinTp_RtDataVariantMapType LinTp_RtDataVariantMap =",
            "{",
            "    .MasterRtDataPtr = LinTp_MasterRuntimePtrs,",
            "    .BackupMasterRtDataPtr = LinTp_BackupMasterRuntimePtrs,",
            "    .SlaveRtDataPtr = NULL_PTR",
            "};",
            "",
            "const LinTp_ConfigType LinTp_Config =",
            "{",
            "    .ChannelConfig = LinTp_ChannelConfigs,",
            "    .RxNSdu = LinTp_RxNSdus,",
            "    .TxNSdu = LinTp_TxNSdus,",
            "    .PbsMap = &LinTp_PbsMap,",
            "    .RtDataVariantMapPtr = &LinTp_RtDataVariantMap,",
            "    .NumOfRxNSdu = 1u,",
            "    .NumOfTxNSdu = 1u,",
            "    .NumOfChannel = 1u,",
            "    .NumOfMasterChannel = 1u,",
            "    .NumOfSlaveChannel = 0u",
            "};",
            "",
            "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
            "",
        ]
    )
    return "\n".join(lines)


def render_linif_pbcfg_c(
    ldf: LdfImport,
    channel: EpcLinChannel,
    master_node: str,
    schedule: LdfScheduleTable,
) -> str:
    frames = _generated_frames(ldf, schedule)
    schedules = _generated_schedules(ldf, schedule)
    tp_enabled = _has_lintp(ldf)
    tx_frames = tuple(frame for frame in frames if frame.publisher == master_node)
    rx_frames = tuple(frame for frame in frames if frame.publisher != master_node)
    tx_index = {frame.name: index for index, frame in enumerate(tx_frames)}
    rx_index = {frame.name: index for index, frame in enumerate(rx_frames)}
    period_ms = _main_period_ms(ldf)

    lines = [
        *_header("LinIf_PBcfg.c", "由 LDF 和 EB Lin.epc 生成的 XMen LinIf post-build 配置。"),
        '#include "LinIf_PBcfg.h"',
        '#include "LinIf_PartitionVar.h"',
        '#include "LinSM.h"',
        '#include "Lin.h"',
        '#include "PduR_LinIf.h"',
        "",
        "LinIf_StatusType LinIf_StatusValue = LINIF_UNINIT;",
        "LinIf_StatusType* const LinIf_Status[1u] =",
        "{",
        "    &LinIf_StatusValue",
        "};",
        "",
        "LinIf_MasterRuntimeType LinIf_MasterRuntime[LINIF_MASTER_CHANNEL_NUMBER];",
        "LinIf_MasterRuntimeType* const LinIf_MasterRtPartitionData[LINIF_MASTER_CHANNEL_NUMBER] =",
        "{",
        "    &LinIf_MasterRuntime[0u]",
        "};",
        "",
        "const Lin_DriverApiType Lin_DriverApi[1u] =",
        "{",
        "    {",
        "        Lin_GetStatus,",
        "        Lin_GoToSleep,",
        "        Lin_GoToSleepInternal,",
        "        Lin_SendFrame,",
        "        Lin_Wakeup,",
        "        Lin_WakeupInternal,",
        "        Lin_CheckWakeup",
        "    }",
        "};",
        "",
    ]

    if tx_frames:
        lines.extend(["static const LinIf_TxPduType LinIf_TxPdus[] =", "{"])
        for frame in tx_frames:
            lines.extend(
                [
                    "    {",
                    "        PduR_LinIfTxConfirmation,",
                    "        LINIF_UL_PDUR,",
                    f"        LINIF_TXPDU_{_macro(frame.name)},",
                    f"        LINIF_TXPDU_{_macro(frame.name)},",
                    "        PduR_LinIfTriggerTransmit,",
                    "        FALSE",
                    "    },",
                ]
            )
        lines.extend(["};", ""])
    else:
        lines.extend(["static const LinIf_TxPduType* const LinIf_TxPdus = NULL_PTR;", ""])

    if rx_frames:
        lines.extend(["static const LinIf_RxPduType LinIf_RxPdus[] =", "{"])
        for frame in rx_frames:
            lines.extend(
                [
                    "    {",
                    "        PduR_LinIfRxIndication,",
                    "        LINIF_UL_PDUR,",
                    f"        LINIF_RXPDU_{_macro(frame.name)}",
                    "    },",
                ]
            )
        lines.extend(["};", ""])

    lines.extend(["static const LinIf_PduDirectionType LinIf_PduDirections[] =", "{"])
    for frame in frames:
        if frame.publisher == master_node:
            lines.extend(
                [
                    "    {",
                    "        NULL_PTR,",
                    f"        &LinIf_TxPdus[{_u(tx_index[frame.name])}],",
                    "        LINIF_TX_PDU",
                    "    },",
                ]
            )
        else:
            lines.extend(
                [
                    "    {",
                    f"        &LinIf_RxPdus[{_u(rx_index[frame.name])}],",
                    "        NULL_PTR,",
                    "        LINIF_RX_PDU",
                    "    },",
                ]
            )
    lines.extend(["};", ""])

    for index, frame in enumerate(frames):
        lines.append(f"static boolean LinIf_Frame{index}_TxPending[1u] = {{ FALSE }};")
    lines.append("")

    lines.extend(["static const LinIf_FrameType LinIf_Frames[] =", "{"])
    for index, frame in enumerate(frames):
        lines.extend(
            [
                "    {",
                "        NULL_PTR,",
                f"        &LinIf_PduDirections[{_u(index)}],",
                "        NULL_PTR,",
                f"        LinIf_Frame{index}_TxPending,",
                f"        {_checksum(frame)},",
                f"        {_linif_frame_type(frame)},",
                f"        {_u(frame.frame_id)},",
                f"        {_u(_protected_id(frame.frame_id))},",
                f"        {_u(index)},",
                f"        {_u(frame.length)},",
                "        0xFFu,",
                "        0u",
                "    },",
            ]
        )
    lines.extend(["};", ""])

    for generated_schedule in schedules:
        lines.extend([f"static const LinIf_EntryType LinIf_ScheduleEntries_{_macro(generated_schedule.name)}[] =", "{"])
        for index, entry in enumerate(generated_schedule.entries):
            frame_index = _frame_index(frames, entry.frame)
            delay_ticks = max(1, math.ceil(entry.delay_ms / period_ms))
            lines.extend(
                [
                    "    {",
                    f"        {_u(frame_index)},",
                    f"        {_u(delay_ticks)},",
                    f"        {_u(index)}",
                    "    },",
                ]
            )
        lines.extend(["};", ""])

    lines.extend(
        [
            "static const LinIf_MasterType LinIf_MasterConfig =",
            "{",
            f"    {_u(_jitter_ms(ldf))}",
            "};",
            "",
            "static const LinIf_NodeType LinIf_NodeConfig =",
            "{",
            "    &LinIf_MasterConfig,",
            "    NULL_PTR,",
            "    LINIF_MASTER",
            "};",
            "",
            "static const LinIf_ScheduleTableType LinIf_ScheduleTables[] =",
            "{",
        ]
    )
    for generated_schedule in schedules:
        lines.extend(
            [
            "    {",
            f"        LinIf_ScheduleEntries_{_macro(generated_schedule.name)},",
            "        LINIF_START_FROM_BEGINNING,",
            "        LINIF_RUN_CONTINUOUS,",
            f"        {_u(len(generated_schedule.entries))},",
            f"        LINIF_SCH_{_macro(generated_schedule.name)}",
            "    },",
            ]
        )
    lines.extend(
        [
            "};",
            "",
            "static const LinIf_LinDriverChannelRef LinIf_ChannelRef =",
            "{",
            "    0u,",
            f"    {_u(channel.channel_id)},",
            "    0u",
            "};",
            "",
            "static const LinIf_ChannelType LinIf_Channels[] =",
            "{",
            "    {",
            "        LINIF_UL_LINSM,",
            "        LinSM_GotoSleepConfirmation,",
            "        LINIF_UL_LINSM,",
            "        NULL_PTR,",
            "        LINIF_UL_LINSM,",
            "        LinSM_ScheduleRequestConfirmation,",
            "        LINIF_UL_LINSM,",
            "        LinSM_WakeupConfirmation,",
            "        LINIF_STARTUP_NORMAL,",
            "        &LinIf_ChannelRef,",
            "        LinIf_Frames,",
            "        &LinIf_NodeConfig,",
            "        LinIf_ScheduleTables,",
            "        NULL_PTR,",
            f"        {_u(period_ms)},",
            "        100u,",
            "        1u,",
            f"        {_u(len(frames))},",
            "        0u,",
            f"        {_u(len(frames))},",
            "        0u,",
            f"        {_u(len(schedules))},",
            "        0u,",
            "        FALSE,",
            f"        {'TRUE' if tp_enabled else 'FALSE'}",
            "    }",
            "};",
            "",
            "static const uint16 LinIf_ScheduleMap[] =",
            "{",
        ]
    )
    for generated_schedule in schedules:
        lines.append(f"    LINIF_SCH_{_macro(generated_schedule.name)},")
    lines.extend(
        [
            "};",
            "",
            "static const LinIf_PbsMapType LinIf_PbsMap =",
            "{",
            "    LinIf_ScheduleMap,",
            "    NULL_PTR,",
            "    NULL_PTR,",
            f"    {_u(len(schedules))},",
            "    0u,",
            "    0u",
            "};",
            "",
            "const LinIf_ConfigType LinIf_Config =",
            "{",
            "    LinIf_TxPdus,",
            "    LinIf_Frames,",
            "    LinIf_Channels,",
            "    NULL_PTR,",
            "    &LinIf_PbsMap,",
            "    0u,",
            f"    {_u(len(tx_frames))},",
            f"    {_u(len(frames))},",
            "    0u",
            "};",
            "",
        ]
    )
    return "\n".join(lines)


def render_linsm_cfg() -> str:
    lines = [
        *_header("LinSM_Cfg.h", "XMen LinSM 最小主节点配置宏。"),
        "#ifndef LINSM_CFG_H_",
        "#define LINSM_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
        "#define LINSM_DEV_ERROR_DETECT STD_OFF",
        "#define LINSM_VERSION_INFO_API STD_OFF",
        "#define LINSM_MASTER_NODE_SUPPORT STD_ON",
        "#define LINSM_SLAVE_NODE_SUPPORT STD_OFF",
        "#define LINSM_TRANSCEIVER_PASSIVER_MODE_SUPPORT STD_OFF",
        "#define LINSM_MULTIPLE_PARTITION_USED STD_OFF",
        "#define LINSM_CHANNEL_NUM 1u",
        "#define LINSM_PARTITION_NUM 1u",
        "",
        "#endif /* LINSM_CFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_linsm_pbcfg_h() -> str:
    lines = [
        *_header("LinSM_PBcfg.h", "XMen LinSM post-build 配置声明。"),
        "#ifndef LINSM_PBCFG_H_",
        "#define LINSM_PBCFG_H_",
        "",
        '#include "LinSM_Internal.h"',
        "",
        "extern const LinSM_ConfigType LinSM_Config;",
        "",
        "#endif /* LINSM_PBCFG_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_linsm_pbcfg_c(channel: EpcLinChannel, ldf: LdfImport, schedule: LdfScheduleTable) -> str:
    _ = channel
    schedules = _generated_schedules(ldf, schedule)
    lines = [
        *_header("LinSM_PBcfg.c", "由 LDF 和 EB Lin.epc 生成的 XMen LinSM post-build 配置。"),
        '#include "LinSM_PBcfg.h"',
        "",
        "static LinSM_RunTimeType LinSM_ChannelRuntime;",
        "",
        "static const LinSM_ScheduleType LinSM_Schedules[] =",
        "{",
    ]
    for generated_schedule in schedules:
        lines.append(f"    LINIF_SCH_{_macro(generated_schedule.name)},")
    lines.extend(
        [
        "};",
        "",
        "static const LinSM_ChannelType LinSM_Channels[] =",
        "{",
        "    {",
        "        50u,",
        "        LINSM_MASTER,",
        "        0u,",
        "        0u,",
        "        &LinSM_ChannelRuntime",
        "    }",
        "};",
        "",
        "const LinSM_ConfigType LinSM_Config =",
        "{",
        "    1u,",
        "    LinSM_Channels,",
        "    LinSM_Schedules",
        "};",
        "",
        ]
    )
    return "\n".join(lines)


def render_pdur_linif_h() -> str:
    lines = [
        *_header("PduR_LinIf.h", "XMen LinIf 到 PduR 的最小接口声明。"),
        "#ifndef PDUR_LINIF_H_",
        "#define PDUR_LINIF_H_",
        "",
        '#include "ComStack_Types.h"',
        "",
        "Std_ReturnType PduR_LinIfTriggerTransmit(PduIdType TxPduId, PduInfoType* PduInfoPtr);",
        "void PduR_LinIfRxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
        "void PduR_LinIfTxConfirmation(PduIdType TxPduId, Std_ReturnType result);",
        "",
        "#endif /* PDUR_LINIF_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_pdur_linif_c() -> str:
    lines = [
        *_header("PduR_LinIf.c", "XMen LinIf 到 PduR 的桥接实现。"),
        '#include "PduR_LinIf.h"',
        "",
        "extern Std_ReturnType PduR_IfTriggerTransmit(PduIdType TxPduId, PduInfoType* PduInfoPtr);",
        "extern void PduR_IfRxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);",
        "extern void PduR_IfTxConfirmation(PduIdType TxPduId, Std_ReturnType result);",
        "",
        "/**",
        " * @brief 将 LinIf 的 TriggerTransmit 回调桥接到通用 PduR 接口。",
        " * @param[in] TxPduId LinIf 传入的 Tx PDU ID。",
        " * @param[in,out] PduInfoPtr 由 LinIf 提供的 payload 缓冲。",
        " * @return 通用 PduR_IfTriggerTransmit 的返回值。",
        " */",
        "Std_ReturnType PduR_LinIfTriggerTransmit(PduIdType TxPduId, PduInfoType* PduInfoPtr)",
        "{",
        "    return PduR_IfTriggerTransmit(TxPduId, PduInfoPtr);",
        "}",
        "",
        "/**",
        " * @brief 将 LinIf 的 RxIndication 回调桥接到通用 PduR 接口。",
        " * @param[in] RxPduId LinIf 传入的 Rx PDU ID。",
        " * @param[in] PduInfoPtr 由 LinIf 提供的接收报文。",
        " */",
        "void PduR_LinIfRxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr)",
        "{",
        "    PduR_IfRxIndication(RxPduId, PduInfoPtr);",
        "}",
        "",
        "/**",
        " * @brief 将 LinIf 的 TxConfirmation 回调桥接到通用 PduR 接口。",
        " * @param[in] TxPduId LinIf 传入的 Tx PDU ID。",
        " * @param[in] result 发送结果。",
        " */",
        "void PduR_LinIfTxConfirmation(PduIdType TxPduId, Std_ReturnType result)",
        "{",
        "    PduR_IfTxConfirmation(TxPduId, result);",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_pdur_lintp_h() -> str:
    lines = [
        *_header("PduR_LinTp.h", "XMen LinTp 到 PduR 的最小接口声明。"),
        "#ifndef PDUR_LINTP_H_",
        "#define PDUR_LINTP_H_",
        "",
        '#include "LinIf_Cfg.h"',
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        '#include "ComStack_Types.h"',
        "",
        "BufReq_ReturnType PduR_LinTpStartOfReception(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    PduLengthType TpSduLength,",
        "    PduLengthType* bufferSizePtr);",
        "BufReq_ReturnType PduR_LinTpCopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr);",
        "BufReq_ReturnType PduR_LinTpCopyTxData(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    const RetryInfoType* retry,",
        "    PduLengthType* availableDataPtr);",
        "void PduR_LinTpRxIndication(PduIdType id, Std_ReturnType result);",
        "void PduR_LinTpTxConfirmation(PduIdType id, Std_ReturnType result);",
        "",
        "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
        "#endif /* PDUR_LINTP_H_ */",
        "",
    ]
    return "\n".join(lines)


def render_pdur_lintp_c() -> str:
    lines = [
        *_header("PduR_LinTp.c", "XMen LinTp 到 PduR 的桥接实现。"),
        '#include "PduR_LinTp.h"',
        "",
        "#if (LINIF_TP_SUPPORTED == STD_ON)",
        "",
        "extern BufReq_ReturnType PduR_TpStartOfReception(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    PduLengthType TpSduLength,",
        "    PduLengthType* bufferSizePtr);",
        "extern BufReq_ReturnType PduR_TpCopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr);",
        "extern BufReq_ReturnType PduR_TpCopyTxData(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    const RetryInfoType* retry,",
        "    PduLengthType* availableDataPtr);",
        "extern void PduR_TpRxIndication(PduIdType id, Std_ReturnType result);",
        "extern void PduR_TpTxConfirmation(PduIdType id, Std_ReturnType result);",
        "",
        "/**",
        " * @brief 将 LinTp 的 StartOfReception 回调桥接到通用 PduR 接口。",
        " * @param[in] id LinTp 传入的 Rx NSdu ID。",
        " * @param[in] info LinTp 传入的元数据。",
        " * @param[in] TpSduLength LIN TP 传入的总长度。",
        " * @param[out] bufferSizePtr 剩余缓冲区大小。",
        " * @return 通用 PduR_TpStartOfReception 的返回值。",
        " */",
        "BufReq_ReturnType PduR_LinTpStartOfReception(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    PduLengthType TpSduLength,",
        "    PduLengthType* bufferSizePtr)",
        "{",
        "    return PduR_TpStartOfReception(id, info, TpSduLength, bufferSizePtr);",
        "}",
        "",
        "/**",
        " * @brief 将 LinTp 的 CopyRxData 回调桥接到通用 PduR 接口。",
        " * @param[in] id LinTp 传入的 Rx NSdu ID。",
        " * @param[in] info LinTp 传入的接收数据。",
        " * @param[out] bufferSizePtr 剩余缓冲区大小。",
        " * @return 通用 PduR_TpCopyRxData 的返回值。",
        " */",
        "BufReq_ReturnType PduR_LinTpCopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr)",
        "{",
        "    return PduR_TpCopyRxData(id, info, bufferSizePtr);",
        "}",
        "",
        "/**",
        " * @brief 将 LinTp 的 CopyTxData 回调桥接到通用 PduR 接口。",
        " * @param[in] id LinTp 传入的 Tx NSdu ID。",
        " * @param[in] info LinTp 传入的发送缓冲。",
        " * @param[in] retry 重试状态。",
        " * @param[out] availableDataPtr 剩余可用数据长度。",
        " * @return 通用 PduR_TpCopyTxData 的返回值。",
        " */",
        "BufReq_ReturnType PduR_LinTpCopyTxData(",
        "    PduIdType id,",
        "    const PduInfoType* info,",
        "    const RetryInfoType* retry,",
        "    PduLengthType* availableDataPtr)",
        "{",
        "    return PduR_TpCopyTxData(id, info, retry, availableDataPtr);",
        "}",
        "",
        "/**",
        " * @brief 将 LinTp 的 RxIndication 回调桥接到通用 PduR 接口。",
        " * @param[in] id LinTp 传入的 Rx NSdu ID。",
        " * @param[in] result 接收结果。",
        " */",
        "void PduR_LinTpRxIndication(PduIdType id, Std_ReturnType result)",
        "{",
        "    PduR_TpRxIndication(id, result);",
        "}",
        "",
        "/**",
        " * @brief 将 LinTp 的 TxConfirmation 回调桥接到通用 PduR 接口。",
        " * @param[in] id LinTp 传入的 Tx NSdu ID。",
        " * @param[in] result 发送结果。",
        " */",
        "void PduR_LinTpTxConfirmation(PduIdType id, Std_ReturnType result)",
        "{",
        "    PduR_TpTxConfirmation(id, result);",
        "}",
        "",
        "#endif /* LINIF_TP_SUPPORTED == STD_ON */",
        "",
    ]
    return "\n".join(lines)


def render_rte_cfg_h(ldf: LdfImport, master_node: str, schedule: LdfScheduleTable) -> str:
    rte_signals = _rte_lite_signals(ldf, master_node, schedule)
    lines = [
        *_header("Rte_Cfg.h", "LIN RTE-lite 到 Com signal 的 ID 映射。"),
        "#ifndef RTE_CFG_H_",
        "#define RTE_CFG_H_",
        "",
        '#include "Std_Types.h"',
        "",
    ]
    if not rte_signals:
        lines.append("#define RTE_LIN_SIGNAL_NUMBER 0u")
    else:
        lines.append(f"#define RTE_LIN_SIGNAL_NUMBER {_u(len(rte_signals))}")
        lines.append("")
        for rte_signal in rte_signals:
            macro = _rte_signal_macro(rte_signal.signal)
            lines.append(f"#define {macro} {_u(rte_signal.com_signal_id)}")
            if rte_signal.is_array:
                lines.append(f"#define {macro}_BYTE_LENGTH {_u(rte_signal.byte_length)}")
    lines.extend(["", "#endif /* RTE_CFG_H_ */", ""])
    return "\n".join(lines)


def render_rte_lin_h(ldf: LdfImport, master_node: str, schedule: LdfScheduleTable) -> str:
    lines = [
        *_header("Rte_Lin.h", "LIN 普通信号 RTE-lite 应用接口。"),
        "#ifndef RTE_LIN_H_",
        "#define RTE_LIN_H_",
        "",
        '#include "Std_Types.h"',
        "",
    ]
    for rte_signal in _rte_lite_signals(ldf, master_node, schedule):
        suffix = _c_identifier(rte_signal.signal)
        value_decl = _rte_value_declaration(rte_signal, const_for_write=True)
        if rte_signal.direction == "write":
            write_param = _rte_write_param_comment(rte_signal)
            lines.extend(
                [
                    "/**",
                    f" * @brief 写入 LIN 信号 {rte_signal.signal}，下层经 Com_SendSignal 进入 BSW。",
                    f" * @param[in] value {write_param}",
                    " * @return Com_SendSignal 的返回值。",
                    " */",
                    f"Std_ReturnType Rte_Write_{suffix}({value_decl});",
                    "",
                ]
            )
        else:
            lines.extend(
                [
                    "/**",
                    f" * @brief 读取 LIN 信号 {rte_signal.signal}，下层经 Com_ReceiveSignal 从 BSW 取值。",
                    " * @param[out] value 非空输出指针，调用方提供存储空间。",
                    " * @return 指针为空返回 E_NOT_OK，否则返回 Com_ReceiveSignal 的返回值。",
                    " */",
                    f"Std_ReturnType Rte_Read_{suffix}({_rte_value_declaration(rte_signal, const_for_write=False)});",
                    "",
                ]
            )
    lines.extend(["#endif /* RTE_LIN_H_ */", ""])
    return "\n".join(lines)


def render_rte_lin_c(ldf: LdfImport, master_node: str, schedule: LdfScheduleTable) -> str:
    lines = [
        *_header("Rte_Lin.c", "LIN 普通信号 RTE-lite 到 Com 的包装实现。"),
        '#include "Rte_Lin.h"',
        '#include "Rte_Cfg.h"',
        '#include "Com.h"',
        "",
    ]
    for rte_signal in _rte_lite_signals(ldf, master_node, schedule):
        suffix = _c_identifier(rte_signal.signal)
        macro = _rte_signal_macro(rte_signal.signal)
        if rte_signal.direction == "write":
            write_param = _rte_write_param_comment(rte_signal)
            lines.extend(
                [
                    "/**",
                    f" * @brief 将应用值转发给 Com_SendSignal，信号来源为 LDF {rte_signal.signal}。",
                    f" * @param[in] value {write_param}",
                    " * @return E_NOT_OK 或 Com_SendSignal 的返回值。",
                    " */",
                    f"Std_ReturnType Rte_Write_{suffix}({_rte_value_declaration(rte_signal, const_for_write=True)})",
                    "{",
                ]
            )
            if rte_signal.is_array:
                lines.extend(
                    [
                        "    if (value == NULL_PTR) {",
                        "        return E_NOT_OK;",
                        "    }",
                        f"    return Com_SendSignal({macro}, value);",
                    ]
                )
            else:
                lines.append(f"    return Com_SendSignal({macro}, &value);")
            lines.extend(["}", ""])
        else:
            lines.extend(
                [
                    "/**",
                    f" * @brief 从 Com_ReceiveSignal 读取 LDF 信号 {rte_signal.signal}。",
                    " * @param[out] value 非空输出指针。",
                    " * @return 指针为空返回 E_NOT_OK，否则返回 Com_ReceiveSignal 的返回值。",
                    " */",
                    f"Std_ReturnType Rte_Read_{suffix}({_rte_value_declaration(rte_signal, const_for_write=False)})",
                    "{",
                    "    if (value == NULL_PTR) {",
                    "        return E_NOT_OK;",
                    "    }",
                    f"    return Com_ReceiveSignal({macro}, value);",
                    "}",
                    "",
                ]
            )
    return "\n".join(lines)


def render_lin_generation_report(
    ldf: LdfImport,
    channel: EpcLinChannel,
    master_node: str,
    schedule: LdfScheduleTable,
    project: str,
) -> str:
    frames = _scheduled_frames(ldf, schedule)
    generated_schedules = _generated_schedules(ldf, schedule)
    diag_frames = _diagnostic_frames(ldf)
    rte_signals = _rte_lite_signals(ldf, master_node, schedule)
    lines = [
        "# LIN 导入与 XMen 配置报告",
        "",
        "## 输入摘要",
        "",
        f"1. 项目：`{project}`",
        f"2. LDF 协议版本：`{ldf.protocol_version}`",
        f"3. LDF 速率：{ldf.baudrate_bps}bps",
        f"4. LDF master：`{master_node}`",
        f"5. EB LinChannel：`{channel.name}`，id={channel.channel_id}，hw={channel.hw_channel}，node={channel.node_type}",
        f"6. 调度表：`{schedule.name}`，entries={len(schedule.entries)}",
        f"7. LinTp：{'STD_ON' if diag_frames else 'STD_OFF'}，diagnostic_frames={len(diag_frames)}，schedules={len(generated_schedules)}",
        f"8. RTE-lite：signals={len(rte_signals)}，边界=`Rte_Read/Write -> Com`",
        "9. PduR 桥接：`PduR_LinIf.c` / `PduR_LinTp.c` 作为 LinIf/LinTp 到通用 PduR API 的薄桥接层。",
        "",
        "## 帧映射",
        "",
    ]
    for index, frame in enumerate(frames, start=1):
        direction = "tx" if frame.publisher == master_node else "rx"
        lines.append(
            f"{index}. {frame.name}：direction={direction}，id=0x{frame.frame_id:X}，"
            f"pid=0x{_protected_id(frame.frame_id):02X}，dlc={frame.length}，publisher={frame.publisher}"
        )
    lines.extend(
        [
            "",
            "## 边界",
            "",
            "1. 当前生成 XMen LinIf/LinSM/ComM/LinTp 主节点最小配置；LIN 无独立 NM，ComM channel 使用 `COMM_NM_VARIANT_NONE` 并请求 LinSM。",
            "2. MCAL Lin 通道配置来自 EB `Lin.epc` 与 `mcal_generated`，本工具不手写 MCAL 配置。",
            "3. LinTp 只在 LDF 存在 0x3C/0x3D Diagnostic_frames 时开启；若 LDF 未提供诊断 schedule，生成器会从诊断帧补一个 `LIN_DIAG` 调度表用于链路验证。",
            "4. Host smoke 只能证明调用链和参数映射；真实 UART4/LIN 总线行为需上板验证。",
            "",
        ]
    )
    return "\n".join(lines)


def render_lin_manifest(
    project: str,
    ldf: LdfImport,
    channel: EpcLinChannel,
    master_node: str,
    schedule: LdfScheduleTable,
) -> str:
    manifest = {
        "project": project,
        "generator": "bsw_config_tool.lin_generator",
        "outputs": list(LIN_OUTPUT_FILES),
        "ldf": asdict(ldf),
        "lin_epc_channel": asdict(channel),
        "master_node": master_node,
        "schedule": schedule.name,
        "generated_schedules": [generated_schedule.name for generated_schedule in _generated_schedules(ldf, schedule)],
        "lintp_enabled": _has_lintp(ldf),
        "lintp_configured_nad": _configured_nad(ldf) if _has_lintp(ldf) else None,
        "rte_lite": {
            "signals": len(_rte_lite_signals(ldf, master_node, schedule)),
            "api": "Rte_Read/Write -> Com_SendSignal/Com_ReceiveSignal",
        },
        "pdur_bridge": {
            "linif": True,
            "lintp": _has_lintp(ldf),
            "api": "LinIf/LinTp -> PduR_If*/PduR_Tp*",
        },
    }
    return json.dumps(manifest, indent=2, ensure_ascii=False)


def _rte_lite_signals(ldf: LdfImport, master_node: str, schedule: LdfScheduleTable) -> tuple[RteLiteSignal, ...]:
    signal_by_name = {signal.name: signal for signal in ldf.signals}
    rte_signals: list[RteLiteSignal] = []
    seen: set[str] = set()
    for frame in _generated_frames(ldf, schedule):
        if frame.frame_type != "unconditional":
            continue
        for frame_signal in frame.signals:
            if frame_signal.signal in seen:
                continue
            signal = signal_by_name.get(frame_signal.signal)
            if signal is None:
                continue
            direction = _rte_signal_direction(signal, master_node)
            if direction is None:
                continue
            rte_signals.append(
                RteLiteSignal(
                    signal=signal.name,
                    direction=direction,
                    value_type=_rte_signal_value_type(signal),
                    is_array=_rte_signal_is_array(signal),
                    byte_length=max(1, math.ceil(signal.width / 8)),
                    com_signal_id=len(rte_signals),
                )
            )
            seen.add(frame_signal.signal)
    return tuple(rte_signals)


def _rte_signal_direction(signal: LdfSignal, master_node: str) -> str | None:
    if signal.publisher == master_node:
        return "write"
    if master_node in signal.subscribers:
        return "read"
    return None


def _rte_signal_value_type(signal: LdfSignal) -> str:
    if _rte_signal_is_array(signal):
        return "uint8"
    if signal.width <= 8:
        return "uint8"
    if signal.width <= 16:
        return "uint16"
    return "uint32"


def _rte_signal_is_array(signal: LdfSignal) -> bool:
    return signal.width > 32 or len(signal.init_values) > 1


def _rte_value_declaration(rte_signal: RteLiteSignal, *, const_for_write: bool) -> str:
    if not rte_signal.is_array:
        if const_for_write:
            return f"{rte_signal.value_type} value"
        return f"{rte_signal.value_type}* value"
    if const_for_write:
        return f"const {rte_signal.value_type}* value"
    return f"{rte_signal.value_type}* value"


def _rte_write_param_comment(rte_signal: RteLiteSignal) -> str:
    if rte_signal.is_array:
        return f"非空指针，指向 {rte_signal.byte_length} 字节应用侧待发送数据。"
    return f"应用侧待发送值，类型由 LDF 信号宽度映射为 {rte_signal.value_type}。"


def _rte_signal_macro(signal_name: str) -> str:
    return f"RTE_LIN_COM_SIGNAL_{_macro(signal_name)}"


def _validate_inputs(
    ldf: LdfImport,
    channel: EpcLinChannel,
    master_node: str,
    schedule: LdfScheduleTable,
) -> None:
    node_names = {node.name for node in ldf.nodes}
    if master_node not in node_names:
        raise ConfigError(f"master node {master_node} not found in LDF")
    if ldf.baudrate_bps and channel.baudrate_bps and ldf.baudrate_bps != channel.baudrate_bps:
        raise ConfigError(
            f"LDF baudrate {ldf.baudrate_bps} does not match Lin.epc {channel.name} baudrate {channel.baudrate_bps}"
        )
    if channel.node_type.upper() != "MASTER":
        raise ConfigError(f"Lin.epc {channel.name} node type must be MASTER for current XMen LinIf generator")
    for entry in schedule.entries:
        try:
            frame = ldf.frame_by_name(entry.frame)
        except KeyError as exc:
            raise ConfigError(f"schedule {schedule.name} references unknown frame {entry.frame}") from exc
        if frame.frame_type != "unconditional" and frame.frame_id not in (0x3C, 0x3D):
            raise ConfigError(f"schedule {schedule.name} references unsupported frame type {frame.frame_type}: {frame.name}")


def _select_channel(epc: LinEpcImport, epc_channel_name: str | None) -> EpcLinChannel:
    if epc_channel_name:
        try:
            return epc.channel_by_name(epc_channel_name)
        except KeyError as exc:
            raise ConfigError(f"Lin.epc channel not found: {epc_channel_name}") from exc
    if len(epc.channels) != 1:
        names = ", ".join(channel.name for channel in epc.channels)
        raise ConfigError(f"Lin.epc has multiple channels; specify --epc-channel. channels={names}")
    return epc.channels[0]


def _select_schedule(ldf: LdfImport, schedule_name: str | None) -> LdfScheduleTable:
    if schedule_name:
        for schedule in ldf.schedules:
            if schedule.name == schedule_name:
                return schedule
        raise ConfigError(f"LDF schedule not found: {schedule_name}")
    if len(ldf.schedules) != 1:
        names = ", ".join(schedule.name for schedule in ldf.schedules)
        raise ConfigError(f"LDF has multiple schedules; specify --schedule. schedules={names}")
    return ldf.schedules[0]


def _scheduled_frames(ldf: LdfImport, schedule: LdfScheduleTable) -> tuple[LdfFrame, ...]:
    frames: list[LdfFrame] = []
    seen: set[str] = set()
    for entry in schedule.entries:
        if entry.frame in seen:
            continue
        frames.append(ldf.frame_by_name(entry.frame))
        seen.add(entry.frame)
    return tuple(frames)


def _diagnostic_frames(ldf: LdfImport) -> tuple[LdfFrame, ...]:
    return tuple(frame for frame in ldf.frames if frame.frame_type == "diagnostic" and frame.frame_id in (0x3C, 0x3D))


def _has_lintp(ldf: LdfImport) -> bool:
    frame_ids = {frame.frame_id for frame in _diagnostic_frames(ldf)}
    return 0x3C in frame_ids and 0x3D in frame_ids


def _generated_schedules(ldf: LdfImport, schedule: LdfScheduleTable) -> tuple[LdfScheduleTable, ...]:
    schedules = [schedule]
    diag_schedule = _diagnostic_schedule(ldf)
    if diag_schedule is None:
        return tuple(schedules)
    scheduled = {entry.frame for entry in schedule.entries}
    diag_names = {entry.frame for entry in diag_schedule.entries}
    if not diag_names.issubset(scheduled):
        schedules.append(diag_schedule)
    return tuple(schedules)


def _generated_frames(ldf: LdfImport, schedule: LdfScheduleTable) -> tuple[LdfFrame, ...]:
    frames: list[LdfFrame] = []
    seen: set[str] = set()
    for generated_schedule in _generated_schedules(ldf, schedule):
        for entry in generated_schedule.entries:
            if entry.frame in seen:
                continue
            frames.append(ldf.frame_by_name(entry.frame))
            seen.add(entry.frame)
    return tuple(frames)


def _diagnostic_schedule(ldf: LdfImport) -> LdfScheduleTable | None:
    if not _has_lintp(ldf):
        return None
    entries: list = []
    for frame_id in (0x3C, 0x3D):
        frame = next(frame for frame in _diagnostic_frames(ldf) if frame.frame_id == frame_id)
        entries.append(
            LdfScheduleEntry(
                frame=frame.name,
                delay_ms=10,
                source_ref=f"LIN_DIAG.{frame.name}",
            )
        )
    return LdfScheduleTable(name="LIN_DIAG", entries=tuple(entries))


def _tx_frames(ldf: LdfImport, schedule: LdfScheduleTable, master_node: str | None = None) -> tuple[LdfFrame, ...]:
    master = master_node or ldf.master_node().name
    return tuple(frame for frame in _scheduled_frames(ldf, schedule) if frame.publisher == master)


def _rx_frames(ldf: LdfImport, schedule: LdfScheduleTable, master_node: str | None = None) -> tuple[LdfFrame, ...]:
    master = master_node or ldf.master_node().name
    return tuple(frame for frame in _scheduled_frames(ldf, schedule) if frame.publisher != master)


def _frame_index(frames: tuple[LdfFrame, ...], frame_name: str) -> int:
    for index, frame in enumerate(frames):
        if frame.name == frame_name:
            return index
    raise ConfigError(f"scheduled frame not generated: {frame_name}")


def _main_period_ms(ldf: LdfImport) -> int:
    master = ldf.master_node()
    if master.timebase_ms is None:
        return 1
    try:
        return max(1, int(Decimal(master.timebase_ms).to_integral_value(rounding=ROUND_HALF_UP)))
    except ArithmeticError:
        return 1


def _jitter_ms(ldf: LdfImport) -> int:
    jitter = ldf.master_node().jitter_ms
    if jitter is None:
        return 0
    return int(Decimal(jitter).to_integral_value(rounding=ROUND_HALF_UP))


def _checksum(frame: LdfFrame) -> str:
    return "LINIF_CLASSIC" if frame.frame_id in (0x3C, 0x3D) else "LINIF_ENHANCED"


def _linif_frame_type(frame: LdfFrame) -> str:
    if frame.frame_id == 0x3C:
        return "LINIF_MRF"
    if frame.frame_id == 0x3D:
        return "LINIF_SRF"
    return "LINIF_UNCONDITIONAL"


def _configured_nad(ldf: LdfImport) -> int:
    for attribute in ldf.node_attributes:
        if attribute.configured_nad is not None:
            return attribute.configured_nad
    return 0x01


def _p2_min_ms(ldf: LdfImport) -> int:
    for attribute in ldf.node_attributes:
        if attribute.p2_min_ms is not None:
            return attribute.p2_min_ms
    return 50


def _n_as_timeout_ms(ldf: LdfImport) -> int:
    for attribute in ldf.node_attributes:
        if attribute.n_as_timeout_ms is not None:
            return attribute.n_as_timeout_ms
    return 1000


def _n_cr_timeout_ms(ldf: LdfImport) -> int:
    for attribute in ldf.node_attributes:
        if attribute.n_cr_timeout_ms is not None:
            return attribute.n_cr_timeout_ms
    return 1000


def _protected_id(frame_id: int) -> int:
    identifier = frame_id & 0x3F
    bit = [(identifier >> index) & 1 for index in range(6)]
    p0 = bit[0] ^ bit[1] ^ bit[2] ^ bit[4]
    p1 = 1 ^ (bit[1] ^ bit[3] ^ bit[4] ^ bit[5])
    return identifier | (p0 << 6) | (p1 << 7)


def _header(filename: str, brief: str) -> list[str]:
    return [
        "/**",
        f" * @file {filename}",
        f" * @brief {brief}",
        " * @version 1.0",
        " * @note 自动生成文件：输入为 LIN LDF 与 EB tresos Lin.epc；不要手工修改。",
        " */",
        "",
    ]


def _macro(value: str) -> str:
    replaced = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_")
    if not replaced:
        return "UNNAMED"
    if replaced[0].isdigit():
        replaced = "_" + replaced
    return replaced.upper()


def _c_identifier(value: str) -> str:
    replaced = re.sub(r"[^A-Za-z0-9_]+", "_", value).strip("_")
    if not replaced:
        return "Unnamed"
    if replaced[0].isdigit():
        replaced = "_" + replaced
    return replaced


def _u(value: int) -> str:
    return f"{value}u"
