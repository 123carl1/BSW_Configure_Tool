/**
 * @file Dem_Host.c
 * @brief Dcm host smoke 使用的 Dem API facade 实现。
 * @version 0.1.0
 * @note 本文件以生成的 Dem_Lcfg 事件表作为配置输入，提供可观测的 Dem 运行态边界。
 */

#include "Dem_Host.h"
#include "NvM.h"

#include <string.h>

#define DEM_HOST_ALL_DTCS 0xFFFFFFu
#define DEM_HOST_NO_SELECTED_EVENT 0xFFFFu
#define DEM_HOST_EVENT_MEMORY_MARKER 0xA5u
#define DEM_HOST_EVENT_MEMORY_RECORD_LENGTH 6u
#define DEM_HOST_EVENT_MEMORY_OFFSET_MARKER 0u
#define DEM_HOST_EVENT_MEMORY_OFFSET_STATUS 1u
#define DEM_HOST_EVENT_MEMORY_OFFSET_ACTIVE 2u
#define DEM_HOST_EVENT_MEMORY_OFFSET_DEBOUNCE 3u
#define DEM_HOST_EVENT_MEMORY_OFFSET_FAILED 4u
#define DEM_HOST_EVENT_MEMORY_OFFSET_AGING 5u

#if (NVM_MAX_BLOCK_LENGTH >= DEM_HOST_EVENT_MEMORY_RECORD_LENGTH)
#define DEM_HOST_EVENT_MEMORY_STORAGE_LENGTH NVM_MAX_BLOCK_LENGTH
#else
#define DEM_HOST_EVENT_MEMORY_STORAGE_LENGTH DEM_HOST_EVENT_MEMORY_RECORD_LENGTH
#endif

static boolean g_demEventActive[DEM_DTC_EVENT_ARRAY_SIZE];
static uint8 g_demEventStatus[DEM_DTC_EVENT_ARRAY_SIZE];
static uint8 g_demEventDebounceCount[DEM_DTC_EVENT_ARRAY_SIZE];
static uint8 g_demEventFailedCount[DEM_DTC_EVENT_ARRAY_SIZE];
static uint8 g_demEventAgingCount[DEM_DTC_EVENT_ARRAY_SIZE];
static uint16 g_demEventOccurrenceOrder[DEM_DTC_EVENT_ARRAY_SIZE];
static uint16 g_demOccurrenceCounter;
static boolean g_demRecordCaptured[DEM_DTC_EVENT_ARRAY_SIZE];
static uint8 g_demSnapshotRecordData[DEM_DTC_EVENT_ARRAY_SIZE][DEM_SNAPSHOT_RECORD_ARRAY_SIZE];
static uint8 g_demExtendedRecordData[DEM_DTC_EVENT_ARRAY_SIZE][DEM_EXTENDED_RECORD_ARRAY_SIZE];
static boolean g_demDtcSettingEnabled;
static uint8 g_demFilterStatusMask;
static boolean g_demFilterReportSupportedDtc;
static uint16 g_demFilterIterator;
static uint16 g_demSelectedEventIndex;
static const Dem_ConfigType* g_demActiveConfigPtr;

static boolean Dem_HostSetActiveConfig(const Dem_ConfigType* configPtr);
static uint16 Dem_HostEventCount(void);
static const Dem_DtcEventType* Dem_HostEventConfig(uint16 eventIndex);
static Std_ReturnType Dem_HostFindEventByDtc(uint32 dtc, uint16* eventIndexPtr);
static Std_ReturnType Dem_HostFindEventById(uint16 eventId, uint16* eventIndexPtr);
static Std_ReturnType Dem_HostGetDTCByStatusMask(uint8 statusMask, boolean mostRecent, uint32* dtcPtr, uint8* statusPtr);
static void Dem_HostMarkEventOccurrence(uint16 eventIndex);
static void Dem_HostCaptureEventRecords(uint16 eventIndex);
static void Dem_HostInvalidateEventRecords(uint16 eventIndex);
static boolean Dem_HostEventMatchesFilter(uint16 eventIndex, uint8 statusMask);
static boolean Dem_HostApplyFailedDebounce(uint16 eventIndex);
static void Dem_HostAgePassedEvents(void);
static void Dem_HostRestoreEventMemory(uint16 eventIndex);
static void Dem_HostPersistEventMemory(uint16 eventIndex);
static uint8 Dem_HostGetFailedCountFromStatus(uint8 status, boolean active, uint8 confirmationThreshold);
static uint8 Dem_HostLimitCounter(uint8 counter, uint8 limit);
static void Dem_HostResetFailureCounters(void);

/**
 * @brief 初始化 Dem host 运行态。
 *
 * @param configPtr 生成的 Dem_ConfigType 配置对象，必须指向有效 DTC 事件表。
 *
 * 事件 active/status 初值来自 active Dem_Config；若 event 绑定 NvM block，
 * 则使用 host NvM facade 恢复 reset 前保存的可见状态。DTC setting、filter
 * 和 selected DTC 状态在每次 EcuM/Dem init 时回到初始值。
 */
void Dem_HostInit(const Dem_ConfigType* configPtr)
{
    uint16 index;

    (void)Dem_HostSetActiveConfig(configPtr);
    for (index = 0u; index < DEM_DTC_EVENT_ARRAY_SIZE; index++) {
        g_demEventActive[index] = FALSE;
        g_demEventStatus[index] = 0u;
        g_demEventDebounceCount[index] = 0u;
        g_demEventFailedCount[index] = 0u;
        g_demEventAgingCount[index] = 0u;
        g_demEventOccurrenceOrder[index] = 0u;
        Dem_HostInvalidateEventRecords(index);
    }
    g_demOccurrenceCounter = 0u;
    for (index = 0u; index < Dem_HostEventCount(); index++) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);

        if (eventConfig != NULL_PTR) {
            g_demEventActive[index] = eventConfig->Active;
            g_demEventStatus[index] = eventConfig->Status;
            g_demEventFailedCount[index] = Dem_HostGetFailedCountFromStatus(
                eventConfig->Status,
                eventConfig->Active,
                eventConfig->ConfirmationThreshold);
            if ((g_demEventActive[index] == TRUE) && (g_demEventStatus[index] != 0u)) {
                g_demEventDebounceCount[index] = eventConfig->FailedDebounceThreshold;
                Dem_HostMarkEventOccurrence(index);
                Dem_HostCaptureEventRecords(index);
            }
            Dem_HostRestoreEventMemory(index);
        }
    }
    g_demDtcSettingEnabled = TRUE;
    g_demFilterStatusMask = 0u;
    g_demFilterReportSupportedDtc = FALSE;
    g_demFilterIterator = 0u;
    g_demSelectedEventIndex = DEM_HOST_NO_SELECTED_EVENT;
}

