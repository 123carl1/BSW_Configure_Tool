"""BSW 配置工具命令行入口。"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

from .generator import generate_project
from .importers.dbc import DbcImport, DbcImportError, load_dbc
from .importers.epc import CanEpcImport, CanEpcImportError, load_can_epc
from .importers.ldf import LdfImportError, load_ldf
from .importers.lin_epc import LinEpcImportError, load_lin_epc
from .lin_generator import generate_lin_project
from .mapping import (
    MappingDraft,
    best_effort_mapping_override,
    build_mapping_draft,
    mapping_override_template,
    render_mapping_draft_yaml,
)
from .model import ConfigError, load_project
from .normalizer import promote_to_bsw_project


def _force_utf8_io() -> None:
    """Windows 默认 cp936 控制台下，强制 stdout/stderr 用 UTF-8 输出中文，
    避免 subprocess.run(..., encoding='utf-8') 调用本入口时 stderr 解码失败。
    pytest capture 等替换流不一定有 reconfigure 方法，这里做容错。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8_io()
    parser = argparse.ArgumentParser(prog="bsw_config_tool")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate_parser = subparsers.add_parser("generate", help="生成 XMen BSW 配置骨架")
    generate_parser.add_argument("config", type=Path, help="输入 JSON 配置文件")
    generate_parser.add_argument("--out", type=Path, required=True, help="输出目录")
    generate_parser.add_argument(
        "--com-main-tx-time-base-ms",
        type=int,
        help="覆盖 Com_MainFunctionTx 调度周期，单位 ms，用于把 DBC 周期转换为 XMen tick",
    )

    import_parser = subparsers.add_parser("import-can", help="导入 DBC 和 Can.epc，生成 mapping 草案")
    import_parser.add_argument("dbc", type=Path, help="输入 DBC 文件")
    import_parser.add_argument("--can-epc", type=Path, required=True, help="EB tresos 生成的 Can.epc")
    import_parser.add_argument("--mcu-epc", type=Path, help="可选 Mcu.epc，仅记录到报告")
    import_parser.add_argument("--mapping", type=Path, help="可选项目级 JSON mapping 确认文件")
    import_parser.add_argument(
        "--auto-mapping",
        choices=("none", "best-effort"),
        default="none",
        help="显式启用 best-effort 自动 mapping，用于 MVP 先跑通生成闭环",
    )
    import_parser.add_argument("--project", required=True, help="项目名")
    import_parser.add_argument("--ecu-node", required=True, help="本 ECU 在 DBC 中的节点名")
    import_parser.add_argument("--require-nm", action="store_true", help="要求 DBC 提供 NM 报文和本 ECU NM 节点属性")
    import_parser.add_argument("--out", type=Path, required=True, help="输出目录")
    import_parser.add_argument("--generate-out", type=Path, help="mapping ready 时直接生成 XMen 配置输出目录")
    import_parser.add_argument(
        "--com-main-tx-time-base-ms",
        type=int,
        default=1,
        help="Com_MainFunctionTx 调度周期，单位 ms，用于 normalized_config 和直接生成",
    )

    import_lin_parser = subparsers.add_parser("import-lin", help="导入 LDF 和 Lin.epc，生成 XMen LinIf/LinSM 配置")
    import_lin_parser.add_argument("ldf", type=Path, help="输入 LDF 文件")
    import_lin_parser.add_argument("--lin-epc", type=Path, required=True, help="EB tresos 生成的 Lin.epc")
    import_lin_parser.add_argument("--project", required=True, help="项目名")
    import_lin_parser.add_argument("--master-node", help="本 ECU 在 LDF 中的 master 节点名；默认使用 LDF Master")
    import_lin_parser.add_argument("--schedule", help="调度表名；默认要求 LDF 只有一个调度表")
    import_lin_parser.add_argument("--epc-channel", help="Lin.epc 通道名；默认要求 Lin.epc 只有一个 LinChannel")
    import_lin_parser.add_argument("--out", type=Path, required=True, help="输出目录")

    args = parser.parse_args(argv)

    if args.command == "generate":
        try:
            project = load_project(args.config)
            if args.com_main_tx_time_base_ms is not None:
                project = replace(
                    project,
                    com_main_tx_time_base_ms=_validate_com_main_tx_time_base_ms(args.com_main_tx_time_base_ms),
                )
            files = generate_project(project, args.out)
        except ConfigError as exc:
            print(f"配置错误: {exc}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"文件错误: {exc}", file=sys.stderr)
            return 1

        for path in files:
            print(path)
        return 0

    if args.command == "import-can":
        try:
            dbc = load_dbc(args.dbc)
            if args.require_nm:
                _validate_required_nm_attributes(dbc, args.ecu_node)
            epc = load_can_epc(args.can_epc)
            overrides = _load_mapping_overrides(args.mapping) if args.mapping else None
            if overrides is not None:
                _validate_mapping_identity(overrides, args.project, args.ecu_node)
            draft = build_mapping_draft(dbc, epc, project=args.project, ecu_node=args.ecu_node, overrides=overrides)
            auto_overrides = None
            effective_overrides = overrides
            if args.auto_mapping == "best-effort" and draft.gate_status != "ready":
                auto_overrides = best_effort_mapping_override(draft)
                effective_overrides = _merge_mapping_overrides(overrides or {}, auto_overrides)
                draft = build_mapping_draft(
                    dbc,
                    epc,
                    project=args.project,
                    ecu_node=args.ecu_node,
                    overrides=effective_overrides,
                )
            com_main_tx_time_base_ms = _validate_com_main_tx_time_base_ms(args.com_main_tx_time_base_ms)
            files = _write_import_outputs(
                dbc,
                epc,
                draft,
                args.out,
                args.mcu_epc,
                auto_overrides,
                effective_overrides,
                com_main_tx_time_base_ms,
            )
            if args.generate_out:
                if draft.gate_status != "ready":
                    blockers = _mapping_blocker_summary(draft)
                    raise ConfigError(
                        f"mapping 门禁未通过；阻断项：{blockers}；"
                        "请先修正 mapping_draft.yaml 或提供 --mapping 后再生成 XMen 配置"
                    )
                project = promote_to_bsw_project(dbc, epc, draft, com_main_tx_time_base_ms)
                files.extend(generate_project(project, args.generate_out))
        except (DbcImportError, CanEpcImportError, ConfigError) as exc:
            print(f"导入错误: {exc}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"文件错误: {exc}", file=sys.stderr)
            return 1

        for path in files:
            print(path)
        return 0

    if args.command == "import-lin":
        try:
            ldf = load_ldf(args.ldf)
            epc = load_lin_epc(args.lin_epc)
            args.out.mkdir(parents=True, exist_ok=True)
            _write_json(args.out / "lin_ldf_import.json", ldf)
            _write_json(args.out / "lin_epc_import.json", epc)
            files = [
                args.out / "lin_ldf_import.json",
                args.out / "lin_epc_import.json",
            ]
            files.extend(
                generate_lin_project(
                    ldf,
                    epc,
                    args.out,
                    project=args.project,
                    master_node=args.master_node,
                    schedule_name=args.schedule,
                    epc_channel_name=args.epc_channel,
                )
            )
        except (LdfImportError, LinEpcImportError, ConfigError) as exc:
            print(f"导入错误: {exc}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"文件错误: {exc}", file=sys.stderr)
            return 1

        for path in files:
            print(path)
        return 0

    parser.error(f"unsupported command: {args.command}")
    return 2


def _write_import_outputs(
    dbc: DbcImport,
    epc: CanEpcImport,
    draft: MappingDraft,
    out_dir: Path,
    mcu_epc: Path | None,
    auto_overrides: dict | None = None,
    effective_overrides: dict | None = None,
    com_main_tx_time_base_ms: int = 1,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = [
        out_dir / "dbc_import.json",
        out_dir / "can_epc_import.json",
        out_dir / "mapping_draft.yaml",
        out_dir / "mapping_override_template.json",
    ]

    _write_json(outputs[0], dbc)
    _write_json(outputs[1], epc)
    outputs[2].write_text(render_mapping_draft_yaml(draft), encoding="utf-8")
    outputs[3].write_text(
        json.dumps(mapping_override_template(draft), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    if auto_overrides is not None:
        auto_path = out_dir / "mapping_auto_override.json"
        auto_path.write_text(json.dumps(auto_overrides, indent=2, ensure_ascii=False), encoding="utf-8")
        outputs.append(auto_path)
    if effective_overrides is not None:
        effective_path = out_dir / "mapping_effective_override.json"
        effective_path.write_text(json.dumps(effective_overrides, indent=2, ensure_ascii=False), encoding="utf-8")
        outputs.append(effective_path)
        checklist_path = out_dir / "mapping_confirmation_checklist.md"
        checklist_path.write_text(_render_mapping_confirmation_checklist(draft, effective_overrides), encoding="utf-8")
        outputs.append(checklist_path)
    filter_patch_suggestions = _hrh_filter_patch_suggestions(epc, draft, effective_overrides)
    if filter_patch_suggestions:
        filter_patch_path = out_dir / "can_epc_filter_patch_suggestions.json"
        filter_patch_path.write_text(json.dumps(filter_patch_suggestions, indent=2, ensure_ascii=False), encoding="utf-8")
        outputs.append(filter_patch_path)
    if draft.gate_status == "ready":
        normalized_path = out_dir / "normalized_config.json"
        _write_normalized_project(
            normalized_path,
            promote_to_bsw_project(dbc, epc, draft, com_main_tx_time_base_ms),
        )
        outputs.append(normalized_path)
    report_path = out_dir / "import_report.md"
    report_path.write_text(_render_import_report(dbc, epc, draft, mcu_epc, effective_overrides), encoding="utf-8")
    outputs.append(report_path)
    return outputs


def _load_mapping_overrides(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid mapping JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("mapping JSON must be an object")
    _validate_mapping_overrides(data)
    return data


def _validate_com_main_tx_time_base_ms(value: int) -> int:
    if value <= 0:
        raise ConfigError("com_main_tx_time_base_ms must be > 0")
    return value


def _validate_required_nm_attributes(dbc: DbcImport, ecu_node: str) -> None:
    if not any(message.is_nm for message in dbc.messages):
        raise ConfigError("DBC does not contain NM message attributes")
    try:
        nm_node = dbc.nm_node_by_name(ecu_node)
    except KeyError as exc:
        raise ConfigError(f"DBC NM attributes do not define NM node for ECU node {ecu_node}") from exc
    if not nm_node.is_nm_node or nm_node.node_identifier is None:
        raise ConfigError(f"DBC NM attributes do not define NodeId for ECU node {ecu_node}")


def _validate_mapping_overrides(data: dict) -> None:
    if "network_bindings" in data:
        items = _required_mapping_list(data, "network_bindings")
        for index, item in enumerate(items):
            _required_mapping_str(item, f"mapping.network_bindings[{index}]", "network")
            _required_mapping_str(item, f"mapping.network_bindings[{index}]", "controller")

    if "tx_hth_policy" in data:
        policy = data["tx_hth_policy"]
        if not isinstance(policy, dict):
            raise ConfigError("mapping.tx_hth_policy must be an object")
        if "rules" in policy:
            rules = policy["rules"]
            if not isinstance(rules, list):
                raise ConfigError("mapping.tx_hth_policy.rules must be a list")
            for index, rule in enumerate(rules):
                if not isinstance(rule, dict):
                    raise ConfigError(f"mapping.tx_hth_policy.rules[{index}] must be an object")
                _required_mapping_str(rule, f"mapping.tx_hth_policy.rules[{index}]", "controller")
                _required_mapping_str(rule, f"mapping.tx_hth_policy.rules[{index}]", "hth")

    if "tx_bindings" in data:
        items = _required_mapping_list(data, "tx_bindings")
        for index, item in enumerate(items):
            pdu_key = _required_pdu_key(item, f"mapping.tx_bindings[{index}]")
            _required_mapping_can_id(pdu_key, f"mapping.tx_bindings[{index}].pdu_key")
            _required_mapping_str(item, f"mapping.tx_bindings[{index}]", "hth")

    if "rx_bindings" in data:
        items = _required_mapping_list(data, "rx_bindings")
        for index, item in enumerate(items):
            pdu_key = _required_pdu_key(item, f"mapping.rx_bindings[{index}]")
            _required_mapping_can_id(pdu_key, f"mapping.rx_bindings[{index}].pdu_key")
            _required_mapping_str(item, f"mapping.rx_bindings[{index}]", "hrh")

    if "excluded_pdus" in data:
        items = _required_mapping_list(data, "excluded_pdus")
        for index, item in enumerate(items):
            pdu_key = item.get("pdu_key", item)
            if not isinstance(pdu_key, dict):
                raise ConfigError(f"mapping.excluded_pdus[{index}].pdu_key must be an object")
            _required_mapping_str(pdu_key, f"mapping.excluded_pdus[{index}].pdu_key", "network")
            _required_mapping_str(pdu_key, f"mapping.excluded_pdus[{index}].pdu_key", "original_name")
            _required_mapping_can_id(pdu_key, f"mapping.excluded_pdus[{index}].pdu_key")


def _validate_mapping_identity(data: dict, project: str, ecu_node: str) -> None:
    mapping_project = data.get("project")
    if mapping_project is not None and mapping_project != project:
        raise ConfigError(f"mapping.project {mapping_project} does not match --project {project}")
    mapping_ecu_node = data.get("ecu_node")
    if mapping_ecu_node is not None and mapping_ecu_node != ecu_node:
        raise ConfigError(f"mapping.ecu_node {mapping_ecu_node} does not match --ecu-node {ecu_node}")


def _required_mapping_list(data: dict, key: str) -> list[dict]:
    value = data[key]
    if not isinstance(value, list):
        raise ConfigError(f"mapping.{key} must be a list")
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ConfigError(f"mapping.{key}[{index}] must be an object")
    return value


def _required_pdu_key(item: dict, path: str) -> dict:
    pdu_key = item.get("pdu_key")
    if not isinstance(pdu_key, dict):
        raise ConfigError(f"{path}.pdu_key must be an object")
    _required_mapping_str(pdu_key, f"{path}.pdu_key", "network")
    _required_mapping_str(pdu_key, f"{path}.pdu_key", "original_name")
    return pdu_key


def _required_mapping_str(data: dict, path: str, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{path}.{key} is required")
    return value


def _required_mapping_can_id(data: dict, path: str) -> int:
    if "can_id" not in data:
        raise ConfigError(f"{path}.can_id is required")
    value = data["can_id"]
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value:
        try:
            return int(value, 0)
        except ValueError as exc:
            raise ConfigError(f"{path}.can_id must be an integer") from exc
    raise ConfigError(f"{path}.can_id must be an integer")


def _merge_mapping_overrides(base: dict, auto: dict) -> dict:
    merged = copy.deepcopy(auto)
    for key in ("schema_version", "project", "ecu_node"):
        if key in base:
            merged[key] = copy.deepcopy(base[key])
    if "network_bindings" in base:
        merged["network_bindings"] = copy.deepcopy(base["network_bindings"])

    base_policy = base.get("tx_hth_policy")
    if _has_concrete_tx_hth_policy(base_policy):
        merged["tx_hth_policy"] = copy.deepcopy(base_policy)
    merged["tx_bindings"] = _merge_by_pdu_key(
        auto.get("tx_bindings", []),
        base.get("tx_bindings", []),
    )

    merged["rx_bindings"] = _merge_by_pdu_key(
        auto.get("rx_bindings", []),
        base.get("rx_bindings", []),
    )
    merged["excluded_pdus"] = _merge_by_pdu_key(
        auto.get("excluded_pdus", []),
        base.get("excluded_pdus", []),
    )
    return merged


def _has_concrete_tx_hth_policy(policy: object) -> bool:
    if not isinstance(policy, dict):
        return False
    if policy.get("mode") != "single_hth_for_all_tx":
        return False
    return any(rule.get("hth") for rule in policy.get("rules", []) if isinstance(rule, dict))


def _merge_by_pdu_key(auto_items: object, base_items: object) -> list[dict]:
    merged: dict[tuple[str, str, str], dict] = {}
    for item in _mapping_items(auto_items):
        merged[_mapping_item_key(item)] = copy.deepcopy(item)
    for item in _mapping_items(base_items):
        merged[_mapping_item_key(item)] = copy.deepcopy(item)
    return list(merged.values())


def _mapping_items(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _mapping_item_key(item: dict) -> tuple[str, str, str]:
    pdu_key = item.get("pdu_key", item)
    if not isinstance(pdu_key, dict):
        pdu_key = {}
    return (
        str(pdu_key.get("network", "")),
        str(pdu_key.get("original_name", "")),
        str(pdu_key.get("can_id", "")),
    )


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(asdict(value), indent=2, ensure_ascii=False), encoding="utf-8")


def _write_normalized_project(path: Path, project: object) -> None:
    data = asdict(project)
    data["project"] = data.pop("name")
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _mapping_blocker_summary(draft: MappingDraft) -> str:
    parts: list[str] = []
    if draft.invalid:
        parts.append(f"invalid={_issue_summary(draft.invalid)}")
    if draft.needs_review:
        parts.append(f"needs_review={_issue_summary(draft.needs_review)}")
    return "；".join(parts) if parts else "无明细"


def _issue_summary(items) -> str:
    grouped: dict[str, list[str]] = {}
    for item in items:
        code = str(item.code)
        grouped.setdefault(code, [])
        if item.object not in grouped[code]:
            grouped[code].append(str(item.object))

    parts = []
    for code in sorted(grouped):
        objects = ", ".join(grouped[code][:3])
        if len(grouped[code]) > 3:
            objects += f", ...(+{len(grouped[code]) - 3})"
        parts.append(f"{code}[{objects}]")
    return ", ".join(parts)


def _render_import_report(
    dbc: DbcImport,
    epc: CanEpcImport,
    draft: MappingDraft,
    mcu_epc: Path | None,
    effective_overrides: dict | None = None,
) -> str:
    signal_count = sum(len(message.signals) for message in dbc.messages)
    lines = [
        "# CAN 导入报告",
        "",
        "## 输入摘要",
        "",
        f"1. DBC 网络：`{dbc.network_name}`",
        f"2. DBC 报文数：{len(dbc.messages)}",
        f"3. DBC 信号数：{signal_count}",
        f"4. DBC 未支持项：{len(dbc.unsupported)}",
        f"5. CanController 数：{len(epc.controllers)}",
        f"6. CanHardwareObject 数：{len(epc.hardware_objects)}",
        f"7. EPC 未支持项：{len(epc.unsupported)}",
        f"8. Mcu.epc：`{mcu_epc}`" if mcu_epc else "8. Mcu.epc：未提供",
        "",
        "## Mapping 门禁",
        "",
        f"1. 状态：`{draft.gate_status}`",
        f"2. needs_review：{len(draft.needs_review)}",
        f"3. invalid：{len(draft.invalid)}",
        "",
        "## 未支持项",
        "",
    ]
    if not dbc.unsupported and not epc.unsupported:
        lines.append("1. 无。")
    else:
        index = 1
        for item in dbc.unsupported:
            lines.append(f"{index}. `{item.code}`：{item.object}，{item.message}")
            index += 1
        for item in epc.unsupported:
            lines.append(f"{index}. `{item.code}`：{item.object}，{item.message}")
            index += 1

    lines.extend(["", "## 报文清单", ""])
    for index, message in enumerate(dbc.messages, start=1):
        cycle = f"{message.cycle_time_ms}ms" if message.cycle_time_ms is not None else "未配置"
        direction = _message_direction(draft, message.name)
        lines.append(
            f"{index}. {message.name}：{direction}，can_id=0x{message.can_id:X}，dlc={message.dlc}，"
            f"sender={message.sender}，cycle={cycle}，signals={len(message.signals)}"
        )

    lines.extend(["", "## 信号清单", ""])
    signal_index = 1
    for message in dbc.messages:
        for signal in message.signals:
            receivers = ",".join(signal.receiver_nodes) if signal.receiver_nodes else "无"
            lines.append(
                f"{signal_index}. {message.name}.{signal.name}：start={signal.start_bit}，"
                f"length={signal.bit_length}，endianness={signal.endianness}，receivers={receivers}"
            )
            signal_index += 1
    if signal_index == 1:
        lines.append("1. 无。")

    lines.extend(["", "## 路由与硬件对象映射", ""])
    route_index = 1
    for binding in draft.tx_bindings:
        hth = _hardware_object_report(epc, binding.hth)
        if _is_nm_message(dbc, binding.pdu):
            lines.append(
                f"{route_index}. {binding.pdu}：ComM/Nm -> CanNmTxPdu_{binding.pdu} -> "
                f"CanIfTxPdu_{binding.pdu} -> HTH {hth}，status={binding.status}"
            )
        else:
            lines.append(
                f"{route_index}. {binding.pdu}：ComTxIPdu_{binding.pdu} -> PduR -> "
                f"CanIfTxPdu_{binding.pdu} -> HTH {hth}，status={binding.status}"
            )
        route_index += 1
    for binding in draft.rx_bindings:
        hrh = _hardware_object_report(epc, binding.hrh)
        if _is_nm_message(dbc, binding.pdu):
            lines.append(
                f"{route_index}. {binding.pdu}：HRH {hrh} -> CanIfRxPdu_{binding.pdu} -> "
                f"CanNmRxPdu_{binding.pdu}，status={binding.status}"
            )
        else:
            lines.append(
                f"{route_index}. {binding.pdu}：HRH {hrh} -> CanIfRxPdu_{binding.pdu} -> "
                f"PduR -> ComRxIPdu_{binding.pdu}，status={binding.status}"
            )
        route_index += 1
    if route_index == 1:
        lines.append("1. 无。")

    lines.extend(["", "## 排除报文", ""])
    excluded_pdus = _excluded_pdu_items(effective_overrides)
    if not excluded_pdus:
        lines.append("1. 无。")
    else:
        for index, item in enumerate(excluded_pdus, start=1):
            original_name = _excluded_item_field(item, "original_name")
            can_id = _excluded_item_field(item, "can_id")
            status = item.get("status", "manual")
            note = item.get("review_note", "无说明")
            lines.append(f"{index}. {original_name}：can_id={can_id}，status={status}，{note}")

    lines.extend(["", "## HRH filter 缺口建议", ""])
    filter_gap_suggestions = _hrh_filter_gap_suggestions(epc, draft, effective_overrides)
    if not filter_gap_suggestions:
        lines.append("1. 无。")
    else:
        lines.extend(filter_gap_suggestions)

    lines.extend(["", "## 阻断项", ""])
    if not draft.needs_review and not draft.invalid:
        lines.append("1. 无。")
    else:
        index = 1
        for item in draft.needs_review:
            lines.append(f"{index}. `{item.code}`：{item.object}，{item.reason}")
            index += 1
        for item in draft.invalid:
            lines.append(f"{index}. `{item.code}`：{item.object}，{item.message}")
            index += 1
    return "\n".join(lines) + "\n"


def _render_mapping_confirmation_checklist(draft: MappingDraft, effective_overrides: dict | None) -> str:
    lines = [
        "# Mapping 确认清单",
        "",
        "## Network 到 CanController 确认",
        "",
    ]
    for index, binding in enumerate(draft.network_bindings, start=1):
        lines.append(
            f"{index}. {binding.network}：controller={binding.controller or '未绑定'}，"
            f"status={binding.status}，confidence={binding.confidence:.2g}"
        )

    lines.extend(["", "## Tx HTH 绑定确认", ""])
    if not draft.tx_bindings:
        lines.append("1. 无。")
    else:
        for index, binding in enumerate(draft.tx_bindings, start=1):
            lines.append(
                f"{index}. {binding.pdu}：controller={binding.controller or '未绑定'}，"
                f"hth={binding.hth or '未绑定'}，status={binding.status}，can_id={_hex(binding.can_id)}"
            )

    lines.extend(["", "## Rx HRH 绑定确认", ""])
    if not draft.rx_bindings:
        lines.append("1. 无。")
    else:
        for index, binding in enumerate(draft.rx_bindings, start=1):
            lines.append(
                f"{index}. {binding.pdu}：controller={binding.controller or '未绑定'}，"
                f"hrh={binding.hrh or '未绑定'}，status={binding.status}，can_id={_hex(binding.can_id)}"
            )

    lines.extend(["", "## 排除报文确认", ""])
    excluded_pdus = _excluded_pdu_items(effective_overrides)
    if not excluded_pdus:
        lines.append("1. 无。")
    else:
        for index, item in enumerate(excluded_pdus, start=1):
            original_name = _excluded_item_field(item, "original_name")
            can_id = _excluded_item_field(item, "can_id")
            status = item.get("status", "manual")
            note = item.get("review_note", "无说明")
            lines.append(f"{index}. {original_name}：can_id={can_id}，status={status}，确认动作={note}")

    lines.extend(
        [
            "",
            "## 确认要求",
            "",
            "1. 将量产采用的条目改为 manual，并保留工程师评审记录。",
            "2. auto 状态只能作为 MVP 闭环输入，不能直接代表量产确认。",
            "3. excluded_pdus 必须确认是不属于本 ECU，或先修正 Can.epc HRH filter 后移除排除。",
        ]
    )
    return "\n".join(lines) + "\n"


def _excluded_pdu_items(effective_overrides: dict | None) -> list[dict]:
    if not isinstance(effective_overrides, dict):
        return []
    items = effective_overrides.get("excluded_pdus", [])
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def _hrh_filter_patch_suggestions(
    epc: CanEpcImport,
    draft: MappingDraft,
    effective_overrides: dict | None,
) -> list[dict]:
    excluded_pdus = _excluded_pdu_items(effective_overrides)
    if not excluded_pdus:
        return []

    controller = next((binding.controller for binding in draft.network_bindings if binding.controller), None)
    suggestions: list[dict] = []
    for item in excluded_pdus:
        can_id = _parse_mapping_can_id(_excluded_item_field(item, "can_id"))
        if can_id is None:
            continue
        suggestions.append(
            {
                "pdu": str(_excluded_item_field(item, "original_name")),
                "network": str(_excluded_item_field(item, "network")),
                "can_id": _hex(can_id),
                "controller": controller,
                "suggested_operation": "add_or_adjust_receive_hrh_filter",
                "suggested_can_hw_filter_code": _hex(can_id),
                "suggested_can_hw_filter_mask": "0x7FF",
                "suggested_can_id_type": "STANDARD",
                "reason": "No RECEIVE HRH filter covers CAN ID",
                "review_note": "若确认该报文属于本 ECU 接收范围，请在 EB tresos Can.epc 中新增或调整对应 HRH filter；否则保留 excluded_pdus。",
            }
        )
    return suggestions


def _hrh_filter_gap_suggestions(
    epc: CanEpcImport,
    draft: MappingDraft,
    effective_overrides: dict | None,
) -> list[str]:
    excluded_pdus = _excluded_pdu_items(effective_overrides)
    if not excluded_pdus:
        return []

    controller = next((binding.controller for binding in draft.network_bindings if binding.controller), None)
    controller_label = controller or "目标 CanController"
    receive_filters = [
        item
        for item in epc.hardware_objects
        if item.object_type == "receive" and (controller is None or item.controller == controller)
    ]
    receive_filter_summary = _receive_filter_summary(receive_filters)

    lines: list[str] = []
    if receive_filter_summary:
        lines.append(f"1. 现有同 Controller RECEIVE HRH filter：{receive_filter_summary}")
    start_index = 2 if receive_filter_summary else 1
    for index, item in enumerate(excluded_pdus, start=start_index):
        original_name = str(_excluded_item_field(item, "original_name"))
        can_id = _parse_mapping_can_id(_excluded_item_field(item, "can_id"))
        can_id_text = _hex(can_id) if can_id is not None else str(_excluded_item_field(item, "can_id") or "未知")
        lines.append(
            f"{index}. {original_name}：当前 Can.epc 无 RECEIVE HRH filter 覆盖 can_id={can_id_text}；"
            f"建议在 {controller_label} 增加或调整 HRH filter："
            f"CanHwFilterCode={can_id_text}，CanHwFilterMask=0x7FF；"
            "或确认该报文不属于本 ECU 后保留 excluded_pdus。"
        )
    return lines


def _excluded_item_field(item: dict, key: str) -> object:
    pdu_key = item.get("pdu_key")
    if isinstance(pdu_key, dict) and key in pdu_key:
        return pdu_key.get(key)
    return item.get(key, "")


def _parse_mapping_can_id(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value:
        try:
            return int(value, 0)
        except ValueError:
            return None
    return None


def _hex(value: int) -> str:
    return f"0x{value:X}"


def _receive_filter_summary(filters) -> str:
    parts = []
    for item in filters[:5]:
        filter_code = _hex(item.filter_code) if item.filter_code is not None else "未配置"
        filter_mask = _hex(item.filter_mask) if item.filter_mask is not None else "未配置"
        parts.append(f"{item.name}(object_id={item.object_id}, code={filter_code}, mask={filter_mask})")
    if len(filters) > 5:
        parts.append(f"...(+{len(filters) - 5})")
    return "；".join(parts)


def _message_direction(draft: MappingDraft, message_name: str) -> str:
    if any(binding.pdu == message_name for binding in draft.tx_bindings):
        return "tx"
    if any(binding.pdu == message_name for binding in draft.rx_bindings):
        return "rx"
    return "not_mapped"


def _is_nm_message(dbc: DbcImport, message_name: str) -> bool:
    try:
        return dbc.message_by_name(message_name).is_nm
    except KeyError:
        return False


def _hardware_object_report(epc: CanEpcImport, name: str | None) -> str:
    if name is None:
        return "未绑定"
    try:
        hardware_object = epc.hardware_object_by_name(name)
    except KeyError:
        return f"{name} object_id=未知"
    return f"{name} object_id={hardware_object.object_id}"


if __name__ == "__main__":
    raise SystemExit(main())
