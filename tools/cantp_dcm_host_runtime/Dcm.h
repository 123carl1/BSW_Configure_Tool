/**
 * @file Dcm.h
 * @brief Dcm MVP host runtime 的 TP 回调接口。
 * @version 0.1.0
 * @note 覆盖 0x10、0x11、0x14、0x19、0x22、0x27、0x2E、0x31、0x3E、0x85、0x78 ResponsePending、subfunction suppress positive response 和基础 NRC。
 */

#ifndef DCM_H_
#define DCM_H_

#include "Dcm_Lcfg.h"
#include "ComStack_Types.h"

void Dcm_Init(const Dcm_ConfigType* configPtr);
void Dcm_DeInit(void);
void Dcm_MainFunction(void);
uint8 Dcm_HostCurrentSession(void);
uint8 Dcm_HostCurrentSecurityLevel(void);
Std_ReturnType Dcm_HostGetLastResponseTiming(
    uint16* elapsedTicksPtr,
    uint16* p2ServerTicksPtr,
    uint16* p2StarServerTicksPtr,
    boolean* withinP2Ptr);
boolean Dcm_HostServiceTimingActive(void);
BufReq_ReturnType Dcm_StartOfReception(
    PduIdType id,
    const PduInfoType* info,
    PduLengthType TpSduLength,
    PduLengthType* bufferSizePtr);
BufReq_ReturnType Dcm_CopyRxData(PduIdType id, const PduInfoType* info, PduLengthType* bufferSizePtr);
void Dcm_TpRxIndication(PduIdType id, Std_ReturnType result);
BufReq_ReturnType Dcm_CopyTxData(
    PduIdType id,
    const PduInfoType* info,
    const RetryInfoType* retry,
    PduLengthType* availableDataPtr);
void Dcm_TpTxConfirmation(PduIdType id, Std_ReturnType result);

#endif /* DCM_H_ */