/**
 * @brief 释放 Dem host 的瞬态筛选和选择状态。
 *
 * 事件可见状态、snapshot/extended 缓存以及 NvM 关联恢复数据保留到下一次 Init。
 * shutdown 只需要清理 Dem facade 的会话性状态，不能把事件表当成重新上电处理。
 */
void Dem_HostDeInit(void)
{
    g_demDtcSettingEnabled = FALSE;
    g_demFilterStatusMask = 0u;
    g_demFilterReportSupportedDtc = FALSE;
    g_demFilterIterator = 0u;
    g_demSelectedEventIndex = DEM_HOST_NO_SELECTED_EVENT;
}

/**
 * @brief 返回当前 Dem 配置支持的 DTC status availability mask。
 * @param statusMaskPtr 输出 status availability mask，必须非 NULL_PTR。
 * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效。
 */
Std_ReturnType Dem_HostGetDTCStatusAvailabilityMask(uint8* statusMaskPtr)
{
    Std_ReturnType result = E_NOT_OK;

    if ((statusMaskPtr != NULL_PTR) && (g_demActiveConfigPtr != NULL_PTR)) {
        *statusMaskPtr = g_demActiveConfigPtr->StatusAvailabilityMask;
        result = E_OK;
    }

    return result;
}

/**
 * @brief 设置 0x19 DTC 列表类子功能使用的过滤条件。
 * @param statusMask UDS DTC status mask；0 表示没有任何 status bit 被请求。
 * @param reportSupportedDtc TRUE 表示返回生成配置支持的全部 DTC，不按运行态 active/status 过滤。
 * @return E_OK 表示过滤条件已记录。
 */
Std_ReturnType Dem_HostSetDTCFilter(uint8 statusMask, boolean reportSupportedDtc)
{
    g_demFilterStatusMask = statusMask;
    g_demFilterReportSupportedDtc = reportSupportedDtc;
    g_demFilterIterator = 0u;
    return E_OK;
}

/**
 * @brief 获取下一条满足过滤条件的 DTC。
 * @param dtcPtr 输出 24-bit UDS DTC，必须非 NULL_PTR。
 * @param statusPtr 输出 DTC status byte，必须非 NULL_PTR。
 * @return E_OK 表示找到一条 DTC；E_NOT_OK 表示参数无效或没有更多 DTC。
 */
Std_ReturnType Dem_HostGetNextFilteredDTC(uint32* dtcPtr, uint8* statusPtr)
{
    Std_ReturnType result = E_NOT_OK;

    if ((dtcPtr != NULL_PTR) && (statusPtr != NULL_PTR)) {
        uint16 index;

        for (index = g_demFilterIterator; index < Dem_HostEventCount(); index++) {
            const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);

            g_demFilterIterator = (uint16)(index + 1u);
            if ((eventConfig != NULL_PTR) &&
                ((g_demFilterReportSupportedDtc == TRUE) ||
                 (Dem_HostEventMatchesFilter(index, g_demFilterStatusMask) == TRUE))) {
                *dtcPtr = eventConfig->Dtc;
                *statusPtr = g_demEventStatus[index];
                result = E_OK;
                break;
            }
        }
    }

    return result;
}

/**
 * @brief 按生成事件表顺序读取首个匹配指定 status mask 的 DTC。
 * @param statusMask UDS DTC status mask；0 表示没有任何 status bit 被请求。
 * @param dtcPtr 输出首个匹配的 24-bit UDS DTC，必须非 NULL_PTR。
 * @param statusPtr 输出匹配 DTC 的当前 status byte，必须非 NULL_PTR。
 * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效或没有匹配 DTC。
 *
 * 0x19 first DTC 类子功能需要稳定的“首个”定义。host MVP 使用生成
 * Dem_Lcfg 的事件表顺序，不在 DCM 层直接访问事件表，也不模拟真实
 * Dem occurrence/time stamp 排序。
 */
Std_ReturnType Dem_HostGetFirstDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr)
{
    Std_ReturnType result = Dem_HostGetDTCByStatusMask(statusMask, FALSE, dtcPtr, statusPtr);

    return result;
}

/**
 * @brief 按 host 运行态 occurrence order 读取最近一次匹配指定 status mask 的 DTC。
 * @param statusMask UDS DTC status mask；0 表示没有任何 status bit 被请求。
 * @param dtcPtr 输出最近匹配的 24-bit UDS DTC，必须非 NULL_PTR。
 * @param statusPtr 输出匹配 DTC 的当前 status byte，必须非 NULL_PTR。
 * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效或没有匹配 DTC。
 *
 * 该接口只记录 host 可见事件被注入或去抖达标的顺序，用于支撑 DCM
 * most recent 类请求；不等同完整 AUTOSAR Dem occurrence storage。
 */
Std_ReturnType Dem_HostGetMostRecentDTCByStatusMask(uint8 statusMask, uint32* dtcPtr, uint8* statusPtr)
{
    Std_ReturnType result = Dem_HostGetDTCByStatusMask(statusMask, TRUE, dtcPtr, statusPtr);

    return result;
}

