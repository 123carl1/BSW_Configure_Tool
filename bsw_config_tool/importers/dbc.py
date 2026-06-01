"""DBC 通信矩阵最小导入器。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..bit_layout import signal_bit_positions

# CAN FD 合法 payload 字节数；DBC 中 BO_ 的 DLC 字段按 Vector/CANdb 约定直接是字节数，
# Classical CAN 取 0..8，CAN FD 增补 12/16/20/24/32/48/64。
_VALID_CANFD_BYTES = frozenset({12, 16, 20, 24, 32, 48, 64})


def _is_valid_can_pdu_byte_count(byte_count: int) -> bool:
    return 0 <= byte_count <= 8 or byte_count in _VALID_CANFD_BYTES


_VERSION_RE = re.compile(r'^VERSION\s+"(?P<name>[^"]*)"\s*$')
_NODES_RE = re.compile(r"^BU_:\s*(?P<nodes>.*)$")
_MESSAGE_RE = re.compile(r"^BO_\s+(?P<can_id>\d+)\s+(?P<name>\w+):\s+(?P<dlc>\d+)\s+(?P<sender>\w+)\s*$")
_NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?"
_SIGNAL_RE = re.compile(
    r"^\s*SG_\s+"
    r"(?P<name>\w+)"
    r"(?:\s+(?P<multiplex>M|m\d+))?"
    r"\s*:\s*"
    r"(?P<start_bit>\d+)\|(?P<bit_length>\d+)@(?P<byte_order>[01])(?P<sign>[+-])\s+"
    rf"\((?P<factor>{_NUMBER}),\s*(?P<offset>{_NUMBER})\)\s+"
    rf"\[(?P<minimum>{_NUMBER})\|(?P<maximum>{_NUMBER})\]\s+"
    r'"(?P<unit>[^"]*)"\s+'
    r"(?P<receivers>.*)$"
)
_CYCLE_TIME_RE = re.compile(r'^BA_\s+"GenMsgCycleTime"\s+BO_\s+(?P<can_id>\d+)\s+(?P<cycle>\d+)\s*;\s*$')
_NM_MESSAGE_ATTR_RE = re.compile(
    r'^BA_\s+"(?P<attr>NmMessage|NmAsrMessage)"\s+BO_\s+(?P<can_id>\d+)\s+(?P<value>\d+)\s*;\s*$'
)
_NM_NODE_ATTR_RE = re.compile(
    r'^BA_\s+"(?P<attr>NmNode|NmAsrNode|NmStationAddress|NmAsrNodeIdentifier)"\s+BU_\s+'
    r"(?P<node>\w+)\s+(?P<value>\d+)\s*;\s*$"
)


class DbcImportError(ValueError):
    """DBC 输入不满足当前 importer 支持的格式。"""


@dataclass(frozen=True)
class DbcDiagnostic:
    code: str
    object: str
    message: str
    source_ref: str
    details: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DbcSignal:
    name: str
    start_bit: int
    bit_length: int
    endianness: str
    is_signed: bool
    factor: float
    offset: float
    minimum: float
    maximum: float
    unit: str
    receiver_nodes: tuple[str, ...]
    multiplex: str | None
    source_ref: str


@dataclass(frozen=True)
class DbcMessage:
    name: str
    raw_can_id: int
    can_id: int
    can_id_type: str
    dlc: int
    sender: str
    signals: tuple[DbcSignal, ...]
    cycle_time_ms: int | None
    source_ref: str
    is_nm: bool = False
    is_asr_nm: bool = False
    is_canfd: bool = False

    def signal_by_name(self, name: str) -> DbcSignal:
        for signal in self.signals:
            if signal.name == name:
                return signal
        raise KeyError(name)


@dataclass(frozen=True)
class DbcNmNode:
    name: str
    node_identifier: int | None
    is_nm_node: bool


@dataclass(frozen=True)
class DbcImport:
    network_name: str
    nodes: tuple[str, ...]
    messages: tuple[DbcMessage, ...]
    nm_nodes: tuple[DbcNmNode, ...]
    unsupported: tuple[DbcDiagnostic, ...]

    def message_by_name(self, name: str) -> DbcMessage:
        for message in self.messages:
            if message.name == name:
                return message
        raise KeyError(name)

    def nm_node_by_name(self, name: str) -> DbcNmNode:
        for node in self.nm_nodes:
            if node.name == name:
                return node
        raise KeyError(name)


def load_dbc(path: Path) -> DbcImport:
    """从 DBC 文件加载通信矩阵子集。"""

    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise DbcImportError(f"failed to read DBC: {path}") from exc

    # DBC 标准未强制编码。国内主机厂常用 GB18030/GBK 携带中文单位或注释，
    # Vector CANdb++ 默认导出 ISO-8859-1。按 UTF-8 → GB18030 → Latin-1 顺序回退，
    # Latin-1 一定能解码（1:1 字节映射）保证 ASCII 子集兜底可用。
    text: str | None = None
    last_error: UnicodeDecodeError | None = None
    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError as exc:
            last_error = exc
    if text is None:
        raise DbcImportError(f"failed to decode DBC text: {path}") from last_error
    return parse_dbc_text(text, source_name=path.name)


def parse_dbc_text(text: str, source_name: str = "<dbc>") -> DbcImport:
    """解析当前 MVP 所需的 DBC 子集。"""

    network_name = ""
    version_seen = False
    nodes: tuple[str, ...] = ()
    messages: list[DbcMessage] = []
    unsupported: list[DbcDiagnostic] = []
    cycle_times: dict[int, int] = {}
    nm_message_attrs: dict[int, dict[str, int]] = {}
    nm_node_attrs: dict[str, dict[str, int]] = {}
    current_message_index: int | None = None
    # Vector CANdb++ 的 VECTOR__INDEPENDENT_SIG_MSG 等虚拟报文不参与总线收发，
    # 其 SG_ 行应一并跳过，避免触发 SIGNAL_OUT_OF_PDU 校验。
    skip_signals_until_next_message = False

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip()
        if not line:
            continue

        version_match = _VERSION_RE.match(line)
        if version_match:
            network_name = version_match.group("name")
            version_seen = True
            continue

        nodes_match = _NODES_RE.match(line)
        if nodes_match:
            node_text = nodes_match.group("nodes").strip()
            nodes = tuple(node_text.split()) if node_text else ()
            continue

        message_match = _MESSAGE_RE.match(line)
        if message_match:
            raw_can_id = int(message_match.group("can_id"), 10)
            message_name = message_match.group("name")
            dlc = int(message_match.group("dlc"), 10)

            # Vector CANdb++ 独立信号虚拟报文：固定名 VECTOR__INDEPENDENT_SIG_MSG，
            # 用于挂载未分配给真实报文的信号（DLC 通常为 0），不参与总线收发，
            # 按 DBC 规范应跳过其 SG_ 行并记入 unsupported。
            if message_name == "VECTOR__INDEPENDENT_SIG_MSG":
                unsupported.append(
                    DbcDiagnostic(
                        code="UNSUPPORTED_VECTOR_INDEPENDENT_SIG_MSG",
                        object=message_name,
                        message="Vector CANdb++ independent signal pseudo-message is skipped",
                        source_ref=f"{source_name}:{line_no}",
                        details={"raw_can_id": f"0x{raw_can_id:X}", "dlc": str(dlc)},
                    )
                )
                current_message_index = None
                skip_signals_until_next_message = True
                continue

            skip_signals_until_next_message = False
            can_id, can_id_type = _decode_can_id(raw_can_id, message_name, source_name, line_no)
            if not _is_valid_can_pdu_byte_count(dlc):
                raise DbcImportError(
                    f"{source_name}:{line_no}: DLC_OUT_OF_RANGE {message_name} dlc={dlc} "
                    f"(allowed: 0..8 for Classical CAN, 12/16/20/24/32/48/64 for CAN FD)"
                )
            is_canfd = dlc > 8
            message = DbcMessage(
                name=message_name,
                raw_can_id=raw_can_id,
                can_id=can_id,
                can_id_type=can_id_type,
                dlc=dlc,
                sender=message_match.group("sender"),
                signals=(),
                cycle_time_ms=None,
                source_ref=f"{source_name}:{line_no}",
                is_canfd=is_canfd,
            )
            messages.append(message)
            current_message_index = len(messages) - 1
            if can_id_type != "standard":
                unsupported.append(
                    DbcDiagnostic(
                        code="UNSUPPORTED_CAN_ID_TYPE",
                        object=message.name,
                        message="MVP only supports standard CAN ID",
                        source_ref=message.source_ref,
                        details={
                            "raw_can_id": f"0x{raw_can_id:X}",
                            "can_id": f"0x{can_id:X}",
                        },
                    )
                )
            continue

        signal_match = _SIGNAL_RE.match(line)
        if signal_match:
            if skip_signals_until_next_message:
                continue
            if current_message_index is None:
                raise DbcImportError(f"{source_name}:{line_no}: signal appears before any message")
            signal = _parse_signal(signal_match, source_name, line_no)
            message = messages[current_message_index]
            _validate_signal_for_message(message, signal)
            messages[current_message_index] = replace(message, signals=message.signals + (signal,))
            if signal.multiplex is not None:
                unsupported.append(
                    DbcDiagnostic(
                        code="UNSUPPORTED_MULTIPLEXED_SIGNAL",
                        object=f"{message.name}.{signal.name}",
                        message="MVP does not support multiplexed signal",
                        source_ref=signal.source_ref,
                        details={"multiplex": signal.multiplex},
                    )
                )
            continue

        cycle_match = _CYCLE_TIME_RE.match(line)
        if cycle_match:
            cycle_times[int(cycle_match.group("can_id"), 10)] = int(cycle_match.group("cycle"), 10)
            continue

        nm_message_match = _NM_MESSAGE_ATTR_RE.match(line)
        if nm_message_match:
            can_id = int(nm_message_match.group("can_id"), 10)
            nm_message_attrs.setdefault(can_id, {})[nm_message_match.group("attr")] = int(
                nm_message_match.group("value"), 10
            )
            continue

        nm_node_match = _NM_NODE_ATTR_RE.match(line)
        if nm_node_match:
            node = nm_node_match.group("node")
            nm_node_attrs.setdefault(node, {})[nm_node_match.group("attr")] = int(
                nm_node_match.group("value"), 10
            )
            continue

        stripped = line.lstrip()
        if stripped.startswith("BO_ "):
            raise DbcImportError(f"DBC_MESSAGE_FORMAT {source_name}:{line_no}: {line}")
        if stripped.startswith("SG_ "):
            raise DbcImportError(f"DBC_SIGNAL_FORMAT {source_name}:{line_no}: {line}")
        if stripped.startswith('BA_ "GenMsgCycleTime"'):
            raise DbcImportError(f"DBC_CYCLE_TIME_FORMAT {source_name}:{line_no}: {line}")

    if not version_seen:
        raise DbcImportError(f"{source_name}: missing VERSION")
    if not network_name:
        # VERSION "" 是 Vector CANdb++ 默认导出值。用源文件名 stem 兜底，确保
        # 多份 DBC 不会出现 PduKey(network="") 冲突，也便于 mapping_override 定位。
        stem = source_name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        if stem.lower().endswith(".dbc"):
            stem = stem[:-4]
        network_name = stem or source_name

    messages = [
        replace(
            message,
            cycle_time_ms=cycle_times.get(message.raw_can_id),
            is_nm=_is_nm_message(message.raw_can_id, nm_message_attrs),
            is_asr_nm=_is_asr_nm_message(message.raw_can_id, nm_message_attrs),
        )
        for message in messages
    ]
    nm_nodes = tuple(_nm_node_from_attrs(node, attrs) for node, attrs in sorted(nm_node_attrs.items()))

    return DbcImport(
        network_name=network_name,
        nodes=nodes,
        messages=tuple(messages),
        nm_nodes=nm_nodes,
        unsupported=tuple(unsupported),
    )


def _is_nm_message(raw_can_id: int, attrs: dict[int, dict[str, int]]) -> bool:
    values = attrs.get(raw_can_id, {})
    return values.get("NmMessage", 0) != 0 or values.get("NmAsrMessage", 0) != 0


def _is_asr_nm_message(raw_can_id: int, attrs: dict[int, dict[str, int]]) -> bool:
    return attrs.get(raw_can_id, {}).get("NmAsrMessage", 0) != 0


def _nm_node_from_attrs(name: str, attrs: dict[str, int]) -> DbcNmNode:
    node_identifier = attrs.get("NmAsrNodeIdentifier", attrs.get("NmStationAddress"))
    return DbcNmNode(
        name=name,
        node_identifier=node_identifier,
        is_nm_node=attrs.get("NmAsrNode", attrs.get("NmNode", 0)) != 0,
    )


def _decode_can_id(raw_can_id: int, message_name: str, source_name: str, line_no: int) -> tuple[int, str]:
    if raw_can_id & 0x80000000:
        return raw_can_id & 0x1FFFFFFF, "extended"
    if raw_can_id > 0x7FF:
        raise DbcImportError(
            f"CAN_ID_OUT_OF_RANGE {message_name} 0x{raw_can_id:X} at {source_name}:{line_no}"
        )
    return raw_can_id, "standard"


def _parse_signal(match: re.Match[str], source_name: str, line_no: int) -> DbcSignal:
    receiver_text = match.group("receivers").strip()
    receivers = tuple(item.strip() for item in receiver_text.split(",") if item.strip())
    bit_length = int(match.group("bit_length"), 10)
    if bit_length <= 0:
        raise DbcImportError(f"{source_name}:{line_no}: SIGNAL_INVALID_LENGTH {match.group('name')}")
    return DbcSignal(
        name=match.group("name"),
        start_bit=int(match.group("start_bit"), 10),
        bit_length=bit_length,
        endianness="little" if match.group("byte_order") == "1" else "big",
        is_signed=match.group("sign") == "-",
        factor=float(match.group("factor")),
        offset=float(match.group("offset")),
        minimum=float(match.group("minimum")),
        maximum=float(match.group("maximum")),
        unit=match.group("unit"),
        receiver_nodes=receivers,
        multiplex=match.group("multiplex"),
        source_ref=f"{source_name}:{line_no}",
    )


def _validate_signal_for_message(message: DbcMessage, signal: DbcSignal) -> None:
    positions = signal_bit_positions(signal.start_bit, signal.bit_length, signal.endianness)
    if positions and (min(positions) < 0 or max(positions) >= message.dlc * 8):
        pdu_last_bit = message.dlc * 8 - 1
        pdu_range = "empty" if pdu_last_bit < 0 else f"0..{pdu_last_bit}"
        raise DbcImportError(
            f"{signal.source_ref}: SIGNAL_OUT_OF_PDU {message.name}.{signal.name} "
            f"uses bits {min(positions)}..{max(positions)} but DLC is {message.dlc} "
            f"(PDU bits {pdu_range})"
        )

    for existing in message.signals:
        overlap = set(positions) & set(
            signal_bit_positions(existing.start_bit, existing.bit_length, existing.endianness)
        )
        if overlap:
            overlap_bits = ",".join(str(bit) for bit in sorted(overlap))
            raise DbcImportError(
                f"{signal.source_ref}: SIGNAL_OVERLAP {message.name}.{signal.name} "
                f"overlaps {message.name}.{existing.name} at bits {overlap_bits}"
            )
