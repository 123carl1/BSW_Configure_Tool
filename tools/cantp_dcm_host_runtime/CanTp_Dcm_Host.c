/**
 * @file CanTp_Dcm_Host.c
 * @brief CanTp + PduR TP + Dcm MVP host runtime。
 * @version 0.1.0
 * @note 用内存中的 CAN frame 和 NvM host runtime 验证最小 UDS 诊断链路。
 */

#define PDUR_HOST_RUNTIME_OWNS_TP_BRIDGE

#include "CanTp.h"
#include "Dcm.h"
#include "Dem.h"
#include "Dcm_SecurityAlgo.h"
#include "EcuM.h"
#include "NvM.h"
#include "PduR_CanTp.h"
#include "PduR_Dcm.h"

#include <string.h>

#define CANTP_HOST_CAN_FRAME_LENGTH 8u
#define CANTP_HOST_PCI_TYPE_SF 0x00u
#define CANTP_HOST_PCI_TYPE_FF 0x10u
#define CANTP_HOST_PCI_TYPE_CF 0x20u
#define CANTP_HOST_PCI_TYPE_FC 0x30u
#define CANTP_HOST_PCI_TYPE_MASK 0xF0u
#define CANTP_HOST_PCI_LENGTH_MASK 0x0Fu
#define CANTP_HOST_FLOW_STATUS_CTS 0x00u
#define CANTP_HOST_FLOW_STATUS_WAIT 0x01u
#define CANTP_HOST_FLOW_STATUS_OVFLW 0x02u
#define CANTP_HOST_FLOW_STATUS_MASK 0x0Fu
#define CANTP_HOST_RESPONSE_BUFFER_LENGTH CANTP_MAX_PAYLOAD_LENGTH
#define DCM_HOST_MAX_RESPONSE_LENGTH CANTP_MAX_PAYLOAD_LENGTH
#define DCM_HOST_SUPPRESS_POSITIVE_RESPONSE_BIT 0x80u
#define DCM_HOST_SUBFUNCTION_MASK 0x7Fu

static uint8 g_cantpRxBuffer[CANTP_MAX_PAYLOAD_LENGTH];
static PduLengthType g_cantpRxLength;
static PduLengthType g_cantpRxOffset;
static uint8 g_cantpExpectedSequence;
static uint16 g_cantpNCrTicksRemaining;
static boolean g_cantpReceiving;
static boolean g_cantpSawFlowControl;
static boolean g_cantpSawFlowControlWait;
static boolean g_cantpSawFlowControlOverflow;
static boolean g_cantpSawRouteError;
static boolean g_cantpSawTimeout;
static uint8 g_cantpResponse[CANTP_HOST_RESPONSE_BUFFER_LENGTH];
static PduLengthType g_cantpResponseLength;
static uint8 g_cantpTxPayload[CANTP_HOST_RESPONSE_BUFFER_LENGTH];
static PduLengthType g_cantpTxLength;
static PduLengthType g_cantpTxOffset;
static PduIdType g_cantpTxNSduId;
static PduLengthType g_cantpTxLastFrameOffset;
static PduLengthType g_cantpTxLastFrameLength;
static uint8 g_cantpTxSequence;
static uint8 g_cantpTxBlockSize;
static uint8 g_cantpTxBlockCounter;
static uint8 g_cantpTxSTminTicks;
static uint8 g_cantpTxSTminTicksRemaining;
static uint16 g_cantpTxNAsTicksRemaining;
static uint16 g_cantpTxNBsTicksRemaining;
static uint16 g_cantpTxNCsTicksRemaining;
static uint16 g_cantpTxFrameCount;
static uint16 g_cantpTxCopyDataCallCount;
static uint16 g_cantpTxRetryCopyDataCallCount;
static boolean g_cantpTxActive;
static boolean g_cantpTxWaitingForCanIfConfirmation;
static boolean g_cantpTxConfirmingConsecutiveFrame;
static boolean g_cantpTxWaitingForFlowControl;
static boolean g_cantpTxCompleted;
static boolean g_cantpTxAborted;
static boolean g_cantpHoldNextTxConfirmation;
static boolean g_cantpRetryNextFailedTxConfirmation;

static uint8 g_dcmRxBuffer[CANTP_MAX_PAYLOAD_LENGTH];
static PduLengthType g_dcmRxLength;
static PduLengthType g_dcmRxOffset;
static uint8 g_dcmTxBuffer[DCM_HOST_MAX_RESPONSE_LENGTH];
static PduLengthType g_dcmTxLength;
static PduLengthType g_dcmTxOffset;
static uint8 g_dcmCurrentSession;
static uint8 g_dcmSecurityLevel;
static uint32 g_dcmSecuritySeed;
static uint8 g_dcmSecurityPendingKeySubFunction;
static boolean g_dcmSecuritySeedValid;
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
static uint8 g_dcmSecurityFailedAttempts[DCM_SECURITY_LEVEL_ARRAY_SIZE];
static uint16 g_dcmSecurityDelayTicksRemaining[DCM_SECURITY_LEVEL_ARRAY_SIZE];
#endif
static uint16 g_dcmS3TickCounter;
static boolean g_dcmServiceTimingActive;
static uint16 g_dcmServiceElapsedTicks;
static uint16 g_dcmP2TicksRemaining;
static uint16 g_dcmP2StarTicksRemaining;
static uint16 g_dcmLastResponseElapsedTicks;
static boolean g_dcmLastResponseWithinP2;
static boolean g_dcmResetRequested;
static uint8 g_dcmResetType;
static boolean g_dcmRoutineStarted;
static const Dcm_RoutineConfigType* g_dcmPendingRoutineConfig;
static uint8 g_dcmPendingRoutineControlType;
static uint16 g_dcmPendingRoutineTicks;
static const Dcm_ConfigType* g_dcmActiveConfigPtr;

static void CanTp_HostStoreResponse(const uint8* data, PduLengthType length);
static Std_ReturnType CanTp_HostStartTransmit(PduIdType nsduId, PduLengthType length);
static Std_ReturnType CanTp_HostHandleFlowControl(const PduInfoType* pduInfoPtr);
static Std_ReturnType CanTp_HostCopyTxSegment(
    uint8* targetPtr,
    PduLengthType length,
    PduLengthType copiedLengthAfterCall,
    const RetryInfoType* retryPtr);
static void CanTp_HostSubmitTxCanFrame(void);
static void CanTp_HostContinueTransmit(void);
static void CanTp_HostEmitConsecutiveFrame(void);
static void CanTp_HostRetryConsecutiveFrame(void);
static void CanTp_HostAfterConsecutiveFrameConfirmed(void);
static void CanTp_HostCompleteTransmit(void);
static void CanTp_HostAbortTransmit(Std_ReturnType result);
static uint8 CanTp_HostSTminToTicks(uint8 stMinMs);
static Std_ReturnType CanTp_HostHandleCompleteRequest(PduLengthType nsduId);
static void Dcm_HostNegativeResponse(uint8 sid, uint8 nrc);
static void Dcm_HostProcessRequest(void);
static boolean Dcm_HostSetActiveConfig(const Dcm_ConfigType* configPtr);
static boolean Dcm_HostTimingConfigIsValid(const Dcm_TimingConfigType* timingConfig);
static const Dcm_DidDescriptorType* Dcm_HostDidConfig(uint16 index);
static const Dcm_SessionConfigType* Dcm_HostSessionConfig(uint16 index);
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
static const Dcm_SecurityLevelConfigType* Dcm_HostSecurityConfig(uint16 index);
#endif
#if (DCM_ROUTINE_COUNT > 0u)
static const Dcm_RoutineConfigType* Dcm_HostRoutineConfig(uint16 index);
#endif
static const Dcm_DidDescriptorType* Dcm_HostFindDid(uint16 did);
static uint8 Dcm_HostCheckDidAccess(const Dcm_DidDescriptorType* didConfig, boolean writeAccess);
static const Dcm_SessionConfigType* Dcm_HostFindSession(uint8 sessionId);
static const Dcm_SecurityLevelConfigType* Dcm_HostFindSecurityBySeed(uint8 subFunction);
static const Dcm_SecurityLevelConfigType* Dcm_HostFindSecurityByKey(uint8 subFunction);
static Std_ReturnType Dcm_HostFindSecurityIndex(const Dcm_SecurityLevelConfigType* securityConfig, uint8* indexPtr);
static const Dcm_RoutineConfigType* Dcm_HostFindRoutine(uint16 routineId);
static uint32 Dcm_HostReadDtcNumber(const uint8* data);
static void Dcm_HostWriteDtcNumber(uint8* data, uint32 dtc);
static uint32 Dcm_HostReadU32(const uint8* data);
static void Dcm_HostWriteU32(uint8* data, uint32 value);
static void Dcm_HostStartServiceTiming(void);
static void Dcm_HostStopServiceTimingOnResponse(void);
static void Dcm_HostCancelServiceTimingWithoutResponse(void);
static void Dcm_HostRefreshS3Timer(void);
static void Dcm_HostClearSecuritySeedState(void);
static void Dcm_HostResetSessionContext(void);
static void Dcm_HostTransmitResponse(void);
static void Dcm_HostTransmitResponsePending(uint8 sid);
static uint8 Dcm_HostSubFunctionValue(uint8 rawSubFunction);
static boolean Dcm_HostSuppressPositiveResponseRequested(uint8 rawSubFunction);
static Std_ReturnType Dcm_HostStartRoutine(const Dcm_RoutineConfigType* routineConfig, uint8 controlType);
static void Dcm_HostCompletePendingRoutine(void);
static void Dcm_HostTickSecurityDelay(void);
static boolean Dcm_HostSecurityDelayActive(uint8 securityIndex);
static void Dcm_HostClearSecurityAttemptState(uint8 securityIndex);
static uint8 Dcm_HostRegisterInvalidSecurityKey(uint8 securityIndex);
static void CanTp_HostResetTransportState(void);
static void CanTp_HostReloadNCrTimer(void);
static void CanTp_HostReloadNAsTimer(void);
static void CanTp_HostReloadNBsTimer(void);
static void CanTp_HostReloadNCsTimer(void);
static boolean CanTp_HostAbortReception(void);
static void Dcm_HostResetRuntimeState(void);

void CanTp_HostReset(void)
{
    CanTp_HostResetTransportState();
    Dcm_Init(&Dcm_Config);
}

/**
 * @brief 释放 CanTp host 的瞬态运行态，不影响 Dcm 侧会话状态。
 *
 * Bsw_System shutdown 会先调用 Dcm_DeInit，再调用 CanTp_DeInit。
 * 这里仅清理 TP 接收/发送缓存和错误标志，便于下一次 Init 重新建链。
 */
void CanTp_DeInit(void)
{
    CanTp_HostResetTransportState();
}

/**
 * @brief 消耗生成配置给出的 CanTp 接收和发送等待预算。
 *
 * FF 后等待 CF 的 N_Cr、FF/CF 下层 TxConfirmation 的 N_As、多帧 Tx 等待
 * FlowControl 的 N_Bs、以及 STmin 后等待发送下一帧 CF 的 N_Cs 都由生成的
 * Bsw_System mainfunction 调度表推进；smoke 只检查 tick 边界，不写死毫秒值。
 */
void CanTp_MainFunction(void)
{
    if ((g_cantpReceiving == TRUE) && (g_cantpNCrTicksRemaining > 0u)) {
        g_cantpNCrTicksRemaining--;
        if (g_cantpNCrTicksRemaining == 0u) {
            g_cantpSawTimeout = TRUE;
            (void)CanTp_HostAbortReception();
        }
    }
    if ((g_cantpTxActive == TRUE) &&
        (g_cantpTxWaitingForCanIfConfirmation == TRUE) &&
        (g_cantpTxNAsTicksRemaining > 0u)) {
        g_cantpTxNAsTicksRemaining--;
        if (g_cantpTxNAsTicksRemaining == 0u) {
            g_cantpSawTimeout = TRUE;
            CanTp_HostAbortTransmit(E_NOT_OK);
        }
    }
    if ((g_cantpTxActive == TRUE) &&
        (g_cantpTxWaitingForCanIfConfirmation == FALSE) &&
        (g_cantpTxWaitingForFlowControl == TRUE) &&
        (g_cantpTxNBsTicksRemaining > 0u)) {
        g_cantpTxNBsTicksRemaining--;
        if (g_cantpTxNBsTicksRemaining == 0u) {
            g_cantpSawTimeout = TRUE;
            CanTp_HostAbortTransmit(E_NOT_OK);
        }
    }
    if ((g_cantpTxActive == TRUE) &&
        (g_cantpTxWaitingForCanIfConfirmation == FALSE) &&
        (g_cantpTxWaitingForFlowControl == FALSE) &&
        (g_cantpTxSTminTicksRemaining > 0u)) {
        g_cantpTxSTminTicksRemaining--;
        if (g_cantpTxSTminTicksRemaining == 0u) {
            g_cantpTxNCsTicksRemaining = 0u;
            CanTp_HostContinueTransmit();
        }
        else if (g_cantpTxNCsTicksRemaining > 0u) {
            g_cantpTxNCsTicksRemaining--;
            if (g_cantpTxNCsTicksRemaining == 0u) {
                g_cantpSawTimeout = TRUE;
                CanTp_HostAbortTransmit(E_NOT_OK);
            }
        }
    }
}

