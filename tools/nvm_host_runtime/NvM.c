/**
 * @file NvM.c
 * @brief NvM MVP host runtime，用 RAM 模拟非易失存储和异步 job。
 * @version 0.1.0
 * @note 覆盖多 block Native 读写、ReadAll/WriteAll、默认值恢复、CRC 损坏检测和 MemIf/Fee mock 后端。
 */

#include "NvM.h"
#include "MemIf.h"

#include <stddef.h>
#include <stdint.h>
#include <string.h>

#if (NVM_BLOCK_NUM_ALL > 0u)
#define NVM_HOST_STORAGE_BLOCKS NVM_BLOCK_NUM_ALL
#else
#define NVM_HOST_STORAGE_BLOCKS 1u
#endif

#if (NVM_MAX_BLOCK_LENGTH > 0u)
#define NVM_HOST_STORAGE_LENGTH NVM_MAX_BLOCK_LENGTH
#else
#define NVM_HOST_STORAGE_LENGTH 1u
#endif

typedef enum
{
    NVM_HOST_JOB_NONE = 0u,
    NVM_HOST_JOB_READ,
    NVM_HOST_JOB_WRITE,
    NVM_HOST_JOB_RESTORE,
    NVM_HOST_JOB_READALL,
    NVM_HOST_JOB_WRITEALL
} NvM_HostJobType;

typedef struct
{
    NvM_HostJobType Type;
    NvM_BlockIdType BlockId;
    uint8* Buffer;
    uint16 MultiIndex;
} NvM_HostJobTypeInfo;

static boolean g_nvmInitialized = FALSE;
static boolean g_nvmInitializedWithGeneratedConfig = FALSE;
static uint32 g_storageCrc[NVM_HOST_STORAGE_BLOCKS];
static NvM_RequestResultType g_status[NVM_HOST_STORAGE_BLOCKS];
static boolean g_ramChanged[NVM_HOST_STORAGE_BLOCKS];
static boolean g_writeOnceDone[NVM_HOST_STORAGE_BLOCKS];
static NvM_HostJobTypeInfo g_job;

static const NvM_BlockDescriptorType* NvM_HostFindBlock(NvM_BlockIdType blockId);
static uint16 NvM_HostBlockIndex(const NvM_BlockDescriptorType* block);
static uint32 NvM_HostCrc(const uint8* data, uint16 length);
static MemIf_JobResultType NvM_HostBackendRead(const NvM_BlockDescriptorType* block, uint8* buffer);
static MemIf_JobResultType NvM_HostBackendWrite(const NvM_BlockDescriptorType* block, const uint8* buffer);
static void NvM_HostLoadDefault(const NvM_BlockDescriptorType* block, NvM_RequestResultType status);
static void NvM_HostCompleteRead(const NvM_BlockDescriptorType* block, uint8* buffer);
static void NvM_HostCompleteWrite(const NvM_BlockDescriptorType* block, const uint8* buffer);
static uint8* NvM_HostResolveJobBuffer(const NvM_BlockDescriptorType* block, uint8* buffer);
static Std_ReturnType NvM_HostStartJob(NvM_HostJobType jobType, NvM_BlockIdType blockId, uint8* buffer);

/**
 * @brief 按 Block ID 查找生成配置中的 block 描述符。
 * @param[in] blockId 生成配置中的 NvM block ID。
 * @return 找到时返回描述符指针，否则返回 NULL_PTR。
 */
static const NvM_BlockDescriptorType* NvM_HostFindBlock(NvM_BlockIdType blockId)
{
    uint16 index;

    for (index = 0u; index < NvM_Config.BlockCount; index++) {
        if (NvM_BlockDescriptor[index].BlockId == blockId) {
            return &NvM_BlockDescriptor[index];
        }
    }
    return NULL_PTR;
}

static uint16 NvM_HostBlockIndex(const NvM_BlockDescriptorType* block)
{
    return (uint16)(block - NvM_BlockDescriptor);
}

/**
 * @brief 计算 host smoke 使用的轻量完整性校验值。
 * @note 这里不模拟 AUTOSAR CRC 配置细节，只用于区分持久化数据是否被破坏。
 */
static uint32 NvM_HostCrc(const uint8* data, uint16 length)
{
    uint16 index;
    uint32 crc = 0x811C9DC5u;

    for (index = 0u; index < length; index++) {
        crc ^= data[index];
        crc *= 16777619u;
    }
    return crc;
}

