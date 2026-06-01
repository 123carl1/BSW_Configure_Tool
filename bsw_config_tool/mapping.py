"""DBC/EPC 到项目级 mapping draft 的最小生成逻辑。"""

from __future__ import annotations

from dataclasses import dataclass

from .importers.dbc import DbcImport, DbcMessage
from .importers.epc import CanEpcImport, EpcHardwareObject


@dataclass(frozen=True)
class PduKey:
    network: str
    original_name: str
    can_id: int


@dataclass(frozen=True)
class FilterMatch:
    filter_code: int
    filter_mask: int
    match_type: str


@dataclass(frozen=True)
class Candidate:
    name: str
    controller: str
    object_id: int
    filter_code: int | None = None
    filter_mask: int | None = None


@dataclass(frozen=True)
class ReviewItem:
    code: str
    object: str
    reason: str
    candidates: tuple[str, ...]
    suggestion: str


@dataclass(frozen=True)
class InvalidItem:
    code: str
    object: str
    message: str
    suggestion: str


@dataclass(frozen=True)
class NetworkBinding:
    network: str
    controller: str | None
    status: str
    confidence: float
    evidence: tuple[str, ...]
    candidates: tuple[str, ...]


@dataclass(frozen=True)
class NetworkManagementOverride:
    """允许 mapping 评审阶段覆盖从 DBC 推断的 NM 参数。

    应用场景：DBC 缺 BA_ "NmNode"/"NmStationAddress" 等 NM 节点属性，或
    NM 报文里 NodeId/CBV 信号命名不是 NM_NodeID/NM_RMR 之类。
    """

    node_id: int
    nid_signal_prefixes: tuple[str, ...]
    cbv_signal_prefixes: tuple[str, ...]
    status: str
    reviewed_by: str | None


@dataclass(frozen=True)
class TxBinding:
    pdu: str
    pdu_key: PduKey
    can_id: int
    sender: str
    controller: str | None
    hth: str | None
    status: str
    confidence: float
    evidence: tuple[str, ...]
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class RxBinding:
    pdu: str
    pdu_key: PduKey
    can_id: int
    sender: str
    controller: str | None
    hrh: str | None
    status: str
    confidence: float
    evidence: tuple[str, ...]
    filter_match: FilterMatch | None
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class MappingDraft:
    schema_version: str
    project: str
    ecu_node: str
    network_bindings: tuple[NetworkBinding, ...]
    tx_bindings: tuple[TxBinding, ...]
    rx_bindings: tuple[RxBinding, ...]
    needs_review: tuple[ReviewItem, ...]
    invalid: tuple[InvalidItem, ...]
    network_management: NetworkManagementOverride | None = None

    @property
    def gate_status(self) -> str:
        return "blocked" if self.needs_review or self.invalid else "ready"

    def tx_binding_by_pdu(self, pdu: str) -> TxBinding:
        for binding in self.tx_bindings:
            if binding.pdu == pdu:
                return binding
        raise KeyError(pdu)

    def rx_binding_by_pdu(self, pdu: str) -> RxBinding:
        for binding in self.rx_bindings:
            if binding.pdu == pdu:
                return binding
        raise KeyError(pdu)


