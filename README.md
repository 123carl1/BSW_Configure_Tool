# BSW Configure Tool

面向汽车电子车身控制器的 AUTOSAR Classic BSW 配置生成与验证工具。

本项目以 JSON、DBC、EB tresos EPC、LIN LDF 等输入为基础，生成可审计、可验证的 BSW 配置代码。当前 MVP 重点覆盖通信、诊断、存储和系统管理的最小闭环，不试图替代完整商业 AUTOSAR 配置器。

## 当前能力

1. 生成 `CanIf + PduR + Com` 基础通信配置。
2. 生成 `NvM + Fee + MemIf` 存储配置与 host smoke 验证。
3. 生成 `DCM + CanTp + Dem` 诊断配置，覆盖常用 UDS 服务的 host smoke 路径。
4. 支持 CAN NM 基础配置与 mapping 人工确认门禁。
5. 支持 LIN LDF 导入，并生成面向 `ComM/LinSM/LinIf/LinTp` 的 RTE-lite 桥接代码。
6. 生成 BswM、EcuM、SchM、OS 相关配置，用 host 侧 smoke 验证初始化、关机、唤醒和 mainfunction 调度路径。

## 边界说明

1. 当前生成物用于 host-side 验证、配置审计和集成试验，不等同于完整量产 AUTOSAR BSW。
2. DCM、Dem、CanTp、EcuM、BswM、OS 均为 MVP 范围内的可验证子集。
3. 真实项目样本、客户数据、商业 MCAL 产物和本地工具路径不应提交到公开仓库。
4. 生成器只有在 mapping 门禁明确 `ready` 后才输出 C 配置；best-effort mapping 只能作为工程师评审输入。

## 安装与运行

本项目主要使用 Python 标准库和 PowerShell 脚本。

运行测试：

```powershell
python -m unittest discover -s tests
```

生成示例配置：

```powershell
python -m bsw_config_tool generate examples/minimal_can_com.json --out build/generated/minimal
```

导入 DBC 与 Can EPC，生成中间产物：

```powershell
python -m bsw_config_tool import-can tests\fixtures\dbc\minimal_body_can1.dbc --can-epc tests\fixtures\epc\can_epc_auto_namespace.xml --project BodyCan --ecu-node BODY_ECU --out build/imported/minimal
```

导入结果通常包括：

1. `dbc_import.json`
2. `can_epc_import.json`
3. `mapping_draft.yaml`
4. `mapping_override_template.json`
5. `normalized_config.json`
6. `import_report.md`

当 mapping 草案中存在 `needs_review` 或 `invalid` 时，不应继续生成最终 C 配置。

## 常用验证

MVP 单元测试：

```powershell
python -m unittest discover -s tests
```

DCM/CanTp host smoke：

```powershell
pwsh -File tools\verify_dcm_uds_smoke.ps1
```

NvM host smoke：

```powershell
pwsh -File tools\verify_nvm_smoke.ps1
```

BswM/EcuM/SchM/OS host smoke：

```powershell
pwsh -File tools\verify_bsw_system_smoke.ps1
```

MVP 完成度门禁：

```powershell
pwsh -File tools\assert_mvp_completion.ps1 -AuditJson build\imported\sample\mvp_completion_audit.json
```

## 目录结构

1. `bsw_config_tool/`：Python 生成器、导入器、normalizer 与 mapping 逻辑。
2. `examples/`：可公开的最小 JSON 配置样例。
3. `tests/`：单元测试与最小夹具。
4. `tools/`：PowerShell 验证、审计和 host smoke 脚本。
5. `docs/`：MVP 设计说明、模型说明和合规性说明。

## 开发约定

1. 提交前运行 `python -m unittest discover -s tests`。
2. 不提交 `build/`、`generated/`、`.codegraph/`、`.playwright-cli/` 等本地生成物。
3. 不提交客户项目文件、商业配置产物、授权文件、真实 DBC/LDF/EPC 或本机绝对路径。
4. 面向公开仓库的说明应使用通用样例名称，避免暴露真实项目代号。