static MemIf_JobResultType NvM_HostBackendRead(const NvM_BlockDescriptorType* block, uint8* buffer)
{
    if (MemIf_Read(block->MemIfDeviceIndex, block->MemIfBlockNumber, 0u, buffer, block->BlockLength) != E_OK) {
        return MEMIF_JOB_FAILED;
    }
    MemIf_HostMainFunction();
    return MemIf_GetJobResult(block->MemIfDeviceIndex);
}

static MemIf_JobResultType NvM_HostBackendWrite(const NvM_BlockDescriptorType* block, const uint8* buffer)
{
    if (MemIf_Write(block->MemIfDeviceIndex, block->MemIfBlockNumber, buffer) != E_OK) {
        return MEMIF_JOB_FAILED;
    }
    MemIf_HostMainFunction();
    return MemIf_GetJobResult(block->MemIfDeviceIndex);
}

static void NvM_HostLoadDefault(const NvM_BlockDescriptorType* block, NvM_RequestResultType status)
{
    uint16 index = NvM_HostBlockIndex(block);

    (void)memcpy(block->NvmRamBlockDataAddress, block->NvmRomBlockDataAddress, block->BlockLength);
    g_status[index] = status;
    g_ramChanged[index] = TRUE;
}

static void NvM_HostCompleteRead(const NvM_BlockDescriptorType* block, uint8* buffer)
{
    uint16 index = NvM_HostBlockIndex(block);
    MemIf_JobResultType memifResult;

    memifResult = NvM_HostBackendRead(block, buffer);
    if (memifResult == MEMIF_BLOCK_INVALID) {
        (void)memcpy(buffer, block->NvmRomBlockDataAddress, block->BlockLength);
        NvM_HostLoadDefault(block, NVM_REQ_RESTORED_FROM_ROM);
    } else if ((memifResult == MEMIF_JOB_OK) && ((block->UseCrc == FALSE) || (g_storageCrc[index] == NvM_HostCrc(buffer, block->BlockLength)))) {
        (void)memcpy(block->NvmRamBlockDataAddress, buffer, block->BlockLength);
        g_status[index] = NVM_REQ_OK;
        g_ramChanged[index] = FALSE;
    } else {
        (void)memcpy(buffer, block->NvmRomBlockDataAddress, block->BlockLength);
        NvM_HostLoadDefault(block, NVM_REQ_INTEGRITY_FAILED);
    }
}

static void NvM_HostCompleteWrite(const NvM_BlockDescriptorType* block, const uint8* buffer)
{
    uint16 index = NvM_HostBlockIndex(block);
    MemIf_JobResultType memifResult;

    memifResult = NvM_HostBackendWrite(block, buffer);
    if (memifResult != MEMIF_JOB_OK) {
        g_status[index] = NVM_REQ_NOT_OK;
        return;
    }
    if (block->UseCrc == TRUE) {
        g_storageCrc[index] = NvM_HostCrc(buffer, block->BlockLength);
    }
    (void)memcpy(block->NvmRamBlockDataAddress, buffer, block->BlockLength);
    g_status[index] = NVM_REQ_OK;
    g_ramChanged[index] = FALSE;
    if (block->WriteOnce == TRUE) {
        g_writeOnceDone[index] = TRUE;
    }
}

/**
 * @brief 将 NULL_PTR 的单 block job 映射到 permanent RAM block。
 * @param[in] block NvM 生成配置中的 block 描述符。
 * @param[in] buffer API 传入的临时 RAM 指针，可为 NULL_PTR。
 * @return 可用于 job 的 RAM 指针；无 permanent RAM 时返回 NULL_PTR。
 */
static uint8* NvM_HostResolveJobBuffer(const NvM_BlockDescriptorType* block, uint8* buffer)
{
    if (buffer != NULL_PTR) {
        return buffer;
    }
    return block->NvmRamBlockDataAddress;
}

static Std_ReturnType NvM_HostStartJob(NvM_HostJobType jobType, NvM_BlockIdType blockId, uint8* buffer)
{
    const NvM_BlockDescriptorType* block;
    uint8* jobBuffer;

    if ((g_nvmInitialized == FALSE) || (g_job.Type != NVM_HOST_JOB_NONE)) {
        return E_NOT_OK;
    }

    block = NvM_HostFindBlock(blockId);
    if (block == NULL_PTR) {
        return E_NOT_OK;
    }
    jobBuffer = NvM_HostResolveJobBuffer(block, buffer);
    if (jobBuffer == NULL_PTR) {
        return E_NOT_OK;
    }
    if ((jobType == NVM_HOST_JOB_WRITE) && (block->WriteProtected == TRUE)) {
        g_status[NvM_HostBlockIndex(block)] = NVM_REQ_NOT_OK;
        return E_NOT_OK;
    }
    if ((jobType == NVM_HOST_JOB_WRITE) && (block->WriteOnce == TRUE) && (g_writeOnceDone[NvM_HostBlockIndex(block)] == TRUE)) {
        g_status[NvM_HostBlockIndex(block)] = NVM_REQ_NOT_OK;
        return E_NOT_OK;
    }

    g_status[NvM_HostBlockIndex(block)] = NVM_REQ_PENDING;
    g_job.Type = jobType;
    g_job.BlockId = blockId;
    g_job.Buffer = jobBuffer;
    g_job.MultiIndex = 0u;
    return E_OK;
}