def build_mapping_draft(
    dbc: DbcImport,
    epc: CanEpcImport,
    project: str,
    ecu_node: str,
    overrides: dict | None = None,
) -> MappingDraft:
    override_index = _OverrideIndex(overrides or {})
    invalid: list[InvalidItem] = []
    needs_review: list[ReviewItem] = []
    controller, network_binding, network_invalid = _resolve_network_binding(dbc, epc, override_index)
    if network_invalid is not None:
        invalid.append(network_invalid)
    if network_binding.status == "needs_review":
        needs_review.append(
            ReviewItem(
                code="AMBIGUOUS_NETWORK_CONTROLLER",
                object=dbc.network_name,
                reason="CanController candidate is not unique",
                candidates=network_binding.candidates,
                suggestion="Bind the DBC network to one CanController in project-level mapping",
            )
        )
    tx_bindings: list[TxBinding] = []
    rx_bindings: list[RxBinding] = []

    # 真实 OEM DBC 里 NM 报文的 SG_ receiver 经常写成 Vector__XXX，
    # 不显式标本 ECU 订阅。按 AUTOSAR/OSEK NM 协议，NM 节点默认订阅其它节点的 NM 报文
    # 用以监测网络忙闲；此处对 is_nm 报文额外允许走 rx 分支，避免依赖 DBC receiver 写法。
    try:
        ecu_is_nm_node = dbc.nm_node_by_name(ecu_node).is_nm_node
    except KeyError:
        ecu_is_nm_node = False

    for message in dbc.messages:
        if message.can_id_type != "standard":
            # 当前 MVP 仅支持 11 位标准 CAN ID。把扩展/混合帧记入 invalid，避免静默丢失，
            # 工程师在 mapping_draft 中能直接看到此消息并通过 excluded_pdus 显式排除。
            invalid.append(
                InvalidItem(
                    code="MAPPING_UNSUPPORTED_CAN_ID_TYPE",
                    object=message.name,
                    message=(
                        f"Message {message.name} uses {message.can_id_type} CAN ID "
                        f"0x{message.can_id:X}; current MVP only supports standard 11-bit CAN ID"
                    ),
                    suggestion=(
                        "Confirm whether this message belongs to this ECU. If not, list it in "
                        "mapping.excluded_pdus. Otherwise extend the tool to support extended CAN ID."
                    ),
                )
            )
            continue
        if override_index.is_excluded(_pdu_key(dbc, message)):
            continue
        if message.sender == ecu_node:
            binding, review, invalid_item = _tx_binding(dbc, epc, message, controller, override_index)
            tx_bindings.append(binding)
            if review is not None:
                needs_review.append(review)
            if invalid_item is not None:
                invalid.append(invalid_item)
        elif _message_receives_node(message, ecu_node) or (message.is_nm and ecu_is_nm_node):
            binding, review, invalid_item = _rx_binding(dbc, epc, message, controller, override_index)
            rx_bindings.append(binding)
            if review is not None:
                needs_review.append(review)
            if invalid_item is not None:
                invalid.append(invalid_item)

    nm_override, nm_invalid = override_index.network_management_override()
    if nm_invalid is not None:
        invalid.append(nm_invalid)

    return MappingDraft(
        schema_version="0.1",
        project=project,
        ecu_node=ecu_node,
        network_bindings=(network_binding,),
        tx_bindings=tuple(tx_bindings),
        rx_bindings=tuple(rx_bindings),
        needs_review=tuple(needs_review),
        invalid=tuple(invalid),
        network_management=nm_override,
    )


def _resolve_network_binding(
    dbc: DbcImport,
    epc: CanEpcImport,
    override_index: "_OverrideIndex",
) -> tuple[str | None, NetworkBinding, InvalidItem | None]:
    network_override = override_index.network_controller(dbc.network_name)
    if network_override is not None:
        controller, override_status = network_override
        candidates = tuple(controller_item.name for controller_item in epc.controllers)
        if controller not in candidates:
            return (
                controller,
                NetworkBinding(
                    network=dbc.network_name,
                    controller=controller,
                    status="invalid",
                    confidence=0.0,
                    evidence=(f"{override_status} network binding", "CanController does not exist in Can.epc"),
                    candidates=candidates,
                ),
                InvalidItem(
                    code="MAPPING_NETWORK_CONTROLLER_NOT_FOUND",
                    object=dbc.network_name,
                    message=f"Manual network binding references missing CanController {controller}",
                    suggestion="Select an existing CanController from Can.epc",
                ),
            )
        return (
            controller,
            NetworkBinding(
                network=dbc.network_name,
                controller=controller,
                status=override_status,
                confidence=1.0 if override_status == "manual" else 0.55,
                evidence=(f"{override_status} network binding",),
                candidates=candidates,
            ),
            None,
        )

    controller = epc.controllers[0].name if len(epc.controllers) == 1 else None
    return controller, _network_binding(dbc, epc, controller), None


