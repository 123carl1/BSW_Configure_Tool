# AUTOSAR SWS MVP 规范对照

## 来源

Notebook：`AUTOSAR Classic R25-11 CP SWS 精选`

Notebook ID：`a77b52c3-6f3d-4402-889a-c6b568563a5f`

子代理已通过 `notebooklm list` 和 `notebooklm source list` 选择来源，并用显式 notebook/source ID 查询。

Sources：

1. CanIf：`AUTOSAR_CP_SWS_CANInterface.pdf`
   - Source ID：`c5dd8910-34f0-435c-97a1-59be20749d75`
2. PduR：`AUTOSAR_CP_SWS_PDURouter.pdf`
   - Source ID：`07c08a18-f77a-4de3-85d9-b005035aff2d`
3. Com：`AUTOSAR_CP_SWS_COM.pdf`
   - Source ID：`78c56398-ce11-4378-ba3d-676d2e3a0f16`

## 总体结论

当前 MVP 方向成立：以普通 CAN I-PDU 为范围，生成 `CanIf + PduR + Com` 的 1:1 IF 本地收发闭环。

当前仍不是完整 AUTOSAR 配置器，也不是 XMen 可直接编译的完整配置输出。已完成的是模型校验、核心宏、include 缺口头文件、PduR 最小 const 路由表草案和生成清单。

## CanIf 对照

符合 MVP 的裁剪：

1. 单 CanDrv、单分区、单变体可作为当前 MVP 边界。
2. PN、Wakeup、Trcv、metadata、dynamic Tx ID 可先关闭。
3. Rx 路径保留 Controller、HRH、RxPdu、CAN ID、mask、DLC 的建模方向。

必须修正或后续补齐：

1. `CanIfCtrlId` 应从 0 开始，并能映射到底层 CanDrv Controller。
2. HTH/HRH 需要引用底层 HOH。
3. 关闭 Tx buffering 时，规范上仍不能省略 `CanIfBufferCfg`。
4. 关闭 Tx buffering 的表达应是 `CanIfBufferSize = 0`，并通过 `CanIfBufferHthRef` 关联 HTH。
5. RxPdu 需要 HRH 引用、DLC、CAN ID 和 CAN ID mask。
6. R25-11 CanIf SWS 使用 LSduR 抽象上层，项目实现中再映射到 XMen PduR。

## PduR 对照

符合 MVP 的裁剪：

1. Tx 方向：`Com Tx -> PduR -> CanIf Tx`。
2. Rx 方向：`CanIf Rx -> PduR -> Com Rx`。
3. TxConfirmation 方向：`CanIf -> PduR_IfTxConfirmation -> Com_TxConfirmation`。
4. 不生成 RoutingPathGroup 时，routing path 按 always enabled 处理。
5. TP、Gateway、Queue、Metadata、Multivariant、Multipartition 可作为后置项。

必须校验：

1. 每条 1:1 IF route 必须能解析出 `SrcPdu -> RoutingPath -> DestPdu`。
2. Tx route 源必须是 Com Tx I-PDU，目标必须是 CanIf Tx PDU。
3. Rx route 源必须是 CanIf Rx PDU，目标必须是 Com Rx I-PDU。
4. PDU ID、module PDU index、Com/CanIf/PduR 三侧长度应保持一致。
5. 当前 no-buffer MVP 禁止生成 queue、TP buffer、gateway buffer、TriggerTransmit 依赖。

## Com 对照

符合 MVP 的裁剪：

1. 普通 `ComIPdu`、普通 `ComSignal`、无 SignalGroup 可作为最小闭环。
2. 无 Gateway、无 TP、无 timeout 可作为当前边界。
3. 无 I-PDU Group 被规范允许，但行为是 `Com_Init` 后隐式启动且不能 stop。

已实现的必要校验：

1. signal 位范围不得超过 I-PDU 长度。
2. 同一 I-PDU 内 signal 位范围不得重叠。
3. Tx signal 支持 `transfer_property`，默认 `pending`。

后续必须补齐：

1. `ComPduIdRef` 到 PduR/全局 PDU 句柄的显式映射。
2. Tx I-PDU 的发送模式路径。
3. `ComSignalType`、`ComSignalEndianness`、`ComTransferProperty` 到 XMen 枚举值的完整映射。
4. 如支持 `UINT8_N` / `UINT8_DYN`，必须增加字节对齐和 OPAQUE endianness 校验。

## MVP 范围与边界

MVP 硬门禁（`tools\assert_mvp_completion.ps1`）的强制项：

1. `dbc_epc_mapping_generates_code`：DBC + Can.epc + 评审后 mapping 能产出 `CanIf + PduR + Com` 配置。
2. `tx_link` / `rx_link`：host 侧 smoke 跑通最小 Tx/Rx 路由链路。
3. `clear_errors`：单元测试与脚本无错误退出。

MVP 范围之外（软指标，不阻塞退出码）：

1. `xmen_full_project_build`：完整 XMen 工程构建。当前拉到的 XMen 开源仓库没有 Makefile / CMake / IAR / S32DS 等工程入口，自动化验证边界只能落在 host 侧编译和链接 XMen `CanIf/PduR/Com` 源码与生成配置。该项保留在 `success_criteria` 中作为可见状态，但只会输出 `Out-of-MVP scope criteria still open` 提示，不再默认拦截 MVP 完成判定。后续拿到带工程入口的 XMen 版本或项目级构建脚本时，再恢复为硬门禁。

任何把该软指标"伪造为 pass"的做法都违反项目红线（见 `AGENTS.md`）；正确方式是保留 `gap` / `not_configured` 状态，让 audit 真实记录。

## 下一步优先级

1. 补齐 CanIf Tx buffer 配置模型，即使关闭 buffering 也生成 size 0 的 buffer 关系。
2. 把 PduR 当前 const 表草案继续推进到可被 XMen 源码编译接受。
3. 补齐 Com I-PDU / Signal const 表，并将 `transfer_property` 映射到 XMen 枚举。
4. 拿到 XMen 完整工程入口或项目级构建脚本后，将 `xmen_full_project_build` 从软指标恢复为硬门禁。
