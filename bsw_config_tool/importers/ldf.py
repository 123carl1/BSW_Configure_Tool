"""LIN LDF 最小导入器。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


class LdfImportError(ValueError):
    """LDF 输入不满足当前 importer 支持的格式。"""


@dataclass(frozen=True)
class LdfDiagnostic:
    code: str
    object: str
    message: str
    source_ref: str


@dataclass(frozen=True)
class LdfNode:
    name: str
    role: str
    timebase_ms: str | None = None
    jitter_ms: str | None = None


@dataclass(frozen=True)
class LdfNodeAttribute:
    name: str
    configured_nad: int | None = None
    p2_min_ms: int | None = None
    n_as_timeout_ms: int | None = None
    n_cr_timeout_ms: int | None = None


@dataclass(frozen=True)
class LdfSignal:
    name: str
    width: int
    init_values: tuple[int, ...]
    publisher: str
    subscribers: tuple[str, ...]
    source_ref: str


@dataclass(frozen=True)
class LdfFrameSignal:
    signal: str
    start_bit: int


@dataclass(frozen=True)
class LdfFrame:
    name: str
    frame_type: str
    frame_id: int
    publisher: str
    length: int
    signals: tuple[LdfFrameSignal, ...]
    source_ref: str


@dataclass(frozen=True)
class LdfScheduleEntry:
    frame: str
    delay_ms: int
    source_ref: str


@dataclass(frozen=True)
class LdfScheduleTable:
    name: str
    entries: tuple[LdfScheduleEntry, ...]


@dataclass(frozen=True)
class LdfImport:
    protocol_version: str
    language_version: str
    baudrate_bps: int
    channel_name: str
    nodes: tuple[LdfNode, ...]
    signals: tuple[LdfSignal, ...]
    frames: tuple[LdfFrame, ...]
    schedules: tuple[LdfScheduleTable, ...]
    node_attributes: tuple[LdfNodeAttribute, ...] = field(default_factory=tuple)
    unsupported: tuple[LdfDiagnostic, ...] = field(default_factory=tuple)

    def master_node(self) -> LdfNode:
        for node in self.nodes:
            if node.role == "master":
                return node
        raise KeyError("master")

    def frame_by_name(self, name: str) -> LdfFrame:
        for frame in self.frames:
            if frame.name == name:
                return frame
        raise KeyError(name)


def load_ldf(path: Path) -> LdfImport:
    """从 LIN LDF 文件导入节点、帧和调度表。"""

    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="gb18030")
    except OSError as exc:
        raise LdfImportError(f"failed to read LDF: {path}") from exc

    try:
        return parse_ldf_text(text)
    except ValueError as exc:
        raise LdfImportError(f"invalid LDF: {path}: {exc}") from exc


def parse_ldf_text(text: str) -> LdfImport:
    clean = _strip_comments(text)
    protocol_version = _parse_version(clean, "LIN_protocol_version")
    language_version = _parse_version(clean, "LIN_language_version")
    baudrate_bps = _parse_baudrate(clean)
    channel_name = _parse_channel_name(clean)
    nodes = tuple(_parse_nodes(clean))
    signals = tuple(_parse_signals(clean))
    frames = tuple(_parse_frames(clean))
    schedules = tuple(_parse_schedules(clean))
    node_attributes = tuple(_parse_node_attributes(clean))
    unsupported = tuple(_unsupported_for_model(nodes, frames, schedules))

    if not nodes:
        raise ValueError("Nodes section not found or empty")
    if not any(node.role == "master" for node in nodes):
        raise ValueError("Master node not found")
    if not frames:
        raise ValueError("Unconditional_frames section not found or empty")
    if not schedules:
        raise ValueError("Schedule_tables section not found or empty")

    return LdfImport(
        protocol_version=protocol_version,
        language_version=language_version,
        baudrate_bps=baudrate_bps,
        channel_name=channel_name,
        nodes=nodes,
        signals=signals,
        frames=frames,
        schedules=schedules,
        node_attributes=node_attributes,
        unsupported=unsupported,
    )


def _strip_comments(text: str) -> str:
    output: list[str] = []
    index = 0
    in_string = False
    escaped = False

    while index < len(text):
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""
        if in_string:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            output.append(char)
            index += 1
            continue
        if char == "/" and next_char == "/":
            index += 2
            while index < len(text) and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and next_char == "*":
            index += 2
            while index + 1 < len(text) and not (text[index] == "*" and text[index + 1] == "/"):
                output.append("\n" if text[index] in "\r\n" else " ")
                index += 1
            index += 2
            continue
        output.append(char)
        index += 1
    return "".join(output)


def _find_matching_brace(text: str, open_index: int) -> int:
    depth = 0
    in_string = False
    escaped = False
    for index in range(open_index, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    raise ValueError("未找到匹配右花括号")


def _find_section(text: str, section_name: str) -> str:
    match = re.search(r"\b" + re.escape(section_name) + r"\b\s*\{", text, flags=re.ASCII)
    if match is None:
        return ""
    open_index = text.find("{", match.start())
    close_index = _find_matching_brace(text, open_index)
    return text[open_index + 1 : close_index]


def _split_top_level(text: str, separator: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_string = False
    escaped = False
    for index, char in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == separator and depth == 0:
            part = text[start:index].strip()
            if part:
                parts.append(part)
            start = index + 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _iter_blocks(section_text: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    cursor = 0
    while cursor < len(section_text):
        open_index = section_text.find("{", cursor)
        if open_index < 0:
            break
        prefix = section_text[cursor:open_index].strip()
        close_index = _find_matching_brace(section_text, open_index)
        body = section_text[open_index + 1 : close_index]
        if prefix:
            blocks.append((prefix, body))
        cursor = close_index + 1
    return blocks


def _parse_version(text: str, key: str) -> str:
    match = re.search(r"\b" + re.escape(key) + r'\b\s*=\s*"([^"]+)"\s*;', text)
    return match.group(1) if match else ""


def _parse_baudrate(text: str) -> int:
    match = re.search(r"\bLIN_speed\b\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*kbps\s*;", text)
    if match is None:
        return 0
    kbps = Decimal(match.group(1))
    return int((kbps * Decimal(1000)).to_integral_value(rounding=ROUND_HALF_UP))


def _parse_channel_name(text: str) -> str:
    match = re.search(r'\bChannel_name\b\s*=\s*"([^"]+)"\s*;', text)
    return match.group(1) if match else ""


def _parse_nodes(text: str) -> list[LdfNode]:
    section = _find_section(text, "Nodes")
    nodes: list[LdfNode] = []
    master = re.search(
        r"\bMaster\b\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*([0-9.]+)\s*ms\s*,\s*([0-9.]+)\s*ms\s*;",
        section,
    )
    if master is not None:
        nodes.append(
            LdfNode(
                name=master.group(1),
                role="master",
                timebase_ms=master.group(2),
                jitter_ms=master.group(3),
            )
        )
    slaves = re.search(r"\bSlaves\b\s*:\s*([^;]+)\s*;", section)
    if slaves is not None:
        for slave in _split_top_level(slaves.group(1), ","):
            name = slave.strip()
            if name:
                nodes.append(LdfNode(name=name, role="slave"))
    return nodes


def _parse_signals(text: str) -> list[LdfSignal]:
    section = _find_section(text, "Signals")
    signals: list[LdfSignal] = []
    for statement in _split_top_level(section, ";"):
        if ":" not in statement:
            continue
        name, rest = statement.split(":", 1)
        parts = _split_top_level(rest, ",")
        if len(parts) < 2:
            continue
        init_text = parts[1].strip()
        if init_text.startswith("{") and init_text.endswith("}"):
            init_values = tuple(_parse_int(item) for item in _split_top_level(init_text[1:-1], ","))
        else:
            init_values = (_parse_int(init_text),)
        signals.append(
            LdfSignal(
                name=name.strip(),
                width=_parse_int(parts[0]),
                init_values=init_values,
                publisher=parts[2].strip() if len(parts) >= 3 else "",
                subscribers=tuple(item.strip() for item in parts[3:] if item.strip()),
                source_ref=name.strip(),
            )
        )
    return signals


def _parse_frames(text: str) -> list[LdfFrame]:
    frames: list[LdfFrame] = []
    frames.extend(_parse_frame_section(text, "Unconditional_frames", "unconditional"))
    frames.extend(_parse_frame_section(text, "Frames", "unconditional"))
    frames.extend(_parse_frame_section(text, "Diagnostic_frames", "diagnostic"))
    return frames


def _parse_frame_section(text: str, section_name: str, frame_type: str) -> list[LdfFrame]:
    section = _find_section(text, section_name)
    frames: list[LdfFrame] = []
    for prefix, body in _iter_blocks(section):
        if ":" not in prefix:
            continue
        name, rest = prefix.split(":", 1)
        parts = _split_top_level(rest, ",")
        if len(parts) < 3 and frame_type != "diagnostic":
            continue
        frame_id = _parse_int(parts[0])
        if frame_type == "diagnostic" and len(parts) == 1:
            publisher = _diagnostic_publisher(frame_id, text)
            length = 8
        else:
            publisher = parts[1].strip()
            length = _parse_int(parts[2])
        frame_signals: list[LdfFrameSignal] = []
        for statement in _split_top_level(body, ";"):
            signal_parts = _split_top_level(statement, ",")
            if len(signal_parts) >= 2:
                frame_signals.append(LdfFrameSignal(signal=signal_parts[0].strip(), start_bit=_parse_int(signal_parts[1])))
        frames.append(
            LdfFrame(
                name=name.strip(),
                frame_type=frame_type,
                frame_id=frame_id,
                publisher=publisher,
                length=length,
                signals=tuple(frame_signals),
                source_ref=name.strip(),
            )
        )
    return frames


def _parse_schedules(text: str) -> list[LdfScheduleTable]:
    section = _find_section(text, "Schedule_tables")
    schedules: list[LdfScheduleTable] = []
    for name, body in _iter_blocks(section):
        entries: list[LdfScheduleEntry] = []
        for statement in _split_top_level(body, ";"):
            match = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s+delay\s+([0-9]+)\s*ms\s*$", statement)
            if match is None:
                continue
            entries.append(
                LdfScheduleEntry(
                    frame=match.group(1),
                    delay_ms=int(match.group(2)),
                    source_ref=f"{name.strip()}.{match.group(1)}",
                )
            )
        if entries:
            schedules.append(LdfScheduleTable(name=name.strip(), entries=tuple(entries)))
    return schedules


def _parse_node_attributes(text: str) -> list[LdfNodeAttribute]:
    section = _find_section(text, "Node_attributes")
    attributes: list[LdfNodeAttribute] = []
    for name, body in _iter_blocks(section):
        attributes.append(
            LdfNodeAttribute(
                name=name.strip(),
                configured_nad=_parse_optional_int(body, "configured_NAD"),
                p2_min_ms=_parse_optional_ms(body, "P2_min"),
                n_as_timeout_ms=_parse_optional_ms(body, "N_As_timeout"),
                n_cr_timeout_ms=_parse_optional_ms(body, "N_Cr_timeout"),
            )
        )
    return attributes


def _parse_optional_int(text: str, key: str) -> int | None:
    match = re.search(r"\b" + re.escape(key) + r"\b\s*=\s*([^;\s]+)\s*;", text)
    return _parse_int(match.group(1)) if match else None


def _parse_optional_ms(text: str, key: str) -> int | None:
    match = re.search(r"\b" + re.escape(key) + r"\b\s*=\s*([0-9]+)\s*ms\s*;", text)
    return int(match.group(1)) if match else None


def _diagnostic_publisher(frame_id: int, text: str) -> str:
    nodes = _parse_nodes(text)
    if frame_id == 0x3C:
        for node in nodes:
            if node.role == "master":
                return node.name
    if frame_id == 0x3D:
        for node in nodes:
            if node.role == "slave":
                return node.name
    return ""


def _unsupported_for_model(
    nodes: tuple[LdfNode, ...] | list[LdfNode],
    frames: tuple[LdfFrame, ...] | list[LdfFrame],
    schedules: tuple[LdfScheduleTable, ...] | list[LdfScheduleTable],
) -> list[LdfDiagnostic]:
    unsupported: list[LdfDiagnostic] = []
    master_count = sum(1 for node in nodes if node.role == "master")
    if master_count != 1:
        unsupported.append(
            LdfDiagnostic(
                code="UNSUPPORTED_MASTER_COUNT",
                object="Nodes",
                message="MVP only supports exactly one LIN master",
                source_ref="Nodes",
            )
        )
    for frame in frames:
        if frame.frame_type != "unconditional" and frame.frame_id not in (0x3C, 0x3D):
            unsupported.append(
                LdfDiagnostic(
                    code="UNSUPPORTED_FRAME_TYPE",
                    object=frame.name,
                    message=f"MVP only generates unconditional frames; got {frame.frame_type}",
                    source_ref=frame.source_ref,
                )
            )
    for schedule in schedules:
        if not schedule.entries:
            unsupported.append(
                LdfDiagnostic(
                    code="EMPTY_SCHEDULE",
                    object=schedule.name,
                    message="Schedule table has no supported frame entries",
                    source_ref=schedule.name,
                )
            )
    return unsupported


def _parse_int(token: str) -> int:
    return int(token.strip().rstrip(",;"), 0)
