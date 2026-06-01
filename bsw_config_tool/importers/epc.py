"""EB tresos Can.epc 最小导入器。"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


class CanEpcImportError(ValueError):
    """Can.epc 输入不满足当前 importer 支持的格式。"""


@dataclass(frozen=True)
class EpcDiagnostic:
    code: str
    object: str
    message: str
    source_ref: str


@dataclass(frozen=True)
class EpcCanController:
    name: str
    controller_id: int
    epc_ref: str


@dataclass(frozen=True)
class EpcHardwareObject:
    name: str
    object_id: int
    object_type: str
    handle_type: str
    can_id_type: str
    controller: str
    filter_code: int | None
    filter_mask: int | None
    epc_ref: str


@dataclass(frozen=True)
class CanEpcImport:
    controllers: tuple[EpcCanController, ...]
    hardware_objects: tuple[EpcHardwareObject, ...]
    unsupported: tuple[EpcDiagnostic, ...]

    def controller_by_name(self, name: str) -> EpcCanController:
        for controller in self.controllers:
            if controller.name == name:
                return controller
        raise KeyError(name)

    def hardware_object_by_name(self, name: str) -> EpcHardwareObject:
        for hardware_object in self.hardware_objects:
            if hardware_object.name == name:
                return hardware_object
        raise KeyError(name)


def load_can_epc(path: Path) -> CanEpcImport:
    """从 EB tresos Can.epc 文件导入 CAN MCAL 硬件对象。"""

    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise CanEpcImportError(f"invalid Can.epc XML: {path}: {exc}") from exc
    except OSError as exc:
        raise CanEpcImportError(f"failed to read Can.epc: {path}") from exc
    return parse_can_epc_root(root)


def parse_can_epc_root(root: ET.Element) -> CanEpcImport:
    controllers: list[EpcCanController] = []
    hardware_objects: list[EpcHardwareObject] = []
    unsupported: list[EpcDiagnostic] = []
    object_ids: set[int] = set()

    for container in _iter_elements(root, "ECUC-CONTAINER-VALUE"):
        definition = _definition_tail(container)
        if definition == "CanController":
            controllers.append(_parse_controller(container))
        elif definition == "CanHardwareObject":
            hardware_object = _parse_hardware_object(container)
            if hardware_object.object_id in object_ids:
                raise CanEpcImportError(
                    f"DUPLICATE_CAN_OBJECT_ID {hardware_object.name} object_id={hardware_object.object_id}"
                )
            object_ids.add(hardware_object.object_id)
            if hardware_object.can_id_type != "standard":
                unsupported.append(
                    EpcDiagnostic(
                        code="UNSUPPORTED_CAN_ID_TYPE",
                        object=hardware_object.name,
                        message="MVP only supports STANDARD CanIdType",
                        source_ref=hardware_object.epc_ref,
                    )
                )
            hardware_objects.append(hardware_object)

    return CanEpcImport(
        controllers=tuple(controllers),
        hardware_objects=tuple(hardware_objects),
        unsupported=tuple(unsupported),
    )


def _parse_controller(container: ET.Element) -> EpcCanController:
    name = _required_short_name(container)
    params = _parameter_values(container)
    controller_id = _required_int(params, "CanControllerId", name)
    return EpcCanController(name=name, controller_id=controller_id, epc_ref=name)


def _parse_hardware_object(container: ET.Element) -> EpcHardwareObject:
    name = _required_short_name(container)
    params = _parameter_values(container)
    refs = _reference_values(container)

    object_id = _required_int_with_alias(
        params,
        ("CanObjectId", "CanHwObjectId", "CanHardwareObjectId"),
        name,
    )
    object_type = _required_text(params, "CanObjectType", name).lower()
    handle_type = _required_text(params, "CanHandleType", name).lower()
    can_id_type = _required_text(params, "CanIdType", name).lower()
    controller_ref = _required_text(refs, "CanControllerRef", name)
    controller = controller_ref.rstrip("/").split("/")[-1]

    filter_code: int | None = None
    filter_mask: int | None = None
    if object_type == "receive":
        filter_params = _filter_parameter_values(container)
        filter_code = _required_int(filter_params, "CanHwFilterCode", name)
        filter_mask = _required_int(filter_params, "CanHwFilterMask", name)

    return EpcHardwareObject(
        name=name,
        object_id=object_id,
        object_type=object_type,
        handle_type=handle_type,
        can_id_type=can_id_type,
        controller=controller,
        filter_code=filter_code,
        filter_mask=filter_mask,
        epc_ref=name,
    )


def _filter_parameter_values(container: ET.Element) -> dict[str, str]:
    for sub_containers in _children(container, "SUB-CONTAINERS"):
        for sub_container in _children(sub_containers, "ECUC-CONTAINER-VALUE"):
            if _definition_tail(sub_container) == "CanHwFilter":
                return _parameter_values(sub_container)
    return {}


def _parameter_values(container: ET.Element) -> dict[str, str]:
    values: dict[str, str] = {}
    for parameter_values in _children(container, "PARAMETER-VALUES"):
        for parameter in list(parameter_values):
            definition = _definition_tail(parameter)
            value = _child_text(parameter, "VALUE")
            if definition and value is not None:
                values[definition] = value
    return values


def _reference_values(container: ET.Element) -> dict[str, str]:
    values: dict[str, str] = {}
    for reference_values in _children(container, "REFERENCE-VALUES"):
        for reference in list(reference_values):
            definition = _definition_tail(reference)
            value = _child_text(reference, "VALUE-REF")
            if definition and value is not None:
                values[definition] = value
    return values


def _required_short_name(container: ET.Element) -> str:
    short_name = _child_text(container, "SHORT-NAME")
    if not short_name:
        raise CanEpcImportError("ECUC_CONTAINER_MISSING_SHORT_NAME")
    return short_name


def _required_text(values: dict[str, str], key: str, object_name: str) -> str:
    value = values.get(key)
    if value is None or value == "":
        raise CanEpcImportError(f"EPC_REQUIRED_PARAMETER_MISSING {object_name}.{key}")
    return value


def _required_int(values: dict[str, str], key: str, object_name: str) -> int:
    return _to_int(_required_text(values, key, object_name), object_name, key)


def _required_int_with_alias(values: dict[str, str], keys: tuple[str, ...], object_name: str) -> int:
    for key in keys:
        if key in values:
            return _to_int(values[key], object_name, key)
    raise CanEpcImportError(f"EPC_REQUIRED_PARAMETER_MISSING {object_name}.{keys[0]}")


def _to_int(value: str, object_name: str, key: str) -> int:
    try:
        return int(value, 0)
    except ValueError as exc:
        raise CanEpcImportError(f"EPC_INVALID_INTEGER {object_name}.{key}={value}") from exc


def _definition_tail(element: ET.Element) -> str:
    definition_ref = _child_text(element, "DEFINITION-REF")
    if definition_ref is None:
        return ""
    return definition_ref.rstrip("/").split("/")[-1]


def _child_text(element: ET.Element, child_name: str) -> str | None:
    child = _first_child(element, child_name)
    return child.text.strip() if child is not None and child.text is not None else None


def _first_child(element: ET.Element, child_name: str) -> ET.Element | None:
    for child in list(element):
        if _local_name(child.tag) == child_name:
            return child
    return None


def _children(element: ET.Element, child_name: str) -> tuple[ET.Element, ...]:
    return tuple(child for child in list(element) if _local_name(child.tag) == child_name)


def _iter_elements(root: ET.Element, element_name: str):
    for element in root.iter():
        if _local_name(element.tag) == element_name:
            yield element


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