def render_mapping_draft_yaml(draft: MappingDraft) -> str:
    """按固定字段顺序渲染当前 mapping draft 子集。"""

    lines: list[str] = [
        f'schema_version: "{draft.schema_version}"',
        f'project: "{draft.project}"',
        "ecu_node:",
        f'  value: "{draft.ecu_node}"',
        '  status: "manual"',
        "  confidence: 1.0",
        "network_bindings:",
    ]

    for binding in draft.network_bindings:
        lines.extend(
            [
                f'  - network: "{binding.network}"',
                f'    controller: {_yaml_string_or_null(binding.controller)}',
                f'    status: "{binding.status}"',
                f"    confidence: {binding.confidence:.2g}",
                "    evidence:",
            ]
        )
        _append_string_list(lines, binding.evidence, indent="      ")
        lines.append("    candidates:")
        _append_string_list(lines, binding.candidates, indent="      ")

    lines.extend(
        [
            "tx_hth_policy:",
            '  mode: "manual_per_pdu"',
            '  status: "needs_review"',
            "  rules: []",
            "tx_bindings:",
        ]
    )
    for binding in draft.tx_bindings:
        lines.extend(
            [
                f'  - pdu: "{binding.pdu}"',
                "    pdu_key:",
                f'      network: "{binding.pdu_key.network}"',
                f'      original_name: "{binding.pdu_key.original_name}"',
                f"      can_id: {_hex(binding.pdu_key.can_id)}",
                f"    can_id: {_hex(binding.can_id)}",
                f'    sender: "{binding.sender}"',
                f'    controller: {_yaml_string_or_null(binding.controller)}',
                f'    hth: {_yaml_string_or_null(binding.hth)}',
                f'    status: "{binding.status}"',
                f"    confidence: {binding.confidence:.2g}",
                "    candidates:",
            ]
        )
        _append_candidates(lines, binding.candidates)

    lines.append("rx_bindings:")
    for binding in draft.rx_bindings:
        lines.extend(
            [
                f'  - pdu: "{binding.pdu}"',
                "    pdu_key:",
                f'      network: "{binding.pdu_key.network}"',
                f'      original_name: "{binding.pdu_key.original_name}"',
                f"      can_id: {_hex(binding.pdu_key.can_id)}",
                f"    can_id: {_hex(binding.can_id)}",
                f'    sender: "{binding.sender}"',
                f'    controller: {_yaml_string_or_null(binding.controller)}',
                f'    hrh: {_yaml_string_or_null(binding.hrh)}',
                f'    status: "{binding.status}"',
                f"    confidence: {binding.confidence:.2g}",
                "    filter_match:",
            ]
        )
        if binding.filter_match is None:
            lines[-1] = "    filter_match: null"
        else:
            lines.extend(
                [
                    f"      filter_code: {_hex(binding.filter_match.filter_code)}",
                    f"      filter_mask: {_hex(binding.filter_match.filter_mask)}",
                    f'      match_type: "{binding.filter_match.match_type}"',
                ]
            )
        lines.append("    candidates:")
        _append_candidates(lines, binding.candidates)

    lines.append("needs_review:")
    _append_issue_items(lines, draft.needs_review)
    lines.append("invalid:")
    _append_invalid_items(lines, draft.invalid)
    return "\n".join(lines) + "\n"


def mapping_override_template(draft: MappingDraft) -> dict:
    """生成工程师可编辑的 JSON mapping 确认模板。"""

    tx_candidates = _tx_candidates_by_controller(draft)
    template = {
        "schema_version": draft.schema_version,
        "project": draft.project,
        "ecu_node": draft.ecu_node,
        "network_bindings": [
            {
                "network": binding.network,
                "controller": binding.controller,
                "status": binding.status if binding.status != "auto" else "manual",
                "reviewed_by": None,
                "candidates": list(binding.candidates),
                "review_note": "确认 DBC 网络对应的 CanController；多 Controller 项目必须人工确认",
            }
            for binding in draft.network_bindings
        ],
        "tx_hth_policy": {
            "mode": "single_hth_for_all_tx",
            "status": "needs_review",
            "reviewed_by": None,
            "rules": [
                {
                    "controller": controller,
                    "hth": None,
                    "status": "needs_review",
                    "reviewed_by": None,
                    "candidates": candidates,
                    "review_note": "确认后将 status 改为 manual，并填写 hth",
                }
                for controller, candidates in tx_candidates
            ],
        },
        "tx_bindings": [
            {
                "pdu_key": _pdu_key_dict(binding.pdu_key),
                "hth": None,
                "status": "needs_review",
                "reviewed_by": None,
                "candidates": [
                    _candidate_dict(candidate)
                    for candidate in binding.candidates
                ],
                "review_note": "确认后填写 hth；适用于不同 Tx PDU 需要绑定不同 HTH 的项目",
            }
            for binding in draft.tx_bindings
            if binding.status == "needs_review"
        ],
        "rx_bindings": [
            {
                "pdu_key": _pdu_key_dict(binding.pdu_key),
                "hrh": None,
                "status": "needs_review",
                "reviewed_by": None,
                "candidates": [
                    _candidate_dict(candidate)
                    for candidate in binding.candidates
                ],
                "review_note": "确认后填写 hrh；若无候选，需要检查 CanHwFilterCode/Mask",
            }
            for binding in draft.rx_bindings
            if binding.status == "needs_review"
        ],
        "excluded_pdus": [
            {
                **_pdu_key_dict(binding.pdu_key),
                "status": "needs_review",
                "reviewed_by": None,
                "review_note": "确认该 PDU 不属于本 ECU 范围后可保留在 excluded_pdus",
            }
            for binding in draft.rx_bindings
            if binding.status == "invalid"
        ],
    }
    return template


