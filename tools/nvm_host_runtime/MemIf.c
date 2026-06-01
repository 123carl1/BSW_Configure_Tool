/**
 * @file MemIf.c
 * @brief MemIf MVP host runtime，转发单 Fee 设备的存储访问。
 * @version 0.1.0
 * @note MemIf 不维护队列和 block 状态，最终 job 结果由底层 Fee mock 提供。
 */

#include "MemIf.h"
#include "Fee.h"

static uint16 g_memifReadCount;
static uint16 g_memifWriteCount;

static boolean MemIf_HostIsFeeDevice(MemIf_DeviceIndexType deviceIndex);

static boolean MemIf_HostIsFeeDevice(MemIf_DeviceIndexType deviceIndex)
{
    return (deviceIndex == MEMIF_DEVICE_INDEX_FEE) || (deviceIndex == MEMIF_BROADCAST_ID);
}

void MemIf_HostInit(void)
{
    Fee_Init(&Fee_Config);
}

Std_ReturnType MemIf_Read(
    MemIf_DeviceIndexType DeviceIndex,
    uint16 BlockNumber,
    uint16 BlockOffset,
    uint8* DataBufferPtr,
    uint16 Length)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return E_NOT_OK;
    }
    g_memifReadCount++;
    return Fee_Read(BlockNumber, BlockOffset, DataBufferPtr, Length);
}

Std_ReturnType MemIf_Write(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber, const uint8* DataBufferPtr)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return E_NOT_OK;
    }
    g_memifWriteCount++;
    return Fee_Write(BlockNumber, DataBufferPtr);
}

void MemIf_Cancel(MemIf_DeviceIndexType DeviceIndex)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == TRUE) {
        Fee_Cancel();
    }
}

MemIf_StatusType MemIf_GetStatus(MemIf_DeviceIndexType DeviceIndex)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return MEMIF_UNINIT;
    }
    return Fee_GetStatus();
}

MemIf_JobResultType MemIf_GetJobResult(MemIf_DeviceIndexType DeviceIndex)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return MEMIF_JOB_FAILED;
    }
    return Fee_GetJobResult();
}

Std_ReturnType MemIf_InvalidateBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return E_NOT_OK;
    }
    return Fee_InvalidateBlock(BlockNumber);
}

Std_ReturnType MemIf_EraseImmediateBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == FALSE) {
        return E_NOT_OK;
    }
    return Fee_EraseImmediateBlock(BlockNumber);
}

void MemIf_HostMainFunction(void)
{
    Fee_MainFunction();
}

void MemIf_HostResetRuntime(void)
{
    Fee_HostResetRuntime();
}

void MemIf_HostCorruptBlock(MemIf_DeviceIndexType DeviceIndex, uint16 BlockNumber)
{
    if (MemIf_HostIsFeeDevice(DeviceIndex) == TRUE) {
        Fee_HostCorruptBlock(BlockNumber);
    }
}

uint16 MemIf_HostReadCount(void)
{
    return g_memifReadCount;
}

uint16 MemIf_HostWriteCount(void)
{
    return g_memifWriteCount;
}
