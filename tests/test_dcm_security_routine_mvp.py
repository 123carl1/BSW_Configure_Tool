import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class DcmSecurityRoutineMvpTests(unittest.TestCase):
    def security_routine_project_data(self):
        return {
            "project": "DiagSecurityRoutine",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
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
            ],
            "nvm_blocks": [
                {
                    "name": "VehicleConfig",
                    "block_id": 2,
                    "length": 8,
                    "ram_block_symbol": "NvM_RamBlock_VehicleConfig",
                    "rom_default": "0x0102030405060708",
                    "crc": True,
                    "write_protected": False,
                    "immediate_write": True,
                }
            ],
            "diagnostics": {
                "rx_pdu": "DiagReq",
                "tx_pdu": "DiagResp",
                "max_payload_length": 64,
                "dids": [
                    {
                        "name": "VehicleConfigDid",
                        "did": "0xF190",
                        "nvm_block": "VehicleConfig",
                        "read": True,
                        "write": True,
                    }
                ],
                "sessions": [
                    {"name": "DefaultSession", "id": "0x01"},
                    {"name": "ExtendedSession", "id": "0x03"},
                ],
                "security_levels": [
                    {
                        "name": "ProgrammingLevel",
                        "level": 1,
                        "request_seed_subfunction": "0x01",
                        "send_key_subfunction": "0x02",
                        "seed": "0x12345678",
                        "algorithm": "xor32",
                        "algorithm_mask": "0xFFFFFFFF",
                    }
                ],
                "routines": [
                    {
                        "name": "NvMCommitRoutine",
                        "routine_id": "0x0201",
                        "start_session": "ExtendedSession",
                        "security_level": "ProgrammingLevel",
                        "result": "0xCAFE",
                        "bind_nvm_block": "VehicleConfig",
                    }
                ],
                "dem_events": [
                    {
                        "name": "VehicleConfigDtc",
                        "event_id": 1,
                        "dtc": "0x123456",
                        "status": "0x08",
                        "snapshot_data": [],
                        "extended_data": [],
                    }
                ],
            },
        }

    def test_model_accepts_security_and_routine_config(self):
        project = project_from_dict(self.security_routine_project_data())

        self.assertIsNotNone(project.diagnostics)
        self.assertIsNone(project.diagnostics.dids[0].read_session)
        self.assertIsNone(project.diagnostics.dids[0].write_session)
        self.assertIsNone(project.diagnostics.dids[0].read_security_level)
        self.assertIsNone(project.diagnostics.dids[0].write_security_level)
        self.assertEqual(project.diagnostics.sessions[1].name, "ExtendedSession")
        self.assertEqual(project.diagnostics.security_levels[0].level, 1)
        self.assertEqual(project.diagnostics.security_levels[0].request_seed_subfunction, 0x01)
        self.assertEqual(project.diagnostics.security_levels[0].send_key_subfunction, 0x02)
        self.assertEqual(project.diagnostics.security_levels[0].algorithm, "xor32")
        self.assertEqual(project.diagnostics.security_levels[0].algorithm_mask, 0xFFFFFFFF)
        self.assertEqual(project.diagnostics.security_levels[0].max_attempts, 3)
        self.assertEqual(project.diagnostics.security_levels[0].delay_ticks, 0)
        self.assertEqual(project.diagnostics.routines[0].routine_id, 0x0201)
        self.assertEqual(project.diagnostics.routines[0].start_session, "ExtendedSession")
        self.assertEqual(project.diagnostics.routines[0].security_level, "ProgrammingLevel")
        self.assertEqual(project.diagnostics.routines[0].response_pending_ticks, 0)

    def test_model_accepts_did_session_and_security_access_control(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["dids"][0]["read_session"] = "DefaultSession"
        data["diagnostics"]["dids"][0]["write_session"] = "ExtendedSession"
        data["diagnostics"]["dids"][0]["read_security_level"] = "ProgrammingLevel"
        data["diagnostics"]["dids"][0]["write_security_level"] = "ProgrammingLevel"

        project = project_from_dict(data)

        did = project.diagnostics.dids[0]
        self.assertEqual(did.read_session, "DefaultSession")
        self.assertEqual(did.write_session, "ExtendedSession")
        self.assertEqual(did.read_security_level, "ProgrammingLevel")
        self.assertEqual(did.write_security_level, "ProgrammingLevel")

    def test_model_rejects_unknown_did_session_and_security_access_control(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["dids"][0]["write_session"] = "MissingSession"

        with self.assertRaisesRegex(ConfigError, "write_session references unknown Dcm session"):
            project_from_dict(data)

        data = self.security_routine_project_data()
        data["diagnostics"]["dids"][0]["write_security_level"] = "MissingLevel"

        with self.assertRaisesRegex(ConfigError, "write_security_level references unknown Dcm security level"):
            project_from_dict(data)

    def test_model_accepts_security_attempt_counter_and_delay(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["max_attempts"] = 2
        data["diagnostics"]["security_levels"][0]["delay_ticks"] = 3

        project = project_from_dict(data)

        level = project.diagnostics.security_levels[0]
        self.assertEqual(level.max_attempts, 2)
        self.assertEqual(level.delay_ticks, 3)

    def test_model_rejects_invalid_security_attempt_counter_and_delay(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["max_attempts"] = 0

        with self.assertRaisesRegex(ConfigError, "max_attempts must be 1..255"):
            project_from_dict(data)

        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["delay_ticks"] = -1

        with self.assertRaisesRegex(ConfigError, "delay_ticks must be 0..65535"):
            project_from_dict(data)

    def test_model_rejects_routine_unknown_security(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["routines"][0]["security_level"] = "MissingLevel"

        with self.assertRaisesRegex(ConfigError, "security_level references unknown Dcm security level"):
            project_from_dict(data)

    def test_model_rejects_routine_unknown_session(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["routines"][0]["start_session"] = "MissingSession"

        with self.assertRaisesRegex(ConfigError, "start_session references unknown Dcm session"):
            project_from_dict(data)

    def test_model_accepts_routine_response_pending_ticks(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["routines"][0]["response_pending_ticks"] = 6

        project = project_from_dict(data)

        self.assertEqual(project.diagnostics.routines[0].response_pending_ticks, 6)

    def test_model_rejects_negative_routine_response_pending_ticks(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["routines"][0]["response_pending_ticks"] = -1

        with self.assertRaisesRegex(ConfigError, "response_pending_ticks must be 0..65535"):
            project_from_dict(data)

    def test_model_rejects_unknown_security_algorithm(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["algorithm"] = "fixed_key"

        with self.assertRaisesRegex(ConfigError, "algorithm must be one of"):
            project_from_dict(data)

    def test_model_accepts_external_security_algorithm_hooks(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["algorithm"] = "external"
        data["diagnostics"]["security_levels"][0]["generate_seed_function"] = "App_DcmGenerateSeed"
        data["diagnostics"]["security_levels"][0]["compare_key_function"] = "App_DcmCompareKey"

        project = project_from_dict(data)

        level = project.diagnostics.security_levels[0]
        self.assertEqual(level.algorithm, "external")
        self.assertEqual(level.generate_seed_function, "App_DcmGenerateSeed")
        self.assertEqual(level.compare_key_function, "App_DcmCompareKey")

    def test_model_rejects_external_security_algorithm_without_hooks(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["algorithm"] = "external"

        with self.assertRaisesRegex(ConfigError, "external algorithm requires"):
            project_from_dict(data)

    def test_generator_emits_security_routine_and_permission_matrix(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["dids"][0]["read_session"] = "DefaultSession"
        data["diagnostics"]["dids"][0]["write_session"] = "ExtendedSession"
        data["diagnostics"]["dids"][0]["write_security_level"] = "ProgrammingLevel"
        data["diagnostics"]["security_levels"][0]["max_attempts"] = 2
        data["diagnostics"]["security_levels"][0]["delay_ticks"] = 3
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)

            dcm_cfg = (out_dir / "Dcm_Cfg.h").read_text(encoding="utf-8")
            dcm_lcfg_h = (out_dir / "Dcm_Lcfg.h").read_text(encoding="utf-8")
            dcm_lcfg = (out_dir / "Dcm_Lcfg.c").read_text(encoding="utf-8")
            dcm_security_algo_h = (out_dir / "Dcm_SecurityAlgo.h").read_text(encoding="utf-8")
            dcm_security_algo = (out_dir / "Dcm_SecurityAlgo.c").read_text(encoding="utf-8")
            ecum_c = (out_dir / "EcuM.c").read_text(encoding="utf-8")
            bsw_system = (out_dir / "Bsw_System.c").read_text(encoding="utf-8")
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        self.assertIn("#define DCM_UDS_SID_SECURITY_ACCESS 0x27u", dcm_cfg)
        self.assertIn("#define DCM_UDS_SID_ROUTINE_CONTROL 0x31u", dcm_cfg)
        self.assertIn("#define DCM_NRC_RESPONSE_PENDING 0x78u", dcm_cfg)
        self.assertIn("#define DCM_NRC_SECURITY_ACCESS_DENIED 0x33u", dcm_cfg)
        self.assertIn("#define DCM_NRC_INVALID_KEY 0x35u", dcm_cfg)
        self.assertIn("#define DCM_NRC_EXCEEDED_NUMBER_OF_ATTEMPTS 0x36u", dcm_cfg)
        self.assertIn("#define DCM_NRC_REQUIRED_TIME_DELAY_NOT_EXPIRED 0x37u", dcm_cfg)
        self.assertIn("#define DCM_NRC_REQUEST_SEQUENCE_ERROR 0x24u", dcm_cfg)
        self.assertIn("#define DCM_SESSION_ExtendedSession 0x03u", dcm_cfg)
        self.assertIn("#define DCM_SECURITY_LEVEL_ProgrammingLevel 1u", dcm_cfg)
        self.assertIn("#define DCM_SECURITY_ALGO_XOR32 1u", dcm_cfg)
        self.assertIn("#define DCM_ROUTINE_NvMCommitRoutine 0x0201u", dcm_cfg)
        self.assertIn("Dcm_SecurityLevelConfigType", dcm_lcfg_h)
        self.assertIn("Dcm_RoutineConfigType", dcm_lcfg_h)
        self.assertIn("Dcm_ConfigType", dcm_lcfg_h)
        self.assertIn("const Dcm_DidDescriptorType* DidDescriptors;", dcm_lcfg_h)
        self.assertIn("uint16 DidCount;", dcm_lcfg_h)
        self.assertIn("const Dcm_SessionConfigType* Sessions;", dcm_lcfg_h)
        self.assertIn("uint8 SessionCount;", dcm_lcfg_h)
        self.assertIn("const Dcm_SecurityLevelConfigType* SecurityLevels;", dcm_lcfg_h)
        self.assertIn("uint8 SecurityLevelCount;", dcm_lcfg_h)
        self.assertIn("const Dcm_RoutineConfigType* Routines;", dcm_lcfg_h)
        self.assertIn("uint8 RoutineCount;", dcm_lcfg_h)
        self.assertIn("extern const Dcm_ConfigType Dcm_Config;", dcm_lcfg_h)
        self.assertIn("uint8 ReadSession;", dcm_lcfg_h)
        self.assertIn("uint8 WriteSession;", dcm_lcfg_h)
        self.assertIn("uint8 ReadSecurityLevel;", dcm_lcfg_h)
        self.assertIn("uint8 WriteSecurityLevel;", dcm_lcfg_h)
        self.assertIn(".ReadSession = DCM_SESSION_DefaultSession", dcm_lcfg)
        self.assertIn(".WriteSession = DCM_SESSION_ExtendedSession", dcm_lcfg)
        self.assertIn(".ReadSecurityLevel = DCM_SECURITY_LEVEL_LOCKED", dcm_lcfg)
        self.assertIn(".WriteSecurityLevel = DCM_SECURITY_LEVEL_ProgrammingLevel", dcm_lcfg)
        self.assertIn(".Seed = 0x12345678u", dcm_lcfg)
        self.assertIn(".Algorithm = DCM_SECURITY_ALGO_XOR32", dcm_lcfg)
        self.assertIn(".AlgorithmMask = 0xFFFFFFFFu", dcm_lcfg)
        self.assertIn(".MaxAttempts = 2u", dcm_lcfg)
        self.assertIn(".DelayTicks = 3u", dcm_lcfg)
        self.assertNotIn(".Key =", dcm_lcfg)
        self.assertIn("Dcm_SecurityGenerateSeed", dcm_security_algo_h)
        self.assertIn("Dcm_SecurityCompareKey", dcm_security_algo_h)
        self.assertIn("expectedKey = Dcm_SecurityApplyXor32(seed, securityConfig->AlgorithmMask);", dcm_security_algo)
        self.assertIn(".StartSession = DCM_SESSION_ExtendedSession", dcm_lcfg)
        self.assertIn(".RequiredSecurityLevel = DCM_SECURITY_LEVEL_ProgrammingLevel", dcm_lcfg)
        self.assertIn(".HasBoundNvmBlock = TRUE", dcm_lcfg)
        self.assertIn(".BoundNvmBlockId = NVM_BLOCK_VehicleConfig", dcm_lcfg)
        self.assertIn(".ResponsePendingTicks = 0u", dcm_lcfg)
        self.assertIn(".RoutineId = DCM_ROUTINE_NvMCommitRoutine", dcm_lcfg)
        self.assertIn("const Dcm_ConfigType Dcm_Config", dcm_lcfg)
        self.assertIn(".DidDescriptors = Dcm_DidDescriptors", dcm_lcfg)
        self.assertIn(".DidCount = DCM_DID_COUNT", dcm_lcfg)
        self.assertIn(".Sessions = Dcm_Sessions", dcm_lcfg)
        self.assertIn(".SessionCount = DCM_SESSION_COUNT", dcm_lcfg)
        self.assertIn(".SecurityLevels = Dcm_SecurityLevels", dcm_lcfg)
        self.assertIn(".SecurityLevelCount = DCM_SECURITY_LEVEL_COUNT", dcm_lcfg)
        self.assertIn(".Routines = Dcm_Routines", dcm_lcfg)
        self.assertIn(".RoutineCount = DCM_ROUTINE_COUNT", dcm_lcfg)
        self.assertIn("typedef struct Dcm_TimingConfigTypeTag", dcm_lcfg_h)
        self.assertIn("uint16 P2ServerMaxMs;", dcm_lcfg_h)
        self.assertIn("uint16 P2StarServerMaxMs;", dcm_lcfg_h)
        self.assertIn("uint16 P2ServerTicks;", dcm_lcfg_h)
        self.assertIn("uint16 P2StarServerTicks;", dcm_lcfg_h)
        self.assertIn("uint16 S3ServerTicks;", dcm_lcfg_h)
        self.assertIn("Dcm_TimingConfigType Timing;", dcm_lcfg_h)
        self.assertIn(".Timing =", dcm_lcfg)
        self.assertIn(".P2ServerMaxMs = DCM_P2_SERVER_MAX_MS", dcm_lcfg)
        self.assertIn(".P2StarServerMaxMs = DCM_P2_STAR_SERVER_MAX_MS", dcm_lcfg)
        self.assertIn(".P2ServerTicks = DCM_P2_SERVER_TICKS", dcm_lcfg)
        self.assertIn(".P2StarServerTicks = DCM_P2_STAR_SERVER_TICKS", dcm_lcfg)
        self.assertIn(".S3ServerTicks = DCM_S3_SERVER_TICKS", dcm_lcfg)
        self.assertIn("0x31 RoutineControl", report)
        self.assertIn("ExtendedSession", report)
        self.assertIn("ProgrammingLevel", report)
        self.assertIn("SecurityAccess 算法适配器", report)
        self.assertIn('#include "NvM_Lcfg.h"', bsw_system)
        self.assertIn('#include "CanTp_Lcfg.h"', bsw_system)
        self.assertIn("NvM_Init((const void*)&NvM_Config);", ecum_c)
        self.assertIn("CanTp_Init((const void*)CanTp_ChannelConfig);", ecum_c)
        self.assertIn("extern void Dcm_Init(const Dcm_ConfigType* configPtr);", ecum_c)
        self.assertIn("Dcm_DeInit();", ecum_c)
        self.assertIn("Dem_DeInit();", ecum_c)
        self.assertIn("CanTp_DeInit();", ecum_c)
        self.assertIn("NvM_DeInit();", ecum_c)
        self.assertNotIn("NvM_Init((const void*)&NvM_Config);", bsw_system)
        self.assertNotIn("CanTp_Init((const void*)CanTp_ChannelConfig);", bsw_system)
        self.assertNotIn("NvM_Init(NULL_PTR);", bsw_system)
        self.assertNotIn("CanTp_Init(NULL_PTR);", bsw_system)

    def test_generator_emits_external_security_algorithm_hooks(self):
        data = self.security_routine_project_data()
        data["diagnostics"]["security_levels"][0]["algorithm"] = "external"
        data["diagnostics"]["security_levels"][0]["generate_seed_function"] = "App_DcmGenerateSeed"
        data["diagnostics"]["security_levels"][0]["compare_key_function"] = "App_DcmCompareKey"
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)

            dcm_cfg = (out_dir / "Dcm_Cfg.h").read_text(encoding="utf-8")
            dcm_lcfg_h = (out_dir / "Dcm_Lcfg.h").read_text(encoding="utf-8")
            dcm_lcfg = (out_dir / "Dcm_Lcfg.c").read_text(encoding="utf-8")
            dcm_security_algo = (out_dir / "Dcm_SecurityAlgo.c").read_text(encoding="utf-8")

        self.assertIn("#define DCM_SECURITY_ALGO_EXTERNAL 2u", dcm_cfg)
        self.assertIn("#define DCM_SECURITY_ProgrammingLevel_GENERATE_SEED App_DcmGenerateSeed", dcm_cfg)
        self.assertIn("#define DCM_SECURITY_ProgrammingLevel_COMPARE_KEY App_DcmCompareKey", dcm_cfg)
        self.assertIn("Dcm_SecurityGenerateSeedFct", dcm_lcfg_h)
        self.assertIn("Dcm_SecurityCompareKeyFct", dcm_lcfg_h)
        self.assertIn("extern Std_ReturnType App_DcmGenerateSeed", dcm_lcfg)
        self.assertIn("extern Std_ReturnType App_DcmCompareKey", dcm_lcfg)
        self.assertIn(".Algorithm = DCM_SECURITY_ALGO_EXTERNAL", dcm_lcfg)
        self.assertIn(".GenerateSeedFct = DCM_SECURITY_ProgrammingLevel_GENERATE_SEED", dcm_lcfg)
        self.assertIn(".CompareKeyFct = DCM_SECURITY_ProgrammingLevel_COMPARE_KEY", dcm_lcfg)
        self.assertIn("securityConfig->GenerateSeedFct(securityConfig, seedPtr)", dcm_security_algo)
        self.assertIn("securityConfig->CompareKeyFct(securityConfig, seed, key)", dcm_security_algo)

    def test_dcm_security_routine_smoke_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_security_routine.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_security_routine_unittest"
            data = self.security_routine_project_data()
            data["diagnostics"]["dids"][0]["write_session"] = "ExtendedSession"
            data["diagnostics"]["dids"][0]["write_security_level"] = "ProgrammingLevel"
            data["diagnostics"]["security_levels"][0]["max_attempts"] = 2
            data["diagnostics"]["security_levels"][0]["delay_ticks"] = 3
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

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
            audit = json.loads((verify_out / "dcm_completion_audit.json").read_text(encoding="utf-8"))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            for expected in (
                "uds_0x27_request_seed",
                "uds_0x27_generated_seed_and_key",
                "uds_0x27_algorithm_key_unlock",
                "uds_0x27_send_key_unlock",
                "uds_0x27_invalid_key_nrc",
                "uds_0x27_exceeded_attempts_nrc",
                "uds_0x27_required_time_delay_nrc",
                "uds_0x27_delay_ticks_driven_by_dcm_mainfunction",
                "uds_0x27_send_key_without_seed_sequence_error",
                "uds_0x2e_write_requires_session",
                "uds_0x2e_write_requires_security",
                "uds_0x2e_write_after_security_unlock",
                "uds_0x31_start_routine",
                "uds_0x31_request_result",
                "routine_security_denied_nrc",
                "routine_session_denied_nrc",
                "ecum_init_generated_config_pointers",
                "dcm_config_links_timing",
                "host_compile",
            ):
                self.assertEqual(criteria.get(expected), "pass", combined)

    def test_dcm_routine_smoke_uses_response_pending_ticks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_security_routine_response_pending.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_routine_pending_unittest"
            data = self.security_routine_project_data()
            data["diagnostics"]["routines"][0]["response_pending_ticks"] = 6
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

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
            audit = json.loads((verify_out / "dcm_completion_audit.json").read_text(encoding="utf-8"))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertEqual(criteria.get("uds_0x31_response_pending"), "pass", combined)
            self.assertEqual(criteria.get("dcm_p2star_response_pending_routine"), "pass", combined)
            self.assertEqual(criteria.get("dcm_pending_routine_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("dcm_pending_routine_cleared_by_session_control"), "pass", combined)
            self.assertEqual(criteria.get("uds_0x31_start_routine"), "pass", combined)

    def test_dcm_security_smoke_uses_generated_seed_and_mask(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_security_routine_dynamic_seed.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_security_dynamic_seed_unittest"
            data = self.security_routine_project_data()
            data["diagnostics"]["security_levels"][0]["seed"] = "0x01020304"
            data["diagnostics"]["security_levels"][0]["algorithm_mask"] = "0xA5A5A5A5"
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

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
            audit = json.loads((verify_out / "dcm_completion_audit.json").read_text(encoding="utf-8"))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertEqual(criteria.get("uds_0x27_generated_seed_and_key"), "pass", combined)
            self.assertEqual(criteria.get("uds_0x27_send_key_unlock"), "pass", combined)

    def test_dcm_security_smoke_uses_external_algorithm_hooks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_security_routine_external.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_security_external_unittest"
            data = self.security_routine_project_data()
            data["diagnostics"]["security_levels"][0]["algorithm"] = "external"
            data["diagnostics"]["security_levels"][0]["seed"] = "0x2468ACE0"
            data["diagnostics"]["security_levels"][0]["algorithm_mask"] = "0x10203040"
            data["diagnostics"]["security_levels"][0]["generate_seed_function"] = "App_DcmGenerateSeed"
            data["diagnostics"]["security_levels"][0]["compare_key_function"] = "App_DcmCompareKey"
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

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
            audit = json.loads((verify_out / "dcm_completion_audit.json").read_text(encoding="utf-8"))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertEqual(criteria.get("uds_0x27_external_algorithm_hook"), "pass", combined)
            self.assertEqual(criteria.get("uds_0x27_send_key_unlock"), "pass", combined)