/**
 * @brief 接收单帧或多帧诊断 CAN frame，并通过 PduR TP 路由交给 Dcm。
 * @param RxPduId CanIf 传入的 Rx PDU ID，必须匹配生成的 CanTp RxCanIfPduId。
 * @param PduInfoPtr 指向 8 字节 Classical CAN frame 的数据描述符，指针和数据均需有效。
 * @return E_OK 表示当前 frame 被 host runtime 接收；E_NOT_OK 表示路由、长度或序号校验失败。
 *
 * 多帧接收时，FF 会启动 N_Cr tick 预算，后续 CF 成功到达后重装预算；
 * 超时由 CanTp_MainFunction 通过生成 Bsw_System 调度推进。
 */
Std_ReturnType CanTp_RxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr)
{
    uint8 pciType;
    PduLengthType payloadLength;
    PduInfoType payloadInfo;
    PduLengthType bufferSize = 0u;

    if ((PduInfoPtr == NULL_PTR) || (PduInfoPtr->SduDataPtr == NULL_PTR) || (PduInfoPtr->SduLength != CANTP_HOST_CAN_FRAME_LENGTH)) {
        g_cantpSawRouteError = TRUE;
        return E_NOT_OK;
    }
    if (RxPduId != CanTp_ChannelConfig[0u].RxCanIfPduId) {
        g_cantpSawRouteError = TRUE;
        return E_NOT_OK;
    }

    pciType = PduInfoPtr->SduDataPtr[0u] & CANTP_HOST_PCI_TYPE_MASK;
    if (pciType == CANTP_HOST_PCI_TYPE_SF) {
        payloadLength = (PduLengthType)(PduInfoPtr->SduDataPtr[0u] & CANTP_HOST_PCI_LENGTH_MASK);
        if ((payloadLength == 0u) || (payloadLength > CANTP_SINGLE_FRAME_MAX_PAYLOAD)) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        if (PduR_CanTpStartOfReception(CanTp_ChannelConfig[0u].RxNSduId, NULL_PTR, payloadLength, &bufferSize) != BUFREQ_OK) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        payloadInfo.SduDataPtr = &PduInfoPtr->SduDataPtr[1u];
        payloadInfo.SduLength = payloadLength;
        if (PduR_CanTpCopyRxData(CanTp_ChannelConfig[0u].RxNSduId, &payloadInfo, &bufferSize) != BUFREQ_OK) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        PduR_CanTpRxIndication(CanTp_ChannelConfig[0u].RxNSduId, E_OK);
        return E_OK;
    }

    if (pciType == CANTP_HOST_PCI_TYPE_FF) {
        payloadLength = (PduLengthType)(((PduInfoPtr->SduDataPtr[0u] & CANTP_HOST_PCI_LENGTH_MASK) << 8u) | PduInfoPtr->SduDataPtr[1u]);
        if ((payloadLength <= CANTP_SINGLE_FRAME_MAX_PAYLOAD) || (payloadLength > CANTP_MAX_PAYLOAD_LENGTH)) {
            if (payloadLength > CANTP_MAX_PAYLOAD_LENGTH) {
                g_cantpSawFlowControlOverflow = TRUE;
            }
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        if (PduR_CanTpStartOfReception(CanTp_ChannelConfig[0u].RxNSduId, NULL_PTR, payloadLength, &bufferSize) != BUFREQ_OK) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        payloadInfo.SduDataPtr = &PduInfoPtr->SduDataPtr[2u];
        payloadInfo.SduLength = CANTP_FIRST_FRAME_PAYLOAD;
        if (PduR_CanTpCopyRxData(CanTp_ChannelConfig[0u].RxNSduId, &payloadInfo, &bufferSize) != BUFREQ_OK) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        g_cantpRxLength = payloadLength;
        g_cantpRxOffset = CANTP_FIRST_FRAME_PAYLOAD;
        g_cantpExpectedSequence = 1u;
        g_cantpReceiving = TRUE;
        g_cantpSawFlowControl = TRUE;
        CanTp_HostReloadNCrTimer();
        return E_OK;
    }

    if (pciType == CANTP_HOST_PCI_TYPE_FC) {
        return CanTp_HostHandleFlowControl(PduInfoPtr);
    }

    if ((pciType == CANTP_HOST_PCI_TYPE_CF) && (g_cantpReceiving == TRUE)) {
        PduLengthType remaining = g_cantpRxLength - g_cantpRxOffset;
        PduLengthType copyLength = (remaining > CANTP_CONSECUTIVE_FRAME_PAYLOAD) ? CANTP_CONSECUTIVE_FRAME_PAYLOAD : remaining;
        if ((PduInfoPtr->SduDataPtr[0u] & CANTP_HOST_PCI_LENGTH_MASK) != g_cantpExpectedSequence) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        payloadInfo.SduDataPtr = &PduInfoPtr->SduDataPtr[1u];
        payloadInfo.SduLength = copyLength;
        if (PduR_CanTpCopyRxData(CanTp_ChannelConfig[0u].RxNSduId, &payloadInfo, &bufferSize) != BUFREQ_OK) {
            g_cantpSawRouteError = TRUE;
            return E_NOT_OK;
        }
        g_cantpRxOffset += copyLength;
        g_cantpExpectedSequence = (uint8)((g_cantpExpectedSequence + 1u) & 0x0Fu);
        if (g_cantpRxOffset >= g_cantpRxLength) {
            g_cantpReceiving = FALSE;
            g_cantpNCrTicksRemaining = 0u;
            PduR_CanTpRxIndication(CanTp_ChannelConfig[0u].RxNSduId, E_OK);
        }
        else {
            CanTp_HostReloadNCrTimer();
        }
        return E_OK;
    }

    g_cantpSawRouteError = TRUE;
    return E_NOT_OK;
}

void CanTp_TxConfirmation(PduIdType TxPduId, Std_ReturnType result)
{
    boolean confirmingConsecutiveFrame;

    if ((TxPduId != CanTp_ChannelConfig[0u].TxCanIfPduId) ||
        (g_cantpTxWaitingForCanIfConfirmation == FALSE)) {
        g_cantpSawRouteError = TRUE;
        return;
    }

    confirmingConsecutiveFrame = g_cantpTxConfirmingConsecutiveFrame;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxNAsTicksRemaining = 0u;
    if (result != E_OK) {
        if ((confirmingConsecutiveFrame == TRUE) &&
            (g_cantpRetryNextFailedTxConfirmation == TRUE) &&
            (g_cantpTxActive == TRUE)) {
            g_cantpRetryNextFailedTxConfirmation = FALSE;
            CanTp_HostRetryConsecutiveFrame();
            return;
        }
        CanTp_HostAbortTransmit(E_NOT_OK);
        return;
    }
    if (confirmingConsecutiveFrame == TRUE) {
        CanTp_HostAfterConsecutiveFrameConfirmed();
        return;
    }
    if ((g_cantpTxActive == TRUE) && (g_cantpTxWaitingForFlowControl == TRUE)) {
        CanTp_HostReloadNBsTimer();
    }
}

PduLengthType CanTp_HostReadResponse(uint8* buffer, PduLengthType capacity)
{
    PduLengthType copyLength = g_cantpResponseLength;

    if ((buffer == NULL_PTR) || (capacity == 0u)) {
        return 0u;
    }
    if (copyLength > capacity) {
        copyLength = capacity;
    }
    (void)memcpy(buffer, g_cantpResponse, copyLength);
    return copyLength;
}

uint16 CanTp_HostTxFrameCount(void)
{
    return g_cantpTxFrameCount;
}

uint16 CanTp_HostTxCopyDataCallCount(void)
{
    return g_cantpTxCopyDataCallCount;
}

uint16 CanTp_HostTxRetryCopyDataCallCount(void)
{
    return g_cantpTxRetryCopyDataCallCount;
}

boolean CanTp_HostSawFlowControl(void)
{
    return g_cantpSawFlowControl;
}

boolean CanTp_HostSawRouteError(void)
{
    return g_cantpSawRouteError;
}

boolean CanTp_HostForceWaitFlowControl(void)
{
    g_cantpSawFlowControlWait = TRUE;
    return TRUE;
}

boolean CanTp_HostSawFlowControlWait(void)
{
    return g_cantpSawFlowControlWait;
}

boolean CanTp_HostSawFlowControlOverflow(void)
{
    return g_cantpSawFlowControlOverflow;
}

boolean CanTp_HostTxWaitingForFlowControl(void)
{
    return g_cantpTxWaitingForFlowControl;
}

boolean CanTp_HostHoldNextTxConfirmation(void)
{
    g_cantpHoldNextTxConfirmation = TRUE;
    return TRUE;
}

boolean CanTp_HostRetryNextFailedTxConfirmation(void)
{
    g_cantpRetryNextFailedTxConfirmation = TRUE;
    return TRUE;
}

boolean CanTp_HostTxWaitingForCanIfConfirmation(void)
{
    return g_cantpTxWaitingForCanIfConfirmation;
}

boolean CanTp_HostTxCompleted(void)
{
    return g_cantpTxCompleted;
}

boolean CanTp_HostTxAborted(void)
{
    return g_cantpTxAborted;
}

boolean CanTp_HostForceTimeout(void)
{
    g_cantpSawTimeout = TRUE;
    return CanTp_HostAbortReception();
}

boolean CanTp_HostSawTimeout(void)
{
    return g_cantpSawTimeout;
}

static void CanTp_HostStoreResponse(const uint8* data, PduLengthType length)
{
    if (length > CANTP_HOST_RESPONSE_BUFFER_LENGTH) {
        length = CANTP_HOST_RESPONSE_BUFFER_LENGTH;
    }
    (void)memcpy(g_cantpResponse, data, length);
    g_cantpResponseLength = length;
}

/**
 * @brief 启动一条 DCM 响应的 CanTp 发送侧状态机。
 * @param nsduId DCM 请求发送的 Tx NSduId，用于后续 CopyTxData 回调。
 * @param length DCM 响应 payload 长度，必须落在生成的 MaxPayloadLength 范围内。
 * @return E_OK 表示响应已被 CanTp 接收；E_NOT_OK 表示长度或发送状态不允许。
 *
 * 单帧和多帧发送都通过 PduR_CanTpCopyTxData 取数；多帧只先取 FirstFrame
 * payload 并等待 tester FlowControl，后续 CF 再分段取数。
 */
static Std_ReturnType CanTp_HostStartTransmit(PduIdType nsduId, PduLengthType length)
{
    if ((length == 0u) ||
        (length > CANTP_HOST_RESPONSE_BUFFER_LENGTH) ||
        (g_cantpTxActive == TRUE)) {
        return E_NOT_OK;
    }

    (void)memset(g_cantpResponse, 0, sizeof(g_cantpResponse));
    g_cantpResponseLength = 0u;
    g_cantpTxCompleted = FALSE;
    g_cantpTxAborted = FALSE;
    g_cantpTxFrameCount = 0u;
    g_cantpTxCopyDataCallCount = 0u;
    g_cantpTxRetryCopyDataCallCount = 0u;
    g_cantpTxNAsTicksRemaining = 0u;
    g_cantpTxNBsTicksRemaining = 0u;
    g_cantpTxNCsTicksRemaining = 0u;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxNSduId = nsduId;
    g_cantpTxLength = length;
    g_cantpTxOffset = 0u;
    g_cantpTxLastFrameOffset = 0u;
    g_cantpTxLastFrameLength = 0u;

    if (length <= CANTP_SINGLE_FRAME_MAX_PAYLOAD) {
        if (CanTp_HostCopyTxSegment(g_cantpResponse, length, length, NULL_PTR) != E_OK) {
            return E_NOT_OK;
        }
        g_cantpResponseLength = length;
        g_cantpTxFrameCount = 1u;
        g_cantpTxCompleted = TRUE;
        PduR_CanTpTxConfirmation(CanTp_ChannelConfig[0u].TxNSduId, E_OK);
        return E_OK;
    }

    if (CanTp_HostCopyTxSegment(
            g_cantpTxPayload,
            CANTP_FIRST_FRAME_PAYLOAD,
            CANTP_FIRST_FRAME_PAYLOAD,
            NULL_PTR) != E_OK) {
        return E_NOT_OK;
    }
    g_cantpTxOffset = CANTP_FIRST_FRAME_PAYLOAD;
    g_cantpTxSequence = 1u;
    g_cantpTxBlockSize = 0u;
    g_cantpTxBlockCounter = 0u;
    g_cantpTxSTminTicks = 0u;
    g_cantpTxSTminTicksRemaining = 0u;
    g_cantpTxNAsTicksRemaining = 0u;
    g_cantpTxNCsTicksRemaining = 0u;
    g_cantpTxActive = TRUE;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxWaitingForFlowControl = TRUE;
    g_cantpTxFrameCount = 1u;
    CanTp_HostSubmitTxCanFrame();
    return E_OK;
}

/**
 * @brief 处理 tester 发来的 FlowControl frame，推进或中止当前多帧响应发送。
 * @param pduInfoPtr 8 字节 Classical CAN FlowControl frame，调用方已确认 PDU 路由。
 * @return E_OK 表示 FC 被当前发送状态接受；E_NOT_OK 表示状态或 FlowStatus 非法。
 */
static Std_ReturnType CanTp_HostHandleFlowControl(const PduInfoType* pduInfoPtr)
{
    uint8 flowStatus;

    if ((pduInfoPtr == NULL_PTR) ||
        (pduInfoPtr->SduDataPtr == NULL_PTR) ||
        (g_cantpTxActive == FALSE) ||
        (g_cantpTxWaitingForFlowControl == FALSE)) {
        g_cantpSawRouteError = TRUE;
        return E_NOT_OK;
    }

    flowStatus = pduInfoPtr->SduDataPtr[0u] & CANTP_HOST_FLOW_STATUS_MASK;
    if (flowStatus == CANTP_HOST_FLOW_STATUS_CTS) {
        g_cantpSawFlowControl = TRUE;
        g_cantpTxBlockSize = pduInfoPtr->SduDataPtr[1u];
        g_cantpTxBlockCounter = 0u;
        g_cantpTxSTminTicks = CanTp_HostSTminToTicks(pduInfoPtr->SduDataPtr[2u]);
        g_cantpTxSTminTicksRemaining = g_cantpTxSTminTicks;
        g_cantpTxWaitingForFlowControl = FALSE;
        g_cantpTxNBsTicksRemaining = 0u;
        if (g_cantpTxSTminTicksRemaining == 0u) {
            g_cantpTxNCsTicksRemaining = 0u;
            CanTp_HostContinueTransmit();
        }
        else {
            CanTp_HostReloadNCsTimer();
        }
        return E_OK;
    }
    if (flowStatus == CANTP_HOST_FLOW_STATUS_WAIT) {
        g_cantpSawFlowControlWait = TRUE;
        CanTp_HostReloadNBsTimer();
        return E_OK;
    }
    if (flowStatus == CANTP_HOST_FLOW_STATUS_OVFLW) {
        g_cantpSawFlowControlOverflow = TRUE;
        CanTp_HostAbortTransmit(E_NOT_OK);
        return E_OK;
    }

    g_cantpSawRouteError = TRUE;
    return E_NOT_OK;
}

/**
 * @brief 通过 PduR/Dcm CopyTxData 取一段待发送响应数据。
 * @param targetPtr 存放本段 payload 的 host 缓冲区，必须非 NULL_PTR。
 * @param length 本段需要复制的字节数，必须大于 0。
 * @param copiedLengthAfterCall 本段完成后从响应起点累计已复制的字节数。
 * @param retryPtr 可选 RetryInfo；TP_DATARETRY 时要求 DCM 从指定 offset 重读。
 * @return E_OK 表示本段数据已取到；E_NOT_OK 表示 CopyTxData 或边界检查失败。
 *
 * 该 helper 让 host CanTp 发送路径按 FF/CF 分段向 DCM 拉取数据，而不是在
 * PduR_DcmTransmit 入口整包缓存响应。
 */
static Std_ReturnType CanTp_HostCopyTxSegment(
    uint8* targetPtr,
    PduLengthType length,
    PduLengthType copiedLengthAfterCall,
    const RetryInfoType* retryPtr)
{
    PduInfoType copyInfo;
    PduLengthType availableData = 0u;
    Std_ReturnType result = E_NOT_OK;

    if ((targetPtr != NULL_PTR) &&
        (length > 0u) &&
        (copiedLengthAfterCall >= length) &&
        (copiedLengthAfterCall <= g_cantpTxLength)) {
        copyInfo.SduDataPtr = targetPtr;
        copyInfo.SduLength = length;
        if ((PduR_CanTpCopyTxData(g_cantpTxNSduId, &copyInfo, retryPtr, &availableData) == BUFREQ_OK) &&
            (availableData == (PduLengthType)(g_cantpTxLength - copiedLengthAfterCall))) {
            g_cantpTxCopyDataCallCount++;
            if ((retryPtr != NULL_PTR) && (retryPtr->TpDataState == TP_DATARETRY)) {
                g_cantpTxRetryCopyDataCallCount++;
            }
            result = E_OK;
        }
    }

    return result;
}

/**
 * @brief 提交一个 host CAN Tx frame，并按需要模拟 CanIf TxConfirmation。
 *
 * smoke 默认立即确认下层发送，保持既有无板闭环的同步行为；测试 N_As 时可
 * 先调用 CanTp_HostHoldNextTxConfirmation()，让下一帧保持等待确认状态。
 */
static void CanTp_HostSubmitTxCanFrame(void)
{
    g_cantpTxWaitingForCanIfConfirmation = TRUE;
    CanTp_HostReloadNAsTimer();
    if (g_cantpHoldNextTxConfirmation == TRUE) {
        g_cantpHoldNextTxConfirmation = FALSE;
    }
    else {
        CanTp_TxConfirmation(CanTp_ChannelConfig[0u].TxCanIfPduId, E_OK);
    }
}

/**
 * @brief 在 CTS 后按 BlockSize/STmin 发送 ConsecutiveFrame。
 *
 * 每次只提交一个 CF 给下层确认；确认回来后再决定完成、继续发送、等待 FC
 * 或等待 STmin tick，避免把 CF 全部当作内存内同步发送。
 */
static void CanTp_HostContinueTransmit(void)
{
    if ((g_cantpTxActive == TRUE) &&
        (g_cantpTxWaitingForFlowControl == FALSE) &&
        (g_cantpTxWaitingForCanIfConfirmation == FALSE)) {
        CanTp_HostEmitConsecutiveFrame();
    }
}

/**
 * @brief 发送一个 ConsecutiveFrame 的 host 状态推进。
 *
 * 当前 host 不保存每个 CAN frame 的 8 字节镜像，只推进 offset、SN、block
 * 计数和帧计数；CF 仍需要下层 TxConfirmation 后才能进入下一步状态。
 */
static void CanTp_HostEmitConsecutiveFrame(void)
{
    PduLengthType remaining;
    PduLengthType copyLength;

    if ((g_cantpTxActive == FALSE) || (g_cantpTxOffset >= g_cantpTxLength)) {
        return;
    }

    remaining = g_cantpTxLength - g_cantpTxOffset;
    copyLength = (remaining > CANTP_CONSECUTIVE_FRAME_PAYLOAD) ? CANTP_CONSECUTIVE_FRAME_PAYLOAD : remaining;
    if (CanTp_HostCopyTxSegment(
            &g_cantpTxPayload[g_cantpTxOffset],
            copyLength,
            (PduLengthType)(g_cantpTxOffset + copyLength),
            NULL_PTR) != E_OK) {
        CanTp_HostAbortTransmit(E_NOT_OK);
        return;
    }
    g_cantpTxLastFrameOffset = g_cantpTxOffset;
    g_cantpTxLastFrameLength = copyLength;
    g_cantpTxOffset += copyLength;
    g_cantpTxSequence = (uint8)((g_cantpTxSequence + 1u) & 0x0Fu);
    g_cantpTxBlockCounter++;
    g_cantpTxFrameCount++;
    g_cantpTxConfirmingConsecutiveFrame = TRUE;
    CanTp_HostSubmitTxCanFrame();
}

/**
 * @brief 对刚失败的 ConsecutiveFrame 执行一次 RetryInfo 重读并重提下层发送。
 *
 * 该路径只在 smoke 显式允许下一次失败 retry 时启用；默认 TxConfirmation
 * 失败仍会中止发送，避免把真实下层错误全部静默吞掉。
 */
static void CanTp_HostRetryConsecutiveFrame(void)
{
    RetryInfoType retryInfo;

    retryInfo.TpDataState = TP_DATARETRY;
    retryInfo.TxTpDataCnt = g_cantpTxLastFrameOffset;
    if ((g_cantpTxLastFrameLength == 0u) ||
        (CanTp_HostCopyTxSegment(
            &g_cantpTxPayload[g_cantpTxLastFrameOffset],
            g_cantpTxLastFrameLength,
            (PduLengthType)(g_cantpTxLastFrameOffset + g_cantpTxLastFrameLength),
            &retryInfo) != E_OK)) {
        CanTp_HostAbortTransmit(E_NOT_OK);
        return;
    }

    g_cantpTxFrameCount++;
    g_cantpTxConfirmingConsecutiveFrame = TRUE;
    CanTp_HostSubmitTxCanFrame();
}

/**
 * @brief 处理 CF 下层确认后的发送状态推进。
 *
 * AUTOSAR CanTp 的下一帧发送、BlockSize 等待和 STmin 等待都发生在下层
 * 发送确认之后；host runtime 用该路径证明 CF 不再绕过 N_As。
 */
static void CanTp_HostAfterConsecutiveFrameConfirmed(void)
{
    if (g_cantpTxOffset >= g_cantpTxLength) {
        CanTp_HostCompleteTransmit();
        return;
    }
    if ((g_cantpTxBlockSize > 0u) && (g_cantpTxBlockCounter >= g_cantpTxBlockSize)) {
        g_cantpTxBlockCounter = 0u;
        g_cantpTxWaitingForFlowControl = TRUE;
        CanTp_HostReloadNBsTimer();
        return;
    }
    if (g_cantpTxSTminTicks > 0u) {
        g_cantpTxSTminTicksRemaining = g_cantpTxSTminTicks;
        CanTp_HostReloadNCsTimer();
        return;
    }
    CanTp_HostContinueTransmit();
}

/**
 * @brief 标记当前多帧响应发送完成，并把完整 payload 暴露给 smoke 读取。
 *
 * g_cantpResponse 保存的是 DCM payload，不是 CAN frame；发送帧数由
 * g_cantpTxFrameCount 记录，用于验证 FF/CF 分段边界。
 */
static void CanTp_HostCompleteTransmit(void)
{
    CanTp_HostStoreResponse(g_cantpTxPayload, g_cantpTxLength);
    g_cantpTxActive = FALSE;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxWaitingForFlowControl = FALSE;
    g_cantpTxNAsTicksRemaining = 0u;
    g_cantpTxNBsTicksRemaining = 0u;
    g_cantpTxNCsTicksRemaining = 0u;
    g_cantpTxCompleted = TRUE;
    PduR_CanTpTxConfirmation(CanTp_ChannelConfig[0u].TxNSduId, E_OK);
}

/**
 * @brief 中止当前多帧响应发送并通知 Dcm Tx 失败。
 * @param result 传给 PduR_CanTpTxConfirmation 的结果，通常为 E_NOT_OK。
 *
 * OVFLW FlowControl 会走到这里，确保旧的未完成响应不会被 HostReadResponse
 * 误认为已经发送成功。
 */
static void CanTp_HostAbortTransmit(Std_ReturnType result)
{
    (void)memset(g_cantpTxPayload, 0, sizeof(g_cantpTxPayload));
    g_cantpTxLength = 0u;
    g_cantpTxOffset = 0u;
    g_cantpTxNSduId = 0u;
    g_cantpTxLastFrameOffset = 0u;
    g_cantpTxLastFrameLength = 0u;
    g_cantpTxLastFrameOffset = 0u;
    g_cantpTxLastFrameLength = 0u;
    g_cantpTxSequence = 1u;
    g_cantpTxBlockSize = 0u;
    g_cantpTxBlockCounter = 0u;
    g_cantpTxSTminTicks = 0u;
    g_cantpTxSTminTicksRemaining = 0u;
    g_cantpTxNAsTicksRemaining = 0u;
    g_cantpTxNBsTicksRemaining = 0u;
    g_cantpTxNCsTicksRemaining = 0u;
    g_cantpTxCopyDataCallCount = 0u;
    g_cantpTxRetryCopyDataCallCount = 0u;
    g_cantpTxActive = FALSE;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxWaitingForFlowControl = FALSE;
    g_cantpTxCompleted = FALSE;
    g_cantpTxAborted = TRUE;
    g_cantpRetryNextFailedTxConfirmation = FALSE;
    g_cantpResponseLength = 0u;
    PduR_CanTpTxConfirmation(CanTp_ChannelConfig[0u].TxNSduId, result);
}

/**
 * @brief 将 UDS FlowControl STmin 毫秒值转换为 host CanTp_MainFunction tick。
 * @param stMinMs 0..0x7F 的毫秒 STmin；本 host 不模拟 0xF1..0xF9 微秒编码。
 * @return 至少 1 tick 的调度等待；0 表示无间隔约束。
 */
static uint8 CanTp_HostSTminToTicks(uint8 stMinMs)
{
    uint16 ticks;

    if (stMinMs == 0u) {
        return 0u;
    }
    if (CANTP_MAIN_FUNCTION_PERIOD_MS == 0u) {
        return 1u;
    }

    ticks = (uint16)((stMinMs + CANTP_MAIN_FUNCTION_PERIOD_MS - 1u) / CANTP_MAIN_FUNCTION_PERIOD_MS);
    if (ticks == 0u) {
        ticks = 1u;
    }
    if (ticks > 0xFFu) {
        ticks = 0xFFu;
    }
    return (uint8)ticks;
}

static Std_ReturnType CanTp_HostHandleCompleteRequest(PduLengthType nsduId)
{
    (void)nsduId;
    return E_OK;
}

BufReq_ReturnType PduR_CanTpStartOfReception(
    PduIdType id,
    const PduInfoType* info,
    PduLengthType TpSduLength,
    PduLengthType* bufferSizePtr)
{
    (void)info;
    return Dcm_StartOfReception(id, info, TpSduLength, bufferSizePtr);
}

BufReq_ReturnType PduR_CanTpCopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr)
{
    return Dcm_CopyRxData(id, info, bufferSizePtr);
}

