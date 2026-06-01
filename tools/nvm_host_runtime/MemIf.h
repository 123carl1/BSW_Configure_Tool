/**
 * @file MemIf.h
 * @brief MemIf host runtime API 声明。
 * @version 0.1.0
 * @note R25-11 公开 API 子集仅做 Fee 单设备转发；Host* API 只用于无硬件 smoke 验证。
 */

#ifndef MEMIF_H_
#define MEMIF_H_

#include "MemIf_Cfg.h"

Std_ReturnType MemIf_Read(
    MemIf_DeviceIndexType DeviceIndex,
    uint16 BlockNumber,
    uint16 BlockOffset,
    uint8* DataBufferPtr,
    uint16 Length);
Std_ReturnType MemIf_Write(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber, const uint8* DataBufferPtr);
void MemIf_Cancel(MemIf_DeviceIndexType DeviceIndex);
MemIf_StatusType MemIf_GetStatus(MemIf_DeviceIndexType DeviceIndex);
MemIf_JobResultType MemIf_GetJobResult(MemIf_DeviceIndexType DeviceIndex);
Std_ReturnType MemIf_InvalidateBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber);
Std_ReturnType MemIf_EraseImmediateBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber);

void MemIf_HostInit(void);
void MemIf_HostMainFunction(void);
void MemIf_HostResetRuntime(void);
void MemIf_HostCorruptBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber);
uint16 MemIf_HostReadCount(void);
uint16 MemIf_HostWriteCount(void);

#endif /* MEMIF_H_ */
