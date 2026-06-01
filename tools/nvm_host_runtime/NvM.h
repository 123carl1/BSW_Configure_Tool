/**
 * @file NvM.h
 * @brief NvM MVP host runtime API 声明。
 * @version 0.1.0
 * @note 该文件用于无硬件环境验证 NvM -> MemIf -> Fee mock 配置，不替代量产 NvM/Fee/Fls 栈。
 */

#ifndef NVM_H_
#define NVM_H_

#include "NvM_Lcfg.h"

void NvM_Init(const NvM_ConfigType* ConfigPtr);
void NvM_DeInit(void);
Std_ReturnType NvM_GetErrorStatus(NvM_BlockIdType BlockId, NvM_RequestResultType* RequestResultPtr);
Std_ReturnType NvM_ReadBlock(NvM_BlockIdType BlockId, void* NvM_DstPtr);
Std_ReturnType NvM_WriteBlock(NvM_BlockIdType BlockId, const void* NvM_SrcPtr);
Std_ReturnType NvM_RestoreBlockDefaults(NvM_BlockIdType BlockId, void* NvM_DestPtr);
Std_ReturnType NvM_SetRamBlockStatus(NvM_BlockIdType BlockId, boolean BlockChanged);
void NvM_ReadAll(void);
void NvM_WriteAll(void);
void NvM_MainFunction(void);

void NvM_HostResetRuntime(void);
void NvM_HostCorruptBlock(NvM_BlockIdType BlockId);
boolean NvM_HostWasInitializedWithGeneratedConfig(void);

#endif /* NVM_H_ */