void PduR_CanTpRxIndication(PduIdType id, Std_ReturnType result)
{
    Dcm_TpRxIndication(id, result);
    (void)CanTp_HostHandleCompleteRequest(id);
}

BufReq_ReturnType PduR_CanTpCopyTxData(
    PduIdType id,
    const PduInfoType* info,
    const RetryInfoType* retry,
    PduLengthType* availableDataPtr)
{
    return Dcm_CopyTxData(id, info, retry, availableDataPtr);
}

void PduR_CanTpTxConfirmation(PduIdType id, Std_ReturnType result)
{
    Dcm_TpTxConfirmation(id, result);
}

Std_ReturnType PduR_DcmTransmit(PduIdType id, const PduInfoType* info)
{
    (void)id;
    if ((info == NULL_PTR) || (info->SduDataPtr == NULL_PTR) || (info->SduLength == 0u)) {
        return E_NOT_OK;
    }
    return CanTp_HostStartTransmit(id, info->SduLength);
}

/**
 * @brief 使用生成 Dcm_Config 初始化 DCM host 运行态并开始新的 Dem operation cycle。
 * @param configPtr 生成的 Dcm_ConfigType 配置对象，必须指向有效诊断配置表。
 *
 * Dem 初始化由生成的 EcuM/Bsw_System init stage 负责；这里不能调用
 * Dem_Init()，否则 DCM re-init 会清空已形成的 Dem event/DTC 运行态。
 */
