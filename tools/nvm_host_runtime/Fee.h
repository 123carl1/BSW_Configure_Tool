/**
 * @file Fee.h
 * @brief Fee mock host runtime API 声明。
 * @version 0.1.0
 * @note 用于验证 NvM -> MemIf -> Fee 的分层路径，不替代量产 Fee/Fls 栈。
 */

#ifndef FEE_H_
#define FEE_H_

#include "Fee_Lcfg.h"

void Fee_Init(const Fee_ConfigType* ConfigPtr);
Std_ReturnType Fee_Read(uint16 BlockNumber, uint16 BlockOffset, uint8* DataBufferPtr, uint16 Length);
Std_ReturnType Fee_Write(uint16 BlockNumber, const uint8* DataBufferPtr);
void Fee_Cancel(void);
MemIf_StatusType Fee_GetStatus(void);
MemIf_JobResultType Fee_GetJobResult(void);
Std_ReturnType Fee_InvalidateBlock(uint16 BlockNumber);
Std_ReturnType Fee_EraseImmediateBlock(uint16 BlockNumber);
void Fee_MainFunction(void);

void Fee_HostResetRuntime(void);
void Fee_HostCorruptBlock(uint16 BlockNumber);

#endif /* FEE_H_ */
