"""将已确认的 DBC/EPC/mapping draft 提升为生成器内部模型。"""

from __future__ import annotations

import re

from .importers.dbc import DbcImport, DbcMessage, DbcSignal
from .importers.epc import CanEpcImport, EpcHardwareObject
from .mapping import MappingDraft
from .model import BswProject, CanController, ConfigError, NetworkManagement, Pdu, Signal


_C_IDENTIFIER_SAFE_CHARS = re.compile(r"[^A-Za-z0-9_]")


def promote_to_bsw_project(
    dbc: DbcImport,
    epc: CanEpcImport,
    draft: MappingDraft,
    com_main_tx_time_base_ms: int = 1,
) -> BswProject:
    """把已通过门禁的 mapping draft 转成当前生成器使用的 BswProject。"""

    if draft.gate_status != "ready":
        raise ConfigError("mapping draft is blocked; resolve needs_review and invalid items first")
    if com_main_tx_time_base_ms <= 0:
        raise ConfigError("com_main_tx_time_base_ms must be > 0")

    controllers = tuple(_controller_from_binding(epc, draft, binding.controller) for binding in draft.network_bindings)
    pdu_by_name = {message.name: message for message in dbc.messages}
    pdus: list[Pdu] = []

    for binding in draft.tx_bindings:
        message = pdu_by_name[binding.pdu]
        pdus.append(_pdu_from_message(message, "tx", binding.controller, _hardware_object_id(epc, binding.hth, message.name)))
    for binding in draft.rx_bindings:
        message = pdu_by_name[binding.pdu]
        pdus.append(_pdu_from_message(message, "rx", binding.controller, _hardware_object_id(epc, binding.hrh, message.name)))

    pdu_tuple = tuple(pdus)

    return BswProject(
        name=_c_identifier(draft.project),
        controllers=controllers,
        pdus=pdu_tuple,
        com_main_tx_time_base_ms=com_main_tx_time_base_ms,
        network_management=_network_management_from_dbc(dbc, draft, pdu_tuple),
    )


def _controller_from_binding(
    epc: CanEpcImport,
    draft: MappingDraft,
    controller_name: str | None,
) -> CanController:
    if controller_name is None:
        raise ConfigError("network binding does not reference a CanController")

    controller = epc.controller_by_name(controller_name)
    # 按 binding.controller 过滤，避免多 network_binding 场景下把 controller A 的 HTH/HRH
    # 误填给 controller B；当前 mapping.py 只输出单个 network_binding，但 normalizer
    # 这层不应该假设 single controller，必须按 controller_name 过滤。
    tx_hth = _first_manual_tx_hth(draft, controller_name)
    rx_hrh = _first_rx_hrh(draft, controller_name)
    hth_object = _required_hardware_object(epc, tx_hth, "HTH")
    hrh_object = _required_hardware_object(epc, rx_hrh, "HRH")
    return CanController(
        name=_c_identifier(controller.name),
        controller_id=controller.controller_id,
        can_driver_id=0,
        hth=hth_object.object_id,
        hrh=hrh_object.object_id,
    )


def _pdu_from_message(
    message: DbcMessage,
    direction: str,
    controller: str | None,
    hardware_object: int,
) -> Pdu:
    if controller is None:
        raise ConfigError(f"{message.name} does not reference a CanController")
    return Pdu(
        name=_c_identifier(message.name),
        direction=direction,
        controller=_c_identifier(controller),
        hardware_object=hardware_object,
        can_id=message.can_id,
        can_id_type=message.can_id_type,
        dlc=message.dlc,
        signals=tuple(_signal_from_dbc(signal, direction) for signal in message.signals if signal.multiplex is None),
        cycle_time_ms=message.cycle_time_ms,
        is_nm=message.is_nm,
        is_canfd=message.is_canfd,
    )