void Dcm_Init(const Dcm_ConfigType* configPtr)
{
    (void)Dcm_HostSetActiveConfig(configPtr);
    Dcm_HostResetRuntimeState();
    Dem_StartOperationCycle();
}

/**
 * @brief 释放 Dcm host 的协议运行态，不触发新的 Dem operation cycle。
 *
 * shutdown 阶段只需要证明 Dcm 侧状态被清理，不代表再次启动 Dem。
 * 因此这里只做 Dcm runtime 清零，不回写或重置 Dem 可见事件状态。
 */
void Dcm_DeInit(void)
{
    Dcm_HostResetRuntimeState();
}

/**
 * @brief 推进 Dcm host 运行态定时器。
 *
 * 无板 host runtime 没有真实 OS tick，本函数由 smoke 按
 * DCM_MAIN_FUNCTION_PERIOD_MS 周期调用，用来验证 P2/P2* 服务计时和
 * S3Server 超时会回到 default session 并重新锁定安全等级；0x11 ECUReset
 * 的延迟动作会锁存到生成 EcuM runtime，再由 Bsw_System 调度帧执行 shutdown。
 */
void Dcm_MainFunction(void)
{
    if (g_dcmResetRequested == TRUE) {
        (void)EcuM_RequestReset(g_dcmResetType);
        Dcm_HostResetSessionContext();
        g_dcmResetRequested = FALSE;
        g_dcmResetType = ECUM_RESET_TYPE_NONE;
        return;
    }
    Dcm_HostTickSecurityDelay();
    if (g_dcmServiceTimingActive == TRUE) {
        g_dcmServiceElapsedTicks++;
        if (g_dcmP2TicksRemaining > 0u) {
            g_dcmP2TicksRemaining--;
        }
        if (g_dcmP2StarTicksRemaining > 0u) {
            g_dcmP2StarTicksRemaining--;
        }
    }
    if (g_dcmPendingRoutineConfig != NULL_PTR) {
        if (g_dcmPendingRoutineTicks > 0u) {
            g_dcmPendingRoutineTicks--;
        }
        if (g_dcmPendingRoutineTicks == 0u) {
            Dcm_HostCompletePendingRoutine();
        }
    }
    if (g_dcmCurrentSession == DCM_SESSION_DEFAULT) {
        return;
    }
    if (g_dcmS3TickCounter > 0u) {
        g_dcmS3TickCounter--;
    }
    if (g_dcmS3TickCounter == 0u) {
        Dcm_HostResetSessionContext();
    }
}

uint8 Dcm_HostCurrentSession(void)
{
    return g_dcmCurrentSession;
}

uint8 Dcm_HostCurrentSecurityLevel(void)
{
    return g_dcmSecurityLevel;
}

/**
 * @brief 读取上一条 DCM 响应的 host timing 观测值。
 * @param elapsedTicksPtr 输出从请求接收到响应发送之间经过的 Dcm_MainFunction tick 数，必须非 NULL_PTR。
 * @param p2ServerTicksPtr 输出生成配置换算得到的 P2Server tick 预算，必须非 NULL_PTR。
 * @param p2StarServerTicksPtr 输出生成配置换算得到的 P2*Server tick 预算，必须非 NULL_PTR。
 * @param withinP2Ptr 输出上一条响应是否在 P2Server 预算内完成，必须非 NULL_PTR。
 * @return E_OK 表示所有输出参数有效；E_NOT_OK 表示参数或 active config 无效。
 */
Std_ReturnType Dcm_HostGetLastResponseTiming(
    uint16* elapsedTicksPtr,
    uint16* p2ServerTicksPtr,
    uint16* p2StarServerTicksPtr,
    boolean* withinP2Ptr)
{
    if ((elapsedTicksPtr == NULL_PTR) ||
        (p2ServerTicksPtr == NULL_PTR) ||
        (p2StarServerTicksPtr == NULL_PTR) ||
        (withinP2Ptr == NULL_PTR) ||
        (g_dcmActiveConfigPtr == NULL_PTR)) {
        return E_NOT_OK;
    }

    *elapsedTicksPtr = g_dcmLastResponseElapsedTicks;
    *p2ServerTicksPtr = g_dcmActiveConfigPtr->Timing.P2ServerTicks;
    *p2StarServerTicksPtr = g_dcmActiveConfigPtr->Timing.P2StarServerTicks;
    *withinP2Ptr = g_dcmLastResponseWithinP2;
    return E_OK;
}

boolean Dcm_HostServiceTimingActive(void)
{
    return g_dcmServiceTimingActive;
}

BufReq_ReturnType Dcm_StartOfReception(
    PduIdType id,
    const PduInfoType* info,
    PduLengthType TpSduLength,
    PduLengthType* bufferSizePtr)
{
    (void)id;
    (void)info;
    if ((TpSduLength == 0u) || (TpSduLength > CANTP_MAX_PAYLOAD_LENGTH) || (bufferSizePtr == NULL_PTR)) {
        return BUFREQ_E_NOT_OK;
    }
    g_dcmRxLength = TpSduLength;
    g_dcmRxOffset = 0u;
    *bufferSizePtr = (PduLengthType)(CANTP_MAX_PAYLOAD_LENGTH - g_dcmRxOffset);
    return BUFREQ_OK;
}

BufReq_ReturnType Dcm_CopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr)
{
    (void)id;
    if ((info == NULL_PTR) || (info->SduDataPtr == NULL_PTR) || (bufferSizePtr == NULL_PTR)) {
        return BUFREQ_E_NOT_OK;
    }
    if ((g_dcmRxOffset + info->SduLength) > g_dcmRxLength) {
        return BUFREQ_E_NOT_OK;
    }
    (void)memcpy(&g_dcmRxBuffer[g_dcmRxOffset], info->SduDataPtr, info->SduLength);
    g_dcmRxOffset += info->SduLength;
    *bufferSizePtr = (PduLengthType)(CANTP_MAX_PAYLOAD_LENGTH - g_dcmRxOffset);
    return BUFREQ_OK;
}

void Dcm_TpRxIndication(PduIdType id, Std_ReturnType result)
{
    (void)id;
    if ((result == E_OK) && (g_dcmRxOffset == g_dcmRxLength)) {
        Dcm_HostStartServiceTiming();
        Dcm_HostProcessRequest();
    }
}

/**
 * @brief 从当前 DCM 响应缓存复制待发送数据，并支持 RetryInfo 触发的回退重读。
 * @param id CanTp Tx NSduId，当前 host runtime 仅保留接口一致性。
 * @param info 目标拷贝缓冲区与长度，指针必须有效且长度不能越过响应边界。
 * @param retry 可选重试信息；TP_DATARETRY 使用 TxTpDataCnt 作为重读 offset。
 * @param availableDataPtr 返回本次拷贝后仍可读取的响应字节数，必须非 NULL_PTR。
 * @return BUFREQ_OK 表示已拷贝；BUFREQ_E_BUSY 表示确认仍 pending；否则表示参数或边界无效。
 */
BufReq_ReturnType Dcm_CopyTxData(
    PduIdType id,
    const PduInfoType* info,
    const RetryInfoType* retry,
    PduLengthType* availableDataPtr)
{
    PduLengthType copyOffset = g_dcmTxOffset;
    BufReq_ReturnType result = BUFREQ_E_NOT_OK;

    (void)id;
    if ((info == NULL_PTR) || (info->SduDataPtr == NULL_PTR) || (availableDataPtr == NULL_PTR)) {
        result = BUFREQ_E_NOT_OK;
    }
    else {
        if (retry != NULL_PTR) {
            if (retry->TpDataState == TP_DATARETRY) {
                copyOffset = retry->TxTpDataCnt;
            }
            else if (retry->TpDataState == TP_CONFPENDING) {
                result = BUFREQ_E_BUSY;
            }
        }
        if (result != BUFREQ_E_BUSY) {
            if ((copyOffset > g_dcmTxLength) || (info->SduLength > (g_dcmTxLength - copyOffset))) {
                result = BUFREQ_E_NOT_OK;
            }
            else {
                /* RetryInfo lets the transport re-read already provided data without rebuilding the DCM response. */
                (void)memcpy(info->SduDataPtr, &g_dcmTxBuffer[copyOffset], info->SduLength);
                g_dcmTxOffset = (PduLengthType)(copyOffset + info->SduLength);
                *availableDataPtr = (PduLengthType)(g_dcmTxLength - g_dcmTxOffset);
                result = BUFREQ_OK;
            }
        }
    }
    return result;
}

void Dcm_TpTxConfirmation(PduIdType id, Std_ReturnType result)
{
    (void)id;
    (void)result;
}

static void Dcm_HostNegativeResponse(uint8 sid, uint8 nrc)
{
    g_dcmTxBuffer[0u] = 0x7Fu;
    g_dcmTxBuffer[1u] = sid;
    g_dcmTxBuffer[2u] = nrc;
    g_dcmTxLength = 3u;
    Dcm_HostTransmitResponse();
}

