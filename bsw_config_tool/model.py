"""最小 CAN 通信配置模型与校验。"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .bit_layout import signal_bit_positions


_C_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_CAN_ID_TYPES = {"standard", "extended"}
_DIRECTIONS = {"tx", "rx"}
_ENDIANNESS = {"little", "big"}
_SIGNAL_TYPES = {
    "boolean",
    "uint8",
    "uint16",
    "uint32",
    "uint64",
    "sint8",
    "sint16",
    "sint32",
    "sint64",
}
_TRANSFER_PROPERTIES = {
    "pending",
    "triggered",
    "triggered_on_change",
}
_NVM_MANAGEMENT_TYPES = {"native"}
_NVM_CRC_TYPES = {"none", "crc8", "crc16", "crc32"}
_CANTP_ADDRESSING_FORMATS = {"normal"}
_ECUM_INIT_STAGES = ("Det", "BswM", "CanIf", "PduR", "Com", "ComM", "NvM", "CanTp", "Dem", "Dcm")
_ECUM_SHUTDOWN_STAGES = ("Dcm", "Dem", "CanTp", "NvM", "ComM", "Com", "PduR", "CanIf")
_BSWM_ECUM_MODES = {"ECUM_STARTUP", "ECUM_RUN", "ECUM_WAKEUP", "ECUM_SHUTDOWN"}
_BSWM_ACTIONS = {"InitCommunication", "EnableCommunication", "ValidateWakeup", "PrepareShutdown"}


class ConfigError(ValueError):
    """配置文件不满足 MVP 模型约束。"""


@dataclass(frozen=True)
class CanController:
    name: str
    controller_id: int
    can_driver_id: int
    hth: int
    hrh: int


@dataclass(frozen=True)
class Signal:
    name: str
    start_bit: int
    bit_length: int
    endianness: str
    type: str
    transfer_property: str


@dataclass(frozen=True)
class Pdu:
    name: str
    direction: str
    controller: str
    hardware_object: int
    can_id: int
    can_id_type: str
    dlc: int
    signals: tuple[Signal, ...]
    cycle_time_ms: int | None = None
    is_nm: bool = False
    is_canfd: bool = False
    com_enabled: bool = True
    pdur_route_enabled: bool = True
    pdur_source_module: str = "auto"
    canif_rx_route_pdu: str | None = None


@dataclass(frozen=True)
class PduRTpBridge:
    nsdu_name: str


# CAN FD 合法 payload 字节数，与 DBC importer 保持一致。
_VALID_CANFD_BYTES = frozenset({12, 16, 20, 24, 32, 48, 64})


def _is_valid_can_pdu_byte_count(byte_count: int) -> bool:
    return 0 <= byte_count <= 8 or byte_count in _VALID_CANFD_BYTES


@dataclass(frozen=True)
class NetworkManagement:
    network_handle: int
    node_id: int
    tx_pdu: str
    rx_pdus: tuple[str, ...]
    nid_position: int
    cbv_position: int
    main_function_period_ms: int = 5
    msg_cycle_time_ms: int = 100
    msg_cycle_offset_ms: int = 0
    msg_timeout_time_ms: int = 20
    repeat_message_time_ms: int = 1500
    timeout_time_ms: int = 2000
    wait_bus_sleep_time_ms: int = 1500
    immediate_nm_transmissions: int = 0
    pn_enabled: bool = False
    pnc_bits: tuple[int, ...] = ()


@dataclass(frozen=True)
class NvMBlock:
    name: str
    block_id: int
    length: int
    management_type: str
    ram_block_symbol: str
    rom_block_symbol: str
    nv_block_symbol: str
    rom_default: tuple[int, ...]
    crc: bool
    crc_type: str
    write_protected: bool
    write_once: bool
    select_block_for_readall: bool
    select_block_for_writeall: bool
    immediate_write: bool
    job_priority: int


@dataclass(frozen=True)
class CanTpConfig:
    addressing_format: str
    block_size: int
    stmin_ms: int
    n_as_ms: int
    n_ar_ms: int
    n_bs_ms: int
    n_br_ms: int
    n_cs_ms: int
    n_cr_ms: int


@dataclass(frozen=True)
class DiagnosticDid:
    name: str
    did: int
    nvm_block: str
    read: bool
    write: bool
    read_session: str | None
    write_session: str | None
    read_security_level: str | None
    write_security_level: str | None


@dataclass(frozen=True)
class DcmSession:
    name: str
    id: int


@dataclass(frozen=True)
class DcmSecurityLevel:
    name: str
    level: int
    request_seed_subfunction: int
    send_key_subfunction: int
    seed: int
    algorithm: str
    algorithm_mask: int
    max_attempts: int
    delay_ticks: int
    generate_seed_function: str | None
    compare_key_function: str | None


@dataclass(frozen=True)
class DcmRoutine:
    name: str
    routine_id: int
    start_session: str
    security_level: str
    result: int
    bind_nvm_block: str | None
    response_pending_ticks: int


@dataclass(frozen=True)
class DemEvent:
    name: str
    event_id: int
    dtc: int
    status: int
    severity: int
    functional_unit: int
    active: bool
    confirmation_threshold: int
    failed_debounce_threshold: int
    aging_threshold: int
    event_memory_nvm_block: str | None
    snapshot_record_number: int
    snapshot_data: tuple[int, ...]
    extended_record_number: int
    extended_data: tuple[int, ...]


@dataclass(frozen=True)
class DiagnosticsConfig:
    rx_pdu: str
    tx_pdu: str
    max_payload_length: int
    main_function_period_ms: int
    p2_server_ms: int
    p2_star_server_ms: int
    s3_server_ms: int
    cantp: CanTpConfig
    dids: tuple[DiagnosticDid, ...]
    sessions: tuple[DcmSession, ...]
    security_levels: tuple[DcmSecurityLevel, ...]
    routines: tuple[DcmRoutine, ...]
    dem_events: tuple[DemEvent, ...]
    dem_events_explicit: bool


@dataclass(frozen=True)
class EcuMWakeupSource:
    wakeup_source: int
    bswm_mode: str
    validation_timeout_ticks: int


@dataclass(frozen=True)
class BswMActionList:
    name: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class BswMModeRule:
    requested_mode: str
    action_list: str
    priority: int


@dataclass(frozen=True)
class BswSystemConfig:
    ecum_init_sequence: tuple[str, ...]
    ecum_shutdown_sequence: tuple[str, ...]
    ecum_wakeup_sources: tuple[EcuMWakeupSource, ...]
    bswm_action_lists: tuple[BswMActionList, ...]
    bswm_mode_rules: tuple[BswMModeRule, ...]


@dataclass(frozen=True)
class BswProject:
    name: str
    controllers: tuple[CanController, ...]
    pdus: tuple[Pdu, ...]
    com_main_tx_time_base_ms: int = 1
    network_management: NetworkManagement | None = None
    nvm_blocks: tuple[NvMBlock, ...] = ()
    diagnostics: DiagnosticsConfig | None = None
    system: BswSystemConfig | None = None
    pdur_tp_bridge: PduRTpBridge | None = None

    @property
    def tx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.pdus if pdu.direction == "tx")

    @property
    def rx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.pdus if pdu.direction == "rx")

    @property
    def com_pdus(self) -> tuple[Pdu, ...]:
        diagnostic_pdu_names = set()
        if self.diagnostics is not None:
            diagnostic_pdu_names = {self.diagnostics.rx_pdu, self.diagnostics.tx_pdu}
        return tuple(
            pdu
            for pdu in self.pdus
            if pdu.com_enabled and (not pdu.is_nm) and (pdu.name not in diagnostic_pdu_names)
        )

    @property
    def com_tx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.com_pdus if pdu.direction == "tx")

    @property
    def com_rx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.com_pdus if pdu.direction == "rx")

    @property
    def nm_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.pdus if pdu.is_nm)

    @property
    def nm_tx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.tx_pdus if pdu.is_nm)

    @property
    def nm_rx_pdus(self) -> tuple[Pdu, ...]:
        return tuple(pdu for pdu in self.rx_pdus if pdu.is_nm)

    @property
    def tx_signals(self) -> tuple[Signal, ...]:
        return tuple(signal for pdu in self.com_tx_pdus for signal in pdu.signals)

    @property
    def rx_signals(self) -> tuple[Signal, ...]:
        return tuple(signal for pdu in self.com_rx_pdus for signal in pdu.signals)


def load_project(path: Path) -> BswProject:
    """从 JSON 文件加载并校验项目配置。"""

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"failed to read config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON config: {exc}") from exc
    return project_from_dict(data)


def project_from_dict(data: dict[str, Any]) -> BswProject:
    name = _required_str(data, "project", "project")
    _validate_identifier(name, "project")

    controllers_data = _required_list(data, "controllers", "project")
    pdus_data = _required_list(data, "pdus", "project")

    controllers = tuple(_parse_controller(item, index) for index, item in enumerate(controllers_data))
    _reject_duplicate_names((controller.name for controller in controllers), "controller")
    controller_names = {controller.name for controller in controllers}

    pdus = tuple(_parse_pdu(item, index, controller_names) for index, item in enumerate(pdus_data))
    _reject_duplicate_names((pdu.name for pdu in pdus), "PDU")
    pdu_by_name = {pdu.name: pdu for pdu in pdus}
    _validate_pdu_routing_refs(pdus, pdu_by_name)

    com_main_tx_time_base_ms = _optional_int(data, "com_main_tx_time_base_ms", 1, "project")
    if com_main_tx_time_base_ms <= 0:
        raise ConfigError("project.com_main_tx_time_base_ms must be > 0")
    network_management = _parse_network_management(data.get("network_management"), pdu_by_name)
    nvm_blocks_data = data.get("nvm_blocks", [])
    if not isinstance(nvm_blocks_data, list):
        raise ConfigError("project.nvm_blocks must be a list")
    nvm_blocks = tuple(_parse_nvm_block(item, index) for index, item in enumerate(nvm_blocks_data))
    _reject_duplicate_names((block.name for block in nvm_blocks), "NvM block")
    _reject_duplicate_names((str(block.block_id) for block in nvm_blocks), "NvM block_id")
    _reject_duplicate_names((block.ram_block_symbol for block in nvm_blocks), "NvM ram_block_symbol")
    _reject_duplicate_names((block.rom_block_symbol for block in nvm_blocks), "NvM rom_block_symbol")
    _reject_duplicate_names((block.nv_block_symbol for block in nvm_blocks), "NvM nv_block_symbol")
    nvm_block_by_name = {block.name: block for block in nvm_blocks}
    diagnostics = _parse_diagnostics(data.get("diagnostics"), pdu_by_name, nvm_block_by_name)
    system = _parse_bsw_system(data.get("system"), network_management, nvm_blocks, diagnostics)
    pdur_tp_bridge = _parse_pdur_tp_bridge(data.get("pdur_tp_bridge"))

    return BswProject(
        name=name,
        controllers=controllers,
        pdus=pdus,
        com_main_tx_time_base_ms=com_main_tx_time_base_ms,
        network_management=network_management,
        nvm_blocks=nvm_blocks,
        diagnostics=diagnostics,
        system=system,
        pdur_tp_bridge=pdur_tp_bridge,
    )


def _parse_controller(data: Any, index: int) -> CanController:
    if not isinstance(data, dict):
        raise ConfigError(f"controllers[{index}] must be an object")

    name = _required_str(data, "name", f"controllers[{index}]")
    _validate_identifier(name, f"controllers[{index}].name")

    return CanController(
        name=name,
        controller_id=_required_int(data, "controller_id", f"controllers[{index}]"),
        can_driver_id=_optional_int(data, "can_driver_id", 0, f"controllers[{index}]"),
        hth=_optional_int(data, "hth", 0, f"controllers[{index}]"),
        hrh=_optional_int(data, "hrh", 0, f"controllers[{index}]"),
    )


def _parse_pdu(data: Any, index: int, controller_names: set[str]) -> Pdu:
    if not isinstance(data, dict):
        raise ConfigError(f"pdus[{index}] must be an object")

    path = f"pdus[{index}]"
    name = _required_str(data, "name", path)
    _validate_identifier(name, f"{path}.name")

    direction = _required_str(data, "direction", path).lower()
    if direction not in _DIRECTIONS:
        raise ConfigError(f"{path}.direction must be tx or rx")

    controller = _required_str(data, "controller", path)
    if controller not in controller_names:
        raise ConfigError(f"{path}.controller references unknown controller: {controller}")

    can_id_type = _optional_str(data, "can_id_type", "standard", path).lower()
    if can_id_type not in _CAN_ID_TYPES:
        raise ConfigError(f"{path}.can_id_type must be standard or extended")

    can_id = _required_int(data, "can_id", path)
    if can_id_type == "standard" and not 0 <= can_id <= 0x7FF:
        raise ConfigError(f"{path}.can_id standard CAN ID must be 0..0x7FF")
    if can_id_type == "extended" and not 0 <= can_id <= 0x1FFFFFFF:
        raise ConfigError(f"{path}.can_id extended CAN ID must be 0..0x1FFFFFFF")

    dlc = _required_int(data, "dlc", path)
    if not _is_valid_can_pdu_byte_count(dlc):
        raise ConfigError(
            f"{path}.dlc must be 0..8 (Classical CAN) or 12/16/20/24/32/48/64 (CAN FD), got {dlc}"
        )
    is_canfd = _optional_bool(data, "is_canfd", dlc > 8, path)
    if dlc > 8 and not is_canfd:
        raise ConfigError(f"{path}.is_canfd must be true when dlc > 8 (got dlc={dlc})")

    cycle_time_ms = _optional_cycle_time(data, path)
    com_enabled = _optional_bool(data, "com_enabled", True, path)
    pdur_route_enabled = _optional_bool(data, "pdur_route_enabled", True, path)
    pdur_source_module = _optional_str(data, "pdur_source_module", "auto", path).lower()
    if pdur_source_module not in {"auto", "com", "canif"}:
        raise ConfigError(f"{path}.pdur_source_module must be auto, com or canif")
    canif_rx_route_pdu = _optional_str_or_none(data, "canif_rx_route_pdu", path)
    if canif_rx_route_pdu is not None:
        _validate_identifier(canif_rx_route_pdu, f"{path}.canif_rx_route_pdu")
        if direction != "rx":
            raise ConfigError(f"{path}.canif_rx_route_pdu is only valid for rx PDU")

    signals_data = _required_list(data, "signals", path)
    signals = tuple(_parse_signal(item, signal_index, path, dlc) for signal_index, item in enumerate(signals_data))
    _reject_duplicate_names((signal.name for signal in signals), f"{path}.signal")
    _validate_non_overlapping_signals(signals, path)

    return Pdu(
        name=name,
        direction=direction,
        controller=controller,
        hardware_object=_optional_int(data, "hardware_object", 0, path),
        can_id=can_id,
        can_id_type=can_id_type,
        dlc=dlc,
        signals=signals,
        cycle_time_ms=cycle_time_ms,
        is_nm=_optional_bool(data, "is_nm", False, path),
        is_canfd=is_canfd,
        com_enabled=com_enabled,
        pdur_route_enabled=pdur_route_enabled,
        pdur_source_module=pdur_source_module,
        canif_rx_route_pdu=canif_rx_route_pdu,
    )


def _validate_pdu_routing_refs(pdus: tuple[Pdu, ...], pdu_by_name: dict[str, Pdu]) -> None:
    for pdu in pdus:
        if pdu.canif_rx_route_pdu is None:
            continue
        target = pdu_by_name.get(pdu.canif_rx_route_pdu)
        if target is None:
            raise ConfigError(f"PDU {pdu.name}.canif_rx_route_pdu references unknown PDU: {pdu.canif_rx_route_pdu}")
        if target.direction != "rx":
            raise ConfigError(f"PDU {pdu.name}.canif_rx_route_pdu must reference an rx PDU")
        if not target.pdur_route_enabled:
            raise ConfigError(f"PDU {pdu.name}.canif_rx_route_pdu must reference a PduR-routed PDU")


def _parse_pdur_tp_bridge(data: Any) -> PduRTpBridge | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ConfigError("pdur_tp_bridge must be an object")
    nsdu_name = _required_str(data, "nsdu_name", "pdur_tp_bridge")
    _validate_identifier(nsdu_name, "pdur_tp_bridge.nsdu_name")
    return PduRTpBridge(nsdu_name=nsdu_name)


def _parse_network_management(data: Any, pdu_by_name: dict[str, Pdu]) -> NetworkManagement | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ConfigError("network_management must be an object")

    path = "network_management"
    tx_pdu = _required_str(data, "tx_pdu", path)
    if tx_pdu not in pdu_by_name:
        raise ConfigError(f"{path}.tx_pdu references unknown PDU: {tx_pdu}")
    if pdu_by_name[tx_pdu].direction != "tx" or not pdu_by_name[tx_pdu].is_nm:
        raise ConfigError(f"{path}.tx_pdu must reference a tx NM PDU")

    rx_pdus_data = _required_list(data, "rx_pdus", path)
    rx_pdus: list[str] = []
    for index, rx_pdu in enumerate(rx_pdus_data):
        if not isinstance(rx_pdu, str) or not rx_pdu:
            raise ConfigError(f"{path}.rx_pdus[{index}] must be a non-empty string")
        if rx_pdu not in pdu_by_name:
            raise ConfigError(f"{path}.rx_pdus[{index}] references unknown PDU: {rx_pdu}")
        if pdu_by_name[rx_pdu].direction != "rx" or not pdu_by_name[rx_pdu].is_nm:
            raise ConfigError(f"{path}.rx_pdus[{index}] must reference an rx NM PDU")
        rx_pdus.append(rx_pdu)

    node_id = _required_int(data, "node_id", path)
    if not 0 <= node_id <= 0xFF:
        raise ConfigError(f"{path}.node_id must be 0..255")

    network_handle = _optional_int(data, "network_handle", 0, path)
    if not 0 <= network_handle <= 0xFF:
        raise ConfigError(f"{path}.network_handle must be 0..255")

    nid_position = _required_pdu_byte_position(data, "nid_position", path)
    cbv_position = _required_pdu_byte_position(data, "cbv_position", path)

    pnc_bits = tuple(_parse_pnc_bits(data.get("pnc_bits", []), pdu_by_name[tx_pdu].dlc, path))
    pn_enabled = _optional_bool(data, "pn_enabled", bool(pnc_bits), path)
    if pnc_bits and not pn_enabled:
        raise ConfigError(f"{path}.pnc_bits requires pn_enabled")

    return NetworkManagement(
        network_handle=network_handle,
        node_id=node_id,
        tx_pdu=tx_pdu,
        rx_pdus=tuple(rx_pdus),
        nid_position=nid_position,
        cbv_position=cbv_position,
        main_function_period_ms=_positive_optional_int(data, "main_function_period_ms", 5, path),
        msg_cycle_time_ms=_positive_optional_int(data, "msg_cycle_time_ms", 100, path),
        msg_cycle_offset_ms=_non_negative_optional_int(data, "msg_cycle_offset_ms", 0, path),
        msg_timeout_time_ms=_positive_optional_int(data, "msg_timeout_time_ms", 20, path),
        repeat_message_time_ms=_positive_optional_int(data, "repeat_message_time_ms", 1500, path),
        timeout_time_ms=_positive_optional_int(data, "timeout_time_ms", 2000, path),
        wait_bus_sleep_time_ms=_positive_optional_int(data, "wait_bus_sleep_time_ms", 1500, path),
        immediate_nm_transmissions=_non_negative_optional_int(data, "immediate_nm_transmissions", 0, path),
        pn_enabled=pn_enabled,
        pnc_bits=pnc_bits,
    )


def _parse_nvm_block(data: Any, index: int) -> NvMBlock:
    if not isinstance(data, dict):
        raise ConfigError(f"nvm_blocks[{index}] must be an object")

    path = f"nvm_blocks[{index}]"
    name = _required_str(data, "name", path)
    _validate_identifier(name, f"{path}.name")

    block_id = _required_int(data, "block_id", path)
    if block_id < 2 or block_id > 0xFFFF:
        raise ConfigError(f"{path}.block_id must be 2..65535")

    length = _required_int(data, "length", path)
    if length <= 0 or length > 0xFFFF:
        raise ConfigError(f"{path}.length must be 1..65535")

    management_type = _optional_str(data, "management_type", "native", path).lower()
    if management_type not in _NVM_MANAGEMENT_TYPES:
        raise ConfigError(f"{path}.management_type must be native")

    ram_block_symbol = _required_str(data, "ram_block_symbol", path)
    _validate_identifier(ram_block_symbol, f"{path}.ram_block_symbol")

    rom_block_symbol = _optional_str(data, "rom_block_symbol", f"NvM_RomBlock_{name}", path)
    _validate_identifier(rom_block_symbol, f"{path}.rom_block_symbol")

    nv_block_symbol = _optional_str(data, "nv_block_symbol", f"NvM_NvBlock_{name}", path)
    _validate_identifier(nv_block_symbol, f"{path}.nv_block_symbol")

    use_crc = _optional_bool(data, "crc", False, path)
    crc_type = _optional_str(data, "crc_type", "crc16" if use_crc else "none", path).lower()
    if crc_type not in _NVM_CRC_TYPES:
        raise ConfigError(f"{path}.crc_type must be none, crc8, crc16, or crc32")
    if use_crc and crc_type == "none":
        raise ConfigError(f"{path}.crc_type must not be none when crc is enabled")

    job_priority = _optional_int(data, "job_priority", 0, path)
    if job_priority < 0 or job_priority > 0xFF:
        raise ConfigError(f"{path}.job_priority must be 0..255")

    rom_default = tuple(_parse_nvm_rom_default(data.get("rom_default"), length, path))
    return NvMBlock(
        name=name,
        block_id=block_id,
        length=length,
        management_type=management_type,
        ram_block_symbol=ram_block_symbol,
        rom_block_symbol=rom_block_symbol,
        nv_block_symbol=nv_block_symbol,
        rom_default=rom_default,
        crc=use_crc,
        crc_type=crc_type,
        write_protected=_optional_bool(data, "write_protected", False, path),
        write_once=_optional_bool(data, "write_once", False, path),
        select_block_for_readall=_optional_bool(data, "select_block_for_readall", True, path),
        select_block_for_writeall=_optional_bool(data, "select_block_for_writeall", True, path),
        immediate_write=_optional_bool(data, "immediate_write", False, path),
        job_priority=job_priority,
    )


def _parse_nvm_rom_default(data: Any, length: int, path: str) -> list[int]:
    if isinstance(data, str):
        text = data.strip()
        if text.startswith(("0x", "0X")):
            text = text[2:]
        if len(text) != length * 2:
            raise ConfigError(f"{path}.rom_default length must match length")
        try:
            values = [int(text[index : index + 2], 16) for index in range(0, len(text), 2)]
        except ValueError as exc:
            raise ConfigError(f"{path}.rom_default must be hex bytes") from exc
        return values

    if not isinstance(data, list):
        raise ConfigError(f"{path}.rom_default must be a byte list or hex string")

    if len(data) != length:
        raise ConfigError(f"{path}.rom_default length must match length")

    values: list[int] = []
    for index, item in enumerate(data):
        value = _to_int(item, f"{path}.rom_default[{index}]")
        if value < 0 or value > 0xFF:
            raise ConfigError(f"{path}.rom_default[{index}] must be 0..255")
        values.append(value)
    return values


def _parse_diagnostics(
    data: Any,
    pdu_by_name: dict[str, Pdu],
    nvm_block_by_name: dict[str, NvMBlock],
) -> DiagnosticsConfig | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ConfigError("diagnostics must be an object")

    path = "diagnostics"
    rx_pdu = _required_str(data, "rx_pdu", path)
    if rx_pdu not in pdu_by_name:
        raise ConfigError(f"{path}.rx_pdu references unknown PDU: {rx_pdu}")
    if pdu_by_name[rx_pdu].direction != "rx":
        raise ConfigError(f"{path}.rx_pdu must reference an rx PDU")
    if pdu_by_name[rx_pdu].dlc != 8:
        raise ConfigError(f"{path}.rx_pdu must reference an 8-byte CAN PDU")
    if pdu_by_name[rx_pdu].is_nm:
        raise ConfigError(f"{path}.rx_pdu must not reference an NM PDU")

    tx_pdu = _required_str(data, "tx_pdu", path)
    if tx_pdu not in pdu_by_name:
        raise ConfigError(f"{path}.tx_pdu references unknown PDU: {tx_pdu}")
    if pdu_by_name[tx_pdu].direction != "tx":
        raise ConfigError(f"{path}.tx_pdu must reference a tx PDU")
    if pdu_by_name[tx_pdu].dlc != 8:
        raise ConfigError(f"{path}.tx_pdu must reference an 8-byte CAN PDU")
    if pdu_by_name[tx_pdu].is_nm:
        raise ConfigError(f"{path}.tx_pdu must not reference an NM PDU")

    max_payload_length = _optional_int(data, "max_payload_length", 64, path)
    if max_payload_length < 8 or max_payload_length > 4095:
        raise ConfigError(f"{path}.max_payload_length must be 8..4095")

    cantp = _parse_cantp_config(data.get("cantp", {}), path)
    sessions = _parse_dcm_sessions(data.get("sessions", []))
    security_levels = _parse_dcm_security_levels(data.get("security_levels", []))
    dids_data = _required_list(data, "dids", path)
    dids = tuple(
        _parse_diagnostic_did(
            item,
            index,
            nvm_block_by_name,
            {session.name for session in sessions},
            {level.name for level in security_levels},
        )
        for index, item in enumerate(dids_data)
    )
    if not dids:
        raise ConfigError(f"{path}.dids must contain at least one DID")
    _reject_duplicate_names((item.name for item in dids), "diagnostic DID")
    _reject_duplicate_names((str(item.did) for item in dids), "diagnostic DID")
    for index, did in enumerate(dids):
        block = nvm_block_by_name[did.nvm_block]
        if (block.length + 3) > max_payload_length:
            raise ConfigError(f"{path}.dids[{index}].nvm_block length exceeds diagnostics.max_payload_length")
    routines = _parse_dcm_routines(
        data.get("routines", []),
        {session.name for session in sessions},
        {level.name for level in security_levels},
        nvm_block_by_name,
    )
    dem_events = _parse_dem_events(data.get("dem_events", []), max_payload_length, nvm_block_by_name)
    dem_events_explicit = len(data.get("dem_events", [])) > 0

    return DiagnosticsConfig(
        rx_pdu=rx_pdu,
        tx_pdu=tx_pdu,
        max_payload_length=max_payload_length,
        main_function_period_ms=_positive_optional_int(data, "main_function_period_ms", 10, path),
        p2_server_ms=_positive_optional_int(data, "p2_server_ms", 50, path),
        p2_star_server_ms=_positive_optional_int(data, "p2_star_server_ms", 500, path),
        s3_server_ms=_positive_optional_int(data, "s3_server_ms", 5000, path),
        cantp=cantp,
        dids=dids,
        sessions=sessions,
        security_levels=security_levels,
        routines=routines,
        dem_events=dem_events,
        dem_events_explicit=dem_events_explicit,
    )


def _parse_bsw_system(
    data: Any,
    network_management: NetworkManagement | None,
    nvm_blocks: tuple[NvMBlock, ...],
    diagnostics: DiagnosticsConfig | None,
) -> BswSystemConfig:
    default_init_sequence = _default_ecum_init_sequence(network_management, nvm_blocks, diagnostics)
    default_shutdown_sequence = _default_ecum_shutdown_sequence(network_management, nvm_blocks, diagnostics)
    default_wakeup_sources = (EcuMWakeupSource(0x00000020, "ECUM_WAKEUP", 10),)
    default_bswm_action_lists = _default_bswm_action_lists()
    default_bswm_mode_rules = _default_bswm_mode_rules()

    if data is None:
        return BswSystemConfig(
            ecum_init_sequence=default_init_sequence,
            ecum_shutdown_sequence=default_shutdown_sequence,
            ecum_wakeup_sources=default_wakeup_sources,
            bswm_action_lists=default_bswm_action_lists,
            bswm_mode_rules=default_bswm_mode_rules,
        )
    if not isinstance(data, dict):
        raise ConfigError("system must be an object")

    ecum_data = data.get("ecum", {})
    if not isinstance(ecum_data, dict):
        raise ConfigError("system.ecum must be an object")

    init_sequence = _parse_ecum_stage_sequence(
        ecum_data.get("init_sequence"),
        default_init_sequence,
        _ECUM_INIT_STAGES,
        "system.ecum.init_sequence",
        "init",
    )
    shutdown_sequence = _parse_ecum_stage_sequence(
        ecum_data.get("shutdown_sequence"),
        default_shutdown_sequence,
        _ECUM_SHUTDOWN_STAGES,
        "system.ecum.shutdown_sequence",
        "shutdown",
    )
    wakeup_sources = _parse_ecum_wakeup_sources(
        ecum_data.get("wakeup_sources"),
        default_wakeup_sources,
        "system.ecum.wakeup_sources",
    )
    bswm_data = data.get("bswm", {})
    if not isinstance(bswm_data, dict):
        raise ConfigError("system.bswm must be an object")
    bswm_action_lists = _parse_bswm_action_lists(
        bswm_data.get("action_lists"),
        default_bswm_action_lists,
        "system.bswm.action_lists",
    )
    bswm_mode_rules = _parse_bswm_mode_rules(
        bswm_data.get("mode_rules"),
        default_bswm_mode_rules,
        {action_list.name for action_list in bswm_action_lists},
        "system.bswm.mode_rules",
    )

    return BswSystemConfig(
        ecum_init_sequence=init_sequence,
        ecum_shutdown_sequence=shutdown_sequence,
        ecum_wakeup_sources=wakeup_sources,
        bswm_action_lists=bswm_action_lists,
        bswm_mode_rules=bswm_mode_rules,
    )


def _default_ecum_init_sequence(
    network_management: NetworkManagement | None,
    nvm_blocks: tuple[NvMBlock, ...],
    diagnostics: DiagnosticsConfig | None,
) -> tuple[str, ...]:
    sequence = ["Det", "BswM", "CanIf", "PduR", "Com"]
    if network_management is not None:
        sequence.append("ComM")
    if nvm_blocks:
        sequence.append("NvM")
    if diagnostics is not None:
        sequence.extend(["CanTp", "Dem", "Dcm"])
    return tuple(sequence)


def _default_ecum_shutdown_sequence(
    network_management: NetworkManagement | None,
    nvm_blocks: tuple[NvMBlock, ...],
    diagnostics: DiagnosticsConfig | None,
) -> tuple[str, ...]:
    sequence: list[str] = []
    if diagnostics is not None:
        sequence.extend(["Dcm", "Dem", "CanTp"])
    if nvm_blocks:
        sequence.append("NvM")
    if network_management is not None:
        sequence.append("ComM")
    sequence.extend(["Com", "PduR", "CanIf"])
    return tuple(sequence)


def _default_bswm_action_lists() -> tuple[BswMActionList, ...]:
    return (
        BswMActionList("Startup", ("InitCommunication", "EnableCommunication")),
        BswMActionList("Run", ("EnableCommunication",)),
        BswMActionList("Wakeup", ("ValidateWakeup",)),
        BswMActionList("Shutdown", ("PrepareShutdown",)),
    )


def _default_bswm_mode_rules() -> tuple[BswMModeRule, ...]:
    return (
        BswMModeRule("ECUM_RUN", "Shutdown", 1),
        BswMModeRule("ECUM_STARTUP", "Startup", 20),
        BswMModeRule("ECUM_RUN", "Run", 30),
        BswMModeRule("ECUM_WAKEUP", "Wakeup", 40),
        BswMModeRule("ECUM_SHUTDOWN", "Shutdown", 50),
    )


def _parse_ecum_stage_sequence(
    data: Any,
    default_sequence: tuple[str, ...],
    allowed_stages: tuple[str, ...],
    path: str,
    stage_kind: str,
) -> tuple[str, ...]:
    if data is None:
        return default_sequence
    if not isinstance(data, list):
        raise ConfigError(f"{path} must be a list")
    if not data:
        raise ConfigError(f"{path} must contain at least one stage")

    stages: list[str] = []
    for index, item in enumerate(data):
        item_path = f"{path}[{index}]"
        if not isinstance(item, str) or not item:
            raise ConfigError(f"{item_path} must be a non-empty string")
        if item not in allowed_stages:
            raise ConfigError(f"{item_path} unknown EcuM {stage_kind} stage: {item}")
        stages.append(item)
    _reject_duplicate_names(stages, f"EcuM {stage_kind} stage")
    return tuple(stages)


def _parse_ecum_wakeup_sources(
    data: Any,
    default_sources: tuple[EcuMWakeupSource, ...],
    path: str,
) -> tuple[EcuMWakeupSource, ...]:
    if data is None:
        return default_sources
    if not isinstance(data, list):
        raise ConfigError(f"{path} must be a list")
    if not data:
        raise ConfigError(f"{path} must contain at least one wakeup source")

    sources: list[EcuMWakeupSource] = []
    for index, item in enumerate(data):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(f"{item_path} must be an object")
        wakeup_source = _required_int(item, "source", item_path)
        if wakeup_source <= 0 or wakeup_source > 0xFFFFFFFF:
            raise ConfigError(f"{item_path}.source must be 1..0xFFFFFFFF")
        bswm_mode = _optional_str(item, "bswm_mode", "ECUM_WAKEUP", item_path)
        if bswm_mode not in _BSWM_ECUM_MODES:
            raise ConfigError(f"{item_path}.bswm_mode must be one of: {', '.join(sorted(_BSWM_ECUM_MODES))}")
        validation_timeout_ticks = _optional_int(item, "validation_timeout_ticks", 10, item_path)
        if validation_timeout_ticks < 0 or validation_timeout_ticks > 0xFFFF:
            raise ConfigError(f"{item_path}.validation_timeout_ticks must be 0..65535")
        sources.append(
            EcuMWakeupSource(
                wakeup_source=wakeup_source,
                bswm_mode=bswm_mode,
                validation_timeout_ticks=validation_timeout_ticks,
            )
        )
    _reject_duplicate_names((str(source.wakeup_source) for source in sources), "EcuM wakeup source")
    return tuple(sources)


def _parse_bswm_action_lists(
    data: Any,
    default_action_lists: tuple[BswMActionList, ...],
    path: str,
) -> tuple[BswMActionList, ...]:
    if data is None:
        return default_action_lists
    if not isinstance(data, list):
        raise ConfigError(f"{path} must be a list")
    if not data:
        raise ConfigError(f"{path} must contain at least one action list")

    action_lists: list[BswMActionList] = []
    for index, item in enumerate(data):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(f"{item_path} must be an object")
        name = _required_str(item, "name", item_path)
        _validate_identifier(name, f"{item_path}.name")
        actions_data = item.get("actions")
        if not isinstance(actions_data, list):
            raise ConfigError(f"{item_path}.actions must be a list")
        if not actions_data:
            raise ConfigError(f"{item_path}.actions must contain at least one action")
        actions: list[str] = []
        for action_index, action in enumerate(actions_data):
            action_path = f"{item_path}.actions[{action_index}]"
            if not isinstance(action, str) or not action:
                raise ConfigError(f"{action_path} must be a non-empty string")
            if action not in _BSWM_ACTIONS:
                raise ConfigError(f"{action_path} unknown BswM action: {action}")
            actions.append(action)
        action_lists.append(BswMActionList(name=name, actions=tuple(actions)))
    _reject_duplicate_names((action_list.name for action_list in action_lists), "BswM action_list")
    return tuple(action_lists)


def _parse_bswm_mode_rules(
    data: Any,
    default_mode_rules: tuple[BswMModeRule, ...],
    action_list_names: set[str],
    path: str,
) -> tuple[BswMModeRule, ...]:
    if data is None:
        return default_mode_rules
    if not isinstance(data, list):
        raise ConfigError(f"{path} must be a list")
    if not data:
        raise ConfigError(f"{path} must contain at least one mode rule")

    mode_rules: list[BswMModeRule] = []
    for index, item in enumerate(data):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(f"{item_path} must be an object")
        requested_mode = _required_str(item, "requested_mode", item_path)
        if requested_mode not in _BSWM_ECUM_MODES:
            raise ConfigError(f"{item_path}.requested_mode must be one of: {', '.join(sorted(_BSWM_ECUM_MODES))}")
        action_list = _required_str(item, "action_list", item_path)
        if action_list not in action_list_names:
            raise ConfigError(f"{item_path}.action_list references unknown BswM action_list: {action_list}")
        priority = _required_int(item, "priority", item_path)
        if priority < 0 or priority > 0xFF:
            raise ConfigError(f"{item_path}.priority must be 0..255")
        mode_rules.append(BswMModeRule(requested_mode=requested_mode, action_list=action_list, priority=priority))
    return tuple(mode_rules)


def _parse_cantp_config(data: Any, parent_path: str) -> CanTpConfig:
    if not isinstance(data, dict):
        raise ConfigError(f"{parent_path}.cantp must be an object")

    path = f"{parent_path}.cantp"
    addressing_format = _optional_str(data, "addressing_format", "normal", path).lower()
    if addressing_format not in _CANTP_ADDRESSING_FORMATS:
        raise ConfigError(f"{path}.addressing_format must be normal")

    block_size = _optional_int(data, "block_size", 0, path)
    if block_size < 0 or block_size > 0xFF:
        raise ConfigError(f"{path}.block_size must be 0..255")

    stmin_ms = _optional_int(data, "stmin_ms", 0, path)
    if stmin_ms < 0 or stmin_ms > 0x7F:
        raise ConfigError(f"{path}.stmin_ms must be 0..127")

    return CanTpConfig(
        addressing_format=addressing_format,
        block_size=block_size,
        stmin_ms=stmin_ms,
        n_as_ms=_positive_optional_int(data, "n_as_ms", 50, path),
        n_ar_ms=_positive_optional_int(data, "n_ar_ms", 50, path),
        n_bs_ms=_positive_optional_int(data, "n_bs_ms", 75, path),
        n_br_ms=_positive_optional_int(data, "n_br_ms", 75, path),
        n_cs_ms=_positive_optional_int(data, "n_cs_ms", 100, path),
        n_cr_ms=_positive_optional_int(data, "n_cr_ms", 100, path),
    )


def _parse_diagnostic_did(
    data: Any,
    index: int,
    nvm_block_by_name: dict[str, NvMBlock],
    session_names: set[str],
    security_level_names: set[str],
) -> DiagnosticDid:
    if not isinstance(data, dict):
        raise ConfigError(f"diagnostics.dids[{index}] must be an object")

    path = f"diagnostics.dids[{index}]"
    name = _required_str(data, "name", path)
    _validate_identifier(name, f"{path}.name")

    did = _required_int(data, "did", path)
    if did < 0 or did > 0xFFFF:
        raise ConfigError(f"{path}.did must be 0..0xFFFF")

    nvm_block = _required_str(data, "nvm_block", path)
    if nvm_block not in nvm_block_by_name:
        raise ConfigError(f"{path}.nvm_block references unknown NvM block: {nvm_block}")

    read_session = _optional_str_or_none(data, "read_session", path)
    if read_session is not None and read_session not in session_names:
        raise ConfigError(f"{path}.read_session references unknown Dcm session: {read_session}")
    write_session = _optional_str_or_none(data, "write_session", path)
    if write_session is not None and write_session not in session_names:
        raise ConfigError(f"{path}.write_session references unknown Dcm session: {write_session}")
    read_security_level = _optional_str_or_none(data, "read_security_level", path)
    if read_security_level is not None and read_security_level not in security_level_names:
        raise ConfigError(f"{path}.read_security_level references unknown Dcm security level: {read_security_level}")
    write_security_level = _optional_str_or_none(data, "write_security_level", path)
    if write_security_level is not None and write_security_level not in security_level_names:
        raise ConfigError(f"{path}.write_security_level references unknown Dcm security level: {write_security_level}")

    return DiagnosticDid(
        name=name,
        did=did,
        nvm_block=nvm_block,
        read=_optional_bool(data, "read", True, path),
        write=_optional_bool(data, "write", True, path),
        read_session=read_session,
        write_session=write_session,
        read_security_level=read_security_level,
        write_security_level=write_security_level,
    )


def _parse_dcm_sessions(data: Any) -> tuple[DcmSession, ...]:
    if not isinstance(data, list):
        raise ConfigError("diagnostics.sessions must be a list")
    if not data:
        data = [
            {"name": "DefaultSession", "id": 0x01},
            {"name": "ExtendedSession", "id": 0x03},
        ]

    sessions: list[DcmSession] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ConfigError(f"diagnostics.sessions[{index}] must be an object")
        path = f"diagnostics.sessions[{index}]"
        name = _required_str(item, "name", path)
        _validate_identifier(name, f"{path}.name")
        session_id = _required_int(item, "id", path)
        if session_id < 0 or session_id > 0x7F:
            raise ConfigError(f"{path}.id must be 0..0x7F")
        sessions.append(DcmSession(name=name, id=session_id))

    _reject_duplicate_names((session.name for session in sessions), "Dcm session")
    _reject_duplicate_names((str(session.id) for session in sessions), "Dcm session id")
    return tuple(sessions)


def _parse_dcm_security_levels(data: Any) -> tuple[DcmSecurityLevel, ...]:
    if not isinstance(data, list):
        raise ConfigError("diagnostics.security_levels must be a list")

    levels: list[DcmSecurityLevel] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ConfigError(f"diagnostics.security_levels[{index}] must be an object")
        path = f"diagnostics.security_levels[{index}]"
        name = _required_str(item, "name", path)
        _validate_identifier(name, f"{path}.name")
        level = _required_int(item, "level", path)
        request_seed_subfunction = _required_int(item, "request_seed_subfunction", path)
        send_key_subfunction = _required_int(item, "send_key_subfunction", path)
        seed = _required_int(item, "seed", path)
        algorithm = _required_str(item, "algorithm", path).lower()
        algorithm_mask = _optional_int(item, "algorithm_mask", 0xFFFFFFFF, path)
        max_attempts = _optional_int(item, "max_attempts", 3, path)
        delay_ticks = _optional_int(item, "delay_ticks", 0, path)
        generate_seed_function = _optional_str_or_none(item, "generate_seed_function", path)
        compare_key_function = _optional_str_or_none(item, "compare_key_function", path)
        if level <= 0 or level > 0x7F:
            raise ConfigError(f"{path}.level must be 1..0x7F")
        for key_name, value in (
            ("request_seed_subfunction", request_seed_subfunction),
            ("send_key_subfunction", send_key_subfunction),
        ):
            if value <= 0 or value > 0x7F:
                raise ConfigError(f"{path}.{key_name} must be 1..0x7F")
        if seed < 0 or seed > 0xFFFFFFFF:
            raise ConfigError(f"{path}.seed must be 0..0xFFFFFFFF")
        if algorithm not in {"xor32", "external"}:
            raise ConfigError(f"{path}.algorithm must be one of: xor32, external")
        if algorithm_mask < 0 or algorithm_mask > 0xFFFFFFFF:
            raise ConfigError(f"{path}.algorithm_mask must be 0..0xFFFFFFFF")
        if max_attempts <= 0 or max_attempts > 0xFF:
            raise ConfigError(f"{path}.max_attempts must be 1..255")
        if delay_ticks < 0 or delay_ticks > 0xFFFF:
            raise ConfigError(f"{path}.delay_ticks must be 0..65535")
        if algorithm == "external":
            if generate_seed_function is None or compare_key_function is None:
                raise ConfigError(
                    f"{path}.external algorithm requires generate_seed_function and compare_key_function"
                )
            _validate_identifier(generate_seed_function, f"{path}.generate_seed_function")
            _validate_identifier(compare_key_function, f"{path}.compare_key_function")
        elif generate_seed_function is not None or compare_key_function is not None:
            raise ConfigError(
                f"{path}.generate_seed_function/compare_key_function are only valid for external algorithm"
            )
        levels.append(
            DcmSecurityLevel(
                name=name,
                level=level,
                request_seed_subfunction=request_seed_subfunction,
                send_key_subfunction=send_key_subfunction,
                seed=seed,
                algorithm=algorithm,
                algorithm_mask=algorithm_mask,
                max_attempts=max_attempts,
                delay_ticks=delay_ticks,
                generate_seed_function=generate_seed_function,
                compare_key_function=compare_key_function,
            )
        )

    _reject_duplicate_names((level.name for level in levels), "Dcm security level")
    _reject_duplicate_names((str(level.level) for level in levels), "Dcm security level id")
    _reject_duplicate_names((str(level.request_seed_subfunction) for level in levels), "Dcm requestSeed subfunction")
    _reject_duplicate_names((str(level.send_key_subfunction) for level in levels), "Dcm sendKey subfunction")
    return tuple(levels)


def _parse_dcm_routines(
    data: Any,
    session_names: set[str],
    security_level_names: set[str],
    nvm_block_by_name: dict[str, NvMBlock],
) -> tuple[DcmRoutine, ...]:
    if not isinstance(data, list):
        raise ConfigError("diagnostics.routines must be a list")

    routines: list[DcmRoutine] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ConfigError(f"diagnostics.routines[{index}] must be an object")
        path = f"diagnostics.routines[{index}]"
        name = _required_str(item, "name", path)
        _validate_identifier(name, f"{path}.name")
        routine_id = _required_int(item, "routine_id", path)
        if routine_id < 0 or routine_id > 0xFFFF:
            raise ConfigError(f"{path}.routine_id must be 0..0xFFFF")
        start_session = _required_str(item, "start_session", path)
        if start_session not in session_names:
            raise ConfigError(f"{path}.start_session references unknown Dcm session: {start_session}")
        security_level = _required_str(item, "security_level", path)
        if security_level not in security_level_names:
            raise ConfigError(f"{path}.security_level references unknown Dcm security level: {security_level}")
        result = _optional_int(item, "result", 0, path)
        if result < 0 or result > 0xFFFF:
            raise ConfigError(f"{path}.result must be 0..0xFFFF")
        response_pending_ticks = _optional_int(item, "response_pending_ticks", 0, path)
        if response_pending_ticks < 0 or response_pending_ticks > 0xFFFF:
            raise ConfigError(f"{path}.response_pending_ticks must be 0..65535")
        bind_nvm_block = item.get("bind_nvm_block")
        if bind_nvm_block is not None:
            if not isinstance(bind_nvm_block, str) or not bind_nvm_block:
                raise ConfigError(f"{path}.bind_nvm_block must be a non-empty string")
            if bind_nvm_block not in nvm_block_by_name:
                raise ConfigError(f"{path}.bind_nvm_block references unknown NvM block: {bind_nvm_block}")
        routines.append(
            DcmRoutine(
                name=name,
                routine_id=routine_id,
                start_session=start_session,
                security_level=security_level,
                result=result,
                bind_nvm_block=bind_nvm_block,
                response_pending_ticks=response_pending_ticks,
            )
        )

    _reject_duplicate_names((routine.name for routine in routines), "Dcm routine")
    _reject_duplicate_names((str(routine.routine_id) for routine in routines), "Dcm routine id")
    return tuple(routines)


def _parse_dem_events(
    data: Any,
    max_payload_length: int,
    nvm_block_by_name: dict[str, NvMBlock],
) -> tuple[DemEvent, ...]:
    if not isinstance(data, list):
        raise ConfigError("diagnostics.dem_events must be a list")
    if not data:
        data = [
            {
                "name": "DefaultDtc",
                "event_id": 1,
                "dtc": 0x123456,
                "status": 0x08,
                "snapshot_data": [],
                "extended_data": [],
            }
        ]

    events: list[DemEvent] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ConfigError(f"diagnostics.dem_events[{index}] must be an object")
        path = f"diagnostics.dem_events[{index}]"
        name = _required_str(item, "name", path)
        _validate_identifier(name, f"{path}.name")
        event_id = _required_int(item, "event_id", path)
        dtc = _required_int(item, "dtc", path)
        status = _optional_int(item, "status", 0x08, path)
        severity = _optional_int(item, "severity", 0, path)
        functional_unit = _optional_int(item, "functional_unit", 0, path)
        active = _optional_bool(item, "active", status != 0, path)
        confirmation_threshold = _optional_int(item, "confirmation_threshold", 2, path)
        failed_debounce_threshold = _optional_int(item, "failed_debounce_threshold", 1, path)
        aging_threshold = _optional_int(item, "aging_threshold", 0, path)
        event_memory_nvm_block = _optional_str_or_none(item, "event_memory_nvm_block", path)
        snapshot_record_number = _optional_int(item, "snapshot_record_number", 1, path)
        snapshot_data = _optional_byte_tuple(item, "snapshot_data", path)
        extended_record_number = _optional_int(item, "extended_record_number", 1, path)
        extended_data = _optional_byte_tuple(item, "extended_data", path)
        if event_id <= 0 or event_id > 0xFFFF:
            raise ConfigError(f"{path}.event_id must be 1..0xFFFF")
        if dtc < 0 or dtc > 0xFFFFFF:
            raise ConfigError(f"{path}.dtc must be 0..0xFFFFFF")
        if status < 0 or status > 0xFF:
            raise ConfigError(f"{path}.status must be 0..0xFF")
        if severity < 0 or severity > 0xFF:
            raise ConfigError(f"{path}.severity must be 0..0xFF")
        if functional_unit < 0 or functional_unit > 0xFF:
            raise ConfigError(f"{path}.functional_unit must be 0..0xFF")
        if confirmation_threshold <= 0 or confirmation_threshold > 0xFF:
            raise ConfigError(f"{path}.confirmation_threshold must be 1..255")
        if failed_debounce_threshold <= 0 or failed_debounce_threshold > 0xFF:
            raise ConfigError(f"{path}.failed_debounce_threshold must be 1..255")
        if aging_threshold < 0 or aging_threshold > 0xFF:
            raise ConfigError(f"{path}.aging_threshold must be 0..255")
        if event_memory_nvm_block is not None:
            if event_memory_nvm_block not in nvm_block_by_name:
                raise ConfigError(f"{path}.event_memory_nvm_block references unknown NvM block: {event_memory_nvm_block}")
            if nvm_block_by_name[event_memory_nvm_block].length < 6:
                raise ConfigError(f"{path}.event_memory_nvm_block length must be >= 6")
        if snapshot_record_number < 0 or snapshot_record_number > 0xFF:
            raise ConfigError(f"{path}.snapshot_record_number must be 0..255")
        if extended_record_number < 0 or extended_record_number > 0xFF:
            raise ConfigError(f"{path}.extended_record_number must be 0..255")
        for key_name, record_data in (("snapshot_data", snapshot_data), ("extended_data", extended_data)):
            if len(record_data) > 0xFF:
                raise ConfigError(f"{path}.{key_name} length must be 0..255")
            if (7 + len(record_data)) > max_payload_length:
                raise ConfigError(f"{path}.{key_name} length exceeds diagnostics.max_payload_length")
        events.append(
            DemEvent(
                name=name,
                event_id=event_id,
                dtc=dtc,
                status=status,
                severity=severity,
                functional_unit=functional_unit,
                active=active,
                confirmation_threshold=confirmation_threshold,
                failed_debounce_threshold=failed_debounce_threshold,
                aging_threshold=aging_threshold,
                event_memory_nvm_block=event_memory_nvm_block,
                snapshot_record_number=snapshot_record_number,
                snapshot_data=snapshot_data,
                extended_record_number=extended_record_number,
                extended_data=extended_data,
            )
        )

    _reject_duplicate_names((event.name for event in events), "Dem event")
    _reject_duplicate_names((str(event.event_id) for event in events), "Dem event id")
    _reject_duplicate_names((str(event.dtc) for event in events), "Dem DTC")
    if (3 + (len(events) * 4)) > max_payload_length:
        raise ConfigError("diagnostics.dem_events reportDTC response exceeds diagnostics.max_payload_length")
    return tuple(events)


def _required_pdu_byte_position(data: dict[str, Any], key: str, path: str) -> int:
    value = _required_int(data, key, path)
    if value not in (0, 1, 0xFF):
        raise ConfigError(f"{path}.{key} must be 0, 1, or 255")
    return value


def _parse_pnc_bits(data: Any, dlc: int, path: str) -> list[int]:
    if not isinstance(data, list):
        raise ConfigError(f"{path}.pnc_bits must be a list")
    max_bit = dlc * 8 - 1
    bits: list[int] = []
    for index, item in enumerate(data):
        bit = _to_int(item, f"{path}.pnc_bits[{index}]")
        if bit < 0 or bit > max_bit:
            raise ConfigError(f"{path}.pnc_bits[{index}] is outside NM PDU bit length")
        bits.append(bit)
    if len(set(bits)) != len(bits):
        raise ConfigError(f"{path}.pnc_bits contains duplicate bit")
    return bits


def _parse_signal(data: Any, index: int, pdu_path: str, dlc: int) -> Signal:
    if not isinstance(data, dict):
        raise ConfigError(f"{pdu_path}.signals[{index}] must be an object")

    path = f"{pdu_path}.signals[{index}]"
    name = _required_str(data, "name", path)
    _validate_identifier(name, f"{path}.name")

    start_bit = _required_int(data, "start_bit", path)
    bit_length = _required_int(data, "bit_length", path)
    if start_bit < 0:
        raise ConfigError(f"{path}.start_bit must be >= 0")
    if bit_length <= 0:
        raise ConfigError(f"{path}.bit_length must be > 0")

    endianness = _optional_str(data, "endianness", "little", path).lower()
    if endianness not in _ENDIANNESS:
        raise ConfigError(f"{path}.endianness must be little or big")
    positions = signal_bit_positions(start_bit, bit_length, endianness)
    if positions and (min(positions) < 0 or max(positions) >= dlc * 8):
        raise ConfigError(f"{path} is outside PDU bit length")

    signal_type = _optional_str(data, "type", "uint8", path).lower()
    if signal_type not in _SIGNAL_TYPES:
        raise ConfigError(f"{path}.type is unsupported: {signal_type}")
    type_width = _signal_type_width(signal_type)
    if bit_length > type_width:
        raise ConfigError(f"{path}.bit_length {bit_length} does not fit {signal_type}")

    transfer_property = _optional_str(data, "transfer_property", "pending", path).lower()
    if transfer_property not in _TRANSFER_PROPERTIES:
        raise ConfigError(f"{path}.transfer_property is unsupported: {transfer_property}")

    return Signal(
        name=name,
        start_bit=start_bit,
        bit_length=bit_length,
        endianness=endianness,
        type=signal_type,
        transfer_property=transfer_property,
    )


def _required_str(data: dict[str, Any], key: str, path: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{path}.{key} must be a non-empty string")
    return value


def _optional_str(data: dict[str, Any], key: str, default: str, path: str) -> str:
    value = data.get(key, default)
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{path}.{key} must be a non-empty string")
    return value


def _optional_str_or_none(data: dict[str, Any], key: str, path: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ConfigError(f"{path}.{key} must be a non-empty string")
    return value


def _required_int(data: dict[str, Any], key: str, path: str) -> int:
    if key not in data:
        raise ConfigError(f"{path}.{key} is required")
    return _to_int(data[key], f"{path}.{key}")


def _optional_int(data: dict[str, Any], key: str, default: int, path: str) -> int:
    return _to_int(data.get(key, default), f"{path}.{key}")


def _optional_bool(data: dict[str, Any], key: str, default: bool, path: str) -> bool:
    value = data.get(key, default)
    if isinstance(value, bool):
        return value
    raise ConfigError(f"{path}.{key} must be a boolean")


def _optional_byte_tuple(data: dict[str, Any], key: str, path: str) -> tuple[int, ...]:
    value = data.get(key, [])
    value_path = f"{path}.{key}"
    if isinstance(value, str):
        text = value[2:] if value.lower().startswith("0x") else value
        if (len(text) % 2) != 0:
            raise ConfigError(f"{value_path} must be hex bytes")
        try:
            return tuple(bytes.fromhex(text))
        except ValueError as exc:
            raise ConfigError(f"{value_path} must be hex bytes") from exc
    if not isinstance(value, list):
        raise ConfigError(f"{value_path} must be a byte list or hex string")
    bytes_out: list[int] = []
    for index, item in enumerate(value):
        byte_value = _to_int(item, f"{value_path}[{index}]")
        if byte_value < 0 or byte_value > 0xFF:
            raise ConfigError(f"{value_path}[{index}] must be 0..255")
        bytes_out.append(byte_value)
    return tuple(bytes_out)


def _positive_optional_int(data: dict[str, Any], key: str, default: int, path: str) -> int:
    value = _optional_int(data, key, default, path)
    if value <= 0:
        raise ConfigError(f"{path}.{key} must be > 0")
    return value


def _non_negative_optional_int(data: dict[str, Any], key: str, default: int, path: str) -> int:
    value = _optional_int(data, key, default, path)
    if value < 0:
        raise ConfigError(f"{path}.{key} must be >= 0")
    return value


def _optional_cycle_time(data: dict[str, Any], path: str) -> int | None:
    if "cycle_time_ms" not in data or data["cycle_time_ms"] is None:
        return None
    cycle_time_ms = _to_int(data["cycle_time_ms"], f"{path}.cycle_time_ms")
    if cycle_time_ms < 0:
        raise ConfigError(f"{path}.cycle_time_ms must be >= 0")
    return cycle_time_ms


def _required_list(data: dict[str, Any], key: str, path: str) -> list[Any]:
    value = data.get(key)
    if not isinstance(value, list):
        raise ConfigError(f"{path}.{key} must be a list")
    return value


def _to_int(value: Any, path: str) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"{path} must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value, 0)
        except ValueError as exc:
            raise ConfigError(f"{path} must be an integer") from exc
    raise ConfigError(f"{path} must be an integer")


def _signal_type_width(signal_type: str) -> int:
    if signal_type == "boolean":
        return 1
    for width in (8, 16, 32, 64):
        if signal_type.endswith(str(width)):
            return width
    raise ConfigError(f"unsupported signal type width: {signal_type}")


def _validate_identifier(value: str, path: str) -> None:
    if not _C_IDENTIFIER_RE.match(value):
        raise ConfigError(f"{path} must be a C identifier")


def _reject_duplicate_names(names: Any, label: str) -> None:
    seen: set[str] = set()
    for name in names:
        if name in seen:
            raise ConfigError(f"duplicate {label} name: {name}")
        seen.add(name)


def _validate_non_overlapping_signals(signals: tuple[Signal, ...], pdu_path: str) -> None:
    used_bits: dict[int, str] = {}
    for signal in signals:
        for bit in signal_bit_positions(signal.start_bit, signal.bit_length, signal.endianness):
            if bit in used_bits:
                raise ConfigError(
                    f"{pdu_path}.signals overlap at bit {bit}: {used_bits[bit]} and {signal.name}"
                )
            used_bits[bit] = signal.name