def best_effort_mapping_override(draft: MappingDraft) -> dict:
    """生成用于 MVP 跑通的自动 mapping override。

    该结果只处理当前 draft 中仍阻塞的项：Tx 多 HTH 时选择 object_id 最小的 HTH，
    Rx 多 HRH 时选择 filter 最精确且 object_id 最小的 HRH，无 HRH 覆盖的 Rx 暂时排除。
    """

    tx_rules = []
    for controller, candidates in _tx_candidates_by_controller(draft):
        if not candidates:
            continue
        chosen = min(candidates, key=lambda candidate: candidate["object_id"])
        tx_rules.append(
            {
                "controller": controller,
                "hth": chosen["name"],
                "status": "auto",
                "confidence": 0.55,
                "candidates": candidates,
                "review_note": "best-effort 自动选择 object_id 最小的 HTH；量产前必须由工程师确认",
            }
        )

    rx_bindings = []
    for binding in draft.rx_bindings:
        if binding.status != "needs_review" or not binding.candidates:
            continue
        chosen = _best_effort_rx_candidate(binding)
        rx_bindings.append(
            {
                "pdu_key": _pdu_key_dict(binding.pdu_key),
                "hrh": chosen.name,
                "status": "auto",
                "confidence": 0.55,
                "candidates": [_candidate_dict(candidate) for candidate in binding.candidates],
                "review_note": "best-effort 自动选择最精确 HRH filter；量产前必须由工程师确认",
            }
        )

    excluded_pdus = [
        {
            **_pdu_key_dict(binding.pdu_key),
            "status": "auto",
            "confidence": 0.3,
            "review_note": "best-effort 因无 HRH filter 覆盖而暂时排除；需检查 Can.epc 或 ECU 接收范围",
        }
        for binding in draft.rx_bindings
        if binding.status == "invalid"
    ]

    return {
        "schema_version": draft.schema_version,
        "project": draft.project,
        "ecu_node": draft.ecu_node,
        "network_bindings": [
            {
                "network": binding.network,
                "controller": binding.controller,
                "status": binding.status,
                "confidence": binding.confidence,
                "candidates": list(binding.candidates),
                "review_note": "best-effort 保留已解析的 DBC network 到 CanController 绑定；量产前必须由工程师确认",
            }
            for binding in draft.network_bindings
            if binding.controller is not None
        ],
        "tx_hth_policy": {
            "mode": "single_hth_for_all_tx",
            "status": "auto",
            "rules": tx_rules,
        },
        "rx_bindings": rx_bindings,
        "excluded_pdus": excluded_pdus,
    }


def _network_binding(dbc: DbcImport, epc: CanEpcImport, controller: str | None) -> NetworkBinding:
    if controller is not None:
        return NetworkBinding(
            network=dbc.network_name,
            controller=controller,
            status="auto",
            confidence=0.9,
            evidence=("Only one CanController found in Can.epc",),
            candidates=(controller,),
        )
    return NetworkBinding(
        network=dbc.network_name,
        controller=None,
        status="needs_review",
        confidence=0.0,
        evidence=("CanController candidate is not unique",),
        candidates=tuple(controller.name for controller in epc.controllers),
    )


def _tx_binding(
    dbc: DbcImport,
    epc: CanEpcImport,
    message: DbcMessage,
    controller: str | None,
    override_index: "_OverrideIndex",
) -> tuple[TxBinding, ReviewItem | None, InvalidItem | None]:
    candidates = tuple(
        _candidate(item)
        for item in epc.hardware_objects
        if item.object_type == "transmit" and item.controller == controller
    )
    pdu_key = _pdu_key(dbc, message)
    hth_per_pdu_override = override_index.tx_hth(pdu_key)
    if hth_per_pdu_override is not None:
        manual_hth, override_status = hth_per_pdu_override
        invalid = _validate_manual_hth(epc, manual_hth, controller, message.name)
        return (
            TxBinding(
                pdu=message.name,
                pdu_key=pdu_key,
                can_id=message.can_id,
                sender=message.sender,
                controller=controller,
                hth=manual_hth,
                status="invalid" if invalid else override_status,
                confidence=0.0 if invalid else (1.0 if override_status == "manual" else 0.55),
                evidence=("Sender node matches ecu_node", f"{override_status} per-pdu HTH binding"),
                candidates=candidates,
            ),
            None,
            invalid,
        )

    hth_override = _hth_override_for_controller(epc, controller, override_index)
    if hth_override is not None:
        manual_hth, override_status = hth_override
        invalid = _validate_manual_hth(epc, manual_hth, controller, message.name)
        return (
            TxBinding(
                pdu=message.name,
                pdu_key=pdu_key,
                can_id=message.can_id,
                sender=message.sender,
                controller=controller,
                hth=manual_hth,
                status="invalid" if invalid else override_status,
                confidence=0.0 if invalid else (1.0 if override_status == "manual" else 0.55),
                evidence=("Sender node matches ecu_node", f"{override_status} single_hth_for_all_tx policy"),
                candidates=candidates,
            ),
            None,
            invalid,
        )

    if len(candidates) == 1:
        return (
            TxBinding(
                pdu=message.name,
                pdu_key=pdu_key,
                can_id=message.can_id,
                sender=message.sender,
                controller=controller,
                hth=candidates[0].name,
                status="auto",
                confidence=0.9,
                evidence=("Sender node matches ecu_node", "Unique HTH candidate under controller"),
                candidates=candidates,
            ),
            None,
            None,
        )

    if not candidates:
        review = ReviewItem(
            code="MAPPING_TX_HTH_NOT_FOUND",
            object=message.name,
            reason=f"No TRANSMIT HTH candidates under controller {controller}",
            candidates=(),
            suggestion="Check Can.epc CanHardwareObject/CanControllerRef or bind the PDU to a valid TRANSMIT HTH",
        )
    else:
        review = ReviewItem(
            code="AMBIGUOUS_TX_HTH",
            object=message.name,
            reason=f"{len(candidates)} TRANSMIT HTH candidates under controller {controller}",
            candidates=tuple(candidate.name for candidate in candidates),
            suggestion="Select one HTH manually or define a project-level Tx HTH policy",
        )
    return (
        TxBinding(
            pdu=message.name,
            pdu_key=pdu_key,
            can_id=message.can_id,
            sender=message.sender,
            controller=controller,
            hth=None,
            status="needs_review",
            confidence=0.5,
            evidence=("Sender node matches ecu_node", "HTH candidate is not unique"),
            candidates=candidates,
        ),
        review,
        None,
    )