/**
 * @brief 选择当前 DCM host runtime 使用的生成配置对象。
 * @param configPtr 生成的 Dcm_ConfigType 配置对象，各表指针与 timing 配置必须有效。
 * @return TRUE 表示配置对象已接受；FALSE 表示配置无效且 runtime 不报告任何对象。
 *
 * 该检查只保护 host runtime 的表访问边界，不推断真实 DCM 对无效配置的 DET 策略。
 */
static boolean Dcm_HostSetActiveConfig(const Dcm_ConfigType* configPtr)
{
    boolean accepted = FALSE;

    g_dcmActiveConfigPtr = NULL_PTR;
    if ((configPtr != NULL_PTR) &&
        (configPtr->DidDescriptors != NULL_PTR) &&
        (configPtr->DidCount <= DCM_DID_ARRAY_SIZE) &&
        (configPtr->Sessions != NULL_PTR) &&
        (configPtr->SessionCount <= DCM_SESSION_ARRAY_SIZE) &&
        (configPtr->SecurityLevels != NULL_PTR) &&
        (configPtr->SecurityLevelCount <= DCM_SECURITY_LEVEL_ARRAY_SIZE) &&
        (configPtr->Routines != NULL_PTR) &&
        (configPtr->RoutineCount <= DCM_ROUTINE_ARRAY_SIZE) &&
        (Dcm_HostTimingConfigIsValid(&configPtr->Timing) == TRUE)) {
        g_dcmActiveConfigPtr = configPtr;
        accepted = TRUE;
    }

    return accepted;
}

/**
 * @brief 校验生成 Dcm_Config.Timing 的 host 计时边界。
 * @param timingConfig 指向生成 timing 配置，必须非 NULL_PTR。
 * @return TRUE 表示 P2、P2Star 与 S3 tick/毫秒值可用于 host smoke；FALSE 表示配置无效。
 *
 * 这里不推导 DSL 调度策略，只防止 host runtime 使用零 tick 或倒置的 P2/P2* 窗口。
 */
static boolean Dcm_HostTimingConfigIsValid(const Dcm_TimingConfigType* timingConfig)
{
    boolean valid = FALSE;

    if ((timingConfig != NULL_PTR) &&
        (timingConfig->P2ServerMaxMs > 0u) &&
        (timingConfig->P2StarServerMaxMs >= timingConfig->P2ServerMaxMs) &&
        (timingConfig->P2ServerTicks > 0u) &&
        (timingConfig->P2StarServerTicks >= timingConfig->P2ServerTicks) &&
        (timingConfig->S3ServerTicks > 0u)) {
        valid = TRUE;
    }

    return valid;
}

/**
 * @brief 返回 active Dcm_Config 中的 DID 描述符。
 * @param index DID 描述符索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示配置无效或越界。
 */
static const Dcm_DidDescriptorType* Dcm_HostDidConfig(uint16 index)
{
    const Dcm_DidDescriptorType* didConfig = NULL_PTR;

    if ((g_dcmActiveConfigPtr != NULL_PTR) &&
        (g_dcmActiveConfigPtr->DidDescriptors != NULL_PTR) &&
        (index < g_dcmActiveConfigPtr->DidCount)) {
        didConfig = &g_dcmActiveConfigPtr->DidDescriptors[index];
    }

    return didConfig;
}

/**
 * @brief 返回 active Dcm_Config 中的 session 配置。
 * @param index session 配置索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示配置无效或越界。
 */
static const Dcm_SessionConfigType* Dcm_HostSessionConfig(uint16 index)
{
    const Dcm_SessionConfigType* sessionConfig = NULL_PTR;

    if ((g_dcmActiveConfigPtr != NULL_PTR) &&
        (g_dcmActiveConfigPtr->Sessions != NULL_PTR) &&
        (index < g_dcmActiveConfigPtr->SessionCount)) {
        sessionConfig = &g_dcmActiveConfigPtr->Sessions[index];
    }

    return sessionConfig;
}

/**
 * @brief 返回 active Dcm_Config 中的 security level 配置。
 * @param index security level 配置索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示配置无效或越界。
 */
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
static const Dcm_SecurityLevelConfigType* Dcm_HostSecurityConfig(uint16 index)
{
    const Dcm_SecurityLevelConfigType* securityConfig = NULL_PTR;

    if ((g_dcmActiveConfigPtr != NULL_PTR) &&
        (g_dcmActiveConfigPtr->SecurityLevels != NULL_PTR) &&
        (index < g_dcmActiveConfigPtr->SecurityLevelCount)) {
        securityConfig = &g_dcmActiveConfigPtr->SecurityLevels[index];
    }

    return securityConfig;
}
#endif

/**
 * @brief 返回 active Dcm_Config 中的 routine 配置。
 * @param index routine 配置索引。
 * @return 非 NULL_PTR 表示索引有效；NULL_PTR 表示配置无效或越界。
 */
#if (DCM_ROUTINE_COUNT > 0u)
static const Dcm_RoutineConfigType* Dcm_HostRoutineConfig(uint16 index)
{
    const Dcm_RoutineConfigType* routineConfig = NULL_PTR;

    if ((g_dcmActiveConfigPtr != NULL_PTR) &&
        (g_dcmActiveConfigPtr->Routines != NULL_PTR) &&
        (index < g_dcmActiveConfigPtr->RoutineCount)) {
        routineConfig = &g_dcmActiveConfigPtr->Routines[index];
    }

    return routineConfig;
}
#endif

static const Dcm_DidDescriptorType* Dcm_HostFindDid(uint16 did)
{
    uint16 index;

    for (index = 0u; index < DCM_DID_ARRAY_SIZE; index++) {
        const Dcm_DidDescriptorType* didConfig = Dcm_HostDidConfig(index);

        if (didConfig == NULL_PTR) {
            break;
        }
        if (didConfig->Did == did) {
            return didConfig;
        }
    }
    return NULL_PTR;
}

/**
 * @brief 校验 DID 读写是否满足生成的 session/security 权限。
 * @param didConfig 生成的 DID 描述符，必须非 NULL_PTR。
 * @param writeAccess TRUE 表示校验 0x2E，FALSE 表示校验 0x22。
 * @return 0 表示允许访问；否则返回可直接用于 negative response 的 NRC。
 *
 * read/write 使能、会话门槛和安全等级门槛全部来自 Dcm_Lcfg.c。
 * session 未满足按 requestOutOfRange 处理，安全等级未满足按 securityAccessDenied 处理。
 */
static uint8 Dcm_HostCheckDidAccess(const Dcm_DidDescriptorType* didConfig, boolean writeAccess)
{
    boolean enabled;
    uint8 requiredSession;
    uint8 requiredSecurityLevel;

    if (didConfig == NULL_PTR) {
        return DCM_NRC_REQUEST_OUT_OF_RANGE;
    }

    if (writeAccess == TRUE) {
        enabled = didConfig->WriteEnabled;
        requiredSession = didConfig->WriteSession;
        requiredSecurityLevel = didConfig->WriteSecurityLevel;
    }
    else {
        enabled = didConfig->ReadEnabled;
        requiredSession = didConfig->ReadSession;
        requiredSecurityLevel = didConfig->ReadSecurityLevel;
    }

    if (enabled == FALSE) {
        return DCM_NRC_REQUEST_OUT_OF_RANGE;
    }
    if ((requiredSession != DCM_SESSION_ANY) && (g_dcmCurrentSession != requiredSession)) {
        return DCM_NRC_REQUEST_OUT_OF_RANGE;
    }
    if ((requiredSecurityLevel != DCM_SECURITY_LEVEL_LOCKED) &&
        (g_dcmSecurityLevel != requiredSecurityLevel)) {
        return DCM_NRC_SECURITY_ACCESS_DENIED;
    }

    return 0u;
}

static const Dcm_SessionConfigType* Dcm_HostFindSession(uint8 sessionId)
{
    uint16 index;

    for (index = 0u; index < DCM_SESSION_ARRAY_SIZE; index++) {
        const Dcm_SessionConfigType* sessionConfig = Dcm_HostSessionConfig(index);

        if (sessionConfig == NULL_PTR) {
            break;
        }
        if (sessionConfig->SessionId == sessionId) {
            return sessionConfig;
        }
    }
    return NULL_PTR;
}

static const Dcm_SecurityLevelConfigType* Dcm_HostFindSecurityBySeed(uint8 subFunction)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    uint16 index;

    for (index = 0u; index < DCM_SECURITY_LEVEL_ARRAY_SIZE; index++) {
        const Dcm_SecurityLevelConfigType* securityConfig = Dcm_HostSecurityConfig(index);

        if (securityConfig == NULL_PTR) {
            break;
        }
        if (securityConfig->RequestSeedSubFunction == subFunction) {
            return securityConfig;
        }
    }
#else
    (void)subFunction;
#endif
    return NULL_PTR;
}

static const Dcm_SecurityLevelConfigType* Dcm_HostFindSecurityByKey(uint8 subFunction)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    uint16 index;

    for (index = 0u; index < DCM_SECURITY_LEVEL_ARRAY_SIZE; index++) {
        const Dcm_SecurityLevelConfigType* securityConfig = Dcm_HostSecurityConfig(index);

        if (securityConfig == NULL_PTR) {
            break;
        }
        if (securityConfig->SendKeySubFunction == subFunction) {
            return securityConfig;
        }
    }
#else
    (void)subFunction;
#endif
    return NULL_PTR;
}

/**
 * @brief 将安全等级配置指针映射回生成表下标。
 * @param securityConfig active Dcm_Config 中的 security 配置指针，必须非 NULL_PTR。
 * @param indexPtr 输出表下标，必须非 NULL_PTR。
 * @return E_OK 表示找到匹配项；E_NOT_OK 表示参数无效或配置不属于生成表。
 */
static Std_ReturnType Dcm_HostFindSecurityIndex(const Dcm_SecurityLevelConfigType* securityConfig, uint8* indexPtr)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    uint16 index;

    if ((securityConfig == NULL_PTR) || (indexPtr == NULL_PTR)) {
        return E_NOT_OK;
    }

    for (index = 0u; index < DCM_SECURITY_LEVEL_ARRAY_SIZE; index++) {
        const Dcm_SecurityLevelConfigType* activeSecurityConfig = Dcm_HostSecurityConfig(index);

        if (activeSecurityConfig == NULL_PTR) {
            break;
        }
        if (activeSecurityConfig == securityConfig) {
            *indexPtr = (uint8)index;
            return E_OK;
        }
    }
#else
    (void)securityConfig;
    (void)indexPtr;
#endif
    return E_NOT_OK;
}

static const Dcm_RoutineConfigType* Dcm_HostFindRoutine(uint16 routineId)
{
#if (DCM_ROUTINE_COUNT > 0u)
    uint16 index;

    for (index = 0u; index < DCM_ROUTINE_ARRAY_SIZE; index++) {
        const Dcm_RoutineConfigType* routineConfig = Dcm_HostRoutineConfig(index);

        if (routineConfig == NULL_PTR) {
            break;
        }
        if (routineConfig->RoutineId == routineId) {
            return routineConfig;
        }
    }
#else
    (void)routineId;
#endif
    return NULL_PTR;
}

static uint32 Dcm_HostReadDtcNumber(const uint8* data)
{
    return ((uint32)data[0u] << 16u) | ((uint32)data[1u] << 8u) | (uint32)data[2u];
}

static void Dcm_HostWriteDtcNumber(uint8* data, uint32 dtc)
{
    data[0u] = (uint8)((dtc >> 16u) & 0xFFu);
    data[1u] = (uint8)((dtc >> 8u) & 0xFFu);
    data[2u] = (uint8)(dtc & 0xFFu);
}

static uint32 Dcm_HostReadU32(const uint8* data)
{
    return ((uint32)data[0u] << 24u) | ((uint32)data[1u] << 16u) | ((uint32)data[2u] << 8u) | (uint32)data[3u];
}

static void Dcm_HostWriteU32(uint8* data, uint32 value)
{
    data[0u] = (uint8)((value >> 24u) & 0xFFu);
    data[1u] = (uint8)((value >> 16u) & 0xFFu);
    data[2u] = (uint8)((value >> 8u) & 0xFFu);
    data[3u] = (uint8)(value & 0xFFu);
}

/**
 * @brief 在 TP 完成接收后启动当前 UDS 服务的 P2/P2* host timing 预算。
 *
 * 这里记录的是 host smoke 中的 Dcm_MainFunction tick，不代表目标 ECU 的
 * 真实 OS alarm 或 Dcm DSL 内部调度实现。
 */
