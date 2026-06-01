/**
 * @file CanTp.h
 * @brief CanTp + Dcm MVP host runtime 的 CanTp 测试接口。
 * @version 0.1.0
 * @note 该文件用于无硬件环境验证诊断链路，不替代量产 CanTp。
 */

#ifndef CANTP_H_
#define CANTP_H_

#include "CanTp_Lcfg.h"

void CanTp_HostReset(void);
void CanTp_DeInit(void);
void CanTp_MainFunction(void);
Std_ReturnType CanTp_RxIndication(PduIdType RxPduId, const PduInfoType* PduInfoPtr);
void CanTp_TxConfirmation(PduIdType TxPduId, Std_ReturnType result);
PduLengthType CanTp_HostReadResponse(uint8* buffer, PduLengthType capacity);
uint16 CanTp_HostTxFrameCount(void);
uint16 CanTp_HostTxCopyDataCallCount(void);
uint16 CanTp_HostTxRetryCopyDataCallCount(void);
boolean CanTp_HostSawFlowControl(void);
boolean CanTp_HostSawRouteError(void);
boolean CanTp_HostForceTimeout(void);
boolean CanTp_HostSawTimeout(void);
boolean CanTp_HostForceWaitFlowControl(void);
boolean CanTp_HostSawFlowControlWait(void);
boolean CanTp_HostSawFlowControlOverflow(void);
boolean CanTp_HostTxWaitingForFlowControl(void);
boolean CanTp_HostHoldNextTxConfirmation(void);
boolean CanTp_HostRetryNextFailedTxConfirmation(void);
boolean CanTp_HostTxWaitingForCanIfConfirmation(void);
boolean CanTp_HostTxCompleted(void);
boolean CanTp_HostTxAborted(void);

#endif /* CANTP_H_ */