def _rx_binding(
    dbc: DbcImport,
    epc: CanEpcImport,
    message: DbcMessage,
    controller: str | None,
    override_index: "_OverrideIndex",
) -> tuple[RxBinding, ReviewItem | None, InvalidItem | None]:
    candidates = tuple(
        _candidate(item)
        for item in epc.hardware_objects
        if item.object_type == "receive" and item.controller == controller and _filter_covers(item, message.can_id)
    )
    pdu_key = _pdu_key(dbc, message)
    hrh_override = override_index.rx_hrh(pdu_key)
    if hrh_override is not None:
        manual_hrh, override_status = hrh_override
        return _manual_rx_binding(epc, message, controller, pdu_key, manual_hrh, candidates, override_status)

    if len(candidates) == 1:
        candidate = candidates[0]
        filter_match = FilterMatch(
            filter_code=candidate.filter_code if candidate.filter_code is not None else 0,
            filter_mask=candidate.filter_mask if candidate.filter_mask is not None else 0,
            match_type="exact" if candidate.filter_mask == 0x7FF and candidate.filter_code == message.can_id else "broad",
        )
        return (
            RxBinding(
                pdu=message.name,
                pdu_key=pdu_key,
                can_id=message.can_id,
                sender=message.sender,
                controller=controller,
                hrh=candidate.name,
                status="auto",
                confidence=0.95 if filter_match.match_type == "exact" else 0.85,
                evidence=("Receiver contains ecu_node", f"{filter_match.match_type} HRH filter match"),
                filter_match=filter_match,
                candidates=candidates,
            ),
            None,
            None,
        )

    if len(candidates) > 1:
        review = ReviewItem(
            code="AMBIGUOUS_RX_HRH",
            object=message.name,
            reason=f"{len(candidates)} RECEIVE HRH candidates cover CAN ID 0x{message.can_id:X}",
            candidates=tuple(candidate.name for candidate in candidates),
            suggestion="Select one HRH manually or refine CanHwFilterCode/Mask",
        )
        return (
            RxBinding(
                pdu=message.name,
                pdu_key=pdu_key,
                can_id=message.can_id,
                sender=message.sender,
                controller=controller,
                hrh=None,
                status="needs_review",
                confidence=0.5,
                evidence=("Receiver contains ecu_node", "HRH filter candidate is not unique"),
                filter_match=None,
                candidates=candidates,
            ),
            review,
            None,
        )

    invalid = InvalidItem(
        code="MAPPING_RX_FILTER_NOT_COVERED",
        object=message.name,
        message=f"CAN ID 0x{message.can_id:X} is not covered by any HRH filter",
        suggestion="Check CanHwFilterCode/Mask or bind the PDU to an HRH that covers this CAN ID",
    )
    return (
        RxBinding(
            pdu=message.name,
            pdu_key=pdu_key,
            can_id=message.can_id,
            sender=message.sender,
            controller=controller,
            hrh=None,
            status="invalid",
            confidence=0.0,
            evidence=("Receiver contains ecu_node", "No HRH filter covers CAN ID"),
            filter_match=None,
            candidates=(),
        ),
        None,
        invalid,
    )


