import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class DcmCanTpMvpTests(unittest.TestCase):
    def diag_project_data(self):
        return {
            "project": "DiagCan",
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
                    "name": "DiagStorage",
                    "block_id": 2,
                    "length": 8,
                    "ram_block_symbol": "NvM_RamBlock_DiagStorage",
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
                        "nvm_block": "DiagStorage",
                        "read": True,
                        "write": True,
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

    def test_model_accepts_minimal_diagnostic_chain(self):
        project = project_from_dict(self.diag_project_data())

        self.assertIsNotNone(project.diagnostics)
        self.assertEqual(project.diagnostics.rx_pdu, "DiagReq")
        self.assertEqual(project.diagnostics.tx_pdu, "DiagResp")
        self.assertEqual(project.diagnostics.max_payload_length, 64)
        self.assertEqual(project.diagnostics.dids[0].did, 0xF190)
        self.assertEqual(project.diagnostics.dids[0].nvm_block, "DiagStorage")
        self.assertTrue(project.diagnostics.dem_events_explicit)

    def test_dem_event_active_state_is_config_driven(self):
        data = self.diag_project_data()
        data["diagnostics"]["dem_events"][0]["status"] = "0x00"

        project = project_from_dict(data)

        self.assertFalse(project.diagnostics.dem_events[0].active)

        data["diagnostics"]["dem_events"][0]["active"] = True
        project = project_from_dict(data)

        self.assertTrue(project.diagnostics.dem_events[0].active)

        data["diagnostics"]["dem_events"][0]["active"] = "yes"
        with self.assertRaisesRegex(ConfigError, "diagnostics.dem_events\\[0\\].active must be a boolean"):
            project_from_dict(data)

    def test_generator_emits_dem_event_initial_active_state(self):
        data = self.diag_project_data()
        data["diagnostics"]["dem_events"][0]["status"] = "0x00"
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            dem_lcfg_c = (out_dir / "Dem_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn(".Active = FALSE", dem_lcfg_c)

        data["diagnostics"]["dem_events"][0]["active"] = True
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            dem_lcfg_c = (out_dir / "Dem_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn(".Active = TRUE", dem_lcfg_c)

    def test_model_rejects_invalid_tp_route_pdu(self):
        data = self.diag_project_data()
        data["diagnostics"]["rx_pdu"] = "DiagResp"

        with self.assertRaisesRegex(ConfigError, "diagnostics.rx_pdu must reference an rx PDU"):
            project_from_dict(data)

    def test_model_rejects_did_without_nvm_block(self):
        data = self.diag_project_data()
        data["diagnostics"]["dids"][0]["nvm_block"] = "MissingBlock"

        with self.assertRaisesRegex(ConfigError, "diagnostics.dids\\[0\\].nvm_block references unknown NvM block"):
            project_from_dict(data)

    def test_model_rejects_diagnostic_pdu_reused_as_nm_pdu(self):
        data = self.diag_project_data()
        data["pdus"][0]["is_nm"] = True

        with self.assertRaisesRegex(ConfigError, "diagnostics.rx_pdu must not reference an NM PDU"):
            project_from_dict(data)

    def test_model_rejects_did_payload_longer_than_tp_payload_capacity(self):
        data = self.diag_project_data()
        data["nvm_blocks"][0]["length"] = 62
        data["nvm_blocks"][0]["rom_default"] = "0x" + ("11" * 62)
        data["diagnostics"]["max_payload_length"] = 64

        with self.assertRaisesRegex(ConfigError, "diagnostics.dids\\[0\\].nvm_block length exceeds diagnostics.max_payload_length"):
            project_from_dict(data)

    def test_generator_emits_cantp_dcm_and_pdur_tp_route_config(self):
        project = project_from_dict(self.diag_project_data())

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            files = generate_project(project, out_dir)

            generated_names = sorted(path.name for path in files)
            for expected in (
                "CanTp_Cfg.h",
                "CanTp_Lcfg.h",
                "CanTp_Lcfg.c",
                "Dcm_Cfg.h",
                "Dcm_Lcfg.h",
                "Dcm_Lcfg.c",
                "PduR_CanTp.h",
                "PduR_Dcm.h",
            ):
                self.assertIn(expected, generated_names)

            cantp_cfg = (out_dir / "CanTp_Cfg.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")
            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            dcm_cfg = (out_dir / "Dcm_Cfg.h").read_text(encoding="utf-8")
            dem_cfg = (out_dir / "Dem_Cfg.h").read_text(encoding="utf-8")
            dcm_lcfg = (out_dir / "Dcm_Lcfg.c").read_text(encoding="utf-8")
            ecum_cfg = (out_dir / "EcuM_Cfg.h").read_text(encoding="utf-8")
            ecum_lcfg = (out_dir / "EcuM_Lcfg.c").read_text(encoding="utf-8")
            ecum_c = (out_dir / "EcuM.c").read_text(encoding="utf-8")
            bsw_system = (out_dir / "Bsw_System.c").read_text(encoding="utf-8")
            pdur_cantp = (out_dir / "PduR_CanTp.h").read_text(encoding="utf-8")
            pdur_dcm = (out_dir / "PduR_Dcm.h").read_text(encoding="utf-8")
            pdur_pb = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        self.assertIn("#define CANTP_RX_NSDU_DiagReq 0u", cantp_cfg)
        self.assertIn("#define CANTP_TX_NSDU_DiagResp 0u", cantp_cfg)
        self.assertIn("#define CANTP_RX_CANIF_PDU_DiagReq CANIF_RXPDU_DiagReq", cantp_cfg)
        self.assertIn("#define CANTP_TX_CANIF_PDU_DiagResp CANIF_TXPDU_DiagResp", cantp_cfg)
        self.assertIn("#define CANTP_N_AS_TICKS 5u", cantp_cfg)
        self.assertIn("CanTp_RxIndication", canif_pb)
        self.assertIn("CanTp_TxConfirmation", canif_pb)
        self.assertIn(".UpRxIndicationApiIndex = 1u", canif_pb)
        self.assertIn(".CanIfUpPduId = CANTP_RX_CANIF_PDU_DiagReq", canif_pb)
        self.assertIn(".UpTxConfirmationApiIndex = 1u", canif_pb)
        self.assertIn(".CanIfUpPduId = CANTP_TX_NSDU_DiagResp", canif_pb)
        self.assertIn("#define PDUR_ROUTINGPATH_MAX 2u", pdur_cfg)
        self.assertIn("#define PDUR_TP_SRCPDU_CanTpToDcm 0u", pdur_cfg)
        self.assertIn("#define PDUR_TP_SRCPDU_DcmToCanTp 1u", pdur_cfg)
        self.assertIn("#define DCM_DID_VehicleConfigDid 0xF190u", dcm_cfg)
        self.assertIn("#define DCM_DID_LENGTH_VehicleConfigDid 8u", dcm_cfg)
        self.assertIn("#define DEM_EVENT_CONFIGURATION_EXPLICIT STD_ON", dem_cfg)
        self.assertIn("#define ECUM_INIT_STAGE_DEM", ecum_cfg)
        self.assertIn('{ECUM_INIT_STAGE_DEM, "Dem_Init"}', ecum_lcfg)
        self.assertLess(ecum_lcfg.index('{ECUM_INIT_STAGE_CANTP, "CanTp_Init"}'), ecum_lcfg.index('{ECUM_INIT_STAGE_DEM, "Dem_Init"}'))
        self.assertLess(ecum_lcfg.index('{ECUM_INIT_STAGE_DEM, "Dem_Init"}'), ecum_lcfg.index('{ECUM_INIT_STAGE_DCM, "Dcm_Init"}'))
        self.assertIn('{OS_BSW_MAINFUNCTION_CANTP_MAINFUNCTION, "CanTp_MainFunction"', ecum_lcfg)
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
        self.assertIn("extern void Dem_Init(const Dem_ConfigType* configPtr);", bsw_system)
        self.assertIn("extern void Dem_DeInit(void);", bsw_system)
        self.assertIn("extern void CanTp_MainFunction(void);", bsw_system)
        self.assertIn("extern void CanTp_DeInit(void);", bsw_system)
        self.assertIn("extern void NvM_DeInit(void);", bsw_system)
        self.assertIn("static void Bsw_SystemCall_CanTp_MainFunction(void)", bsw_system)
        self.assertIn("case ECUM_INIT_STAGE_DEM:", ecum_c)
        self.assertIn("Dem_Init(&Dem_Config);", ecum_c)
        self.assertIn("case ECUM_SHUTDOWN_STAGE_DCM:", ecum_c)
        self.assertIn("case ECUM_SHUTDOWN_STAGE_DEM:", ecum_c)
        self.assertIn("case ECUM_SHUTDOWN_STAGE_CANTP:", ecum_c)
        self.assertIn("case ECUM_SHUTDOWN_STAGE_NVM:", ecum_c)
        self.assertIn("Dcm_DeInit();", ecum_c)
        self.assertIn("Dem_DeInit();", ecum_c)
        self.assertIn("CanTp_DeInit();", ecum_c)
        self.assertIn("NvM_DeInit();", ecum_c)
        self.assertNotIn("Dcm_DeInit();", bsw_system)
        self.assertNotIn("Dem_DeInit();", bsw_system)
        self.assertNotIn("CanTp_DeInit();", bsw_system)
        self.assertNotIn("NvM_DeInit();", bsw_system)
        self.assertIn(".NvmBlockId = NVM_BLOCK_DiagStorage", dcm_lcfg)
        self.assertIn(".RamBlockDataAddress = NvM_RamBlock_DiagStorage", dcm_lcfg)
        self.assertIn("PduR_CanTpStartOfReception", pdur_cantp)
        self.assertIn("PduR_DcmTransmit", pdur_dcm)
        self.assertIn("PduR_TpRoute_CanTpToDcm", pdur_pb)
        self.assertIn("PduR_TpRoute_DcmToCanTp", pdur_pb)
        self.assertIn("PduR_DestPduRefs_CanTpToDcm", pdur_pb)
        self.assertIn("PduR_DestPduRefs_DcmToCanTp", pdur_pb)
        self.assertIn(".TpRoute = TRUE", pdur_pb)
        self.assertIn(".BswModuleIndex = PDUR_BSW_MODULE_CANTP", pdur_pb)
        self.assertIn(".BswModuleIndex = PDUR_BSW_MODULE_DCM", pdur_pb)
        self.assertIn(".PduRSrcPduNum = 2u", pdur_pb)
        self.assertIn(".PduRRoutingPathNum = 2u", pdur_pb)
        self.assertIn("CanTp", manifest["target_modules"])
        self.assertIn("Dcm", manifest["target_modules"])
        self.assertEqual(manifest["counts"]["diagnostic_dids"], 1)
        self.assertIn("CanIfRxPdu_DiagReq -> PduR TP -> CanTp -> PduR TP -> Dcm", report)
        self.assertIn("Dcm -> PduR TP -> CanTp -> CanIfTxPdu_DiagResp", report)

    def test_dcm_uds_smoke_compiles_and_verifies_minimal_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_config.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_uds_mvp_unittest"
            config.write_text(json.dumps(self.diag_project_data(), indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)
            self.assertTrue((generated / "Dem.h").exists())
            self.assertTrue((generated / "Dem.c").exists())
            dcm_host = Path("tools/cantp_dcm_host_runtime/CanTp_Dcm_Host.c").read_text(encoding="utf-8")
            dem_host_facade = Path("tools/cantp_dcm_host_runtime/Dem_Host.c").read_text(encoding="utf-8")
            dcm_h = Path("tools/cantp_dcm_host_runtime/Dcm.h").read_text(encoding="utf-8")
            dcm_lcfg_h = (generated / "Dcm_Lcfg.h").read_text(encoding="utf-8")
            dcm_lcfg_c = (generated / "Dcm_Lcfg.c").read_text(encoding="utf-8")
            ecum_c = (generated / "EcuM.c").read_text(encoding="utf-8")
            dem_h = (generated / "Dem.h").read_text(encoding="utf-8")
            dem_cfg = (generated / "Dem_Cfg.h").read_text(encoding="utf-8")
            dem_c = (generated / "Dem.c").read_text(encoding="utf-8")
            self.assertIn("Dcm_ConfigType", dcm_lcfg_h)
            self.assertIn("extern const Dcm_ConfigType Dcm_Config;", dcm_lcfg_h)
            self.assertIn("const Dcm_ConfigType Dcm_Config", dcm_lcfg_c)
            self.assertIn(".DidDescriptors = Dcm_DidDescriptors", dcm_lcfg_c)
            self.assertIn(".SecurityLevels = Dcm_SecurityLevels", dcm_lcfg_c)
            self.assertIn("void Dcm_Init(const Dcm_ConfigType* configPtr);", dcm_h)
            self.assertIn("Dcm_Init(&Dcm_Config);", ecum_c)
            self.assertIn("static const Dcm_ConfigType* g_dcmActiveConfigPtr", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2ServerTicks", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2StarServerTicks", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.S3ServerTicks", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2ServerMaxMs", dcm_host)
            self.assertIn("g_dcmActiveConfigPtr->Timing.P2StarServerMaxMs", dcm_host)
            self.assertNotIn("*p2ServerTicksPtr = DCM_P2_SERVER_TICKS;", dcm_host)
            self.assertNotIn("g_dcmP2TicksRemaining = DCM_P2_SERVER_TICKS;", dcm_host)
            self.assertNotIn("g_dcmS3TickCounter = DCM_S3_SERVER_TICKS;", dcm_host)
            self.assertIn("Dcm_HostDidConfig(index)", dcm_host)
            self.assertIn("Dcm_HostSecurityConfig(index)", dcm_host)
            self.assertIn("Dcm_HostRoutineConfig(index)", dcm_host)
            self.assertIn("Dcm_HostSetActiveConfig(configPtr);", dcm_host)
            self.assertIn("Dcm_Init(&Dcm_Config);", dcm_host)
            self.assertIn("CanTp_HostHandleFlowControl", dcm_host)
            self.assertIn("CanTp_HostTxWaitingForFlowControl", dcm_host)
            self.assertIn("CanTp_HostContinueTransmit", dcm_host)
            self.assertIn("CanTp_HostReloadNAsTimer", dcm_host)
            self.assertIn("CANTP_N_AS_TICKS", dcm_host)
            self.assertIn("CanTp_HostTxWaitingForCanIfConfirmation", dcm_host)
            self.assertIn("CanTp_HostReloadNBsTimer", dcm_host)
            self.assertIn("CANTP_N_BS_TICKS", dcm_host)
            self.assertIn("CanTp_HostReloadNCsTimer", dcm_host)
            self.assertIn("CANTP_N_CS_TICKS", dcm_host)
            self.assertIn("CanTp_HostCopyTxSegment", dcm_host)
            self.assertIn("PduR_CanTpCopyTxData", dcm_host)
            self.assertIn("CanTp_HostRetryConsecutiveFrame", dcm_host)
            self.assertIn("CanTp_HostRetryNextFailedTxConfirmation", dcm_host)
            self.assertNotIn("(void)memcpy(g_cantpTxPayload, data, length);", dcm_host)
            self.assertIn("g_dcmTxOffset", dcm_host)
            self.assertIn("TP_DATARETRY", dcm_host)
            self.assertNotIn("(void)retry;", dcm_host)
            self.assertNotIn("Dcm_DidDescriptors[index].", dcm_host)
            self.assertNotIn("Dcm_SecurityLevels[index].", dcm_host)
            self.assertNotIn("Dcm_Routines[index].", dcm_host)
            self.assertIn('#include "Dem.h"', dcm_host)
            self.assertNotIn('#include "Dem_Host.h"', dcm_host)
            self.assertNotIn('#include "Dem_Host.h"', dem_h)
            self.assertIn('#include "Dem_Lcfg.h"', dem_h)
            self.assertIn('#include "Dem_Host.h"', dem_c)
            self.assertIn("Dem_StartOperationCycle();", dcm_host)
            dcm_init_body = dcm_host[dcm_host.index("void Dcm_Init(const Dcm_ConfigType* configPtr)") : dcm_host.index("void Dcm_MainFunction(void)")]
            self.assertNotIn("Dem_Init();", dcm_init_body)
            self.assertIn("#define DEM_STATUS_CONFIRMED_DTC 0x08u", dem_cfg)
            self.assertIn("Std_ReturnType Dem_GetDTCStatusAvailabilityMask", dem_h)
            self.assertIn("Std_ReturnType Dem_SetDTCFilter(uint8 statusMask, boolean reportSupportedDtc);", dem_h)
            self.assertIn("Std_ReturnType Dem_GetFirstDTCByStatusMask", dem_h)
            self.assertIn("Std_ReturnType Dem_GetMostRecentDTCByStatusMask", dem_h)
            self.assertIn("Std_ReturnType Dem_GetDTCSeverity", dem_h)
            self.assertIn("extern const Dem_ConfigType Dem_Config;", dem_h)
            self.assertIn("void Dem_Init(const Dem_ConfigType* configPtr);", dem_h)
            self.assertIn("void Dem_DeInit(void);", dem_h)
            self.assertIn("Dem_HostInit(configPtr);", dem_c)
            self.assertIn("Dem_HostDeInit();", dem_c)
            self.assertIn("DEM_HOST_EVENT_MEMORY_RECORD_LENGTH 6u", dem_host_facade)
            self.assertIn("DEM_HOST_EVENT_MEMORY_OFFSET_DEBOUNCE", dem_host_facade)
            self.assertIn("DEM_HOST_EVENT_MEMORY_OFFSET_FAILED", dem_host_facade)
            self.assertIn("DEM_HOST_EVENT_MEMORY_OFFSET_AGING", dem_host_facade)
            self.assertIn("Dem_SetDTCFilter(0u, TRUE)", dcm_host)
            self.assertIn("subFunction == 0x0Au", dcm_host)
            self.assertIn("subFunction == 0x09u", dcm_host)
            self.assertIn("subFunction == 0x0Bu", dcm_host)
            self.assertIn("subFunction == 0x0Cu", dcm_host)
            self.assertIn("subFunction == 0x0Du", dcm_host)
            self.assertIn("subFunction == 0x0Eu", dcm_host)
            self.assertIn("Dem_GetFirstDTCByStatusMask", dcm_host)
            self.assertIn("Dem_GetMostRecentDTCByStatusMask", dcm_host)
            self.assertIn("Dem_GetDTCSeverity", dcm_host)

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
            report = (verify_out / "dcm_uds_smoke_report.md").read_text(encoding="utf-8")
            for marker in (
                "uds_0x10_session_control: pass",
                "uds_0x10_suppress_positive_response: pass",
                "uds_0x11_suppress_positive_response: pass",
                "cantp_tx_waits_for_fc: pass",
                "cantp_tx_fc_cts_completes: pass",
                "cantp_tx_fc_wait_keeps_pending: pass",
                "cantp_tx_fc_ovflw_aborts: pass",
                "cantp_tx_ff_nas_timeout_uses_generated_config: pass",
                "cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick: pass",
                "cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick: pass",
                "cantp_tx_nbs_timeout_uses_generated_config: pass",
                "cantp_tx_nbs_timeout_driven_by_bsw_os_tick: pass",
                "cantp_tx_stmin_driven_by_bsw_os_tick: pass",
                "cantp_tx_ncs_timeout_uses_generated_config: pass",
                "cantp_tx_ncs_timeout_driven_by_bsw_os_tick: pass",
                "cantp_tx_uses_copy_tx_data: pass",
                "cantp_tx_cf_retry_uses_retry_info: pass",
                "dcm_copy_tx_data_retry_info: pass",
                "uds_0x19_report_supported_dtc: pass",
                "uds_0x19_report_severity_information: pass",
                "uds_0x19_report_first_test_failed_dtc: pass",
                "uds_0x19_report_first_confirmed_dtc: pass",
                "uds_0x19_report_most_recent_test_failed_dtc: pass",
                "uds_0x19_report_most_recent_confirmed_dtc: pass",
                "uds_0x22_read_nvm_did: pass",
                "uds_0x2e_write_nvm_did: pass",
                "uds_0x85_suppress_positive_response: pass",
                "write_reboot_readback: pass",
                "unsupported_sid_nrc: pass",
                "invalid_did_nrc: pass",
                "host_compile: pass",
            ):
                self.assertIn(marker, combined)
            self.assertIn("状态：host_smoke_passed", report)
            self.assertTrue(all(item["status"] == "pass" for item in audit["success_criteria"]))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            self.assertEqual(criteria.get("cantp_ncr_timeout_uses_generated_config"), "pass", combined)
            self.assertEqual(criteria.get("cantp_ncr_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_waits_for_fc"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_fc_cts_completes"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_fc_wait_keeps_pending"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_fc_ovflw_aborts"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_ff_nas_timeout_uses_generated_config"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_ff_nas_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_cf_nas_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_nbs_timeout_uses_generated_config"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_nbs_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_stmin_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_ncs_timeout_uses_generated_config"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_ncs_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_uses_copy_tx_data"), "pass", combined)
            self.assertEqual(criteria.get("cantp_tx_cf_retry_uses_retry_info"), "pass", combined)
            self.assertEqual(criteria.get("dcm_copy_tx_data_retry_info"), "pass", combined)
            self.assertEqual(criteria.get("dcm_s3_timeout_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("dcm_ecu_reset_driven_by_bsw_os_tick"), "pass", combined)
            self.assertEqual(criteria.get("dcm_ecu_reset_requests_ecum"), "pass", combined)
            self.assertEqual(criteria.get("dcm_ecu_reset_shutdowns_bsw_system"), "pass", combined)
            self.assertEqual(criteria.get("dcm_ecu_reset_suppress_shutdowns_bsw_system"), "pass", combined)
            self.assertEqual(criteria.get("bsw_system_restart_after_ecu_reset"), "pass", combined)

    def test_dcm_uds_smoke_rejects_implicit_default_dem_event_as_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diag_without_explicit_dem.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_dcm_implicit_dem_rejected_unittest"
            data = self.diag_project_data()
            data["diagnostics"].pop("dem_events")
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)
            dem_cfg = (generated / "Dem_Cfg.h").read_text(encoding="utf-8")
            self.assertIn("#define DEM_EVENT_CONFIGURATION_EXPLICIT STD_OFF", dem_cfg)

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
            self.assertNotEqual(result.returncode, 0, combined)
            self.assertIn("requires explicit diagnostics.dem_events", combined)
