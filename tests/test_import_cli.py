import subprocess
import sys
import tempfile
import unittest
import json
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures"


class ImportCliTests(unittest.TestCase):
    def write_two_controller_epc(self, root: Path, source_name: str = "can_epc_ambiguous_hoh.xml") -> Path:
        epc_text = (FIXTURES / "epc" / source_name).read_text(encoding="utf-8")
        controller2 = """                <ECUC-CONTAINER-VALUE>
                  <SHORT-NAME>CanController_CAN2</SHORT-NAME>
                  <DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/AUTOSAR/EcucDefs/Can/CanConfigSet/CanController</DEFINITION-REF>
                  <PARAMETER-VALUES>
                    <ECUC-NUMERICAL-PARAM-VALUE>
                      <DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/AUTOSAR/EcucDefs/Can/CanConfigSet/CanController/CanControllerId</DEFINITION-REF>
                      <VALUE>1</VALUE>
                    </ECUC-NUMERICAL-PARAM-VALUE>
                  </PARAMETER-VALUES>
                </ECUC-CONTAINER-VALUE>
"""
        marker = "                <ECUC-CONTAINER-VALUE>\n                  <SHORT-NAME>CanHardwareObject_Tx0</SHORT-NAME>"
        epc_path = root / "can_epc_two_controllers.xml"
        epc_path.write_text(epc_text.replace(marker, controller2 + marker, 1), encoding="utf-8")
        return epc_path

    def test_import_command_writes_intermediate_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "imported"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--out",
                    str(out_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out_dir / "dbc_import.json").exists())
            self.assertTrue((out_dir / "can_epc_import.json").exists())
            self.assertTrue((out_dir / "mapping_draft.yaml").exists())
            self.assertTrue((out_dir / "mapping_override_template.json").exists())
            self.assertTrue((out_dir / "import_report.md").exists())
            self.assertIn("mapping_override_template.json", result.stdout)

    def test_import_command_can_require_dbc_nm_attributes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "imported"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--require-nm",
                    "--out",
                    str(out_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("DBC does not contain NM message attributes", result.stderr)

    def test_import_report_routes_nm_pdus_to_cannm_not_com(self):
        dbc_text = """\
VERSION "UNIT_TEST_POT_CAN1"
BU_: POT ZCUD Vector__XXX
BO_ 1287 PotZCUDCAN1NMFr01: 8 POT
 SG_ NM_NodeID_POT : 7|8@0+ (1,0) [0|255] "" Vector__XXX
 SG_ NM_RMR_POT : 8|1@0+ (1,0) [0|1] "" Vector__XXX
 SG_ NM_CS_POT : 11|1@0+ (1,0) [0|1] "" Vector__XXX
 SG_ NM_AW_POT : 12|1@0+ (1,0) [0|1] "" Vector__XXX
 SG_ NM_PNI_POT : 14|1@0+ (1,0) [0|1] "" Vector__XXX
BO_ 837 PotBodyNMFrReceive: 8 ZCUD
 SG_ NM_NodeID_CCM : 7|8@0+ (1,0) [0|255] "" POT
 SG_ NM_RMR_CCM : 8|1@0+ (1,0) [0|1] "" POT
BA_ "NmAsrMessage" BO_ 1287 1;
BA_ "NmMessage" BO_ 1287 1;
BA_ "NmAsrMessage" BO_ 837 1;
BA_ "NmMessage" BO_ 837 1;
BA_ "NmAsrNodeIdentifier" BU_ POT 7;
BA_ "NmAsrNode" BU_ POT 1;
"""
        mapping_override = {
            "network_bindings": [
                {"network": "UNIT_TEST_POT_CAN1", "controller": "CanController_CAN1", "status": "manual"}
            ],
            "tx_hth_policy": {
                "mode": "single_hth_for_all_tx",
                "status": "manual",
                "rules": [{"controller": "CanController_CAN1", "hth": "CanHardwareObject_Tx0"}],
            },
            "rx_bindings": [
                {
                    "pdu_key": {
                        "network": "UNIT_TEST_POT_CAN1",
                        "original_name": "PotBodyNMFrReceive",
                        "can_id": "0x345",
                    },
                    "hrh": "CanHardwareObject_RxBroad_300",
                }
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dbc_path = root / "pot_nm.dbc"
            mapping_path = root / "mapping_override.json"
            out_dir = root / "imported"
            dbc_path.write_text(dbc_text, encoding="utf-8")
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(dbc_path),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "PotCan",
                    "--ecu-node",
                    "POT",
                    "--mapping",
                    str(mapping_path),
                    "--require-nm",
                    "--out",
                    str(out_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (out_dir / "import_report.md").read_text(encoding="utf-8")

            self.assertNotIn("ComTxIPdu_PotZCUDCAN1NMFr01", report)
            self.assertNotIn("ComRxIPdu_PotBodyNMFrReceive", report)
            self.assertIn("CanNmTxPdu_PotZCUDCAN1NMFr01", report)
            self.assertIn("CanIfRxPdu_PotBodyNMFrReceive -> CanNmRxPdu_PotBodyNMFrReceive", report)

    def test_import_command_applies_mapping_override_file(self):
        mapping_override = {
            "tx_hth_policy": {
                "mode": "single_hth_for_all_tx",
                "status": "manual",
                "rules": [{"controller": "CanController_CAN1", "hth": "CanHardwareObject_Tx0"}],
            },
            "rx_bindings": [
                {
                    "pdu_key": {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxBroad", "can_id": "0x345"},
                    "hrh": "CanHardwareObject_RxBroad_300",
                }
            ],
            "excluded_pdus": [
                {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxNoFilter", "can_id": "0x777"}
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")
            out_dir = root / "imported"

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(out_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (out_dir / "import_report.md").read_text(encoding="utf-8")
            mapping = (out_dir / "mapping_draft.yaml").read_text(encoding="utf-8")
            normalized = json.loads((out_dir / "normalized_config.json").read_text(encoding="utf-8"))
            self.assertIn("状态：`ready`", report)
            self.assertIn("## 报文清单", report)
            self.assertIn("TxStatus：tx，can_id=0x100，dlc=8，sender=BODY_ECU，cycle=10ms，signals=3", report)
            self.assertIn(
                "TxStatus：ComTxIPdu_TxStatus -> PduR -> CanIfTxPdu_TxStatus -> "
                "HTH CanHardwareObject_Tx0 object_id=0",
                report,
            )
            self.assertIn(
                "RxBroad：HRH CanHardwareObject_RxBroad_300 object_id=2 -> "
                "CanIfRxPdu_RxBroad -> PduR -> ComRxIPdu_RxBroad",
                report,
            )
            self.assertIn('hth: "CanHardwareObject_Tx0"', mapping)
            self.assertIn('hrh: "CanHardwareObject_RxBroad_300"', mapping)
            self.assertEqual(normalized["project"], "BodyCan")
            self.assertEqual(normalized["com_main_tx_time_base_ms"], 1)
            self.assertEqual(len(normalized["pdus"]), 3)
            tx_pdu = next(item for item in normalized["pdus"] if item["name"] == "TxStatus")
            rx_broad = next(item for item in normalized["pdus"] if item["name"] == "RxBroad")
            self.assertEqual(tx_pdu["hardware_object"], 0)
            self.assertEqual(tx_pdu["cycle_time_ms"], 10)
            self.assertEqual(rx_broad["hardware_object"], 2)
            self.assertEqual(rx_broad["cycle_time_ms"], 100)

    def test_import_command_auto_mapping_best_effort_outputs_normalized_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "imported"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--auto-mapping",
                    "best-effort",
                    "--out",
                    str(out_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out_dir / "mapping_auto_override.json").exists())
            self.assertTrue((out_dir / "mapping_effective_override.json").exists())
            self.assertTrue((out_dir / "mapping_confirmation_checklist.md").exists())
            self.assertTrue((out_dir / "can_epc_filter_patch_suggestions.json").exists())
            self.assertTrue((out_dir / "normalized_config.json").exists())
            report = (out_dir / "import_report.md").read_text(encoding="utf-8")
            checklist = (out_dir / "mapping_confirmation_checklist.md").read_text(encoding="utf-8")
            auto_mapping = json.loads((out_dir / "mapping_auto_override.json").read_text(encoding="utf-8"))
            effective_mapping = json.loads((out_dir / "mapping_effective_override.json").read_text(encoding="utf-8"))
            filter_suggestions = json.loads(
                (out_dir / "can_epc_filter_patch_suggestions.json").read_text(encoding="utf-8")
            )
            normalized = json.loads((out_dir / "normalized_config.json").read_text(encoding="utf-8"))

            self.assertIn("状态：`ready`", report)
            self.assertIn("## 排除报文", report)
            self.assertIn("RxNoFilter：can_id=0x777，status=auto", report)
            self.assertIn("best-effort 因无 HRH filter 覆盖", report)
            self.assertIn("## HRH filter 缺口建议", report)
            self.assertIn(
                "RxNoFilter：当前 Can.epc 无 RECEIVE HRH filter 覆盖 can_id=0x777",
                report,
            )
            self.assertIn("CanHwFilterCode=0x777，CanHwFilterMask=0x7FF", report)
            self.assertIn("确认该报文不属于本 ECU 后保留 excluded_pdus", report)
            self.assertIn("# Mapping 确认清单", checklist)
            self.assertIn("## Tx HTH 绑定确认", checklist)
            self.assertIn("TxStatus：controller=CanController_CAN1，hth=CanHardwareObject_Tx0，status=auto", checklist)
            self.assertIn("## Rx HRH 绑定确认", checklist)
            self.assertIn("RxCommand：controller=CanController_CAN1，hrh=CanHardwareObject_RxExact_201，status=auto", checklist)
            self.assertIn("## 排除报文确认", checklist)
            self.assertIn("RxNoFilter：can_id=0x777，status=auto", checklist)
            self.assertEqual(auto_mapping["tx_hth_policy"]["status"], "auto")
            self.assertEqual(auto_mapping["tx_hth_policy"]["rules"][0]["hth"], "CanHardwareObject_Tx0")
            self.assertEqual(auto_mapping["excluded_pdus"][0]["original_name"], "RxNoFilter")
            self.assertEqual(effective_mapping["tx_hth_policy"]["rules"][0]["hth"], "CanHardwareObject_Tx0")
            self.assertEqual(effective_mapping["excluded_pdus"][0]["original_name"], "RxNoFilter")
            self.assertEqual(filter_suggestions[0]["pdu"], "RxNoFilter")
            self.assertEqual(filter_suggestions[0]["controller"], "CanController_CAN1")
            self.assertEqual(filter_suggestions[0]["can_id"], "0x777")
            self.assertEqual(filter_suggestions[0]["suggested_can_hw_filter_code"], "0x777")
            self.assertEqual(filter_suggestions[0]["suggested_can_hw_filter_mask"], "0x7FF")
            tx_pdu = next(item for item in normalized["pdus"] if item["name"] == "TxStatus")
            self.assertEqual(tx_pdu["hardware_object"], 0)

    def test_import_command_replays_effective_mapping_without_auto_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first_import = root / "first_import"
            replay_import = root / "replay_import"
            replay_generated = root / "replay_generated"

            first_result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--auto-mapping",
                    "best-effort",
                    "--out",
                    str(first_import),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(first_result.returncode, 0, first_result.stderr)
            effective_mapping = first_import / "mapping_effective_override.json"
            self.assertTrue(effective_mapping.exists())

            replay_result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(effective_mapping),
                    "--out",
                    str(replay_import),
                    "--generate-out",
                    str(replay_generated),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(replay_result.returncode, 0, replay_result.stderr)
            self.assertNotIn("--auto-mapping", " ".join(replay_result.args))
            first_normalized = json.loads((first_import / "normalized_config.json").read_text(encoding="utf-8"))
            replay_normalized = json.loads((replay_import / "normalized_config.json").read_text(encoding="utf-8"))
            self.assertEqual(replay_normalized, first_normalized)
            self.assertTrue((replay_generated / "CanIf_PBcfg.c").exists())
            self.assertTrue((replay_generated / "PduR_PBcfg.c").exists())
            self.assertTrue((replay_generated / "Com_PBcfg.c").exists())

    def test_import_command_generates_xmen_configs_when_mapping_ready(self):
        mapping_override = {
            "tx_hth_policy": {
                "mode": "single_hth_for_all_tx",
                "status": "manual",
                "rules": [{"controller": "CanController_CAN1", "hth": "CanHardwareObject_Tx0"}],
            },
            "rx_bindings": [
                {
                    "pdu_key": {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxBroad", "can_id": "0x345"},
                    "hrh": "CanHardwareObject_RxBroad_300",
                }
            ],
            "excluded_pdus": [
                {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxNoFilter", "can_id": "0x777"}
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")
            import_dir = root / "imported"
            generated_dir = root / "generated"

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_ambiguous_hoh.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(import_dir),
                    "--generate-out",
                    str(generated_dir),
                    "--com-main-tx-time-base-ms",
                    "5",
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((import_dir / "normalized_config.json").exists())
            self.assertTrue((generated_dir / "CanIf_PBcfg.c").exists())
            self.assertTrue((generated_dir / "PduR_PBcfg.c").exists())
            self.assertTrue((generated_dir / "Com_PBcfg.c").exists())
            self.assertIn("CanIf_PBcfg.c", result.stdout)
            normalized = json.loads((import_dir / "normalized_config.json").read_text(encoding="utf-8"))
            report = (generated_dir / "generation_report.md").read_text(encoding="utf-8")
            com_pb = (generated_dir / "Com_PBcfg.c").read_text(encoding="utf-8")
            self.assertEqual(normalized["com_main_tx_time_base_ms"], 5)
            self.assertIn("ComMainTxTimeBase=5ms", report)
            self.assertIn(".TxModeTimePeriod = 2u", com_pb)

    def test_import_command_rejects_generate_out_when_mapping_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            import_dir = root / "imported"
            generated_dir = root / "generated"

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--out",
                    str(import_dir),
                    "--generate-out",
                    str(generated_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("mapping 门禁未通过", result.stderr)
            self.assertIn("MAPPING_RX_FILTER_NOT_COVERED", result.stderr)
            self.assertIn("RxNoFilter", result.stderr)
            self.assertTrue((import_dir / "mapping_draft.yaml").exists())
            self.assertTrue((import_dir / "import_report.md").exists())
            self.assertFalse((generated_dir / "CanIf_PBcfg.c").exists())

    def test_import_command_rejects_mapping_with_wrong_field_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps({"rx_bindings": {"bad": "shape"}}), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("mapping.rx_bindings must be a list", result.stderr)

    def test_import_command_reports_dbc_signal_overlap_bits(self):
        dbc_text = """\
VERSION "INLINE"
BU_: BODY_ECU ECU_A
BO_ 82 MotorolaOverlap: 8 BODY_ECU
 SG_ First : 31|8@0+ (1,0) [0|255] "" ECU_A
 SG_ Second : 30|2@0+ (1,0) [0|3] "" ECU_A
"""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dbc_path = root / "overlap.dbc"
            dbc_path.write_text(dbc_text, encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(dbc_path),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("SIGNAL_OVERLAP", result.stderr)
            self.assertIn("MotorolaOverlap.Second", result.stderr)
            self.assertIn("MotorolaOverlap.First", result.stderr)
            self.assertIn("bits 29,30", result.stderr)

    def test_import_command_reports_dbc_signal_out_of_pdu_bits(self):
        dbc_text = """\
VERSION "INLINE"
BU_: BODY_ECU ECU_A
BO_ 100 BadLength: 1 BODY_ECU
 SG_ TooLong : 7|2@1+ (1,0) [0|3] "" ECU_A
"""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dbc_path = root / "outside.dbc"
            dbc_path.write_text(dbc_text, encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(dbc_path),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("SIGNAL_OUT_OF_PDU", result.stderr)
            self.assertIn("BadLength.TooLong", result.stderr)
            self.assertIn("uses bits 7..8", result.stderr)
            self.assertIn("PDU bits 0..7", result.stderr)

    def test_import_command_rejects_mapping_with_incomplete_rx_binding_key(self):
        mapping_override = {
            "rx_bindings": [
                {
                    "pdu_key": {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxBroad"},
                    "hrh": "CanHardwareObject_RxBroad_300",
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("mapping.rx_bindings[0].pdu_key.can_id is required", result.stderr)

    def test_import_command_rejects_mapping_with_mismatched_project(self):
        mapping_override = {"project": "OtherProject"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("mapping.project OtherProject does not match --project BodyCan", result.stderr)

    def test_import_command_rejects_mapping_with_mismatched_ecu_node(self):
        mapping_override = {"ecu_node": "OTHER_ECU"}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(root / "imported"),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("mapping.ecu_node OTHER_ECU does not match --ecu-node BODY_ECU", result.stderr)

    def test_import_command_reports_hth_hrh_type_mismatch_when_generation_requested(self):
        mapping_override = {
            "tx_hth_policy": {
                "mode": "single_hth_for_all_tx",
                "status": "manual",
                "rules": [{"controller": "CanController_CAN1", "hth": "CanHardwareObject_RxExact_201"}],
            },
            "rx_bindings": [
                {
                    "pdu_key": {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxCommand", "can_id": "0x201"},
                    "hrh": "CanHardwareObject_Tx0",
                }
            ],
            "excluded_pdus": [
                {"network": "UNIT_TEST_BODY_CAN1", "original_name": "RxNoFilter", "can_id": "0x777"}
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")
            import_dir = root / "imported"
            generated_dir = root / "generated"

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(FIXTURES / "epc" / "can_epc_auto_namespace.xml"),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--out",
                    str(import_dir),
                    "--generate-out",
                    str(generated_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("MAPPING_TX_BOUND_TO_HRH", result.stderr)
            self.assertIn("MAPPING_RX_BOUND_TO_HTH", result.stderr)
            self.assertIn("TxStatus", result.stderr)
            self.assertIn("RxCommand", result.stderr)
            report = (import_dir / "import_report.md").read_text(encoding="utf-8")
            self.assertIn("MAPPING_TX_BOUND_TO_HRH", report)
            self.assertIn("MAPPING_RX_BOUND_TO_HTH", report)
            self.assertFalse((generated_dir / "CanIf_PBcfg.c").exists())

    def test_import_command_auto_mapping_preserves_manual_network_binding(self):
        mapping_override = {
            "network_bindings": [
                {
                    "network": "UNIT_TEST_BODY_CAN1",
                    "controller": "CanController_CAN1",
                    "status": "manual",
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            epc_path = self.write_two_controller_epc(root)
            mapping_path = root / "mapping_override.json"
            mapping_path.write_text(json.dumps(mapping_override), encoding="utf-8")
            import_dir = root / "imported"
            generated_dir = root / "generated"

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "import-can",
                    str(FIXTURES / "dbc" / "minimal_body_can1.dbc"),
                    "--can-epc",
                    str(epc_path),
                    "--project",
                    "BodyCan",
                    "--ecu-node",
                    "BODY_ECU",
                    "--mapping",
                    str(mapping_path),
                    "--auto-mapping",
                    "best-effort",
                    "--out",
                    str(import_dir),
                    "--generate-out",
                    str(generated_dir),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (import_dir / "import_report.md").read_text(encoding="utf-8")
            normalized = json.loads((import_dir / "normalized_config.json").read_text(encoding="utf-8"))
            effective_mapping = json.loads((import_dir / "mapping_effective_override.json").read_text(encoding="utf-8"))

            self.assertIn("状态：`ready`", report)
            self.assertEqual(normalized["controllers"][0]["name"], "CanController_CAN1")
            self.assertEqual(effective_mapping["network_bindings"][0]["status"], "manual")
            self.assertEqual(effective_mapping["network_bindings"][0]["controller"], "CanController_CAN1")
            self.assertEqual(effective_mapping["tx_hth_policy"]["status"], "auto")
            self.assertEqual(effective_mapping["excluded_pdus"][0]["original_name"], "RxNoFilter")
            self.assertTrue((generated_dir / "CanIf_PBcfg.c").exists())


if __name__ == "__main__":
    unittest.main()