/**
 * @brief 读取生成配置中指定 DTC 的 severity、functional unit 与当前 status。
 * @param dtc 24-bit UDS DTC 编号。
 * @param severityPtr 输出 DTC severity，必须非 NULL_PTR。
 * @param functionalUnitPtr 输出 DTC functional unit，必须非 NULL_PTR。
 * @param statusPtr 输出当前 DTC status，必须非 NULL_PTR。
 * @return E_OK 表示 DTC 存在；E_NOT_OK 表示参数无效或 DTC 未配置。
 *
 * 0x19 reportSeverityInformationOfDTC 通过该 facade 读取生成 Dem_Lcfg，
 * DCM 不直接访问 Dem event 表。
 */
Std_ReturnType Dem_HostGetDTCSeverity(
    uint32 dtc,
    uint8* severityPtr,
    uint8* functionalUnitPtr,
    uint8* statusPtr)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    if ((severityPtr != NULL_PTR) &&
        (functionalUnitPtr != NULL_PTR) &&
        (statusPtr != NULL_PTR) &&
        (Dem_HostFindEventByDtc(dtc, &eventIndex) == E_OK)) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);

        if (eventConfig != NULL_PTR) {
            *severityPtr = eventConfig->Severity;
            *functionalUnitPtr = eventConfig->FunctionalUnit;
            *statusPtr = g_demEventStatus[eventIndex];
            result = E_OK;
        }
    }

    return result;
}

/**
 * @brief 清除指定 DTC 或全部 DTC 的运行态与已选择记录。
 * @param groupOfDtc 24-bit DTC；0xFFFFFF 表示全部 DTC。
 * @return E_OK 表示至少清除一条或请求全部清除；E_NOT_OK 表示没有匹配 DTC。
 *
 * 清除会复位 active、status、简化确认计数和已选择记录，确保后续
 * 0x19 record 请求不能继续读取已清除 DTC 的旧记录。
 */
Std_ReturnType Dem_HostClearDTCGroup(uint32 groupOfDtc)
{
    uint16 index;
    boolean matched = FALSE;

    for (index = 0u; index < Dem_HostEventCount(); index++) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);

        if ((eventConfig != NULL_PTR) &&
            ((groupOfDtc == DEM_HOST_ALL_DTCS) || (eventConfig->Dtc == groupOfDtc))) {
            g_demEventActive[index] = FALSE;
            g_demEventStatus[index] = 0u;
            g_demEventDebounceCount[index] = 0u;
            g_demEventFailedCount[index] = 0u;
            g_demEventAgingCount[index] = 0u;
            g_demEventOccurrenceOrder[index] = 0u;
            Dem_HostInvalidateEventRecords(index);
            Dem_HostPersistEventMemory(index);
            matched = TRUE;
        }
    }
    if (matched == TRUE) {
        g_demSelectedEventIndex = DEM_HOST_NO_SELECTED_EVENT;
    }

    return (matched == TRUE) ? E_OK : E_NOT_OK;
}

/**
 * @brief 更新指定 Dem event 的 host 运行态 status 与 active 状态。
 * @param eventId 生成配置中的 Dem event ID。
 * @param status UDS DTC status byte，后续 0x19 report/snapshot/extended 读取该运行态值。
 * @param active TRUE 表示该 event 当前参与 DTC 过滤；FALSE 表示该 event 当前不可报告。
 * @return E_OK 表示 event 存在且已处理；E_NOT_OK 表示 eventId 未配置。
 *
 * DTC setting disabled 时，host facade 会忽略新的状态注入，仅返回 E_OK；
 * 该接口只证明 Dcm 通过 Dem facade 读取运行态 DTC status 的边界；它不会捕获
 * snapshot/extended data，也不推断真实 ECU 的故障监测或存储策略。
 */
Std_ReturnType Dem_HostSetEventStatus(uint16 eventId, uint8 status, boolean active)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    if (Dem_HostFindEventById(eventId, &eventIndex) == E_OK) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);

        if ((g_demDtcSettingEnabled == TRUE) && (eventConfig != NULL_PTR)) {
            g_demEventStatus[eventIndex] = status;
            g_demEventActive[eventIndex] = active;
            g_demEventFailedCount[eventIndex] = Dem_HostGetFailedCountFromStatus(
                status,
                active,
                eventConfig->ConfirmationThreshold);
            if ((active == TRUE) && (status != 0u)) {
                g_demEventDebounceCount[eventIndex] = eventConfig->FailedDebounceThreshold;
                g_demEventAgingCount[eventIndex] = 0u;
                Dem_HostMarkEventOccurrence(eventIndex);
            }
            else {
                g_demEventDebounceCount[eventIndex] = 0u;
                g_demEventAgingCount[eventIndex] = 0u;
                g_demEventOccurrenceOrder[eventIndex] = 0u;
            }
            if ((active == FALSE) || (status == 0u)) {
                Dem_HostInvalidateEventRecords(eventIndex);
            }
            Dem_HostPersistEventMemory(eventIndex);
        }
        result = E_OK;
    }

    return result;
}

/**
 * @brief 报告一次 event failure，并按配置去抖后推进简化 DTC 确认状态。
 * @param eventId 生成配置中的 Dem event ID。
 * @return E_OK 表示 failure 已处理；E_NOT_OK 表示 eventId 未配置。
 *
 * failed debounce、confirmedDTC 和 aging 门限均来自 active Dem_Config 配置，
 * 用于验证 Dcm/Dem 运行态交互不再依赖 host 固定常量。DTC setting disabled 时，
 * failure 仍被接受但不应改写 UDS status。该实现只覆盖连续 failed 上报去抖，
 * 并在显式绑定 NvM block 时保存可见 status/active；snapshot/extended data 只从生成配置
 * 复制到 host 运行态缓存，不模拟完整 AUTOSAR Dem event memory。
 */