def _message_receives_node(message: DbcMessage, ecu_node: str) -> bool:
    return any(ecu_node in signal.receiver_nodes for signal in message.signals)


def _pdu_key(dbc: DbcImport, message: DbcMessage) -> PduKey:
    return PduKey(network=dbc.network_name, original_name=message.name, can_id=message.can_id)


def _candidate(hardware_object: EpcHardwareObject) -> Candidate:
    return Candidate(
        name=hardware_object.name,
        controller=hardware_object.controller,
        object_id=hardware_object.object_id,
        filter_code=hardware_object.filter_code,
        filter_mask=hardware_object.filter_mask,
    )


def _filter_covers(hardware_object: EpcHardwareObject, can_id: int) -> bool:
    if hardware_object.filter_code is None or hardware_object.filter_mask is None:
        return False
    return (can_id & hardware_object.filter_mask) == (hardware_object.filter_code & hardware_object.filter_mask)


class _OverrideIndex:
    def __init__(self, overrides: dict):
        self._overrides = overrides
        self._network_bindings = {
            str(item.get("network", "")): (str(item.get("controller")), _override_status(item))
            for item in overrides.get("network_bindings", [])
            if item.get("network") and item.get("controller")
        }
        self._excluded = {
            self._key_from_mapping(item)
            for item in overrides.get("excluded_pdus", [])
        }
        self._rx_bindings = {
            self._key_from_mapping(item.get("pdu_key", {})): (item.get("hrh"), _override_status(item))
            for item in overrides.get("rx_bindings", [])
            if item.get("hrh")
        }
        self._tx_bindings = {
            self._key_from_mapping(item.get("pdu_key", {})): (item.get("hth"), _override_status(item))
            for item in overrides.get("tx_bindings", [])
            if item.get("hth")
        }

    def is_excluded(self, pdu_key: PduKey) -> bool:
        return _key_tuple(pdu_key) in self._excluded

    def rx_hrh(self, pdu_key: PduKey) -> tuple[str, str] | None:
        return self._rx_bindings.get(_key_tuple(pdu_key))

    def tx_hth(self, pdu_key: PduKey) -> tuple[str, str] | None:
        return self._tx_bindings.get(_key_tuple(pdu_key))

    def network_controller(self, network: str) -> tuple[str, str] | None:
        return self._network_bindings.get(network)

    def tx_single_hth(self, controller: str | None) -> tuple[str, str] | None:
        policy = self._overrides.get("tx_hth_policy", {})
        if policy.get("mode") != "single_hth_for_all_tx" or policy.get("status") not in ("manual", "auto"):
            return None
        for rule in policy.get("rules", []):
            if rule.get("controller") == controller:
                hth = rule.get("hth")
                if hth:
                    return hth, _override_status(rule, fallback=policy.get("status", "manual"))
        return None

    def network_management_override(self) -> tuple[NetworkManagementOverride | None, InvalidItem | None]:
        raw = self._overrides.get("network_management")
        if raw is None:
            return None, None
        if not isinstance(raw, dict):
            return None, InvalidItem(
                code="MAPPING_INVALID_NM_OVERRIDE",
                object="network_management",
                message="mapping override 'network_management' 必须是对象",
                suggestion="按 schema 提供 node_id/nid_signal_prefixes/cbv_signal_prefixes",
            )
        if "node_id" not in raw:
            return None, InvalidItem(
                code="MAPPING_NM_NODE_ID_MISSING",
                object="network_management",
                message="mapping override 'network_management.node_id' 必填",
                suggestion="填入本 ECU 在 NM 网络上的 NodeId (0..255)",
            )
        try:
            node_id = _to_int(raw["node_id"])
        except (TypeError, ValueError):
            return None, InvalidItem(
                code="MAPPING_NM_NODE_ID_INVALID",
                object="network_management",
                message=f"mapping override 'network_management.node_id' 非法: {raw['node_id']!r}",
                suggestion="使用 0..255 的整数或 0xNN 形式",
            )
        if not 0 <= node_id <= 0xFF:
            return None, InvalidItem(
                code="MAPPING_NM_NODE_ID_OUT_OF_RANGE",
                object="network_management",
                message=f"mapping override 'network_management.node_id' {node_id} 超出 0..255",
                suggestion="使用 0..255 的整数",
            )
        status = str(raw.get("status", "")).strip()
        raw_reviewed_by = raw.get("reviewed_by")
        reviewed_by = str(raw_reviewed_by).strip() if raw_reviewed_by is not None else ""
        if status != "manual" or not reviewed_by:
            return None, InvalidItem(
                code="MAPPING_NM_OVERRIDE_REVIEW_REQUIRED",
                object="network_management",
                message="mapping override 'network_management' 必须 status=manual 且填写 reviewed_by",
                suggestion="人工确认 NM node_id 与 NID/CBV 信号前缀后填写 reviewed_by",
            )
        nid_prefixes = _str_tuple(raw.get("nid_signal_prefixes")) or ("NM_NodeID",)
        cbv_prefixes = _str_tuple(raw.get("cbv_signal_prefixes")) or (
            "NM_RMR",
            "NM_CS",
            "NM_AW",
            "NM_PNI",
        )
        return (
            NetworkManagementOverride(
                node_id=node_id,
                nid_signal_prefixes=nid_prefixes,
                cbv_signal_prefixes=cbv_prefixes,
                status=status,
                reviewed_by=reviewed_by,
            ),
            None,
        )

    @staticmethod
    def _key_from_mapping(value: dict) -> tuple[str, str, int]:
        return (
            str(value.get("network", "")),
            str(value.get("original_name", "")),
            _to_int(value.get("can_id", 0)),
        )


