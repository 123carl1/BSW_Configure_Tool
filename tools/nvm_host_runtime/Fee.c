/**
 * @file Fee.c
 * @brief Fee mock host runtime，用 RAM 模拟 Fee/Fls 持久化和异步 job。
 * @version 0.1.0
 * @note 当前仅支持单 Fee 设备、Native block、整块写入和按偏移读取。
 */

#include "Fee.h"

#include <stddef.h>
#include <string.h>

#if (FEE_BLOCK_COUNT > 0u)
#define FEE_HOST_STORAGE_BLOCKS FEE_BLOCK_COUNT
#else
#define FEE_HOST_STORAGE_BLOCKS 1u
#endif

#if (FEE_MAX_BLOCK_LENGTH > 0u)
#define FEE_HOST_STORAGE_LENGTH FEE_MAX_BLOCK_LENGTH
#else
#define FEE_HOST_STORAGE_LENGTH 1u
#endif

typedef enum
{
    FEE_HOST_JOB_NONE = 0u,
    FEE_HOST_JOB_READ,
    FEE_HOST_JOB_WRITE,
    FEE_HOST_JOB_INVALIDATE,
    FEE_HOST_JOB_ERASE_IMMEDIATE
} Fee_HostJobType;

typedef struct
{
    Fee_HostJobType Type;
    uint16 BlockNumber;
    uint16 BlockOffset;
    uint8* Buffer;
    uint16 Length;
} Fee_HostJobInfoType;

static boolean g_feeInitialized = FALSE;
static boolean g_feeBlockValid[FEE_HOST_STORAGE_BLOCKS];
static uint8 g_feeStorage[FEE_HOST_STORAGE_BLOCKS][FEE_HOST_STORAGE_LENGTH];
static MemIf_StatusType g_feeStatus = MEMIF_UNINIT;
static MemIf_JobResultType g_feeJobResult = MEMIF_JOB_FAILED;
static Fee_HostJobInfoType g_feeJob;

static const Fee_BlockConfigType* Fee_HostFindBlock(uint16 blockNumber);
static uint16 Fee_HostBlockIndex(const Fee_BlockConfigType* block);
static void Fee_HostClearJob(void);
static Std_ReturnType Fee_HostStartJob(Fee_HostJobType jobType, uint16 blockNumber, uint16 blockOffset, uint8* buffer, uint16 length);

/**
 * @brief 按 Fee block number 查找生成配置中的 Fee block。
 * @param[in] blockNumber 与 NvM block ID 对齐的 Fee block number。
 * @return 找到时返回 block 配置指针，否则返回 NULL_PTR。
 */
static const Fee_BlockConfigType* Fee_HostFindBlock(uint16 blockNumber)
{
    uint16 index;

    for (index = 0u; index < Fee_Config.BlockCount; index++) {
        if (Fee_BlockConfigs[index].BlockNumber == blockNumber) {
            return &Fee_BlockConfigs[index];
        }
    }
    return NULL_PTR;
}

static uint16 Fee_HostBlockIndex(const Fee_BlockConfigType* block)
{
    return (uint16)(block - Fee_BlockConfigs);
}

static void Fee_HostClearJob(void)
{
    g_feeJob.Type = FEE_HOST_JOB_NONE;
    g_feeJob.BlockNumber = 0u;
    g_feeJob.BlockOffset = 0u;
    g_feeJob.Buffer = NULL_PTR;
    g_feeJob.Length = 0u;
}

/**
 * @brief 启动一个 Fee mock job，返回值只表示请求是否被接受。
 * @param[in] jobType 需要模拟的 Fee job 类型。
 * @param[in] blockNumber Fee block number。
 * @param[in] blockOffset 读操作偏移；写和擦除类操作应为 0。
 * @param[in,out] buffer 读写缓冲区。
 * @param[in] length 读长度；写操作使用配置中的整块长度。
 * @return E_OK 表示 job 已进入 pending，E_NOT_OK 表示参数或状态非法。
 */
static Std_ReturnType Fee_HostStartJob(Fee_HostJobType jobType, uint16 blockNumber, uint16 blockOffset, uint8* buffer, uint16 length)
{
    const Fee_BlockConfigType* block;

    if ((g_feeInitialized == FALSE) || (g_feeStatus != MEMIF_IDLE)) {
        return E_NOT_OK;
    }
    block = Fee_HostFindBlock(blockNumber);
    if (block == NULL_PTR) {
        g_feeJobResult = MEMIF_JOB_FAILED;
        return E_NOT_OK;
    }
    if (((jobType == FEE_HOST_JOB_READ) || (jobType == FEE_HOST_JOB_WRITE)) && (buffer == NULL_PTR)) {
        g_feeJobResult = MEMIF_JOB_FAILED;
        return E_NOT_OK;
    }
    if ((jobType == FEE_HOST_JOB_READ) && (((uint32)blockOffset + (uint32)length) > block->BlockSize)) {
        g_feeJobResult = MEMIF_JOB_FAILED;
        return E_NOT_OK;
    }

    g_feeStatus = MEMIF_BUSY;
    g_feeJobResult = MEMIF_JOB_PENDING;
    g_feeJob.Type = jobType;
    g_feeJob.BlockNumber = blockNumber;
    g_feeJob.BlockOffset = blockOffset;
    g_feeJob.Buffer = buffer;
    g_feeJob.Length = length;
    return E_OK;
}