def _network_management_from_dbc(
    dbc: DbcImport,
    draft: MappingDraft,
    pdus: tuple[Pdu, ...],
) -> NetworkManagement | None:
    nm_pdus = tuple(pdu for pdu in pdus if pdu.is_nm)
    if not nm_pdus:
        return None

    # mapping 评审阶段允许覆盖 DBC 未显式标注的 NM 节点属性（node_id / 信号命名）。
    override = draft.network_management
    if override is not None:
        node_id = override.node_id
        nid_prefixes = override.nid_signal_prefixes
        cbv_prefixes = override.cbv_signal_prefixes
    else:
        try:
            nm_node = dbc.nm_node_by_name(draft.ecu_node)
        except KeyError as exc:
            raise ConfigError(
                f"network_management.node_id is required for NM node {draft.ecu_node}"
            ) from exc
        if not nm_node.is_nm_node or nm_node.node_identifier is None:
            raise ConfigError(
                f"network_management.node_id is required for NM node {draft.ecu_node}"
            )
        node_id = nm_node.node_identifier
        nid_prefixes = ("NM_NodeID",)
        cbv_prefixes = ("NM_RMR", "NM_CS", "NM_AW", "NM_PNI")

    tx_nm_pdus = tuple(pdu for pdu in nm_pdus if pdu.direction == "tx")
    rx_nm_pdus = tuple(pdu for pdu in nm_pdus if pdu.direction == "rx")
    if len(tx_nm_pdus) != 1:
        raise ConfigError("network_management.tx_pdu requires exactly one tx NM PDU")
    if not rx_nm_pdus:
        raise ConfigError("network_management.rx_pdus requires at least one rx NM PDU")

    tx_message = dbc.message_by_name(tx_nm_pdus[0].name)
    return NetworkManagement(
        network_handle=0,
        node_id=node_id,
        tx_pdu=tx_nm_pdus[0].name,
        rx_pdus=tuple(pdu.name for pdu in rx_nm_pdus),
        nid_position=_infer_nm_byte_position(tx_message, nid_prefixes),
        cbv_position=_infer_nm_byte_position(tx_message, cbv_prefixes),
        pn_enabled=bool(_infer_pnc_bits(tx_message)),
        pnc_bits=_infer_pnc_bits(tx_message),
    )


def _infer_nm_byte_position(message: DbcMessage, prefixes: tuple[str, ...]) -> int:
    for signal in message.signals:
        if any(signal.name.startswith(prefix) for prefix in prefixes):
            return signal.start_bit // 8
    joined = "/".join(prefixes)
    raise ConfigError(f"network_management {message.name} missing {joined} signal; NID/CBV position cannot be inferred")


def _infer_pnc_bits(message: DbcMessage) -> tuple[int, ...]:
    return tuple(
        signal.start_bit
        for signal in message.signals
        if signal.name.startswith("PNC") and signal.bit_length == 1
    )


def _signal_from_dbc(signal: DbcSignal, direction: str) -> Signal:
    return Signal(
        name=_c_identifier(signal.name),
        start_bit=signal.start_bit,
        bit_length=signal.bit_length,
        endianness=signal.endianness,
        type=_signal_type(signal),
        # ComTransferProperty 仅对 Tx signal 有意义（SWS_Com_00558），Rx 侧 Com 不使用该字段，
        # 这里两侧都填 pending 占位。
        transfer_property="pending",
    )


def _signal_type(signal: DbcSignal) -> str:
    if not signal.is_signed and signal.bit_length == 1:
        return "boolean"
    prefix = "sint" if signal.is_signed else "uint"
    if signal.bit_length <= 8:
        return f"{prefix}8"
    if signal.bit_length <= 16:
        return f"{prefix}16"
    if signal.bit_length <= 32:
        return f"{prefix}32"
    if signal.bit_length <= 64:
        return f"{prefix}64"
    raise ConfigError(f"unsupported signal width: {signal.name} {signal.bit_length}")


def _first_manual_tx_hth(draft: MappingDraft, controller_name: str) -> str:
    for binding in draft.tx_bindings:
        if binding.controller != controller_name:
            continue
        if binding.hth is not None:
            return binding.hth
    raise ConfigError(
        f"mapping draft does not contain any Tx HTH binding for controller {controller_name}"
    )


def _first_rx_hrh(draft: MappingDraft, controller_name: str) -> str:
    for binding in draft.rx_bindings:
        if binding.controller != controller_name:
            continue
        if binding.hrh is not None:
            return binding.hrh
    raise ConfigError(
        f"mapping draft does not contain any Rx HRH binding for controller {controller_name}"
    )


def _hardware_object_id(epc: CanEpcImport, name: str | None, pdu_name: str) -> int:
    if name is None:
        raise ConfigError(f"{pdu_name} does not reference a hardware object")
    return _required_hardware_object(epc, name, "PDU").object_id


def _required_hardware_object(epc: CanEpcImport, name: str, label: str) -> EpcHardwareObject:
    try:
        return epc.hardware_object_by_name(name)
    except KeyError as exc:
        raise ConfigError(f"{label} references unknown CanHardwareObject: {name}") from exc


def _c_identifier(value: str) -> str:
    cleaned = _C_IDENTIFIER_SAFE_CHARS.sub("_", value)
    if not cleaned:
        raise ConfigError("empty name cannot be converted to C identifier")
    if cleaned[0].isdigit():
        cleaned = f"_{cleaned}"
    return cleaned
