import json
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.model import ConfigError, project_from_dict, load_project


class ModelValidationTests(unittest.TestCase):
    def minimal_config(self):
        return {
            "project": "BodyCan",
            "controllers": [
                {
                    "name": "CAN0",
                    "controller_id": 0,
                    "can_driver_id": 0,
                    "hth": 0,
                    "hrh": 1,
                }
            ],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": "0x123",
                    "can_id_type": "standard",
                    "dlc": 8,
                    "signals": [
                        {
                            "name": "LampRequest",
                            "start_bit": 0,
                            "bit_length": 8,
                            "endianness": "little",
                            "type": "uint8",
                        }
                    ],
                },
                {
                    "name": "RxCommand",
                    "direction": "rx",
                    "controller": "CAN0",
                    "can_id": "0x321",
                    "can_id_type": "standard",
                    "dlc": 8,
                    "signals": [
                        {
                            "name": "LampCommand",
                            "start_bit": 0,
                            "bit_length": 1,
                            "endianness": "little",
                            "type": "boolean",
                        }
                    ],
                },
            ],
        }

    def test_valid_minimal_config_loads(self):
        project = project_from_dict(self.minimal_config())

        self.assertEqual(project.name, "BodyCan")
        self.assertEqual(len(project.controllers), 1)
        self.assertEqual(len(project.tx_pdus), 1)
        self.assertEqual(len(project.rx_pdus), 1)
        self.assertEqual(project.tx_pdus[0].signals[0].name, "LampRequest")
        self.assertEqual(project.tx_pdus[0].signals[0].transfer_property, "pending")
        self.assertEqual(project.com_main_tx_time_base_ms, 1)

    def test_load_project_reads_json_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(self.minimal_config()), encoding="utf-8")

            project = load_project(path)

        self.assertEqual(project.name, "BodyCan")
        self.assertEqual(project.controllers[0].name, "CAN0")

    def test_rejects_unknown_controller_reference(self):
        data = self.minimal_config()
        data["pdus"][0]["controller"] = "CAN9"

        with self.assertRaisesRegex(ConfigError, "unknown controller"):
            project_from_dict(data)

    def test_rejects_standard_can_id_out_of_range(self):
        data = self.minimal_config()
        data["pdus"][0]["can_id"] = "0x800"

        with self.assertRaisesRegex(ConfigError, "standard CAN ID"):
            project_from_dict(data)

    def test_rejects_signal_outside_pdu_dlc(self):
        data = self.minimal_config()
        data["pdus"][0]["signals"][0]["start_bit"] = 63
        data["pdus"][0]["signals"][0]["bit_length"] = 2

        with self.assertRaisesRegex(ConfigError, "outside PDU"):
            project_from_dict(data)

    def test_rejects_invalid_can_pdu_dlc(self):
        # dlc=9 既不是 Classical CAN (0..8) 也不是合法 CAN FD (12/16/20/24/32/48/64)。
        data = self.minimal_config()
        data["pdus"][0]["dlc"] = 9

        with self.assertRaisesRegex(ConfigError, r"0\.\.8.*CAN FD"):
            project_from_dict(data)

    def test_accepts_can_fd_dlc_and_auto_marks_is_canfd(self):
        # dlc=12 是合法 CAN FD 字节数；is_canfd 缺省时按 dlc > 8 自动判定。
        data = self.minimal_config()
        data["pdus"][0]["dlc"] = 12

        project = project_from_dict(data)

        self.assertEqual(project.tx_pdus[0].dlc, 12)
        self.assertTrue(project.tx_pdus[0].is_canfd)
        # Classical CAN PDU 默认 is_canfd 必须保持 False，避免老配置被错误标记。
        self.assertFalse(project.rx_pdus[0].is_canfd)

    def test_rejects_explicit_classical_flag_with_fd_dlc(self):
        # 工程师如果显式声明 is_canfd=False 但 dlc>8，必须拒绝以暴露配置矛盾。
        data = self.minimal_config()
        data["pdus"][0]["dlc"] = 16
        data["pdus"][0]["is_canfd"] = False

        with self.assertRaisesRegex(ConfigError, r"is_canfd must be true when dlc > 8"):
            project_from_dict(data)

    def test_rejects_signal_width_larger_than_storage_type(self):
        data = self.minimal_config()
        data["pdus"][0]["signals"][0]["bit_length"] = 9
        data["pdus"][0]["signals"][0]["type"] = "uint8"

        with self.assertRaisesRegex(ConfigError, "does not fit uint8"):
            project_from_dict(data)

    def test_rejects_overlapping_signals_in_same_pdu(self):
        data = self.minimal_config()
        data["pdus"][0]["signals"].append(
            {
                "name": "OverlapSignal",
                "start_bit": 4,
                "bit_length": 8,
                "endianness": "little",
                "type": "uint8",
            }
        )

        with self.assertRaisesRegex(ConfigError, "overlap"):
            project_from_dict(data)

    def test_accepts_adjacent_big_endian_signals(self):
        data = self.minimal_config()
        data["pdus"][0]["signals"] = [
            {
                "name": "LeftValue",
                "start_bit": 31,
                "bit_length": 7,
                "endianness": "big",
                "type": "uint8",
            },
            {
                "name": "LeftUpdateBit",
                "start_bit": 24,
                "bit_length": 1,
                "endianness": "big",
                "type": "boolean",
            },
            {
                "name": "RightValue",
                "start_bit": 39,
                "bit_length": 7,
                "endianness": "big",
                "type": "uint8",
            },
            {
                "name": "RightUpdateBit",
                "start_bit": 32,
                "bit_length": 1,
                "endianness": "big",
                "type": "boolean",
            },
        ]

        project = project_from_dict(data)

        self.assertEqual(len(project.tx_pdus[0].signals), 4)

    def test_accepts_explicit_transfer_property(self):
        data = self.minimal_config()
        data["pdus"][0]["signals"][0]["transfer_property"] = "triggered"

        project = project_from_dict(data)

        self.assertEqual(project.tx_pdus[0].signals[0].transfer_property, "triggered")

    def test_accepts_optional_pdu_cycle_time(self):
        data = self.minimal_config()
        data["pdus"][0]["cycle_time_ms"] = 10

        project = project_from_dict(data)

        self.assertEqual(project.tx_pdus[0].cycle_time_ms, 10)
        self.assertIsNone(project.rx_pdus[0].cycle_time_ms)

    def test_rejects_negative_pdu_cycle_time(self):
        data = self.minimal_config()
        data["pdus"][0]["cycle_time_ms"] = -1

        with self.assertRaisesRegex(ConfigError, "cycle_time_ms must be >= 0"):
            project_from_dict(data)

    def test_accepts_explicit_com_main_tx_time_base(self):
        data = self.minimal_config()
        data["com_main_tx_time_base_ms"] = 5

        project = project_from_dict(data)

        self.assertEqual(project.com_main_tx_time_base_ms, 5)

    def test_rejects_invalid_com_main_tx_time_base(self):
        data = self.minimal_config()
        data["com_main_tx_time_base_ms"] = 0

        with self.assertRaisesRegex(ConfigError, "com_main_tx_time_base_ms must be > 0"):
            project_from_dict(data)

    def test_accepts_network_management_config_for_nm_pdus(self):
        data = self.minimal_config()
        data["pdus"][0].update({"name": "PotZCUDCAN1NMFr01", "is_nm": True, "can_id": "0x507"})
        data["pdus"][1].update({"name": "PotBodyNMFrReceive", "is_nm": True, "can_id": "0x500"})
        data["network_management"] = {
            "network_handle": 0,
            "node_id": 7,
            "tx_pdu": "PotZCUDCAN1NMFr01",
            "rx_pdus": ["PotBodyNMFrReceive"],
            "nid_position": 0,
            "cbv_position": 1,
            "main_function_period_ms": 5,
            "msg_cycle_time_ms": 100,
            "repeat_message_time_ms": 1500,
            "timeout_time_ms": 2000,
            "wait_bus_sleep_time_ms": 1500,
        }

        project = project_from_dict(data)

        self.assertIsNotNone(project.network_management)
        self.assertEqual(project.network_management.node_id, 7)
        self.assertEqual(project.nm_tx_pdus[0].name, "PotZCUDCAN1NMFr01")
        self.assertEqual(project.nm_rx_pdus[0].name, "PotBodyNMFrReceive")
        self.assertEqual(project.com_tx_pdus, ())
        self.assertEqual(project.com_rx_pdus, ())

    def test_rejects_network_management_when_node_id_missing(self):
        data = self.minimal_config()
        data["pdus"][0]["is_nm"] = True
        data["pdus"][1]["is_nm"] = True
        data["network_management"] = {
            "network_handle": 0,
            "tx_pdu": "TxStatus",
            "rx_pdus": ["RxCommand"],
            "nid_position": 0,
            "cbv_position": 1,
        }

        with self.assertRaisesRegex(ConfigError, "network_management.node_id is required"):
            project_from_dict(data)

    def test_rejects_network_management_when_tx_pdu_is_not_nm(self):
        data = self.minimal_config()
        data["pdus"][1]["is_nm"] = True
        data["network_management"] = {
            "network_handle": 0,
            "node_id": 7,
            "tx_pdu": "TxStatus",
            "rx_pdus": ["RxCommand"],
            "nid_position": 0,
            "cbv_position": 1,
        }

        with self.assertRaisesRegex(ConfigError, "network_management.tx_pdu must reference a tx NM PDU"):
            project_from_dict(data)

    def test_rejects_network_management_pnc_bit_outside_pdu(self):
        data = self.minimal_config()
        data["pdus"][0].update({"name": "PotZCUDCAN1NMFr01", "is_nm": True, "can_id": "0x507"})
        data["pdus"][1].update({"name": "PotBodyNMFrReceive", "is_nm": True, "can_id": "0x500"})
        data["network_management"] = {
            "network_handle": 0,
            "node_id": 7,
            "tx_pdu": "PotZCUDCAN1NMFr01",
            "rx_pdus": ["PotBodyNMFrReceive"],
            "nid_position": 0,
            "cbv_position": 1,
            "pnc_bits": [64],
        }

        with self.assertRaisesRegex(ConfigError, "network_management.pnc_bits\\[0\\] is outside NM PDU bit length"):
            project_from_dict(data)


if __name__ == "__main__":
    unittest.main()
