import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class NvMCanTpLevel2Tests(unittest.TestCase):
    def nvm_level2_data(self):
        return {
            "project": "NvmLevel2",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [],
            "nvm_blocks": [
                {
                    "name": "VehicleConfig",
                    "block_id": 2,
                    "length": 4,
                    "management_type": "native",
                    "ram_block_symbol": "NvM_RamBlock_VehicleConfig",
                    "rom_block_symbol": "NvM_RomBlock_VehicleConfig",
                    "nv_block_symbol": "NvM_NvBlock_VehicleConfig",
                    "rom_default": [1, 2, 3, 4],
                    "crc": True,
                    "crc_type": "crc32",
                    "write_protected": False,
                    "write_once": False,
                    "select_block_for_readall": True,
                    "select_block_for_writeall": True,
                    "immediate_write": True,
                    "job_priority": 1,
                },
                {
                    "name": "ReadOnlyCal",
                    "block_id": 3,
                    "length": 2,
                    "management_type": "native",
                    "ram_block_symbol": "NvM_RamBlock_ReadOnlyCal",
                    "rom_block_symbol": "NvM_RomBlock_ReadOnlyCal",
                    "nv_block_symbol": "NvM_NvBlock_ReadOnlyCal",
                    "rom_default": "0xAA55",
                    "crc": False,
                    "crc_type": "none",
                    "write_protected": True,
                    "write_once": True,
                    "select_block_for_readall": False,
                    "select_block_for_writeall": False,
                    "immediate_write": False,
                    "job_priority": 3,
                },
            ],
        }

    def cantp_level2_data(self):
        data = self.nvm_level2_data()
        data["project"] = "CanTpLevel2"
        data["pdus"] = [
            {
                "name": "DiagReq",
                "direction": "rx",
                "controller": "CAN0",
                "hardware_object": 1,
                "can_id": 0x7E0,
                "can_id_type": "standard",
                "dlc": 8,
                "signals": [],
            },
            {
                "name": "DiagResp",
                "direction": "tx",
                "controller": "CAN0",
                "hardware_object": 0,
                "can_id": 0x7E8,
                "can_id_type": "standard",
                "dlc": 8,
                "signals": [],
            },
        ]
        data["nvm_blocks"][0]["length"] = 8
        data["nvm_blocks"][0]["rom_default"] = "0x0102030405060708"
        data["nvm_blocks"].append(
            {
                "name": "DemEventMemory",
                "block_id": 4,
                "length": 6,
                "management_type": "native",
                "ram_block_symbol": "NvM_RamBlock_DemEventMemory",
                "rom_block_symbol": "NvM_RomBlock_DemEventMemory",
                "nv_block_symbol": "NvM_NvBlock_DemEventMemory",
                "rom_default": "0x000000000000",
                "crc": False,
                "crc_type": "none",
                "write_protected": False,
                "write_once": False,
                "select_block_for_readall": False,
                "select_block_for_writeall": False,
                "immediate_write": True,
                "job_priority": 2,
            }
        )
        data["diagnostics"] = {
            "rx_pdu": "DiagReq",
            "tx_pdu": "DiagResp",
            "max_payload_length": 64,
            "main_function_period_ms": 10,
            "p2_server_ms": 50,
            "p2_star_server_ms": 500,
            "s3_server_ms": 5000,
            "cantp": {
                "addressing_format": "normal",
                "block_size": 1,
                "stmin_ms": 5,
                "n_as_ms": 20,
                "n_ar_ms": 20,
                "n_bs_ms": 30,
                "n_br_ms": 30,
                "n_cs_ms": 40,
                "n_cr_ms": 40,
            },
            "dids": [
                {
                    "name": "VehicleConfigDid",
                    "did": "0xF190",
                    "nvm_block": "VehicleConfig",
                    "read": True,
                    "write": True,
                }
            ],
            "dem_events": [
                {
                    "name": "SupplyVoltageLow",
                    "event_id": 1,
                    "dtc": "0xABCDEF",
                    "status": "0x09",
                    "severity": "0x40",
                    "functional_unit": "0x21",
                    "confirmation_threshold": 3,
                    "failed_debounce_threshold": 2,
                    "aging_threshold": 2,
                    "event_memory_nvm_block": "DemEventMemory",
                    "snapshot_record_number": 2,
                    "snapshot_data": [0x10, 0x20],
                    "extended_record_number": 3,
                    "extended_data": "0xAA55",
                }
            ],
        }
        return data

    def test_nvm_model_accepts_level2_block_fields(self):
        project = project_from_dict(self.nvm_level2_data())

        block = project.nvm_blocks[0]
        self.assertEqual(block.management_type, "native")
        self.assertEqual(block.rom_block_symbol, "NvM_RomBlock_VehicleConfig")
        self.assertEqual(block.nv_block_symbol, "NvM_NvBlock_VehicleConfig")
        self.assertEqual(block.crc_type, "crc32")
        self.assertFalse(block.write_once)
        self.assertTrue(block.select_block_for_readall)
        self.assertTrue(block.select_block_for_writeall)
        self.assertEqual(block.job_priority, 1)

    def test_nvm_model_rejects_invalid_level2_fields(self):
        data = self.nvm_level2_data()
        data["nvm_blocks"][0]["crc_type"] = "sha1"
        with self.assertRaisesRegex(ConfigError, "nvm_blocks\\[0\\].crc_type must be"):
            project_from_dict(data)

        data = self.nvm_level2_data()
        data["nvm_blocks"][0]["select_block_for_readall"] = "yes"
        with self.assertRaisesRegex(ConfigError, "select_block_for_readall must be a boolean"):
            project_from_dict(data)

        data = self.nvm_level2_data()
        data["nvm_blocks"][0]["job_priority"] = -1
        with self.assertRaisesRegex(ConfigError, "job_priority must be 0..255"):
            project_from_dict(data)

    def test_nvm_generator_emits_level2_block_descriptors(self):
        project = project_from_dict(self.nvm_level2_data())

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            cfg = (out_dir / "NvM_Cfg.h").read_text(encoding="utf-8")
            lcfg_h = (out_dir / "NvM_Lcfg.h").read_text(encoding="utf-8")
            lcfg_c = (out_dir / "NvM_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define NVM_BLOCK_MANAGEMENT_NATIVE 0u", cfg)
        self.assertIn("#define NVM_CRC_TYPE_CRC32 3u", cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig_MANAGEMENT_TYPE NVM_BLOCK_MANAGEMENT_NATIVE", cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig_CRC_TYPE NVM_CRC_TYPE_CRC32", cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig_SELECT_READALL STD_ON", cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig_SELECT_WRITEALL STD_ON", cfg)
        self.assertIn("boolean WriteOnce;", lcfg_h)
        self.assertIn("boolean SelectBlockForReadAll;", lcfg_h)
        self.assertIn("uint8 JobPriority;", lcfg_h)
        self.assertIn(".NvBlockDataAddress = NvM_NvBlock_VehicleConfig", lcfg_c)
        self.assertIn(".SelectBlockForWriteAll = TRUE", lcfg_c)

    def test_nvm_level2_host_smoke_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "nvm_level2.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_nvm_level2_unittest"
            config.write_text(json.dumps(self.nvm_level2_data(), indent=2), encoding="utf-8")
            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)
            ecum_cfg = (generated / "EcuM_Cfg.h").read_text(encoding="utf-8")
            ecum_lcfg = (generated / "EcuM_Lcfg.c").read_text(encoding="utf-8")
            ecum_c = (generated / "EcuM.c").read_text(encoding="utf-8")
            bsw_system = (generated / "Bsw_System.c").read_text(encoding="utf-8")
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_NVM 3u", ecum_cfg)
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_COUNT 4u", ecum_cfg)
            self.assertIn('{ECUM_SHUTDOWN_STAGE_NVM, "NvM_DeInit"}', ecum_lcfg)
            self.assertLess(ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_NVM, "NvM_DeInit"}'), ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_COM, "Com_DeInit"}'))
            self.assertIn("NvM_DeInit();", ecum_c)
            self.assertNotIn("NvM_DeInit();", bsw_system)
            result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_nvm_smoke.ps1",
                    "-GeneratedDir",
                    str(generated),
                    "-OutDir",
                    str(verify_out),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )

            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            audit = json.loads((verify_out / "nvm_completion_audit.json").read_text(encoding="utf-8"))
            required = {
                "host_compile",
                "nvm_init_default_restore",
                "nvm_read_block",
                "nvm_write_block",
                "nvm_write_reboot_readback",
                "nvm_crc_integrity_failed",
                "nvm_readall",
                "nvm_writeall",
                "nvm_write_protected",
                "nvm_set_ram_block_status",
            }
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertTrue(required.issubset(criteria.keys()))
            self.assertTrue(all(criteria[item] == "pass" for item in required))

    def test_cantp_model_accepts_and_rejects_level2_timing(self):
        project = project_from_dict(self.cantp_level2_data())

        self.assertEqual(project.diagnostics.cantp.addressing_format, "normal")
        self.assertEqual(project.diagnostics.cantp.block_size, 1)
        self.assertEqual(project.diagnostics.cantp.stmin_ms, 5)
        self.assertEqual(project.diagnostics.cantp.n_cr_ms, 40)
        self.assertEqual(project.diagnostics.main_function_period_ms, 10)
        self.assertEqual(project.diagnostics.p2_server_ms, 50)
        self.assertEqual(project.diagnostics.p2_star_server_ms, 500)
        self.assertEqual(project.diagnostics.s3_server_ms, 5000)
        self.assertEqual(project.diagnostics.dem_events[0].dtc, 0xABCDEF)
        self.assertEqual(project.diagnostics.dem_events[0].severity, 0x40)
        self.assertEqual(project.diagnostics.dem_events[0].functional_unit, 0x21)
        self.assertEqual(project.diagnostics.dem_events[0].confirmation_threshold, 3)
        self.assertEqual(project.diagnostics.dem_events[0].failed_debounce_threshold, 2)
        self.assertEqual(project.diagnostics.dem_events[0].aging_threshold, 2)
        self.assertEqual(project.diagnostics.dem_events[0].event_memory_nvm_block, "DemEventMemory")
        self.assertEqual(project.diagnostics.dem_events[0].snapshot_record_number, 2)
        self.assertEqual(project.diagnostics.dem_events[0].snapshot_data, (0x10, 0x20))
        self.assertEqual(project.diagnostics.dem_events[0].extended_record_number, 3)
        self.assertEqual(project.diagnostics.dem_events[0].extended_data, (0xAA, 0x55))

        data = self.cantp_level2_data()
        data["diagnostics"]["cantp"]["block_size"] = 256
        with self.assertRaisesRegex(ConfigError, "block_size must be 0..255"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["cantp"]["stmin_ms"] = 128
        with self.assertRaisesRegex(ConfigError, "stmin_ms must be 0..127"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["max_payload_length"] = 5000
        with self.assertRaisesRegex(ConfigError, "max_payload_length must be 8..4095"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["s3_server_ms"] = 0
        with self.assertRaisesRegex(ConfigError, "diagnostics.s3_server_ms must be > 0"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["dtc"] = "0x1000000"
        with self.assertRaisesRegex(ConfigError, "diagnostics.dem_events\\[0\\].dtc must be 0..0xFFFFFF"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["severity"] = 256
        with self.assertRaisesRegex(ConfigError, "diagnostics.dem_events\\[0\\].severity must be 0..0xFF"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["functional_unit"] = -1
        with self.assertRaisesRegex(ConfigError, "diagnostics.dem_events\\[0\\].functional_unit must be 0..0xFF"):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["confirmation_threshold"] = 0
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].confirmation_threshold must be 1..255",
        ):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["failed_debounce_threshold"] = 0
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].failed_debounce_threshold must be 1..255",
        ):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["aging_threshold"] = -1
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].aging_threshold must be 0..255",
        ):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["event_memory_nvm_block"] = "MissingBlock"
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].event_memory_nvm_block references unknown NvM block",
        ):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["nvm_blocks"][2]["length"] = 5
        data["nvm_blocks"][2]["rom_default"] = "0x0000000000"
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].event_memory_nvm_block length must be >= 6",
        ):
            project_from_dict(data)

        data = self.cantp_level2_data()
        data["diagnostics"]["dem_events"][0]["snapshot_data"] = list(range(58))
        with self.assertRaisesRegex(
            ConfigError,
            "diagnostics.dem_events\\[0\\].snapshot_data length exceeds diagnostics.max_payload_length",
        ):
            project_from_dict(data)

    def test_cantp_generator_and_host_smoke_cover_level2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "cantp_level2.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_cantp_level2_unittest"
            config.write_text(json.dumps(self.cantp_level2_data(), indent=2), encoding="utf-8")
            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)
            cfg = (generated / "CanTp_Cfg.h").read_text(encoding="utf-8")
            lcfg_c = (generated / "CanTp_Lcfg.c").read_text(encoding="utf-8")
            self.assertIn("#define CANTP_ADDRESSING_FORMAT_NORMAL 0u", cfg)
            self.assertIn("#define CANTP_BLOCK_SIZE 1u", cfg)
            self.assertIn("#define CANTP_STMIN_MS 5u", cfg)
            self.assertIn("#define CANTP_MAIN_FUNCTION_PERIOD_MS 10u", cfg)
            self.assertIn("#define CANTP_N_AS_TICKS 2u", cfg)
            self.assertIn("#define CANTP_N_BS_TICKS 3u", cfg)
            self.assertIn("#define CANTP_N_CR_TICKS 4u", cfg)
            self.assertIn("#define CANTP_N_CS_TICKS 4u", cfg)
            self.assertIn(".NAsMs = 20u", lcfg_c)
            self.assertIn(".NBsMs = 30u", lcfg_c)
            self.assertIn(".NCrMs = 40u", lcfg_c)
            self.assertIn(".NCsMs = 40u", lcfg_c)
            dcm_cfg = (generated / "Dcm_Cfg.h").read_text(encoding="utf-8")
            self.assertIn("#define DCM_UDS_SID_ECU_RESET 0x11u", dcm_cfg)
            self.assertIn("#define DCM_UDS_SID_CLEAR_DIAGNOSTIC_INFORMATION 0x14u", dcm_cfg)
            self.assertIn("#define DCM_UDS_SID_READ_DTC_INFORMATION 0x19u", dcm_cfg)
            self.assertIn("#define DCM_UDS_SID_TESTER_PRESENT 0x3Eu", dcm_cfg)
            self.assertIn("#define DCM_UDS_SID_CONTROL_DTC_SETTING 0x85u", dcm_cfg)
            self.assertIn("#define DCM_MAIN_FUNCTION_PERIOD_MS 10u", dcm_cfg)
            self.assertIn("#define DCM_P2_SERVER_MAX_MS 50u", dcm_cfg)
            self.assertIn("#define DCM_P2_STAR_SERVER_MAX_MS 500u", dcm_cfg)
            self.assertIn("#define DCM_P2_SERVER_TICKS 5u", dcm_cfg)
            self.assertIn("#define DCM_P2_STAR_SERVER_TICKS 50u", dcm_cfg)
            self.assertIn("#define DCM_S3_SERVER_TIMEOUT_MS 5000u", dcm_cfg)
            self.assertIn("#define DCM_S3_SERVER_TICKS 500u", dcm_cfg)
            ecum_cfg = (generated / "EcuM_Cfg.h").read_text(encoding="utf-8")
            ecum_lcfg = (generated / "EcuM_Lcfg.c").read_text(encoding="utf-8")
            ecum_c = (generated / "EcuM.c").read_text(encoding="utf-8")
            bsw_system = (generated / "Bsw_System.c").read_text(encoding="utf-8")
            self.assertIn('{OS_BSW_MAINFUNCTION_CANTP_MAINFUNCTION, "CanTp_MainFunction", 10u', ecum_lcfg)
            self.assertLess(ecum_lcfg.index('"CanTp_MainFunction"'), ecum_lcfg.index('"Dcm_MainFunction"'))
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_DCM 0u", ecum_cfg)
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_DEM 1u", ecum_cfg)
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_CANTP 2u", ecum_cfg)
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_NVM 3u", ecum_cfg)
            self.assertIn("#define ECUM_SHUTDOWN_STAGE_COUNT 7u", ecum_cfg)
            self.assertIn('{ECUM_SHUTDOWN_STAGE_DCM, "Dcm_DeInit"}', ecum_lcfg)
            self.assertIn('{ECUM_SHUTDOWN_STAGE_DEM, "Dem_DeInit"}', ecum_lcfg)
            self.assertIn('{ECUM_SHUTDOWN_STAGE_CANTP, "CanTp_DeInit"}', ecum_lcfg)
            self.assertIn('{ECUM_SHUTDOWN_STAGE_NVM, "NvM_DeInit"}', ecum_lcfg)
            self.assertLess(ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_DCM, "Dcm_DeInit"}'), ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_DEM, "Dem_DeInit"}'))
            self.assertLess(ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_DEM, "Dem_DeInit"}'), ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_CANTP, "CanTp_DeInit"}'))
            self.assertLess(ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_CANTP, "CanTp_DeInit"}'), ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_NVM, "NvM_DeInit"}'))
            self.assertLess(ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_NVM, "NvM_DeInit"}'), ecum_lcfg.index('{ECUM_SHUTDOWN_STAGE_COM, "Com_DeInit"}'))
            self.assertIn("Dcm_DeInit();", ecum_c)
            self.assertIn("Dem_DeInit();", ecum_c)
            self.assertIn("CanTp_DeInit();", ecum_c)
            self.assertIn("NvM_DeInit();", ecum_c)
            self.assertNotIn("Dcm_DeInit();", bsw_system)
            self.assertNotIn("Dem_DeInit();", bsw_system)
            self.assertNotIn("CanTp_DeInit();", bsw_system)
            self.assertNotIn("NvM_DeInit();", bsw_system)
            dem_cfg = (generated / "Dem_Cfg.h").read_text(encoding="utf-8")
            dem_lcfg_h = (generated / "Dem_Lcfg.h").read_text(encoding="utf-8")
            dem_lcfg_c = (generated / "Dem_Lcfg.c").read_text(encoding="utf-8")
            dcm_host = Path("tools/cantp_dcm_host_runtime/CanTp_Dcm_Host.c").read_text(encoding="utf-8")
            self.assertIn('#include "EcuM.h"', dcm_host)
            self.assertIn("EcuM_RequestReset(g_dcmResetType);", dcm_host)
            self.assertIn("g_dcmResetType = ECUM_RESET_TYPE_HARD;", dcm_host)
            self.assertIn("#define DEM_DTC_EVENT_COUNT 1u", dem_cfg)
            self.assertIn("#define DEM_EVENT_CONFIGURATION_EXPLICIT STD_ON", dem_cfg)
            self.assertIn("#define DEM_EVENT_SupplyVoltageLow 1u", dem_cfg)
            self.assertIn("Dem_DtcEventType", dem_lcfg_h)
            self.assertIn("Dem_ConfigType", dem_lcfg_h)
            self.assertIn("const Dem_DtcEventType* DtcEvents;", dem_lcfg_h)
            self.assertIn("uint16 DtcEventCount;", dem_lcfg_h)
            self.assertIn("uint8 StatusAvailabilityMask;", dem_lcfg_h)
            self.assertIn("uint8 ConfirmationThreshold;", dem_lcfg_h)
            self.assertIn("uint8 FailedDebounceThreshold;", dem_lcfg_h)
            self.assertIn("uint8 AgingThreshold;", dem_lcfg_h)
            self.assertIn('#include "NvM_Lcfg.h"', dem_lcfg_h)
            self.assertIn("boolean EventMemoryEnabled;", dem_lcfg_h)
            self.assertIn("NvM_BlockIdType EventMemoryBlockId;", dem_lcfg_h)
            self.assertIn(".Dtc = 0xABCDEFu", dem_lcfg_c)
            self.assertIn(".Severity = 0x40u", dem_lcfg_c)
            self.assertIn(".FunctionalUnit = 0x21u", dem_lcfg_c)
            self.assertIn(".ConfirmationThreshold = 3u", dem_lcfg_c)
            self.assertIn(".FailedDebounceThreshold = 2u", dem_lcfg_c)
            self.assertIn(".AgingThreshold = 2u", dem_lcfg_c)
            self.assertIn(".EventMemoryEnabled = TRUE", dem_lcfg_c)
            self.assertIn(".EventMemoryBlockId = NVM_BLOCK_DemEventMemory", dem_lcfg_c)
            self.assertIn(".SnapshotRecordNumber = 2u", dem_lcfg_c)
            self.assertIn("Dem_Snapshot_SupplyVoltageLow", dem_lcfg_c)
            self.assertIn(".ExtendedRecordNumber = 3u", dem_lcfg_c)
            self.assertIn("Dem_Extended_SupplyVoltageLow", dem_lcfg_c)
            self.assertIn("const Dem_ConfigType Dem_Config", dem_lcfg_c)
            self.assertIn(".DtcEvents = Dem_DtcEvents", dem_lcfg_c)
            self.assertIn(".DtcEventCount = DEM_DTC_EVENT_COUNT", dem_lcfg_c)
            self.assertIn(".StatusAvailabilityMask = DEM_STATUS_AVAILABILITY_MASK", dem_lcfg_c)
            self.assertTrue((generated / "Dem.h").exists())
            self.assertTrue((generated / "Dem.c").exists())
            dem_h = (generated / "Dem.h").read_text(encoding="utf-8")
            dem_c = (generated / "Dem.c").read_text(encoding="utf-8")
            dem_host_h = Path("tools/cantp_dcm_host_runtime/Dem_Host.h").read_text(encoding="utf-8")
            dem_host_c = Path("tools/cantp_dcm_host_runtime/Dem_Host.c").read_text(encoding="utf-8")
            self.assertIn('#include "Dem.h"', dcm_host)
            self.assertNotIn('#include "Dem_Host.h"', dcm_host)
            self.assertNotIn('#include "Dem_Host.h"', dem_h)
            self.assertIn('#include "Dem_Lcfg.h"', dem_h)
            self.assertIn('#include "Dem_Host.h"', dem_c)
            self.assertNotIn("Dem_DtcEvents", dcm_host)
            self.assertNotIn("g_demEventActive", dcm_host)
            self.assertIn("Dem_StartOperationCycle();", dcm_host)
            dcm_init_body = dcm_host[dcm_host.index("void Dcm_Init(const Dcm_ConfigType* configPtr)") : dcm_host.index("void Dcm_MainFunction(void)")]
            self.assertNotIn("Dem_Init();", dcm_init_body)
            self.assertIn("void Dem_Init(const Dem_ConfigType* configPtr);", dem_h)
            self.assertIn("Std_ReturnType Dem_GetDTCStatusAvailabilityMask", dem_h)
            self.assertIn("Std_ReturnType Dem_GetFirstDTCByStatusMask", dem_h)
            self.assertIn("Std_ReturnType Dem_GetMostRecentDTCByStatusMask", dem_h)
            self.assertIn("Dem_HostInit(configPtr);", dem_c)
            self.assertIn("Dem_HostSetEventStatus", dem_host_h)
            self.assertIn("Dem_HostReportEventFailed", dem_host_h)
            self.assertIn("Dem_HostReportEventPassed", dem_host_h)
            self.assertIn("Dem_HostStartOperationCycle", dem_host_h)
            self.assertIn("Dem_HostGetEventStatus", dem_host_h)
            self.assertIn("g_demEventStatus", dem_host_c)
            self.assertIn("g_demEventFailedCount", dem_host_c)
            self.assertIn("static const Dem_ConfigType* g_demActiveConfigPtr", dem_host_c)
            self.assertIn("Dem_HostEventConfig(eventIndex)", dem_host_c)
            self.assertNotIn("Dem_DtcEvents[index].", dem_host_c)
            self.assertNotIn("Dem_DtcEvents[eventIndex].", dem_host_c)
            self.assertIn("Dcm_HostStartServiceTiming();", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2ServerTicks", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2StarServerTicks", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.S3ServerTicks", dcm_host)
            self.assertNotIn("*p2ServerTicksPtr = DCM_P2_SERVER_TICKS;", dcm_host)
            self.assertNotIn("g_dcmP2TicksRemaining = DCM_P2_SERVER_TICKS;", dcm_host)
            self.assertNotIn("g_dcmS3TickCounter = DCM_S3_SERVER_TICKS;", dcm_host)
            dcm_host_h = Path("tools/cantp_dcm_host_runtime/Dcm.h").read_text(encoding="utf-8")
            self.assertIn("void Dcm_Init(const Dcm_ConfigType* configPtr);", dcm_host_h)
            self.assertIn("Dcm_HostGetLastResponseTiming", dcm_host_h)
            self.assertIn("Dcm_HostCurrentSecurityLevel", dcm_host_h)
            result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_dcm_uds_smoke.ps1",
                    "-GeneratedDir",
                    str(generated),
                    "-OutDir",
                    str(verify_out),
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            combined = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, combined)
            self.assertNotIn("warning:", combined.lower())
            audit = json.loads((verify_out / "dcm_completion_audit.json").read_text(encoding="utf-8"))
            required = {
                "host_compile",
                "cantp_sf_rx",
                "cantp_sf_tx",
                "cantp_ff_cf_rx",
                "cantp_ff_cf_tx",
                "cantp_flow_control_cts",
                "cantp_block_size",
                "cantp_ncr_timeout_uses_generated_config",
                "cantp_ncr_timeout_driven_by_bsw_os_tick",
                "cantp_tx_ff_nas_timeout_uses_generated_config",
                "cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick",
                "cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick",
                "cantp_tx_nbs_timeout_uses_generated_config",
                "cantp_tx_nbs_timeout_driven_by_bsw_os_tick",
                "cantp_tx_stmin_driven_by_bsw_os_tick",
                "cantp_tx_ncs_timeout_uses_generated_config",
                "cantp_tx_ncs_timeout_driven_by_bsw_os_tick",
                "cantp_tx_uses_copy_tx_data",
                "cantp_tx_cf_retry_uses_retry_info",
                "dcm_copy_tx_data_retry_info",
                "cantp_sequence_error",
                "cantp_timeout",
                "cantp_route_error",
                "uds_0x11_ecu_reset",
                "dcm_ecu_reset_requests_ecum",
                "dcm_ecu_reset_shutdowns_bsw_system",
                "bsw_system_restart_after_ecu_reset",
                "uds_0x14_clear_dtc",
                "uds_0x19_report_dtc",
                "dem_status_mask_zero_filters_no_dtc",
                "uds_0x19_report_supported_dtc",
                "uds_0x19_report_severity_information",
                "uds_0x19_report_first_test_failed_dtc",
                "uds_0x19_report_first_confirmed_dtc",
                "uds_0x19_report_most_recent_test_failed_dtc",
                "uds_0x19_report_most_recent_confirmed_dtc",
                "uds_0x19_snapshot_record",
                "uds_0x19_extended_data",
                "uds_0x19_rejects_unconfigured_record",
                "dem_api_facade",
                "dem_event_status_update",
                "dem_event_lifecycle_pending",
                "dem_event_lifecycle_confirmed",
                "dem_event_lifecycle_passed_retains_confirmed",
                "dem_aging_clears_confirmed_after_passed_cycles",
                "dem_event_memory_restores_status_after_reset",
                "dem_event_memory_restores_debounce_counter_after_reset",
                "dem_event_memory_restores_aging_counter_after_reset",
                "dem_clear_resets_event_lifecycle",
                "dem_clear_blocks_dtc_records",
                "dem_operation_cycle_resets_confirmation_counter",
                "uds_0x3e_tester_present",
                "uds_0x85_control_dtc_setting",
                "uds_0x85_disable_keeps_0x19_visible",
                "dem_0x85_disable_ignores_status_report_api",
                "dem_0x85_disable_freezes_status_update",
                "uds_0x85_disable_freezes_0x19_status",
                "uds_0x85_enable_restores_0x19",
                "dcm_p2_p2star_timing",
                "dcm_s3_session_timeout",
            }
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertTrue(required.issubset(criteria.keys()))
            self.assertTrue(all(criteria[item] == "pass" for item in required))