Std_ReturnType Dem_HostReportEventFailed(uint16 eventId)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    if (Dem_HostFindEventById(eventId, &eventIndex) == E_OK) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);

        if ((g_demDtcSettingEnabled == TRUE) && (eventConfig != NULL_PTR)) {
            if (Dem_HostApplyFailedDebounce(eventIndex) == TRUE) {
                if (g_demEventFailedCount[eventIndex] < eventConfig->ConfirmationThreshold) {
                    g_demEventFailedCount[eventIndex]++;
                }

                g_demEventAgingCount[eventIndex] = 0u;
                g_demEventActive[eventIndex] = TRUE;
                g_demEventStatus[eventIndex] |=
                    (uint8)(DEM_HOST_STATUS_TEST_FAILED |
                            DEM_HOST_STATUS_PENDING_DTC |
                            DEM_HOST_STATUS_TEST_FAILED_SINCE_LAST_CLEAR);
                if (g_demEventFailedCount[eventIndex] >= eventConfig->ConfirmationThreshold) {
                    g_demEventStatus[eventIndex] |= DEM_HOST_STATUS_CONFIRMED_DTC;
                }
                Dem_HostMarkEventOccurrence(eventIndex);
                Dem_HostCaptureEventRecords(eventIndex);
            }
            Dem_HostPersistEventMemory(eventIndex);
        }
        result = E_OK;
    }

    return result;
}

/**
 * @brief 报告一次 event pass，并保留需要通过 clearDTC 消除的历史位。
 * @param eventId 生成配置中的 Dem event ID。
 * @return E_OK 表示 pass 已处理；E_NOT_OK 表示 eventId 未配置。
 *
 * confirmedDTC 与 testFailedSinceLastClear 由 0x14 clearDTC 清除，避免
 * host smoke 把一次 pass 错误等同于故障历史已被诊断存储删除。DTC setting
 * disabled 时，pass 仍被接受但不应改写 UDS status。
 */
Std_ReturnType Dem_HostReportEventPassed(uint16 eventId)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    if (Dem_HostFindEventById(eventId, &eventIndex) == E_OK) {
        if (g_demDtcSettingEnabled == TRUE) {
            g_demEventDebounceCount[eventIndex] = 0u;
            g_demEventFailedCount[eventIndex] = 0u;
            g_demEventAgingCount[eventIndex] = 0u;
            g_demEventStatus[eventIndex] &=
                (uint8)(~(DEM_HOST_STATUS_TEST_FAILED | DEM_HOST_STATUS_PENDING_DTC));
            g_demEventActive[eventIndex] = (g_demEventStatus[eventIndex] != 0u) ? TRUE : FALSE;
            if (g_demEventActive[eventIndex] == FALSE) {
                g_demEventOccurrenceOrder[eventIndex] = 0u;
                Dem_HostInvalidateEventRecords(eventIndex);
            }
            Dem_HostPersistEventMemory(eventIndex);
        }
        result = E_OK;
    }

    return result;
}

/**
 * @brief 开启一个新的 host operation cycle，并推进简化 aging 边界。
 * @return E_OK 表示 cycle 起点已记录。
 *
 * 该接口只提供最小的周期边界语义，用于 smoke 证明未确认或未去抖的
 * failure 不会跨周期自动累积，并按 AgingThreshold 清除 confirmedDTC。
 * 绑定 NvM block 时仅保存 host 可见 status/active，不模拟完整 AUTOSAR Dem event memory。
 */
Std_ReturnType Dem_HostStartOperationCycle(void)
{
    Dem_HostResetFailureCounters();
    Dem_HostAgePassedEvents();
    return E_OK;
}

/**
 * @brief 读取指定 event 的 host 运行态，供 smoke 校验状态演进。
 * @param eventId 生成配置中的 Dem event ID。
 * @param statusPtr 输出 UDS DTC status byte，必须非 NULL_PTR。
 * @param activePtr 输出当前 event 是否可由 0x19 报告，必须非 NULL_PTR。
 * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效或 eventId 未配置。
 */
Std_ReturnType Dem_HostGetEventStatus(uint16 eventId, uint8* statusPtr, boolean* activePtr)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    if ((statusPtr != NULL_PTR) &&
        (activePtr != NULL_PTR) &&
        (Dem_HostFindEventById(eventId, &eventIndex) == E_OK)) {
        *statusPtr = g_demEventStatus[eventIndex];
        *activePtr = g_demEventActive[eventIndex];
        result = E_OK;
    }

    return result;
}

/**
 * @brief 允许 DCM 通过 Dem host facade 读取和报告 DTC。
 * @return E_OK 表示 DTC setting 已置为 enabled。
 */
Std_ReturnType Dem_HostEnableDTCSetting(void)
{
    g_demDtcSettingEnabled = TRUE;
    return E_OK;
}

/**
 * @brief 禁止 DCM 通过 Dem host facade 推进新的 DTC status 更新。
 * @return E_OK 表示 DTC setting 已置为 disabled。
 *
 * 已存在且未被清除的 DTC 仍可通过 0x19 读取；该开关仅冻结后续状态报告。
 */
Std_ReturnType Dem_HostDisableDTCSetting(void)
{
    g_demDtcSettingEnabled = FALSE;
    return E_OK;
}

/**
 * @brief 选择后续 snapshot/extended data 读取所使用的 DTC。
 * @param dtc 24-bit UDS DTC。
 * @return E_OK 表示 DTC 存在且当前可读；E_NOT_OK 表示 DTC 不存在或 inactive。
 */
Std_ReturnType Dem_HostSelectDTC(uint32 dtc)
{
    uint16 eventIndex = 0u;
    Std_ReturnType result = E_NOT_OK;

    g_demSelectedEventIndex = DEM_HOST_NO_SELECTED_EVENT;
    if ((Dem_HostFindEventByDtc(dtc, &eventIndex) == E_OK) &&
        (g_demEventActive[eventIndex] == TRUE)) {
        g_demSelectedEventIndex = eventIndex;
        result = E_OK;
    }

    return result;
}