static void Dcm_HostStartServiceTiming(void)
{
    g_dcmServiceElapsedTicks = 0u;
    if (g_dcmActiveConfigPtr != NULL_PTR) {
        g_dcmServiceTimingActive = TRUE;
        g_dcmP2TicksRemaining = g_dcmActiveConfigPtr->Timing.P2ServerTicks;
        g_dcmP2StarTicksRemaining = g_dcmActiveConfigPtr->Timing.P2StarServerTicks;
    }
    else {
        g_dcmServiceTimingActive = FALSE;
        g_dcmP2TicksRemaining = 0u;
        g_dcmP2StarTicksRemaining = 0u;
    }
}

/**
 * @brief 在 DCM 响应交给 PduR 前冻结上一条服务的 timing 观测值。
 *
 * P2 判定使用生成的 tick 预算；若服务已经发送 0x78 ResponsePending，
 * 最终响应仍通过本函数冻结完整 elapsed tick，用于验证 P2* 覆盖窗口。
 */
static void Dcm_HostStopServiceTimingOnResponse(void)
{
    if (g_dcmServiceTimingActive == TRUE) {
        g_dcmLastResponseElapsedTicks = g_dcmServiceElapsedTicks;
        g_dcmLastResponseWithinP2 = (g_dcmP2TicksRemaining > 0u) ? TRUE : FALSE;
        g_dcmServiceTimingActive = FALSE;
    }
}

/**
 * @brief 结束不会发出诊断响应的服务 timing。
 *
 * suppress positive response 仍然是一次完整请求；没有 Tx PDU 时只清运行态，
 * 不覆盖上一条真实响应的 P2/P2Star 观测值。
 */
static void Dcm_HostCancelServiceTimingWithoutResponse(void)
{
    g_dcmServiceTimingActive = FALSE;
    g_dcmP2TicksRemaining = 0u;
    g_dcmP2StarTicksRemaining = 0u;
}

/**
 * @brief 返回 UDS subfunction 的实际值，剥离 suppress positive response bit。
 * @param rawSubFunction 请求报文中的原始 subfunction 字节。
 * @return 低 7 bit 的 subfunction 值。
 */
static uint8 Dcm_HostSubFunctionValue(uint8 rawSubFunction)
{
    return (uint8)(rawSubFunction & DCM_HOST_SUBFUNCTION_MASK);
}

/**
 * @brief 判断 UDS subfunction 是否请求 suppress positive response。
 * @param rawSubFunction 请求报文中的原始 subfunction 字节。
 * @return TRUE 表示 bit7 置位且正响应应被抑制。
 */
static boolean Dcm_HostSuppressPositiveResponseRequested(uint8 rawSubFunction)
{
    return ((rawSubFunction & DCM_HOST_SUPPRESS_POSITIVE_RESPONSE_BIT) != 0u) ? TRUE : FALSE;
}

static void Dcm_HostRefreshS3Timer(void)
{
    if ((g_dcmCurrentSession != DCM_SESSION_DEFAULT) && (g_dcmActiveConfigPtr != NULL_PTR)) {
        g_dcmS3TickCounter = g_dcmActiveConfigPtr->Timing.S3ServerTicks;
    }
}

/**
 * @brief 清除当前 SecurityAccess requestSeed 与 sendKey 匹配状态。
 *
 * 会话切换、reset 或成功解锁后都不能让旧 seed 在新的诊断上下文中继续使用。
 */
static void Dcm_HostClearSecuritySeedState(void)
{
    g_dcmSecuritySeed = 0u;
    g_dcmSecurityPendingKeySubFunction = 0u;
    g_dcmSecuritySeedValid = FALSE;
}

static void Dcm_HostResetSessionContext(void)
{
    g_dcmCurrentSession = DCM_SESSION_DEFAULT;
    g_dcmSecurityLevel = DCM_SECURITY_LEVEL_LOCKED;
    Dcm_HostClearSecuritySeedState();
    g_dcmRoutineStarted = FALSE;
    g_dcmPendingRoutineConfig = NULL_PTR;
    g_dcmPendingRoutineControlType = 0u;
    g_dcmPendingRoutineTicks = 0u;
    g_dcmS3TickCounter = 0u;
}

/**
 * @brief 分发一条已由 CanTp 重组完成的 UDS 请求。
 *
 * 该 host runtime 只验证生成配置与 Dcm/CanTp/NvM/Dem 最小边界，
 * Dem 侧通过标准 Dem API 面访问生成事件配置，不代表完整 AUTOSAR Dem 事件存储。
 */