void Fee_Init(const Fee_ConfigType* ConfigPtr)
{
    (void)ConfigPtr;
    g_feeInitialized = TRUE;
    g_feeStatus = MEMIF_IDLE;
    g_feeJobResult = MEMIF_JOB_OK;
    Fee_HostClearJob();
}

Std_ReturnType Fee_Read(uint16 BlockNumber, uint16 BlockOffset, uint8* DataBufferPtr, uint16 Length)
{
    return Fee_HostStartJob(FEE_HOST_JOB_READ, BlockNumber, BlockOffset, DataBufferPtr, Length);
}

Std_ReturnType Fee_Write(uint16 BlockNumber, const uint8* DataBufferPtr)
{
    return Fee_HostStartJob(FEE_HOST_JOB_WRITE, BlockNumber, 0u, (uint8*)DataBufferPtr, 0u);
}

void Fee_Cancel(void)
{
    if (g_feeStatus == MEMIF_BUSY) {
        g_feeStatus = MEMIF_IDLE;
        g_feeJobResult = MEMIF_JOB_CANCELED;
        Fee_HostClearJob();
    }
}

MemIf_StatusType Fee_GetStatus(void)
{
    return g_feeStatus;
}

MemIf_JobResultType Fee_GetJobResult(void)
{
    return g_feeJobResult;
}

Std_ReturnType Fee_InvalidateBlock(uint16 BlockNumber)
{
    return Fee_HostStartJob(FEE_HOST_JOB_INVALIDATE, BlockNumber, 0u, NULL_PTR, 0u);
}

Std_ReturnType Fee_EraseImmediateBlock(uint16 BlockNumber)
{
    return Fee_HostStartJob(FEE_HOST_JOB_ERASE_IMMEDIATE, BlockNumber, 0u, NULL_PTR, 0u);
}

/**
 * @brief 推进一个 pending Fee mock job，模拟底层 Fee/Fls 异步完成。
 */
void Fee_MainFunction(void)
{
    const Fee_BlockConfigType* block;
    uint16 index;

    if ((g_feeInitialized == FALSE) || (g_feeStatus != MEMIF_BUSY)) {
        return;
    }

    block = Fee_HostFindBlock(g_feeJob.BlockNumber);
    if (block == NULL_PTR) {
        g_feeStatus = MEMIF_IDLE;
        g_feeJobResult = MEMIF_JOB_FAILED;
        Fee_HostClearJob();
        return;
    }

    index = Fee_HostBlockIndex(block);
    if (g_feeJob.Type == FEE_HOST_JOB_READ) {
        if (g_feeBlockValid[index] == FALSE) {
            g_feeJobResult = MEMIF_BLOCK_INVALID;
        } else {
            (void)memcpy(g_feeJob.Buffer, &g_feeStorage[index][g_feeJob.BlockOffset], g_feeJob.Length);
            (void)memcpy(block->NvBlockDataAddress, g_feeStorage[index], block->BlockSize);
            g_feeJobResult = MEMIF_JOB_OK;
        }
    } else if (g_feeJob.Type == FEE_HOST_JOB_WRITE) {
        (void)memcpy(g_feeStorage[index], g_feeJob.Buffer, block->BlockSize);
        (void)memcpy(block->NvBlockDataAddress, g_feeJob.Buffer, block->BlockSize);
        g_feeBlockValid[index] = TRUE;
        g_feeJobResult = MEMIF_JOB_OK;
    } else {
        g_feeBlockValid[index] = FALSE;
        (void)memset(g_feeStorage[index], 0, block->BlockSize);
        (void)memset(block->NvBlockDataAddress, 0, block->BlockSize);
        g_feeJobResult = MEMIF_JOB_OK;
    }

    g_feeStatus = MEMIF_IDLE;
    Fee_HostClearJob();
}

void Fee_HostResetRuntime(void)
{
    g_feeInitialized = FALSE;
    g_feeStatus = MEMIF_UNINIT;
    g_feeJobResult = MEMIF_JOB_FAILED;
    Fee_HostClearJob();
}

void Fee_HostCorruptBlock(uint16 BlockNumber)
{
    const Fee_BlockConfigType* block = Fee_HostFindBlock(BlockNumber);

    if ((block != NULL_PTR) && (block->BlockSize > 0u)) {
        g_feeStorage[Fee_HostBlockIndex(block)][0u] ^= 0xFFu;
    }
}