void NvM_HostResetRuntime(void)
{
    g_nvmInitialized = FALSE;
    g_nvmInitializedWithGeneratedConfig = FALSE;
    g_job.Type = NVM_HOST_JOB_NONE;
    g_job.BlockId = 0u;
    g_job.Buffer = NULL_PTR;
    g_job.MultiIndex = 0u;
    MemIf_HostResetRuntime();
}

void NvM_HostCorruptBlock(NvM_BlockIdType BlockId)
{
    const NvM_BlockDescriptorType* block = NvM_HostFindBlock(BlockId);

    if ((block != NULL_PTR) && (block->BlockLength > 0u)) {
        MemIf_HostCorruptBlock(block->MemIfDeviceIndex, block->MemIfBlockNumber);
    }
}

void NvM_Init(const NvM_ConfigType* ConfigPtr)
{
    uint16 index;
    const NvM_BlockDescriptorType* block;
    uint8 readBuffer[NVM_HOST_STORAGE_LENGTH];

    MemIf_HostInit();
    g_nvmInitialized = TRUE;
    g_nvmInitializedWithGeneratedConfig = (ConfigPtr == &NvM_Config) ? TRUE : FALSE;
    g_job.Type = NVM_HOST_JOB_NONE;

    for (index = 0u; index < NvM_Config.BlockCount; index++) {
        MemIf_JobResultType memifResult;

        block = &NvM_BlockDescriptor[index];
        memifResult = NvM_HostBackendRead(block, readBuffer);
        if (memifResult == MEMIF_BLOCK_INVALID) {
            NvM_HostLoadDefault(block, NVM_REQ_RESTORED_FROM_ROM);
        } else if ((memifResult == MEMIF_JOB_OK) && ((block->UseCrc == FALSE) || (g_storageCrc[index] == NvM_HostCrc(readBuffer, block->BlockLength)))) {
            (void)memcpy(block->NvmRamBlockDataAddress, readBuffer, block->BlockLength);
            g_status[index] = NVM_REQ_OK;
            g_ramChanged[index] = FALSE;
        } else {
            NvM_HostLoadDefault(block, NVM_REQ_INTEGRITY_FAILED);
        }
    }
}

/**
 * @brief 释放 NvM host 的初始化态，但保留底层存储和 job 结果缓存。
 *
 * shutdown 阶段只需要让后续 API 进入未初始化路径，不应清掉 MemIf/Fee
 * 中已经保存的数据，也不应把 block 的持久化内容恢复成默认值。
 */
void NvM_DeInit(void)
{
    g_nvmInitialized = FALSE;
    g_nvmInitializedWithGeneratedConfig = FALSE;
    g_job.Type = NVM_HOST_JOB_NONE;
    g_job.BlockId = 0u;
    g_job.Buffer = NULL_PTR;
    g_job.MultiIndex = 0u;
}

/**
 * @brief 判断最近一次 NvM_Init 是否接收了生成的 NvM_Config。
 * @return TRUE 表示 init 入口使用生成配置对象；FALSE 表示未初始化或传入了其他指针。
 * @note 该接口用于 host smoke 区分“只调用 init”与“EcuM init stage 带入生成配置”。
 */
boolean NvM_HostWasInitializedWithGeneratedConfig(void)
{
    return g_nvmInitializedWithGeneratedConfig;
}

Std_ReturnType NvM_GetErrorStatus(NvM_BlockIdType BlockId, NvM_RequestResultType* RequestResultPtr)
{
    const NvM_BlockDescriptorType* block;

    if ((g_nvmInitialized == FALSE) || (RequestResultPtr == NULL_PTR)) {
        return E_NOT_OK;
    }

    block = NvM_HostFindBlock(BlockId);
    if (block == NULL_PTR) {
        return E_NOT_OK;
    }

    *RequestResultPtr = g_status[NvM_HostBlockIndex(block)];
    return E_OK;
}