/**
 * @brief 读取已选择 DTC 的 snapshot 或 extended data。
 * @param recordKind DEM_HOST_RECORD_SNAPSHOT 或 DEM_HOST_RECORD_EXTENDED。
 * @param recordNumber UDS 记录号，必须匹配生成的 snapshot/extended record number。
 * @param dtcPtr 输出 DTC，必须非 NULL_PTR。
 * @param statusPtr 输出 DTC status，必须非 NULL_PTR。
 * @param dataPtr 输出记录数据指针，必须非 NULL_PTR。
 * @param dataLengthPtr 输出记录数据长度，必须非 NULL_PTR。
 * @return E_OK 表示输出有效；E_NOT_OK 表示参数无效、未选择 DTC 或记录类型不支持。
 */
Std_ReturnType Dem_HostGetDTCRecord(
    uint8 recordKind,
    uint8 recordNumber,
    uint32* dtcPtr,
    uint8* statusPtr,
    const uint8** dataPtr,
    uint8* dataLengthPtr)
{
    const Dem_DtcEventType* eventConfig;
    Std_ReturnType result = E_NOT_OK;

    (void)recordNumber;
    if ((dtcPtr != NULL_PTR) &&
        (statusPtr != NULL_PTR) &&
        (dataPtr != NULL_PTR) &&
        (dataLengthPtr != NULL_PTR) &&
        (g_demSelectedEventIndex != DEM_HOST_NO_SELECTED_EVENT) &&
        (g_demSelectedEventIndex < Dem_HostEventCount()) &&
        (g_demRecordCaptured[g_demSelectedEventIndex] == TRUE)) {
        eventConfig = Dem_HostEventConfig(g_demSelectedEventIndex);
        if (eventConfig != NULL_PTR) {
            *dtcPtr = eventConfig->Dtc;
            *statusPtr = g_demEventStatus[g_demSelectedEventIndex];
            if ((recordKind == DEM_HOST_RECORD_SNAPSHOT) &&
                (recordNumber == eventConfig->SnapshotRecordNumber) &&
                (eventConfig->SnapshotLength <= DEM_SNAPSHOT_RECORD_ARRAY_SIZE)) {
                *dataPtr = g_demSnapshotRecordData[g_demSelectedEventIndex];
                *dataLengthPtr = eventConfig->SnapshotLength;
                result = E_OK;
            }
            else if ((recordKind == DEM_HOST_RECORD_EXTENDED) &&
                     (recordNumber == eventConfig->ExtendedRecordNumber) &&
                     (eventConfig->ExtendedLength <= DEM_EXTENDED_RECORD_ARRAY_SIZE)) {
                *dataPtr = g_demExtendedRecordData[g_demSelectedEventIndex];
                *dataLengthPtr = eventConfig->ExtendedLength;
                result = E_OK;
            }
            else {
                /* Unsupported record kind or generated length guard failure. */
            }
        }
    }

    return result;
}

/**
 * @brief 返回生成配置中的 Dem 事件描述，供 host smoke 构造期望响应。
 * @param index active Dem_Config 的 DTC event 索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示索引越界。
 */
const Dem_DtcEventType* Dem_HostGetConfiguredEvent(uint16 index)
{
    return Dem_HostEventConfig(index);
}

/**
 * @brief 选择当前 Dem host runtime 使用的生成配置对象。
 * @param configPtr 生成的 Dem_ConfigType 配置对象，DtcEvents 必须非 NULL_PTR。
 * @return TRUE 表示配置对象已接受；FALSE 表示配置无效且 runtime 不报告任何 event。
 *
 * 该检查只保护 host runtime 的数组边界，不推断真实 Dem 对无效配置的 DET/错误处理。
 */
static boolean Dem_HostSetActiveConfig(const Dem_ConfigType* configPtr)
{
    boolean accepted = FALSE;

    g_demActiveConfigPtr = NULL_PTR;
    if ((configPtr != NULL_PTR) &&
        (configPtr->DtcEvents != NULL_PTR) &&
        (configPtr->DtcEventCount <= DEM_DTC_EVENT_ARRAY_SIZE)) {
        g_demActiveConfigPtr = configPtr;
        accepted = TRUE;
    }

    return accepted;
}

/**
 * @brief 返回 active Dem_Config 中声明的 event 数量。
 * @return 当前配置可访问的 event 数量；配置无效时为 0。
 */
static uint16 Dem_HostEventCount(void)
{
    uint16 eventCount = 0u;

    if ((g_demActiveConfigPtr != NULL_PTR) &&
        (g_demActiveConfigPtr->DtcEvents != NULL_PTR) &&
        (g_demActiveConfigPtr->DtcEventCount <= DEM_DTC_EVENT_ARRAY_SIZE)) {
        eventCount = g_demActiveConfigPtr->DtcEventCount;
    }

    return eventCount;
}

/**
 * @brief 返回 active Dem_Config 中的单个 event 配置。
 * @param eventIndex active 配置内的 event 索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示配置无效或索引越界。
 */
static const Dem_DtcEventType* Dem_HostEventConfig(uint16 eventIndex)
{
    const Dem_DtcEventType* eventConfig = NULL_PTR;

    if ((g_demActiveConfigPtr != NULL_PTR) &&
        (g_demActiveConfigPtr->DtcEvents != NULL_PTR) &&
        (eventIndex < Dem_HostEventCount())) {
        eventConfig = &g_demActiveConfigPtr->DtcEvents[eventIndex];
    }

    return eventConfig;
}

/**
 * @brief 通过 24-bit UDS DTC 查找运行态数组索引。
 * @param dtc UDS DTC 编号。
 * @param eventIndexPtr 输出运行态数组索引，必须非 NULL_PTR。
 * @return E_OK 表示找到匹配 DTC；E_NOT_OK 表示参数无效或 DTC 未配置。
 */