def _hth_override_for_controller(
    epc: CanEpcImport,
    controller: str | None,
    override_index: _OverrideIndex,
) -> tuple[str, str] | None:
    del epc
    return override_index.tx_single_hth(controller)


def _validate_manual_hth(
    epc: CanEpcImport,
    hth: str,
    controller: str | None,
    pdu_name: str,
) -> InvalidItem | None:
    hardware_object = _hardware_object_by_name_or_none(epc, hth)
    if hardware_object is None:
        return InvalidItem(
            code="MAPPING_MISSING_HOH",
            object=pdu_name,
            message=f"Manual HTH {hth} does not exist",
            suggestion="Select an existing TRANSMIT CanHardwareObject",
        )
    if hardware_object.object_type != "transmit":
        return InvalidItem(
            code="MAPPING_TX_BOUND_TO_HRH",
            object=pdu_name,
            message=f"Tx PDU is manually bound to RECEIVE HOH {hth}",
            suggestion="Select a TRANSMIT CanHardwareObject",
        )
    if hardware_object.controller != controller:
        return InvalidItem(
            code="MAPPING_CONTROLLER_MISMATCH",
            object=pdu_name,
            message=f"Manual HTH {hth} belongs to controller {hardware_object.controller}, not {controller}",
            suggestion="Select an HTH under the same CanController",
        )
    return None


def _manual_rx_binding(
    epc: CanEpcImport,
    message: DbcMessage,
    controller: str | None,
    pdu_key: PduKey,
    hrh: str,
    candidates: tuple[Candidate, ...],
    override_status: str = "manual",
) -> tuple[RxBinding, ReviewItem | None, InvalidItem | None]:
    hardware_object = _hardware_object_by_name_or_none(epc, hrh)
    invalid = _validate_manual_hrh(hardware_object, hrh, controller, message)
    filter_match = None if invalid or hardware_object is None else _filter_match_for(hardware_object, message.can_id)
    return (
        RxBinding(
            pdu=message.name,
            pdu_key=pdu_key,
            can_id=message.can_id,
            sender=message.sender,
            controller=controller,
            hrh=hrh,
            status="invalid" if invalid else override_status,
            confidence=0.0 if invalid else (1.0 if override_status == "manual" else 0.55),
            evidence=("Receiver contains ecu_node", f"{override_status} HRH binding"),
            filter_match=filter_match,
            candidates=candidates,
        ),
        None,
        invalid,
    )


def _validate_manual_hrh(
    hardware_object: EpcHardwareObject | None,
    hrh: str,
    controller: str | None,
    message: DbcMessage,
) -> InvalidItem | None:
    if hardware_object is None:
        return InvalidItem(
            code="MAPPING_MISSING_HOH",
            object=message.name,
            message=f"Manual HRH {hrh} does not exist",
            suggestion="Select an existing RECEIVE CanHardwareObject",
        )
    if hardware_object.object_type != "receive":
        return InvalidItem(
            code="MAPPING_RX_BOUND_TO_HTH",
            object=message.name,
            message=f"Rx PDU is manually bound to TRANSMIT HOH {hrh}",
            suggestion="Select a RECEIVE CanHardwareObject",
        )
    if hardware_object.controller != controller:
        return InvalidItem(
            code="MAPPING_CONTROLLER_MISMATCH",
            object=message.name,
            message=f"Manual HRH {hrh} belongs to controller {hardware_object.controller}, not {controller}",
            suggestion="Select an HRH under the same CanController",
        )
    if not _filter_covers(hardware_object, message.can_id):
        return InvalidItem(
            code="MAPPING_RX_FILTER_NOT_COVERED",
            object=message.name,
            message=f"Manual HRH {hrh} does not cover CAN ID 0x{message.can_id:X}",
            suggestion="Check CanHwFilterCode/Mask or exclude the PDU if it is not in ECU scope",
        )
    return None