Std_ReturnType NvM_ReadBlock(NvM_BlockIdType BlockId, void* NvM_DstPtr)
{
    return NvM_HostStartJob(NVM_HOST_JOB_READ, BlockId, (uint8*)NvM_DstPtr);
}

Std_ReturnType NvM_WriteBlock(NvM_BlockIdType BlockId, const void* NvM_SrcPtr)
{
    return NvM_HostStartJob(NVM_HOST_JOB_WRITE, BlockId, (uint8*)NvM_SrcPtr);
}

Std_ReturnType NvM_RestoreBlockDefaults(NvM_BlockIdType BlockId, void* NvM_DestPtr)
{
    return NvM_HostStartJob(NVM_HOST_JOB_RESTORE, BlockId, (uint8*)NvM_DestPtr);
}

Std_ReturnType NvM_SetRamBlockStatus(NvM_BlockIdType BlockId, boolean BlockChanged)
{
    const NvM_BlockDescriptorType* block;

    if (g_nvmInitialized == FALSE) {
        return E_NOT_OK;
    }
    block = NvM_HostFindBlock(BlockId);
    if (block == NULL_PTR) {
        return E_NOT_OK;
    }
    g_ramChanged[NvM_HostBlockIndex(block)] = BlockChanged;
    return E_OK;
}

void NvM_ReadAll(void)
{
    if ((g_nvmInitialized == TRUE) && (g_job.Type == NVM_HOST_JOB_NONE)) {
        g_job.Type = NVM_HOST_JOB_READALL;
        g_job.BlockId = 0u;
        g_job.Buffer = NULL_PTR;
        g_job.MultiIndex = 0u;
    }
}

void NvM_WriteAll(void)
{
    if ((g_nvmInitialized == TRUE) && (g_job.Type == NVM_HOST_JOB_NONE)) {
        g_job.Type = NVM_HOST_JOB_WRITEALL;
        g_job.BlockId = 0u;
        g_job.Buffer = NULL_PTR;
        g_job.MultiIndex = 0u;
    }
}

/**
 * @brief 推进一个 pending job，模拟底层 MemIf/Fee 异步完成。
 */
void NvM_MainFunction(void)
{
    const NvM_BlockDescriptorType* block;

    if ((g_nvmInitialized == FALSE) || (g_job.Type == NVM_HOST_JOB_NONE)) {
        return;
    }

    if ((g_job.Type == NVM_HOST_JOB_READALL) || (g_job.Type == NVM_HOST_JOB_WRITEALL)) {
        while (g_job.MultiIndex < NvM_Config.BlockCount) {
            uint16 index;

            block = &NvM_BlockDescriptor[g_job.MultiIndex];
            g_job.MultiIndex++;
            index = NvM_HostBlockIndex(block);
            if ((g_job.Type == NVM_HOST_JOB_READALL) && (block->SelectBlockForReadAll == TRUE)) {
                NvM_HostCompleteRead(block, block->NvmRamBlockDataAddress);
                return;
            }
            if ((g_job.Type == NVM_HOST_JOB_WRITEALL) && (block->SelectBlockForWriteAll == TRUE) && (block->WriteProtected == FALSE)) {
                NvM_HostCompleteWrite(block, block->NvmRamBlockDataAddress);
                return;
            }
            g_status[index] = NVM_REQ_OK;
        }
        g_job.Type = NVM_HOST_JOB_NONE;
        g_job.BlockId = 0u;
        g_job.Buffer = NULL_PTR;
        g_job.MultiIndex = 0u;
        return;
    }

    block = NvM_HostFindBlock(g_job.BlockId);
    if (block == NULL_PTR) {
        g_job.Type = NVM_HOST_JOB_NONE;
        return;
    }

    if (g_job.Type == NVM_HOST_JOB_WRITE) {
        NvM_HostCompleteWrite(block, g_job.Buffer);
    } else if (g_job.Type == NVM_HOST_JOB_READ) {
        NvM_HostCompleteRead(block, g_job.Buffer);
    } else {
        (void)memcpy(g_job.Buffer, block->NvmRomBlockDataAddress, block->BlockLength);
        NvM_HostLoadDefault(block, NVM_REQ_RESTORED_FROM_ROM);
    }

    g_job.Type = NVM_HOST_JOB_NONE;
    g_job.BlockId = 0u;
    g_job.Buffer = NULL_PTR;
    g_job.MultiIndex = 0u;
}
