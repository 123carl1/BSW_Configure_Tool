"""EB tresos Lin.epc 最小导入器。"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


class LinEpcImportError(ValueError):
    """Lin.epc 输入不满足当前 importer 支持的格式。"""


@dataclass(frozen=True)
class EpcLinChannel:
    name: str
    channel_id: int
    baudrate_bps: int
    hw_channel: str
    node_type: str
    epc_ref: str


@dataclass(frozen=True)
class LinEpcImport:
    channels: tuple[EpcLinChannel, ...]

    def channel_by_name(self, name: str) -> EpcLinChannel:
        for channel in self.channels:
            if channel.name == name:
                return channel
        raise KeyError(name)


def load_lin_epc(path: Path) -> LinEpcImport:
    """从 EB tresos Lin.epc 文件导入 LIN MCAL 通道。"""

    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise LinEpcImportError(f"invalid Lin.epc XML: {path}: {exc}") from exc
    except OSError as exc:
        raise LinEpcImportError(f"failed to read Lin.epc: {path}") from exc
    return parse_lin_epc_root(root)


def parse_lin_epc_root(root: ET.Element) -> LinEpcImport:
    channels: list[EpcLinChannel] = []
    channel_ids: set[int] = set()
    for container in _iter_elements(root, "ECUC-CONTAINER-VALUE"):
        if _definition_tail(container) != "LinChannel":
            continue
        channel = _parse_channel(container)
        if channel.channel_id in channel_ids:
            raise LinEpcImportError(f"DUPLICATE_LIN_CHANNEL_ID {channel.name} channel_id={channel.channel_id}")
        channel_ids.add(channel.channel_id)
        channels.append(channel)
    if not channels:
        raise LinEpcImportError("Lin.epc does not contain LinChannel")
    return LinEpcImport(channels=tuple(channels))


def _parse_channel(container: ET.Element) -> EpcLinChannel:
    name = _required_short_name(container)
    params = _parameter_values(container)
    return EpcLinChannel(
        name=name,
        channel_id=_required_int(params, "LinChannelId", name),
        baudrate_bps=_required_int(params, "LinChannelBaudRate", name),
        hw_channel=_required_text(params, "LinHwChannel", name),
        node_type=_required_text(params, "LinNodeType", name),
        epc_ref=name,
    )


def _iter_elements(root: ET.Element, local_name: str):
    for element in root.iter():
        if _local_name(element.tag) == local_name:
            yield element


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _required_short_name(container: ET.Element) -> str:
    for child in container:
        if _local_name(child.tag) == "SHORT-NAME" and child.text:
            return child.text
    raise LinEpcImportError("ECUC-CONTAINER-VALUE missing SHORT-NAME")


def _definition_tail(container: ET.Element) -> str:
    for child in container:
        if _local_name(child.tag) == "DEFINITION-REF" and child.text:
            return child.text.rsplit("/", 1)[-1]
    return ""


def _parameter_values(container: ET.Element) -> dict[str, str]:
    values: dict[str, str] = {}
    for param in _iter_elements(container, "ECUC-NUMERICAL-PARAM-VALUE"):
        _add_parameter_value(values, param)
    for param in _iter_elements(container, "ECUC-TEXTUAL-PARAM-VALUE"):
        _add_parameter_value(values, param)
    return values


def _add_parameter_value(values: dict[str, str], param: ET.Element) -> None:
    name = ""
    value = ""
    for child in param:
        local = _local_name(child.tag)
        if local == "DEFINITION-REF" and child.text:
            name = child.text.rsplit("/", 1)[-1]
        elif local == "VALUE" and child.text is not None:
            value = child.text
    if name:
        values[name] = value


def _required_text(params: dict[str, str], key: str, channel: str) -> str:
    value = params.get(key)
    if value is None or value == "":
        raise LinEpcImportError(f"{channel} missing {key}")
    return value


def _required_int(params: dict[str, str], key: str, channel: str) -> int:
    value = _required_text(params, key, channel)
    try:
        return int(value, 0)
    except ValueError as exc:
        raise LinEpcImportError(f"{channel} {key} must be integer") from exc