def _filter_match_for(hardware_object: EpcHardwareObject, can_id: int) -> FilterMatch | None:
    if hardware_object.filter_code is None or hardware_object.filter_mask is None:
        return None
    match_type = "exact" if hardware_object.filter_mask == 0x7FF and hardware_object.filter_code == can_id else "broad"
    return FilterMatch(filter_code=hardware_object.filter_code, filter_mask=hardware_object.filter_mask, match_type=match_type)


def _hardware_object_by_name_or_none(epc: CanEpcImport, name: str) -> EpcHardwareObject | None:
    for hardware_object in epc.hardware_objects:
        if hardware_object.name == name:
            return hardware_object
    return None


def _key_tuple(pdu_key: PduKey) -> tuple[str, str, int]:
    return (pdu_key.network, pdu_key.original_name, pdu_key.can_id)


def _to_int(value: object) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value, 0)
    return 0


def _str_tuple(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(text for item in value if (text := str(item).strip()))
    if isinstance(value, str) and value.strip():
        return (value.strip(),)
    return ()


def _append_string_list(lines: list[str], values: tuple[str, ...], indent: str) -> None:
    if not values:
        lines.append(f"{indent}[]")
        return
    for value in values:
        lines.append(f'{indent}- "{value}"')


def _append_candidates(lines: list[str], candidates: tuple[Candidate, ...]) -> None:
    if not candidates:
        lines.append("      []")
        return
    for candidate in candidates:
        lines.extend(
            [
                f'      - name: "{candidate.name}"',
                f"        object_id: {candidate.object_id}",
                f'        controller: "{candidate.controller}"',
            ]
        )
        if candidate.filter_code is not None:
            lines.append(f"        filter_code: {_hex(candidate.filter_code)}")
        if candidate.filter_mask is not None:
            lines.append(f"        filter_mask: {_hex(candidate.filter_mask)}")


def _append_issue_items(lines: list[str], items: tuple[ReviewItem, ...]) -> None:
    if not items:
        lines.append("  []")
        return
    for item in items:
        lines.extend(
            [
                f'  - code: "{item.code}"',
                f'    object: "{item.object}"',
                f'    reason: "{item.reason}"',
                "    candidates:",
            ]
        )
        _append_string_list(lines, item.candidates, indent="      ")
        lines.append(f'    suggestion: "{item.suggestion}"')


def _append_invalid_items(lines: list[str], items: tuple[InvalidItem, ...]) -> None:
    if not items:
        lines.append("  []")
        return
    for item in items:
        lines.extend(
            [
                f'  - code: "{item.code}"',
                f'    object: "{item.object}"',
                f'    message: "{item.message}"',
                f'    suggestion: "{item.suggestion}"',
            ]
        )


def _yaml_string_or_null(value: str | None) -> str:
    return "null" if value is None else f'"{value}"'


def _hex(value: int) -> str:
    return f"0x{value:X}"


def _tx_candidates_by_controller(draft: MappingDraft) -> tuple[tuple[str, list[dict]], ...]:
    result: dict[str, dict[str, Candidate]] = {}
    for binding in draft.tx_bindings:
        if binding.status != "needs_review" or binding.controller is None:
            continue
        bucket = result.setdefault(binding.controller, {})
        for candidate in binding.candidates:
            bucket[candidate.name] = candidate
    return tuple(
        (controller, [_candidate_dict(candidate) for candidate in candidates.values()])
        for controller, candidates in result.items()
    )


def _best_effort_rx_candidate(binding: RxBinding) -> Candidate:
    return min(
        binding.candidates,
        key=lambda candidate: (
            -(candidate.filter_mask if candidate.filter_mask is not None else 0),
            0 if candidate.filter_code == binding.can_id else 1,
            candidate.object_id,
        ),
    )


def _pdu_key_dict(pdu_key: PduKey) -> dict:
    return {
        "network": pdu_key.network,
        "original_name": pdu_key.original_name,
        "can_id": _hex(pdu_key.can_id),
    }


def _candidate_dict(candidate: Candidate) -> dict:
    data = {
        "name": candidate.name,
        "controller": candidate.controller,
        "object_id": candidate.object_id,
    }
    if candidate.filter_code is not None:
        data["filter_code"] = _hex(candidate.filter_code)
    if candidate.filter_mask is not None:
        data["filter_mask"] = _hex(candidate.filter_mask)
    return data


def _override_status(value: dict, fallback: str = "manual") -> str:
    status = str(value.get("status", fallback))
    return status if status in ("manual", "auto") else fallback
