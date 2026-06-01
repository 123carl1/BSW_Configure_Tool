import unittest
from pathlib import Path

from bsw_config_tool.importers.epc import CanEpcImportError, load_can_epc


FIXTURES = Path(__file__).parent / "fixtures" / "epc"


class CanEpcImporterTests(unittest.TestCase):
    def test_imports_controller_and_hardware_objects(self):
        epc = load_can_epc(FIXTURES / "can_epc_auto_namespace.xml")

        self.assertEqual(len(epc.controllers), 1)
        controller = epc.controller_by_name("CanController_CAN1")
        self.assertEqual(controller.controller_id, 0)

        self.assertEqual(len(epc.hardware_objects), 3)
        tx0 = epc.hardware_object_by_name("CanHardwareObject_Tx0")
        self.assertEqual(tx0.object_type, "transmit")
        self.assertEqual(tx0.object_id, 0)
        self.assertEqual(tx0.controller, "CanController_CAN1")

        rx_exact = epc.hardware_object_by_name("CanHardwareObject_RxExact_201")
        self.assertEqual(rx_exact.object_type, "receive")
        self.assertEqual(rx_exact.object_id, 1)
        self.assertEqual(rx_exact.can_id_type, "standard")
        self.assertEqual(rx_exact.filter_code, 0x201)
        self.assertEqual(rx_exact.filter_mask, 0x7FF)

        rx_broad = epc.hardware_object_by_name("CanHardwareObject_RxBroad_300")
        self.assertEqual(rx_broad.filter_code, 0x300)
        self.assertEqual(rx_broad.filter_mask, 0x700)

    def test_rejects_hardware_object_missing_required_parameter(self):
        with self.assertRaisesRegex(
            CanEpcImportError,
            "EPC_REQUIRED_PARAMETER_MISSING.*CanHardwareObject_MissingType.*CanObjectType",
        ):
            load_can_epc(FIXTURES / "can_epc_missing_object_type.xml")


if __name__ == "__main__":
    unittest.main()