static void Dcm_HostProcessRequest(void)
{
    uint8 sid;
    const Dcm_DidDescriptorType* didConfig;

    sid = g_dcmRxBuffer[0u];
    Dcm_HostRefreshS3Timer();
    if (sid == DCM_UDS_SID_DIAGNOSTIC_SESSION_CONTROL) {
        uint8 subFunction;

        if (g_dcmRxLength != 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = Dcm_HostSubFunctionValue(g_dcmRxBuffer[1u]);
        if (Dcm_HostFindSession(subFunction) == NULL_PTR) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
            return;
        }
        g_dcmCurrentSession = subFunction;
        g_dcmSecurityLevel = DCM_SECURITY_LEVEL_LOCKED;
        Dcm_HostClearSecuritySeedState();
        g_dcmRoutineStarted = FALSE;
        g_dcmPendingRoutineConfig = NULL_PTR;
        g_dcmPendingRoutineControlType = 0u;
        g_dcmPendingRoutineTicks = 0u;
        Dcm_HostRefreshS3Timer();
        if (Dcm_HostSuppressPositiveResponseRequested(g_dcmRxBuffer[1u]) == TRUE) {
            Dcm_HostCancelServiceTimingWithoutResponse();
            return;
        }
        g_dcmTxBuffer[0u] = 0x50u;
        g_dcmTxBuffer[1u] = subFunction;
        g_dcmTxBuffer[2u] = (uint8)((g_dcmActiveConfigPtr->Timing.P2ServerMaxMs >> 8u) & 0xFFu);
        g_dcmTxBuffer[3u] = (uint8)(g_dcmActiveConfigPtr->Timing.P2ServerMaxMs & 0xFFu);
        g_dcmTxBuffer[4u] = (uint8)((g_dcmActiveConfigPtr->Timing.P2StarServerMaxMs >> 8u) & 0xFFu);
        g_dcmTxBuffer[5u] = (uint8)(g_dcmActiveConfigPtr->Timing.P2StarServerMaxMs & 0xFFu);
        g_dcmTxLength = 6u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_TESTER_PRESENT) {
        uint8 subFunction;

        if (g_dcmRxLength != 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = Dcm_HostSubFunctionValue(g_dcmRxBuffer[1u]);
        if (subFunction != 0x00u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
            return;
        }
        if (Dcm_HostSuppressPositiveResponseRequested(g_dcmRxBuffer[1u]) == TRUE) {
            Dcm_HostCancelServiceTimingWithoutResponse();
            return;
        }
        g_dcmTxBuffer[0u] = 0x7Eu;
        g_dcmTxBuffer[1u] = subFunction;
        g_dcmTxLength = 2u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_ECU_RESET) {
        uint8 subFunction;

        if (g_dcmRxLength != 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = Dcm_HostSubFunctionValue(g_dcmRxBuffer[1u]);
        if (subFunction != 0x01u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
            return;
        }
        g_dcmResetRequested = TRUE;
        g_dcmResetType = ECUM_RESET_TYPE_HARD;
        if (Dcm_HostSuppressPositiveResponseRequested(g_dcmRxBuffer[1u]) == TRUE) {
            Dcm_HostCancelServiceTimingWithoutResponse();
            return;
        }
        g_dcmTxBuffer[0u] = 0x51u;
        g_dcmTxBuffer[1u] = subFunction;
        g_dcmTxLength = 2u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_CONTROL_DTC_SETTING) {
        uint8 subFunction;

        if (g_dcmRxLength != 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = Dcm_HostSubFunctionValue(g_dcmRxBuffer[1u]);
        if ((subFunction != 0x01u) && (subFunction != 0x02u)) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
            return;
        }
        if (subFunction == 0x01u) {
            (void)Dem_EnableDTCSetting();
        }
        else {
            (void)Dem_DisableDTCSetting();
        }
        if (Dcm_HostSuppressPositiveResponseRequested(g_dcmRxBuffer[1u]) == TRUE) {
            Dcm_HostCancelServiceTimingWithoutResponse();
            return;
        }
        g_dcmTxBuffer[0u] = 0xC5u;
        g_dcmTxBuffer[1u] = subFunction;
        g_dcmTxLength = 2u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_CLEAR_DIAGNOSTIC_INFORMATION) {
        uint32 groupOfDtc;

        if (g_dcmRxLength != 4u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        groupOfDtc = Dcm_HostReadDtcNumber(&g_dcmRxBuffer[1u]);
        if (Dem_ClearDTCGroup(groupOfDtc) != E_OK) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
            return;
        }
        g_dcmTxBuffer[0u] = 0x54u;
        g_dcmTxLength = 1u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_READ_DTC_INFORMATION) {
        uint8 subFunction;
        uint8 statusMask;
        uint32 responseDtc;
        uint8 responseStatus;

        if (g_dcmRxLength < 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = g_dcmRxBuffer[1u];
        if (subFunction == 0x01u) {
            uint16 responseDtcCount;

            /* 0x19/0x01 只统计当前 Dem filter 可见的 DTC，不直接访问配置表。 */
            if (g_dcmRxLength != 3u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            statusMask = g_dcmRxBuffer[2u];
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            if (Dem_SetDTCFilter(statusMask, FALSE) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            responseDtcCount = 0u;
            while (Dem_GetNextFilteredDTC(&responseDtc, &responseStatus) == E_OK) {
                responseDtcCount++;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmTxBuffer[2u] = responseStatus;
            g_dcmTxBuffer[3u] = DCM_DTC_FORMAT_IDENTIFIER;
            g_dcmTxBuffer[4u] = (uint8)((responseDtcCount >> 8u) & 0xFFu);
            g_dcmTxBuffer[5u] = (uint8)(responseDtcCount & 0xFFu);
            g_dcmTxLength = 6u;
            Dcm_HostTransmitResponse();
            return;
        }
        if (subFunction == 0x02u) {
            if (g_dcmRxLength != 3u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            statusMask = g_dcmRxBuffer[2u];
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            if (Dem_SetDTCFilter(statusMask, FALSE) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            g_dcmTxBuffer[2u] = responseStatus;
            g_dcmTxLength = 3u;
            while (Dem_GetNextFilteredDTC(&responseDtc, &responseStatus) == E_OK) {
                if ((g_dcmTxLength + 4u) > DCM_HOST_MAX_RESPONSE_LENGTH) {
                    Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                    return;
                }
                Dcm_HostWriteDtcNumber(&g_dcmTxBuffer[g_dcmTxLength], responseDtc);
                g_dcmTxBuffer[g_dcmTxLength + 3u] = responseStatus;
                g_dcmTxLength = (PduLengthType)(g_dcmTxLength + 4u);
            }
            Dcm_HostTransmitResponse();
            return;
        }
        if (subFunction == 0x0Au) {
            if (g_dcmRxLength != 2u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            if (Dem_SetDTCFilter(0u, TRUE) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            g_dcmTxBuffer[2u] = responseStatus;
            g_dcmTxLength = 3u;
            while (Dem_GetNextFilteredDTC(&responseDtc, &responseStatus) == E_OK) {
                if ((g_dcmTxLength + 4u) > DCM_HOST_MAX_RESPONSE_LENGTH) {
                    Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                    return;
                }
                Dcm_HostWriteDtcNumber(&g_dcmTxBuffer[g_dcmTxLength], responseDtc);
                g_dcmTxBuffer[g_dcmTxLength + 3u] = responseStatus;
                g_dcmTxLength = (PduLengthType)(g_dcmTxLength + 4u);
            }
            Dcm_HostTransmitResponse();
            return;
        }
        if ((subFunction == 0x0Bu) ||
            (subFunction == 0x0Cu) ||
            (subFunction == 0x0Du) ||
            (subFunction == 0x0Eu)) {
            uint8 selectedDtcStatusMask;

            if (g_dcmRxLength != 2u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            if ((subFunction == 0x0Bu) || (subFunction == 0x0Du)) {
                selectedDtcStatusMask = DEM_STATUS_TEST_FAILED;
            }
            else {
                selectedDtcStatusMask = DEM_STATUS_CONFIRMED_DTC;
            }

            responseDtc = 0u;
            statusMask = 0u;
            if ((subFunction == 0x0Du) || (subFunction == 0x0Eu)) {
                (void)Dem_GetMostRecentDTCByStatusMask(selectedDtcStatusMask, &responseDtc, &statusMask);
            }
            else {
                (void)Dem_GetFirstDTCByStatusMask(selectedDtcStatusMask, &responseDtc, &statusMask);
            }
            if (statusMask == 0u) {
                responseDtc = 0u;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            g_dcmTxBuffer[2u] = responseStatus;
            Dcm_HostWriteDtcNumber(&g_dcmTxBuffer[3u], responseDtc);
            g_dcmTxBuffer[6u] = statusMask;
            g_dcmTxLength = 7u;
            Dcm_HostTransmitResponse();
            return;
        }
        if (subFunction == 0x09u) {
            uint8 severity;
            uint8 functionalUnit;
            uint32 dtc;

            if (g_dcmRxLength != 5u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            dtc = Dcm_HostReadDtcNumber(&g_dcmRxBuffer[2u]);
            if (Dem_GetDTCStatusAvailabilityMask(&responseStatus) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            if (Dem_GetDTCSeverity(dtc, &severity, &functionalUnit, &statusMask) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
                return;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            g_dcmTxBuffer[2u] = responseStatus;
            g_dcmTxBuffer[3u] = severity;
            g_dcmTxBuffer[4u] = functionalUnit;
            Dcm_HostWriteDtcNumber(&g_dcmTxBuffer[5u], dtc);
            g_dcmTxBuffer[8u] = statusMask;
            g_dcmTxLength = 9u;
            Dcm_HostTransmitResponse();
            return;
        }
        if ((subFunction == 0x04u) || (subFunction == 0x06u)) {
            const uint8* recordData;
            uint8 recordLength;
            uint8 recordNumber;
            uint32 dtc;

            if (g_dcmRxLength != 6u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            dtc = Dcm_HostReadDtcNumber(&g_dcmRxBuffer[2u]);
            recordNumber = g_dcmRxBuffer[5u];
            if (Dem_SelectDTC(dtc) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
                return;
            }
            if (Dem_GetDTCRecord(
                    subFunction,
                    recordNumber,
                    &responseDtc,
                    &responseStatus,
                    &recordData,
                    &recordLength) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
                return;
            }
            if ((7u + recordLength) > DCM_HOST_MAX_RESPONSE_LENGTH) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmTxBuffer[0u] = 0x59u;
            g_dcmTxBuffer[1u] = subFunction;
            Dcm_HostWriteDtcNumber(&g_dcmTxBuffer[2u], responseDtc);
            g_dcmTxBuffer[5u] = responseStatus;
            g_dcmTxBuffer[6u] = recordNumber;
            if ((recordData != NULL_PTR) && (recordLength > 0u)) {
                (void)memcpy(&g_dcmTxBuffer[7u], recordData, recordLength);
            }
            g_dcmTxLength = (PduLengthType)(7u + recordLength);
            Dcm_HostTransmitResponse();
            return;
        }
        Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
        return;
    }

    if (sid == DCM_UDS_SID_SECURITY_ACCESS) {
        const Dcm_SecurityLevelConfigType* securityConfig;
        uint8 securityIndex = 0u;
        uint8 subFunction;
        uint32 seed;

        if (g_dcmRxLength < 2u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        subFunction = g_dcmRxBuffer[1u];
        securityConfig = Dcm_HostFindSecurityBySeed(subFunction);
        if (securityConfig != NULL_PTR) {
            if (g_dcmRxLength != 2u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            if ((Dcm_HostFindSecurityIndex(securityConfig, &securityIndex) != E_OK) ||
                (Dcm_HostSecurityDelayActive(securityIndex) == TRUE)) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_REQUIRED_TIME_DELAY_NOT_EXPIRED);
                return;
            }
            if (Dcm_SecurityGenerateSeed(securityConfig, &seed) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmSecuritySeed = seed;
            g_dcmSecurityPendingKeySubFunction = securityConfig->SendKeySubFunction;
            g_dcmSecuritySeedValid = TRUE;
            g_dcmTxBuffer[0u] = 0x67u;
            g_dcmTxBuffer[1u] = subFunction;
            Dcm_HostWriteU32(&g_dcmTxBuffer[2u], seed);
            g_dcmTxLength = 6u;
            Dcm_HostTransmitResponse();
            return;
        }
        securityConfig = Dcm_HostFindSecurityByKey(subFunction);
        if (securityConfig == NULL_PTR) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
            return;
        }
        if (g_dcmRxLength != 6u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        if ((Dcm_HostFindSecurityIndex(securityConfig, &securityIndex) != E_OK) ||
            (Dcm_HostSecurityDelayActive(securityIndex) == TRUE)) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUIRED_TIME_DELAY_NOT_EXPIRED);
            return;
        }
        /* sendKey must follow the matching requestSeed sub-function. */
        if ((g_dcmSecuritySeedValid == FALSE) || (g_dcmSecurityPendingKeySubFunction != subFunction)) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_SEQUENCE_ERROR);
            return;
        }
        if (Dcm_SecurityCompareKey(securityConfig, g_dcmSecuritySeed, Dcm_HostReadU32(&g_dcmRxBuffer[2u])) != E_OK) {
            Dcm_HostNegativeResponse(sid, Dcm_HostRegisterInvalidSecurityKey(securityIndex));
            return;
        }
        Dcm_HostClearSecurityAttemptState(securityIndex);
        g_dcmSecurityLevel = securityConfig->Level;
        Dcm_HostClearSecuritySeedState();
        g_dcmTxBuffer[0u] = 0x67u;
        g_dcmTxBuffer[1u] = subFunction;
        g_dcmTxLength = 2u;
        Dcm_HostTransmitResponse();
        return;
    }

    if (sid == DCM_UDS_SID_ROUTINE_CONTROL) {
        const Dcm_RoutineConfigType* routineConfig;
        uint16 routineId;
        uint8 controlType;

        if (g_dcmRxLength != 4u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        controlType = g_dcmRxBuffer[1u];
        routineId = (uint16)(((uint16)g_dcmRxBuffer[2u] << 8u) | g_dcmRxBuffer[3u]);
        routineConfig = Dcm_HostFindRoutine(routineId);
        if (routineConfig == NULL_PTR) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
            return;
        }
        if (g_dcmCurrentSession != routineConfig->StartSession) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
            return;
        }
        if (g_dcmSecurityLevel != routineConfig->RequiredSecurityLevel) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_SECURITY_ACCESS_DENIED);
            return;
        }
        if (controlType == 0x01u) {
            if (routineConfig->ResponsePendingTicks > 0u) {
                g_dcmPendingRoutineConfig = routineConfig;
                g_dcmPendingRoutineControlType = controlType;
                g_dcmPendingRoutineTicks = routineConfig->ResponsePendingTicks;
                Dcm_HostTransmitResponsePending(sid);
                return;
            }
            if (Dcm_HostStartRoutine(routineConfig, controlType) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            Dcm_HostTransmitResponse();
            return;
        }
        if (controlType == 0x03u) {
            if (g_dcmRoutineStarted == FALSE) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_CONDITIONS_NOT_CORRECT);
                return;
            }
            g_dcmTxBuffer[0u] = 0x71u;
            g_dcmTxBuffer[1u] = controlType;
            g_dcmTxBuffer[2u] = g_dcmRxBuffer[2u];
            g_dcmTxBuffer[3u] = g_dcmRxBuffer[3u];
            g_dcmTxBuffer[4u] = (uint8)((routineConfig->Result >> 8u) & 0xFFu);
            g_dcmTxBuffer[5u] = (uint8)(routineConfig->Result & 0xFFu);
            g_dcmTxLength = 6u;
            Dcm_HostTransmitResponse();
            return;
        }
        Dcm_HostNegativeResponse(sid, DCM_NRC_SUBFUNCTION_NOT_SUPPORTED);
        return;
    }

    if ((sid == DCM_UDS_SID_READ_DATA_BY_IDENTIFIER) || (sid == DCM_UDS_SID_WRITE_DATA_BY_IDENTIFIER)) {
        uint16 did;
        uint8 didAccessNrc;

        if (g_dcmRxLength < 3u) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        did = (uint16)(((uint16)g_dcmRxBuffer[1u] << 8u) | g_dcmRxBuffer[2u]);
        didConfig = Dcm_HostFindDid(did);
        if (didConfig == NULL_PTR) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
            return;
        }
        if (sid == DCM_UDS_SID_READ_DATA_BY_IDENTIFIER) {
            if (g_dcmRxLength != 3u) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
                return;
            }
            didAccessNrc = Dcm_HostCheckDidAccess(didConfig, FALSE);
            if (didAccessNrc != 0u) {
                Dcm_HostNegativeResponse(sid, didAccessNrc);
                return;
            }
            if (NvM_ReadBlock(didConfig->NvmBlockId, NULL_PTR) != E_OK) {
                Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
                return;
            }
            NvM_MainFunction();
            g_dcmTxBuffer[0u] = 0x62u;
            g_dcmTxBuffer[1u] = g_dcmRxBuffer[1u];
            g_dcmTxBuffer[2u] = g_dcmRxBuffer[2u];
            (void)memcpy(&g_dcmTxBuffer[3u], didConfig->RamBlockDataAddress, didConfig->Length);
            g_dcmTxLength = (PduLengthType)(3u + didConfig->Length);
            Dcm_HostTransmitResponse();
            return;
        }
        if (g_dcmRxLength != (PduLengthType)(3u + didConfig->Length)) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_INCORRECT_MESSAGE_LENGTH);
            return;
        }
        didAccessNrc = Dcm_HostCheckDidAccess(didConfig, TRUE);
        if (didAccessNrc != 0u) {
            Dcm_HostNegativeResponse(sid, didAccessNrc);
            return;
        }
        (void)memcpy(didConfig->RamBlockDataAddress, &g_dcmRxBuffer[3u], didConfig->Length);
        if (NvM_WriteBlock(didConfig->NvmBlockId, NULL_PTR) != E_OK) {
            Dcm_HostNegativeResponse(sid, DCM_NRC_REQUEST_OUT_OF_RANGE);
            return;
        }
        NvM_MainFunction();
        g_dcmTxBuffer[0u] = 0x6Eu;
        g_dcmTxBuffer[1u] = g_dcmRxBuffer[1u];
        g_dcmTxBuffer[2u] = g_dcmRxBuffer[2u];
        g_dcmTxLength = 3u;
        Dcm_HostTransmitResponse();
        return;
    }

    Dcm_HostNegativeResponse(sid, DCM_NRC_SERVICE_NOT_SUPPORTED);
}

static void Dcm_HostTransmitResponse(void)
{
    PduInfoType info;

    Dcm_HostStopServiceTimingOnResponse();
    g_dcmTxOffset = 0u;
    info.SduDataPtr = g_dcmTxBuffer;
    info.SduLength = g_dcmTxLength;
    (void)PduR_DcmTransmit(CanTp_ChannelConfig[0u].TxNSduId, &info);
}

/**
 * @brief 发送 0x78 ResponsePending，但保持当前服务 timing 继续运行。
 * @param sid 正在处理的 UDS service id。
 *
 * ResponsePending 是当前请求的中间响应，不能冻结 P2/P2* 观测值；
 * 最终响应仍由 Dcm_HostTransmitResponse 负责停止 timing。
 */
static void Dcm_HostTransmitResponsePending(uint8 sid)
{
    PduInfoType info;

    g_dcmTxBuffer[0u] = 0x7Fu;
    g_dcmTxBuffer[1u] = sid;
    g_dcmTxBuffer[2u] = DCM_NRC_RESPONSE_PENDING;
    g_dcmTxLength = 3u;
    g_dcmTxOffset = 0u;
    info.SduDataPtr = g_dcmTxBuffer;
    info.SduLength = g_dcmTxLength;
    (void)PduR_DcmTransmit(CanTp_ChannelConfig[0u].TxNSduId, &info);
}

/**
 * @brief 执行 RoutineControl StartRoutine 的 host 可观察动作并填充正响应。
 * @param routineConfig 生成的 routine 配置，必须非 NULL_PTR。
 * @param controlType UDS RoutineControl subfunction，目前只传入 startRoutine。
 * @return E_OK 表示 routine 动作完成并已填充响应；E_NOT_OK 表示配置或 NvM 动作失败。
 *
 * 当前 host 只把 bound NvM block 的 WriteAll 作为可验证动作，不模拟真实应用
 * routine 状态机或目标 ECU 的异步执行线程。
 */
static Std_ReturnType Dcm_HostStartRoutine(const Dcm_RoutineConfigType* routineConfig, uint8 controlType)
{
    if (routineConfig == NULL_PTR) {
        return E_NOT_OK;
    }
    if (routineConfig->HasBoundNvmBlock == TRUE) {
        uint16 nvmStep;

        if (NvM_SetRamBlockStatus(routineConfig->BoundNvmBlockId, TRUE) != E_OK) {
            return E_NOT_OK;
        }
        NvM_WriteAll();
        /* WriteAll 每次 MainFunction 只推进一个 block，这里跑完整个生成配置。 */
        for (nvmStep = 0u; nvmStep <= NVM_BLOCK_NUM_ALL; nvmStep++) {
            NvM_MainFunction();
        }
    }
    g_dcmRoutineStarted = TRUE;
    g_dcmTxBuffer[0u] = 0x71u;
    g_dcmTxBuffer[1u] = controlType;
    g_dcmTxBuffer[2u] = (uint8)((routineConfig->RoutineId >> 8u) & 0xFFu);
    g_dcmTxBuffer[3u] = (uint8)(routineConfig->RoutineId & 0xFFu);
    g_dcmTxLength = 4u;
    return E_OK;
}

/**
 * @brief 推进由 ResponsePending 延后的 RoutineControl StartRoutine 完成。
 *
 * 由 Dcm_MainFunction 按生成的 response_pending_ticks 调用。完成时发送最终
 * 0x71 响应；若 host 动作失败，则发送条件不满足 NRC 并清除 pending 状态。
 */
static void Dcm_HostCompletePendingRoutine(void)
{
    const Dcm_RoutineConfigType* routineConfig = g_dcmPendingRoutineConfig;
    uint8 controlType = g_dcmPendingRoutineControlType;

    g_dcmPendingRoutineConfig = NULL_PTR;
    g_dcmPendingRoutineControlType = 0u;
    g_dcmPendingRoutineTicks = 0u;
    if (Dcm_HostStartRoutine(routineConfig, controlType) == E_OK) {
        Dcm_HostTransmitResponse();
    }
    else {
        Dcm_HostNegativeResponse(DCM_UDS_SID_ROUTINE_CONTROL, DCM_NRC_CONDITIONS_NOT_CORRECT);
    }
}

/**
 * @brief 推进 SecurityAccess delay 窗口。
 *
 * 每次 Dcm_MainFunction 调用代表一个由生成调度表触发的 DCM tick；
 * delay 归零时同步释放失败计数，避免 host smoke 用脚本直接清状态。
 */
static void Dcm_HostTickSecurityDelay(void)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    uint16 index;

    for (index = 0u; index < DCM_SECURITY_LEVEL_ARRAY_SIZE; index++) {
        if (Dcm_HostSecurityConfig(index) == NULL_PTR) {
            break;
        }
        if (g_dcmSecurityDelayTicksRemaining[index] > 0u) {
            g_dcmSecurityDelayTicksRemaining[index]--;
            if (g_dcmSecurityDelayTicksRemaining[index] == 0u) {
                g_dcmSecurityFailedAttempts[index] = 0u;
            }
        }
    }
#endif
}

/**
 * @brief 查询指定安全等级是否仍处于 SecurityAccess delay 窗口。
 * @param securityIndex active Dcm_Config 中的安全等级下标。
 * @return TRUE 表示 requestSeed/sendKey 需要返回 requiredTimeDelayNotExpired。
 */
static boolean Dcm_HostSecurityDelayActive(uint8 securityIndex)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    if (Dcm_HostSecurityConfig(securityIndex) == NULL_PTR) {
        return FALSE;
    }
    return (g_dcmSecurityDelayTicksRemaining[securityIndex] > 0u) ? TRUE : FALSE;
#else
    (void)securityIndex;
    return FALSE;
#endif
}

/**
 * @brief 清除指定安全等级的失败计数和 delay 窗口。
 * @param securityIndex active Dcm_Config 中的安全等级下标。
 * @note 成功解锁或 Dcm runtime 重新初始化时调用，不改变当前会话本身。
 */
static void Dcm_HostClearSecurityAttemptState(uint8 securityIndex)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    if (Dcm_HostSecurityConfig(securityIndex) != NULL_PTR) {
        g_dcmSecurityFailedAttempts[securityIndex] = 0u;
        g_dcmSecurityDelayTicksRemaining[securityIndex] = 0u;
    }
#else
    (void)securityIndex;
#endif
}

/**
 * @brief 记录一次 SecurityAccess sendKey 失败并返回对应 NRC。
 * @param securityIndex active Dcm_Config 中的安全等级下标。
 * @return 未达到门限返回 invalidKey；达到门限返回 exceededNumberOfAttempts。
 *
 * 达到门限且配置了 DelayTicks 时，后续 requestSeed/sendKey 需等待 Dcm_MainFunction
 * 周期消耗 delay 窗口；该行为只验证 DCM 到生成安全等级配置的运行态边界。
 */
static uint8 Dcm_HostRegisterInvalidSecurityKey(uint8 securityIndex)
{
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    const Dcm_SecurityLevelConfigType* securityConfig;

    securityConfig = Dcm_HostSecurityConfig(securityIndex);
    if (securityConfig == NULL_PTR) {
        return DCM_NRC_INVALID_KEY;
    }

    if (g_dcmSecurityFailedAttempts[securityIndex] < 0xFFu) {
        g_dcmSecurityFailedAttempts[securityIndex]++;
    }
    if (g_dcmSecurityFailedAttempts[securityIndex] >= securityConfig->MaxAttempts) {
        if (securityConfig->DelayTicks > 0u) {
            g_dcmSecurityDelayTicksRemaining[securityIndex] = securityConfig->DelayTicks;
        }
        Dcm_HostClearSecuritySeedState();
        return DCM_NRC_EXCEEDED_NUMBER_OF_ATTEMPTS;
    }

    return DCM_NRC_INVALID_KEY;
#else
    (void)securityIndex;
    return DCM_NRC_INVALID_KEY;
#endif
}

/**
 * @brief 清空 CanTp host 的接收/发送缓存与错误标志。
 *
 * 该 helper 只处理 TP 侧瞬态状态，不触碰 Dcm 会话、Dem 运行周期或 NvM 数据。
 */
static void CanTp_HostResetTransportState(void)
{
    (void)memset(g_cantpRxBuffer, 0, sizeof(g_cantpRxBuffer));
    (void)memset(g_cantpResponse, 0, sizeof(g_cantpResponse));
    (void)memset(g_cantpTxPayload, 0, sizeof(g_cantpTxPayload));
    g_cantpRxLength = 0u;
    g_cantpRxOffset = 0u;
    g_cantpExpectedSequence = 1u;
    g_cantpNCrTicksRemaining = 0u;
    g_cantpReceiving = FALSE;
    g_cantpSawFlowControl = FALSE;
    g_cantpSawFlowControlWait = FALSE;
    g_cantpSawFlowControlOverflow = FALSE;
    g_cantpSawRouteError = FALSE;
    g_cantpSawTimeout = FALSE;
    g_cantpResponseLength = 0u;
    g_cantpTxLength = 0u;
    g_cantpTxOffset = 0u;
    g_cantpTxNSduId = 0u;
    g_cantpTxSequence = 1u;
    g_cantpTxBlockSize = 0u;
    g_cantpTxBlockCounter = 0u;
    g_cantpTxSTminTicks = 0u;
    g_cantpTxSTminTicksRemaining = 0u;
    g_cantpTxNAsTicksRemaining = 0u;
    g_cantpTxNBsTicksRemaining = 0u;
    g_cantpTxNCsTicksRemaining = 0u;
    g_cantpTxFrameCount = 0u;
    g_cantpTxCopyDataCallCount = 0u;
    g_cantpTxRetryCopyDataCallCount = 0u;
    g_cantpTxActive = FALSE;
    g_cantpTxWaitingForCanIfConfirmation = FALSE;
    g_cantpTxConfirmingConsecutiveFrame = FALSE;
    g_cantpTxWaitingForFlowControl = FALSE;
    g_cantpTxCompleted = FALSE;
    g_cantpTxAborted = FALSE;
    g_cantpHoldNextTxConfirmation = FALSE;
    g_cantpRetryNextFailedTxConfirmation = FALSE;
}

/**
 * @brief 按生成的 N_Cr tick 数重装当前多帧接收等待预算。
 */
static void CanTp_HostReloadNCrTimer(void)
{
    g_cantpNCrTicksRemaining = CANTP_N_CR_TICKS;
}

/**
 * @brief 按生成的 N_As tick 数重装当前 CAN frame 下层确认等待预算。
 */
static void CanTp_HostReloadNAsTimer(void)
{
    g_cantpTxNAsTicksRemaining = CANTP_N_AS_TICKS;
}

/**
 * @brief 按生成的 N_Bs tick 数重装当前多帧发送等待 FC 的预算。
 *
 * FirstFrame 后、FC WAIT 后以及 BlockSize 分块发送完成后都会进入等待 FC
 * 状态；这些等待点共用同一个 N_Bs 超时口径。
 */
static void CanTp_HostReloadNBsTimer(void)
{
    g_cantpTxNBsTicksRemaining = CANTP_N_BS_TICKS;
}

/**
 * @brief 按生成的 N_Cs tick 数重装当前多帧发送等待 CF 的预算。
 *
 * CTS 接收后或上一帧 CF 发出后，若 STmin 要求延迟下一帧 CF，则 N_Cs
 * 防止 host 发送状态机在 STmin 等待中永久挂起。
 */
static void CanTp_HostReloadNCsTimer(void)
{
    g_cantpTxNCsTicksRemaining = CANTP_N_CS_TICKS;
}

/**
 * @brief 中止正在进行的多帧接收并通知 Dcm 当前 TP 接收失败。
 * @return TRUE 表示本次确实从接收中状态退出；FALSE 表示没有正在接收的多帧。
 *
 * route error 与 N_Cr timeout 都复用该路径，保证 Dcm_TpRxIndication 看到
 * E_NOT_OK，而不是把半包数据留在 host 缓冲区。
 */
static boolean CanTp_HostAbortReception(void)
{
    if (g_cantpReceiving == FALSE) {
        return FALSE;
    }
    g_cantpReceiving = FALSE;
    g_cantpNCrTicksRemaining = 0u;
    g_cantpSawRouteError = TRUE;
    PduR_CanTpRxIndication(CanTp_ChannelConfig[0u].RxNSduId, E_NOT_OK);
    return TRUE;
}

/**
 * @brief 清空 Dcm host 的协议运行态，但保留 Dem 侧事件状态。
 *
 * 该 helper 用于 Dcm_Init/Dcm_DeInit 共享的底层复位逻辑；是否启动新的
 * Dem operation cycle 由调用方决定。
 */
static void Dcm_HostResetRuntimeState(void)
{
    uint16 securityIndex;

    (void)memset(g_dcmRxBuffer, 0, sizeof(g_dcmRxBuffer));
    (void)memset(g_dcmTxBuffer, 0, sizeof(g_dcmTxBuffer));
    g_dcmRxLength = 0u;
    g_dcmRxOffset = 0u;
    g_dcmTxLength = 0u;
    g_dcmTxOffset = 0u;
    g_dcmCurrentSession = DCM_SESSION_DEFAULT;
    g_dcmSecurityLevel = DCM_SECURITY_LEVEL_LOCKED;
    Dcm_HostClearSecuritySeedState();
    g_dcmS3TickCounter = 0u;
    g_dcmServiceTimingActive = FALSE;
    g_dcmServiceElapsedTicks = 0u;
    g_dcmP2TicksRemaining = 0u;
    g_dcmP2StarTicksRemaining = 0u;
    g_dcmLastResponseElapsedTicks = 0u;
    g_dcmLastResponseWithinP2 = FALSE;
    g_dcmResetRequested = FALSE;
    g_dcmResetType = ECUM_RESET_TYPE_NONE;
    g_dcmRoutineStarted = FALSE;
    g_dcmPendingRoutineConfig = NULL_PTR;
    g_dcmPendingRoutineControlType = 0u;
    g_dcmPendingRoutineTicks = 0u;
#if (DCM_SECURITY_LEVEL_COUNT > 0u)
    for (securityIndex = 0u; securityIndex < DCM_SECURITY_LEVEL_ARRAY_SIZE; securityIndex++) {
        if (Dcm_HostSecurityConfig(securityIndex) == NULL_PTR) {
            break;
        }
        Dcm_HostClearSecurityAttemptState((uint8)securityIndex);
    }
#else
    (void)securityIndex;
#endif
}