static Std_ReturnType Dem_HostFindEventByDtc(uint32 dtc, uint16* eventIndexPtr)
{
    Std_ReturnType result = E_NOT_OK;

    if (eventIndexPtr != NULL_PTR) {
        uint16 index;

        for (index = 0u; index < Dem_HostEventCount(); index++) {
            const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);

            if ((eventConfig != NULL_PTR) && (eventConfig->Dtc == dtc)) {
                *eventIndexPtr = index;
                result = E_OK;
                break;
            }
        }
    }

    return result;
}

/**
 * @brief 通过生成配置中的 event ID 查找运行态数组索引。
 * @param eventId Dem_Cfg.h 中导出的 DEM_EVENT_* 编号。
 * @param eventIndexPtr 输出运行态数组索引，必须非 NULL_PTR。
 * @return E_OK 表示找到匹配事件；E_NOT_OK 表示参数无效或事件未配置。
 */
static Std_ReturnType Dem_HostFindEventById(uint16 eventId, uint16* eventIndexPtr)
{
    Std_ReturnType result = E_NOT_OK;

    if (eventIndexPtr != NULL_PTR) {
        uint16 index;

        for (index = 0u; index < Dem_HostEventCount(); index++) {
            const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);

            if ((eventConfig != NULL_PTR) && (eventConfig->EventId == eventId)) {
                *eventIndexPtr = index;
                result = E_OK;
                break;
            }
        }
    }

    return result;
}

/**
 * @brief 按 status mask 从 host runtime 中选出首个或最近一个 DTC。
 * @param statusMask UDS DTC status mask；0 表示没有请求任何 status bit。
 * @param mostRecent TRUE 表示按 occurrence order 取最近一次事件。
 * @param dtcPtr 输出 24-bit UDS DTC，必须非 NULL_PTR。
 * @param statusPtr 输出当前 DTC status，必须非 NULL_PTR。
 * @return E_OK 表示找到匹配 DTC；E_NOT_OK 表示参数无效或没有匹配事件。
 *
 * host MVP 只维护事件被注入或去抖达标的相对顺序。first DTC 使用生成
 * 事件表顺序，most recent DTC 使用本文件维护的 occurrence counter。
 */
static Std_ReturnType Dem_HostGetDTCByStatusMask(
    uint8 statusMask,
    boolean mostRecent,
    uint32* dtcPtr,
    uint8* statusPtr)
{
    Std_ReturnType result = E_NOT_OK;

    if ((dtcPtr != NULL_PTR) && (statusPtr != NULL_PTR)) {
        uint16 index;
        uint16 selectedIndex = DEM_HOST_NO_SELECTED_EVENT;
        uint16 selectedOrder = 0u;

        for (index = 0u; index < Dem_HostEventCount(); index++) {
            if (Dem_HostEventMatchesFilter(index, statusMask) == TRUE) {
                if (mostRecent == FALSE) {
                    selectedIndex = index;
                    break;
                }
                if (g_demEventOccurrenceOrder[index] >= selectedOrder) {
                    selectedOrder = g_demEventOccurrenceOrder[index];
                    selectedIndex = index;
                }
            }
        }

        if (selectedIndex != DEM_HOST_NO_SELECTED_EVENT) {
            const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(selectedIndex);

            if (eventConfig != NULL_PTR) {
                *dtcPtr = eventConfig->Dtc;
                *statusPtr = g_demEventStatus[selectedIndex];
                result = E_OK;
            }
        }
    }

    return result;
}

/**
 * @brief 记录单个 event 的 host occurrence 顺序。
 * @param eventIndex active Dem_Config 配置表索引。
 *
 * occurrence order 只服务 0x19 most recent 类 host smoke。计数达到
 * uint16 边界时清空旧顺序再从 1 重新开始，避免 0 被误判为未发生。
 */
static void Dem_HostMarkEventOccurrence(uint16 eventIndex)
{
    if (eventIndex < Dem_HostEventCount()) {
        if (g_demOccurrenceCounter >= 0xFFFEu) {
            uint16 index;

            for (index = 0u; index < DEM_DTC_EVENT_ARRAY_SIZE; index++) {
                g_demEventOccurrenceOrder[index] = 0u;
            }
            g_demOccurrenceCounter = 0u;
        }

        g_demOccurrenceCounter++;
        g_demEventOccurrenceOrder[eventIndex] = g_demOccurrenceCounter;
    }
}

/**
 * @brief 将配置中的 DTC record 复制到 host 运行态缓存。
 * @param eventIndex active Dem_Config 配置表索引。
 *
 * host smoke 把 reportEventFailed 作为 snapshot/extended data 的捕获边界；
 * 直接注入 status 只改变 0x19 reportDTCByStatusMask 可见状态，不制造冻结帧记录。
 */
static void Dem_HostCaptureEventRecords(uint16 eventIndex)
{
    const Dem_DtcEventType* eventConfig;

    if (eventIndex < Dem_HostEventCount()) {
        boolean snapshotReady = TRUE;
        boolean extendedReady = TRUE;

        eventConfig = Dem_HostEventConfig(eventIndex);
        if (eventConfig != NULL_PTR) {
            (void)memset(g_demSnapshotRecordData[eventIndex], 0, sizeof(g_demSnapshotRecordData[eventIndex]));
            (void)memset(g_demExtendedRecordData[eventIndex], 0, sizeof(g_demExtendedRecordData[eventIndex]));
            if (eventConfig->SnapshotLength > DEM_SNAPSHOT_RECORD_ARRAY_SIZE) {
                snapshotReady = FALSE;
            }
            else if (eventConfig->SnapshotLength > 0u) {
                if (eventConfig->SnapshotData != NULL_PTR) {
                    (void)memcpy(
                        g_demSnapshotRecordData[eventIndex],
                        eventConfig->SnapshotData,
                        eventConfig->SnapshotLength);
                }
                else {
                    snapshotReady = FALSE;
                }
            }
            else {
                /* Zero-length snapshot record is a valid captured empty record. */
            }
            if (eventConfig->ExtendedLength > DEM_EXTENDED_RECORD_ARRAY_SIZE) {
                extendedReady = FALSE;
            }
            else if (eventConfig->ExtendedLength > 0u) {
                if (eventConfig->ExtendedData != NULL_PTR) {
                    (void)memcpy(
                        g_demExtendedRecordData[eventIndex],
                        eventConfig->ExtendedData,
                        eventConfig->ExtendedLength);
                }
                else {
                    extendedReady = FALSE;
                }
            }
            else {
                /* Zero-length extended record is a valid captured empty record. */
            }
            g_demRecordCaptured[eventIndex] =
                ((snapshotReady == TRUE) && (extendedReady == TRUE)) ? TRUE : FALSE;
        }
    }
}

/**
 * @brief 清空指定 event 的 host DTC record 捕获态。
 * @param eventIndex 运行态数组索引，必须小于 DEM_DTC_EVENT_ARRAY_SIZE。
 *
 * clearDTC、inactive status 或无故障初值都会让后续 0x19 snapshot/extended
 * 请求返回 requestOutOfRange，避免读取已经失效的旧冻结帧。
 */
static void Dem_HostInvalidateEventRecords(uint16 eventIndex)
{
    if (eventIndex < DEM_DTC_EVENT_ARRAY_SIZE) {
        g_demRecordCaptured[eventIndex] = FALSE;
        (void)memset(g_demSnapshotRecordData[eventIndex], 0, sizeof(g_demSnapshotRecordData[eventIndex]));
        (void)memset(g_demExtendedRecordData[eventIndex], 0, sizeof(g_demExtendedRecordData[eventIndex]));
    }
}

/**
 * @brief 判断指定 event 是否 active 且满足 0x19 status mask 过滤条件。
 * @param eventIndex 运行态数组索引。
 * @param statusMask UDS DTC status mask；0 表示没有任何 status bit 被请求。
 * @return TRUE 表示该 event 可被 reportDTCByStatusMask 报告。
 */
static boolean Dem_HostEventMatchesFilter(uint16 eventIndex, uint8 statusMask)
{
    boolean matches = FALSE;

    if ((eventIndex < Dem_HostEventCount()) && (g_demEventActive[eventIndex] == TRUE)) {
        matches = ((g_demEventStatus[eventIndex] & statusMask) != 0u) ? TRUE : FALSE;
    }

    return matches;
}

/**
 * @brief 推进配置驱动的 failed debounce 计数。
 * @param eventIndex active Dem_Config 配置表索引。
 * @return TRUE 表示本次 failed 上报已达到生成配置的 FailedDebounceThreshold。
 *
 * 该 helper 只建模连续 failed 上报阈值，给 host smoke 一个可验证的
 * Dem debounce 边界；不推断真实 Dem counter storage 或 aging 策略。
 */
static boolean Dem_HostApplyFailedDebounce(uint16 eventIndex)
{
    boolean debounced = FALSE;

    if (eventIndex < Dem_HostEventCount()) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);

        if (eventConfig != NULL_PTR) {
            if (g_demEventDebounceCount[eventIndex] < eventConfig->FailedDebounceThreshold) {
                g_demEventDebounceCount[eventIndex]++;
            }
            if (g_demEventDebounceCount[eventIndex] >= eventConfig->FailedDebounceThreshold) {
                debounced = TRUE;
            }
        }
    }

    return debounced;
}

/**
 * @brief 按生成配置推进 pass 后的简化 aging 计数。
 *
 * 仅当 event 已 pass、无 pending/testFailed 且仍有 confirmedDTC 时计数；
 * 达到 AgingThreshold 后只清 confirmedDTC，testFailedSinceLastClear 仍需
 * 0x14 clearDTC 清除。AgingThreshold 为 0 表示本 host 边界关闭 aging。
 */
static void Dem_HostAgePassedEvents(void)
{
    uint16 index;

    for (index = 0u; index < Dem_HostEventCount(); index++) {
        const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(index);
        uint8 status = g_demEventStatus[index];
        boolean agingCandidate =
            ((eventConfig != NULL_PTR) &&
             (eventConfig->AgingThreshold > 0u) &&
             ((status & DEM_HOST_STATUS_CONFIRMED_DTC) != 0u) &&
             ((status & (DEM_HOST_STATUS_TEST_FAILED | DEM_HOST_STATUS_PENDING_DTC)) == 0u))
                ? TRUE
                : FALSE;

        if (agingCandidate == TRUE) {
            if (g_demEventAgingCount[index] < eventConfig->AgingThreshold) {
                g_demEventAgingCount[index]++;
            }
            if (g_demEventAgingCount[index] >= eventConfig->AgingThreshold) {
                g_demEventStatus[index] &= (uint8)(~DEM_HOST_STATUS_CONFIRMED_DTC);
                g_demEventActive[index] = (g_demEventStatus[index] != 0u) ? TRUE : FALSE;
                if (g_demEventActive[index] == FALSE) {
                    g_demEventOccurrenceOrder[index] = 0u;
                    Dem_HostInvalidateEventRecords(index);
                }
                Dem_HostPersistEventMemory(index);
            }
            else {
                Dem_HostPersistEventMemory(index);
            }
        }
        else {
            g_demEventAgingCount[index] = 0u;
        }
    }
}

/**
 * @brief 从显式绑定的 NvM block 恢复单个 event 的 host 可见状态。
 * @param eventIndex active Dem_Config 配置表索引。
 *
 * 记录格式由本 host facade 固定为 marker、status、active 和简化生命周期计数。
 * 未写入 marker 时沿用生成配置默认值；计数器按生成门限限幅，避免损坏的 NvM
 * 数据把 host 运行态推到配置边界之外。
 */
static void Dem_HostRestoreEventMemory(uint16 eventIndex)
{
    const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);
    uint8 record[DEM_HOST_EVENT_MEMORY_STORAGE_LENGTH];

    if ((eventConfig != NULL_PTR) &&
        (eventConfig->EventMemoryEnabled == TRUE)) {
        (void)memset(record, 0, sizeof(record));
        if (NvM_ReadBlock(eventConfig->EventMemoryBlockId, record) == E_OK) {
            NvM_MainFunction();
            if (record[DEM_HOST_EVENT_MEMORY_OFFSET_MARKER] == DEM_HOST_EVENT_MEMORY_MARKER) {
                g_demEventStatus[eventIndex] = record[DEM_HOST_EVENT_MEMORY_OFFSET_STATUS];
                g_demEventActive[eventIndex] =
                    ((record[DEM_HOST_EVENT_MEMORY_OFFSET_ACTIVE] != 0u) &&
                     (g_demEventStatus[eventIndex] != 0u))
                        ? TRUE
                        : FALSE;
                g_demEventDebounceCount[eventIndex] = Dem_HostLimitCounter(
                    record[DEM_HOST_EVENT_MEMORY_OFFSET_DEBOUNCE],
                    eventConfig->FailedDebounceThreshold);
                g_demEventFailedCount[eventIndex] = Dem_HostLimitCounter(
                    record[DEM_HOST_EVENT_MEMORY_OFFSET_FAILED],
                    eventConfig->ConfirmationThreshold);
                g_demEventAgingCount[eventIndex] = Dem_HostLimitCounter(
                    record[DEM_HOST_EVENT_MEMORY_OFFSET_AGING],
                    eventConfig->AgingThreshold);
                if ((g_demEventActive[eventIndex] == TRUE) && (g_demEventStatus[eventIndex] != 0u)) {
                    Dem_HostMarkEventOccurrence(eventIndex);
                    Dem_HostCaptureEventRecords(eventIndex);
                }
                else {
                    g_demEventOccurrenceOrder[eventIndex] = 0u;
                    Dem_HostInvalidateEventRecords(eventIndex);
                }
            }
        }
    }
}

/**
 * @brief 把单个 event 的 host 可见状态写入显式绑定的 NvM block。
 * @param eventIndex active Dem_Config 配置表索引。
 *
 * host smoke 持久化 Dcm 可观测 status/active 及简化 debounce、failed、aging
 * 计数，用来验证 reset 后 lifecycle 能按生成门限继续推进。该记录仍不是完整
 * AUTOSAR Dem event memory。
 */
static void Dem_HostPersistEventMemory(uint16 eventIndex)
{
    const Dem_DtcEventType* eventConfig = Dem_HostEventConfig(eventIndex);
    uint8 record[DEM_HOST_EVENT_MEMORY_STORAGE_LENGTH];

    if ((eventConfig != NULL_PTR) &&
        (eventConfig->EventMemoryEnabled == TRUE)) {
        (void)memset(record, 0, sizeof(record));
        record[DEM_HOST_EVENT_MEMORY_OFFSET_MARKER] = DEM_HOST_EVENT_MEMORY_MARKER;
        record[DEM_HOST_EVENT_MEMORY_OFFSET_STATUS] = g_demEventStatus[eventIndex];
        record[DEM_HOST_EVENT_MEMORY_OFFSET_ACTIVE] = (g_demEventActive[eventIndex] == TRUE) ? 1u : 0u;
        record[DEM_HOST_EVENT_MEMORY_OFFSET_DEBOUNCE] = g_demEventDebounceCount[eventIndex];
        record[DEM_HOST_EVENT_MEMORY_OFFSET_FAILED] = g_demEventFailedCount[eventIndex];
        record[DEM_HOST_EVENT_MEMORY_OFFSET_AGING] = g_demEventAgingCount[eventIndex];
        if (NvM_WriteBlock(eventConfig->EventMemoryBlockId, record) == E_OK) {
            NvM_MainFunction();
        }
    }
}

/**
 * @brief 从配置或直接注入的 DTC status 推导简化确认计数。
 * @param status UDS DTC status byte。
 * @param active TRUE 表示 event 参与运行态报告。
 * @param confirmationThreshold 生成配置中的 confirmedDTC 门限，必须大于 0。
 * @return 0 表示无失败历史；1 表示未确认失败；阈值表示已确认。
 *
 * 该映射只用于保持 facade 内部计数与对外 status 一致，不推断完整
 * operation cycle 状态。
 */
static uint8 Dem_HostGetFailedCountFromStatus(uint8 status, boolean active, uint8 confirmationThreshold)
{
    uint8 failedCount = 0u;

    if ((active == TRUE) && (status != 0u)) {
        if ((status & DEM_HOST_STATUS_CONFIRMED_DTC) != 0u) {
            failedCount = confirmationThreshold;
        }
        else if ((status & (DEM_HOST_STATUS_TEST_FAILED | DEM_HOST_STATUS_PENDING_DTC)) != 0u) {
            failedCount = 1u;
        }
        else {
            /* Other status bits keep the simplified failure counter at zero. */
        }
    }

    return failedCount;
}

/**
 * @brief 将 NvM 中恢复的简化计数限制到生成门限内。
 * @param counter NvM 记录中的计数值。
 * @param limit 生成配置给出的计数上限；0 表示该计数功能关闭。
 * @return 限幅后的计数值。
 */
static uint8 Dem_HostLimitCounter(uint8 counter, uint8 limit)
{
    uint8 limitedCounter = counter;

    if (limit == 0u) {
        limitedCounter = 0u;
    }
    else if (limitedCounter > limit) {
        limitedCounter = limit;
    }
    else {
        /* Counter already fits the generated threshold. */
    }

    return limitedCounter;
}

/**
 * @brief 重置所有配置 event 的简化 failure/debounce 计数。
 *
 * 该 helper 只影响 host facade 的 failed debounce 与 confirmedDTC
 * 门限判断，不修改 aging 计数、现有 status、active 或已选择 DTC 记录。
 */
static void Dem_HostResetFailureCounters(void)
{
    uint16 index;

    for (index = 0u; index < Dem_HostEventCount(); index++) {
        g_demEventDebounceCount[index] = 0u;
        g_demEventFailedCount[index] = 0u;
    }
}
