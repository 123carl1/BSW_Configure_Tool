import json
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class GeneratorTests(unittest.TestCase):
    def project(self):
        return project_from_dict(
            {
                "project": "BodyCan",
                "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
                "pdus": [
                    {
                        "name": "TxStatus",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 5,
                        "can_id": 0x123,
                        "can_id_type": "standard",
                        "cycle_time_ms": 10,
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
                        "hardware_object": 7,
                        "can_id": 0x321,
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
        )

    def nm_project(self):
        return project_from_dict(
            {
                "project": "PotCan",
                "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 21, "hrh": 20}],
                "pdus": [
                    {
                        "name": "PotZCUDCAN1NMFr01",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 21,
                        "can_id": 0x507,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "is_nm": True,
                        "signals": [],
                    },
                    {
                        "name": "PotBodyNMFrReceive",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 20,
                        "can_id": 0x500,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "is_nm": True,
                        "signals": [],
                    },
                ],
                "network_management": {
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
                    "pnc_bits": [23],
                },
            }
        )

    def test_generates_expected_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            files = generate_project(self.project(), out_dir)

            generated_names = sorted(path.name for path in files)
            self.assertEqual(
                generated_names,
                [
                    "BswM.c",
                    "BswM.h",
                    "BswM_Cfg.h",
                    "BswM_Lcfg.c",
                    "BswM_Lcfg.h",
                    "Bsw_System.c",
                    "Bsw_System.h",
                    "CanIf_Cfg.h",
                    "CanIf_CfgTypes.h",
                    "CanIf_PBcfg.c",
                    "CanIf_PBcfg.h",
                    "CanNm_Cfg.h",
                    "CanNm_PBcfg.c",
                    "CanNm_PBcfg.h",
                    "CanSM_Cfg.h",
                    "CanSM_PBcfg.c",
                    "CanSM_PBcfg.h",
                    "CanTp_Cfg.h",
                    "CanTp_Lcfg.c",
                    "CanTp_Lcfg.h",
                    "ComM_Cfg.h",
                    "ComM_PBcfg.c",
                    "Com_Cfg.h",
                    "Com_PBcfg.c",
                    "Com_PBcfg.h",
                    "Dcm_Cfg.h",
                    "Dcm_Lcfg.c",
                    "Dcm_Lcfg.h",
                    "Dcm_SecurityAlgo.c",
                    "Dcm_SecurityAlgo.h",
                    "Dem.c",
                    "Dem.h",
                    "Dem_Cfg.h",
                    "Dem_Lcfg.c",
                    "Dem_Lcfg.h",
                    "Det_Cfg.h",
                    "Det_Lcfg.c",
                    "Det_Lcfg.h",
                    "EcuM.c",
                    "EcuM.h",
                    "EcuM_Cfg.h",
                    "EcuM_Lcfg.c",
                    "EcuM_Lcfg.h",
                    "Fee_Cfg.h",
                    "Fee_Lcfg.c",
                    "Fee_Lcfg.h",
                    "MemIf_Cfg.h",
                    "MemIf_Types.h",
                    "Nm_Cfg.c",
                    "Nm_Cfg.h",
                    "NvM_Cfg.h",
                    "NvM_Lcfg.c",
                    "NvM_Lcfg.h",
                    "Os_Cfg.c",
                    "Os_Cfg.h",
                    "PduR_CanTp.h",
                    "PduR_Cfg.h",
                    "PduR_Com.h",
                    "PduR_Dcm.h",
                    "PduR_PBcfg.c",
                    "SchM_Cfg.c",
                    "SchM_Cfg.h",
                    "generation_report.md",
                    "manifest.json",
                ],
            )
            self.assertTrue((out_dir / "CanIf_Cfg.h").exists())
            self.assertTrue((out_dir / "CanIf_CfgTypes.h").exists())
            self.assertTrue((out_dir / "CanIf_PBcfg.h").exists())
            self.assertTrue((out_dir / "CanNm_Cfg.h").exists())
            self.assertTrue((out_dir / "CanNm_PBcfg.h").exists())
            self.assertTrue((out_dir / "PduR_Cfg.h").exists())
            self.assertTrue((out_dir / "PduR_Com.h").exists())
            self.assertTrue((out_dir / "Com_Cfg.h").exists())
            self.assertTrue((out_dir / "Com_PBcfg.h").exists())

            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["project"], "BodyCan")
            self.assertEqual(manifest["counts"]["tx_pdus"], 1)
            self.assertEqual(manifest["counts"]["rx_pdus"], 1)
            self.assertIn("CanIf_Cfg.h", manifest["files"])
            self.assertIn("manifest.json", manifest["files"])
            self.assertIn("generation_report.md", manifest["files"])

    def test_generates_cannm_config_and_routes_nm_pdus_away_from_com(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.nm_project(), out_dir)

            canif_cfg = (out_dir / "CanIf_Cfg.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")
            cannm_cfg = (out_dir / "CanNm_Cfg.h").read_text(encoding="utf-8")
            cannm_pb = (out_dir / "CanNm_PBcfg.c").read_text(encoding="utf-8")
            comm_cfg = (out_dir / "Com_Cfg.h").read_text(encoding="utf-8")
            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

        self.assertIn("#define CANIF_TXPDU_PotZCUDCAN1NMFr01 0u", canif_cfg)
        self.assertIn("#define CANIF_RXPDU_PotBodyNMFrReceive 0u", canif_cfg)
        self.assertIn("CanNm_TxConfirmation", canif_pb)
        self.assertIn("CanNm_RxIndication", canif_pb)
        self.assertIn(".CanIfRxPduForNM = TRUE", canif_pb)
        self.assertIn(".UpTxConfirmationApiIndex = 1u", canif_pb)
        self.assertIn(".UpRxIndicationApiIndex = 1u", canif_pb)
        self.assertIn(".CanIfUpPduId = CanNm_CanIf_Cfg_Tx_PotZCUDCAN1NMFr01", canif_pb)
        self.assertIn(".CanIfUpPduId = CanNm_Cfg_Rx_PotBodyNMFrReceive", canif_pb)

        self.assertIn("#define CANNM_NUMBER_OF_CHANNEL 1u", cannm_cfg)
        self.assertIn("#define CANNM_TX_PDU_NUMBER 1u", cannm_cfg)
        self.assertIn("#define CANNM_RX_PDU_NUMBER 1u", cannm_cfg)
        self.assertIn("#define CANNM_PDU_MAX_LENGTH 8u", cannm_cfg)
        self.assertIn("#define CANNM_MAIN_FUNCTION_PERIOD 5u", cannm_cfg)
        self.assertIn("CanNm_Cfg_Rx_PotBodyNMFrReceive", cannm_cfg)
        self.assertIn("CanNm_CanIf_Cfg_Tx_PotZCUDCAN1NMFr01", cannm_cfg)
        self.assertIn(".NodeId = 7u", cannm_pb)
        self.assertIn(".LowerLayerPduId = CANIF_TXPDU_PotZCUDCAN1NMFr01", cannm_pb)
        self.assertIn(".RxPduId = CanNm_Cfg_Rx_PotBodyNMFrReceive", cannm_pb)
        self.assertIn(".PduNidPosition = CANNM_PDU_BYTE_0", cannm_pb)
        self.assertIn(".PduCbvPosition = CANNM_PDU_BYTE_1", cannm_pb)

        self.assertIn("#define COM_MAX_TXIPDU_NUMBER 0u", comm_cfg)
        self.assertIn("#define COM_MAX_RXIPDU_NUMBER 0u", comm_cfg)
        self.assertIn("#define PDUR_ROUTINGPATH_MAX 0u", pdur_cfg)
        self.assertNotIn("ComTxIPdu_PotZCUDCAN1NMFr01", report)
        self.assertNotIn("ComRxIPdu_PotBodyNMFrReceive", report)
        self.assertIn("ComM/Nm -> CanNmTxPdu_PotZCUDCAN1NMFr01", report)
        self.assertIn("CanIfRxPdu_PotBodyNMFrReceive -> CanNmRxPdu_PotBodyNMFrReceive", report)
        self.assertEqual(manifest["counts"]["nm_pdus"], 2)
        self.assertIn("CanNm", manifest["target_modules"])

    def test_generates_nm_and_comm_bridge_for_nm_request_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.nm_project(), out_dir)

            nm_cfg = (out_dir / "Nm_Cfg.h").read_text(encoding="utf-8")
            nm_pb = (out_dir / "Nm_Cfg.c").read_text(encoding="utf-8")
            comm_cfg = (out_dir / "ComM_Cfg.h").read_text(encoding="utf-8")
            comm_pb = (out_dir / "ComM_PBcfg.c").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

        self.assertIn("#define NM_NUMBER_OF_CHANNELS 1u", nm_cfg)
        self.assertIn("#define NM_IF_ALL_CHANNEL_PASSIVE_MODE_ENABLED STD_OFF", nm_cfg)
        self.assertIn(".BusNmType = NM_BUSNM_CANNM", nm_pb)
        self.assertIn(".ComMChannelRef = 0u", nm_pb)
        self.assertIn(".BusNmApi = &Nm_CanNmApi", nm_pb)
        self.assertIn(".BusNm_NetworkRequest = CanNm_NetworkRequest", nm_pb)
        self.assertIn(".BusNm_NetworkRelease = CanNm_NetworkRelease", nm_pb)
        self.assertIn(".BusNm_GetState = CanNm_GetState", nm_pb)

        self.assertIn("#define COMM_NM_ENABLED STD_ON", comm_cfg)
        self.assertIn("#define COMM_CHANNEL_NUMBER 1u", comm_cfg)
        self.assertIn("#define COMM_USER_NUMBER 1u", comm_cfg)
        self.assertIn("#define COMM_USER_PotCan 0u", comm_cfg)
        self.assertIn("const ComM_ConfigType ComM_Config", comm_pb)
        self.assertIn(".BusSMRequestComMode = CanSM_RequestComMode", comm_pb)
        self.assertIn(".NmVariant = COMM_NM_VARIANT_FULL", comm_pb)
        self.assertIn(".Users = ComM_Channel0Users", comm_pb)
        self.assertIn(".ChannelConfigs = ComM_ChannelConfigs", comm_pb)
        self.assertIn(".UserConfigs = ComM_UserConfigs", comm_pb)
        self.assertIn("Nm", manifest["target_modules"])
        self.assertIn("ComM", manifest["target_modules"])

    def test_generates_cansm_config_for_comm_bus_mode_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.nm_project(), out_dir)

            cansm_cfg = (out_dir / "CanSM_Cfg.h").read_text(encoding="utf-8")
            cansm_pbh = (out_dir / "CanSM_PBcfg.h").read_text(encoding="utf-8")
            cansm_pb = (out_dir / "CanSM_PBcfg.c").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

        self.assertIn("#define CANSM_NETWORK_NUM 1u", cansm_cfg)
        self.assertIn("#define CANSM_DEV_ERROR_DETECT STD_OFF", cansm_cfg)
        self.assertIn("const CanSM_ManagerNetworkType* CanSMManagerNetworkRef", cansm_pbh)
        self.assertIn("extern const CanSM_ConfigType CanSM_Config", cansm_pbh)
        self.assertIn("static const uint8 CanSM_ControllerIds[]", cansm_pb)
        self.assertIn("0u", cansm_pb)
        self.assertIn(".NetWorkRefControllerNumber = 1u", cansm_pb)
        self.assertIn(".ControllerId = CanSM_ControllerIds", cansm_pb)
        self.assertIn(".ComMNetworkHandleRef = 0u", cansm_pb)
        self.assertIn(".ControllerRef = &CanSM_ControllerRef", cansm_pb)
        self.assertIn(".RuntimeNetPtr = &CanSM_NetworkRuntime", cansm_pb)
        self.assertIn(".CanSMModeRequestRepetitionTime = 5u", cansm_pb)
        self.assertIn(".CanSMModeRequestRepetitionMax = 3u", cansm_pb)
        self.assertIn("CanSM", manifest["target_modules"])

    def test_generates_report_with_routes_signals_and_hardware_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        self.assertIn("# XMen BSW 配置生成报告", report)
        self.assertIn("TxStatus", report)
        self.assertIn("RxCommand", report)
        self.assertIn("LampRequest", report)
        self.assertIn("LampCommand", report)
        self.assertIn("TxStatus | tx | 0x123 | 8 | 10ms", report)
        self.assertIn(
            "Com TxMode 周期 | 已生成 1 个 Tx PDU；ComMainTxTimeBase=1ms；TxModeTimePeriod 使用 cycle_time_ms / com_main_tx_time_base_ms 的 tick 数",
            report,
        )
        self.assertIn("ComTxIPdu_TxStatus -> PduR -> CanIfTxPdu_TxStatus -> HTH 5", report)
        self.assertIn("HRH 7 -> CanIfRxPdu_RxCommand -> PduR -> ComRxIPdu_RxCommand", report)
        self.assertIn("未支持项", report)
        self.assertIn("EcuM/BswM/SchM/OS 完整系统集成", report)
        self.assertIn("仍未替代真实 AUTOSAR OS task", report)

    def test_headers_contain_core_xmen_macros(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            canif_cfg = (out_dir / "CanIf_Cfg.h").read_text(encoding="utf-8")
            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            pdur_pbcfg = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")
            com_cfg = (out_dir / "Com_Cfg.h").read_text(encoding="utf-8")
            com_pbcfg_h = (out_dir / "Com_PBcfg.h").read_text(encoding="utf-8")

        self.assertIn('#include "Std_Types.h"', canif_cfg)
        self.assertIn("#define CANIF_TXPDU_NUMBER 1u", canif_cfg)
        self.assertIn("#define CANIF_RXPDU_NUMBER 1u", canif_cfg)
        self.assertIn('#include "ComStack_Types.h"', pdur_cfg)
        self.assertIn('#include "ComStack_Types.h"', pdur_pbcfg)
        self.assertIn("#define PDUR_BSW_MODULE_COM 0u", pdur_cfg)
        self.assertIn("#define PDUR_BSW_MODULE_CANIF 1u", pdur_cfg)
        self.assertIn("#define COM_MAX_TXSIGNAL_NUMBER 1u", com_cfg)
        self.assertIn("#define COM_MAX_RXSIGNAL_NUMBER 1u", com_cfg)
        self.assertIn("#define COM_TXMODE_AND_FILTER_SUPPORT STD_ON", com_cfg)
        self.assertIn("#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX 1u", com_pbcfg_h)
        self.assertIn("#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX 1u", com_pbcfg_h)
        self.assertIn("#define COM_MAX_TX_MODE_TRUE_PERIOD_NUMBER 1u", com_pbcfg_h)

    def test_xmen_include_gap_headers_contain_core_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            canif_cfgtypes = (out_dir / "CanIf_CfgTypes.h").read_text(encoding="utf-8")
            canif_pbcfg_h = (out_dir / "CanIf_PBcfg.h").read_text(encoding="utf-8")
            com_pbcfg_h = (out_dir / "Com_PBcfg.h").read_text(encoding="utf-8")

        self.assertIn("typedef struct CanIf_CtrlConfigTypeTag", canif_cfgtypes)
        self.assertIn("extern const CanIf_CtrlConfigType CanIf_CtrlCfgData", canif_cfgtypes)
        self.assertIn("CANIF_CANCTRLID2INDEX_NUMBER", canif_pbcfg_h)
        self.assertIn("CANIF_HOHID_INVALID", canif_pbcfg_h)
        self.assertIn("COM_MAX_TXIPDUBUFF_SIZE 8u", com_pbcfg_h)
        self.assertIn("COM_MAX_RXIPDUBUFF_SIZE 8u", com_pbcfg_h)

    def test_com_zero_ipdu_config_emits_dummy_runtime_buffers_for_xmen_compile(self):
        data = json.loads(Path("examples/minimal_dcm_uds.json").read_text(encoding="utf-8"))
        project = project_from_dict(data)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(project, out_dir)

            com_pbcfg_h = (out_dir / "Com_PBcfg.h").read_text(encoding="utf-8")
            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX 1u", com_pbcfg_h)
        self.assertIn("#define COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX 1u", com_pbcfg_h)
        self.assertIn("#define COM_MAX_TXIPDUBUFF_SIZE 1u", com_pbcfg_h)
        self.assertIn("#define COM_MAX_RXIPDUBUFF_SIZE 1u", com_pbcfg_h)
        self.assertIn("uint8* Com_TxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_TX]", com_pb)
        self.assertIn("uint8* Com_RxIPduRuntimeBuff[COM_MAX_NUMBER_OF_MAIN_FUNCTION_RX]", com_pb)
        self.assertIn(".TxPduNum = 0u", com_pb)
        self.assertIn(".RxPduNum = 0u", com_pb)

    def test_post_build_files_record_route_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            pdur_pb = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")
            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("TxStatus", pdur_pb)
        self.assertIn("RxCommand", pdur_pb)
        self.assertIn("CanIfTxPdu_TxStatus", canif_pb)
        self.assertIn("ComTxSignal_LampRequest", com_pb)
        self.assertIn("transfer_property: pending", com_pb)

    def test_pdur_post_build_contains_real_route_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            pdur_pb = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define PDUR_TRIGGER_TRANSMIT STD_ON", pdur_cfg)
        self.assertIn("static const PduIdType PduR_DestPduRefs_TxStatus[]", pdur_pb)
        self.assertIn("static const PduR_RoutingPathType PduR_RoutingPaths[]", pdur_pb)
        self.assertIn("static const PduR_SrcPduType PduR_SrcPdus[]", pdur_pb)
        self.assertIn("static const PduR_DestPduType PduR_DestPdus[]", pdur_pb)
        self.assertIn("const PduR_BswModuleType PduR_BswModuleConfigData[PDUR_BSW_MODULE_SUM]", pdur_pb)
        self.assertIn(".TriggertransmitApi = (PduR_ModuleTriggertransmitApiType)NULL_PTR", pdur_pb)
        self.assertIn("const PduR_PBConfigType PduR_Config", pdur_pb)
        self.assertIn("PDUR_BSW_MODULE_COM", pdur_pb)
        self.assertIn("PDUR_BSW_MODULE_CANIF", pdur_pb)
        self.assertIn(
            ".PduRSrcModulePduIndex = (PduIdType)(COM_MAX_RXIPDU_NUMBER + COM_TXIPDU_TxStatus)",
            pdur_pb,
        )

    def test_pdur_routes_are_enabled_at_init(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            pdur_pb = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define PDUR_ROUTING_PATH_GROUP_MAX 1u", pdur_cfg)
        self.assertIn("static const PduIdType PduR_DefaultRouteGroupDestPdus[]", pdur_pb)
        self.assertIn("static const PduR_RoutingPathGroupType PduR_RoutingPathGroups[]", pdur_pb)
        self.assertIn(".PduRIsEnabledAtInit = TRUE", pdur_pb)
        self.assertIn(".PduRDestPduRefNumber = 2u", pdur_pb)
        self.assertIn(".RoutingPathGroupCnt = 1u", pdur_pb)
        self.assertIn(".PduRRoutingPathGroupRef = PduR_RoutingPathGroups", pdur_pb)

    def test_canif_post_build_uses_per_pdu_hardware_object_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            canif_pbcfg_h = (out_dir / "CanIf_PBcfg.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define CANIF_TXPDU_TxStatus_HTH 5u", canif_pbcfg_h)
        self.assertIn("#define CANIF_RXPDU_RxCommand_HRH 7u", canif_pbcfg_h)
        self.assertIn("hardware_object: 5", canif_pb)
        self.assertIn("hardware_object: 7", canif_pb)

    def test_canif_post_build_contains_xmen_config_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            canif_cfg = (out_dir / "CanIf_Cfg.h").read_text(encoding="utf-8")
            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            canif_cfgtypes = (out_dir / "CanIf_CfgTypes.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define CANIF_TXBYTEBUFFER_MAX_NUMBER 0u", canif_cfg)
        self.assertIn("#define CANIF_TXPDUBUFFER_MAX_NUMBER 0u", canif_cfg)
        self.assertIn("#define CANIF_TXBUFFER_MAX_NUMBER 1u", canif_cfg)
        self.assertIn("#define CANIF_RXBYTEBUFFER_MAX_NUMBER 0u", canif_cfg)
        self.assertIn("#define CANIF_CAN_IDTYPE CANIF_CAN_IDTYPE_UINT32", canif_cfg)
        self.assertIn("#define CANIF_TX_STANDARD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_STANDARD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_PDUID_INVALID 0xFFu", canif_cfg)
        self.assertIn("#define PDUR_PDU_ID_INVALID 0xFFu", pdur_cfg)

        self.assertIn("typedef void (*CanIf_UpTxConfirmationApiType)", canif_cfgtypes)
        self.assertIn("typedef void (*CanIf_UpRxIndicationApiType)", canif_cfgtypes)
        self.assertIn("typedef struct CanIf_RuntimeTypeTag", canif_cfgtypes)
        self.assertIn("extern CanIf_RuntimeType* CanIf_Runtime[CANIF_PARTITION_NUMBER]", canif_cfgtypes)
        self.assertIn("CANIF_UPCONFIRMTXPDU_NUMBER(partitionIndex)", canif_cfgtypes)
        self.assertIn("CANIF_UPCONFIRMTXPDU(partitionIndex, upCfmTxPduIndex)", canif_cfgtypes)

        self.assertIn("static const CanIf_HthConfigType CanIf_HthConfigData[]", canif_pb)
        self.assertIn("const PduIdType CanIf_UpConfirmTxPduNumber[CANIF_PARTITION_NUMBER]", canif_pb)
        self.assertIn("CanIf_UpConfirmTxPduType* const CanIf_UpConfirmTxPduRefs", canif_pb)
        self.assertIn(".CanObjectId = 5u", canif_pb)
        self.assertIn("static const CanIf_HrhConfigType CanIf_HrhConfigData[]", canif_pb)
        self.assertIn(".CanObjectId = 7u", canif_pb)
        self.assertIn("static const CanIf_BufferConfigType CanIf_TxBufferConfigData[]", canif_pb)
        self.assertIn(".PduLength = 8u", canif_pb)
        self.assertIn(".BufferSize = 0u", canif_pb)
        self.assertIn(".BufferConfigNumber = 1u", canif_pb)
        self.assertIn(".BufferConfigRef = CanIf_TxBufferConfigData", canif_pb)
        self.assertIn("static const CanIf_TxPduConfigType CanIf_TxPduConfigData[]", canif_pb)
        self.assertIn(".CanIfTxPduHthId = 0u", canif_pb)
        self.assertIn(".TxBufferIndex = 0u", canif_pb)
        self.assertIn(".CanIfUpPduId = PDUR_DESTPDU_TxStatus", canif_pb)
        self.assertIn(".UpConfirmTxPduPtr = &CanIf_UpConfirmTxPduData[0u]", canif_pb)
        self.assertIn("static const CanIf_RxPduConfigType CanIf_RxPduConfigData[]", canif_pb)
        self.assertIn(".CanIfRxPduHrhId = 0u", canif_pb)
        self.assertIn(".CanIfUpPduId = PDUR_SRCPDU_RxCommand", canif_pb)
        self.assertIn(".CanIfRxPduCanIdMasked = 0x321u", canif_pb)
        self.assertIn(".CanIfRxPduCanIdMask = 0x7FFu", canif_pb)
        self.assertIn("const CanIf_ConfigType CanIf_Config", canif_pb)
        self.assertIn("PduR_IfTxConfirmation", canif_pb)
        self.assertIn("PduR_IfRxIndication", canif_pb)

    def test_canif_post_build_emits_can_fd_macros_id_type_and_mask(self):
        # 包含 CAN FD Tx/Rx PDU 与 Classical Rx PDU 的混合工程，验证 CanIf
        # 配置同时打开 FD 与 Classical 支持，并按 XMen CanIf 过滤方式写出 CanId。
        project = project_from_dict(
            {
                "project": "FdMix",
                "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
                "pdus": [
                    {
                        "name": "FdTxFrame",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 5,
                        "can_id": 0x123,
                        "can_id_type": "standard",
                        "dlc": 64,
                        "signals": [
                            {
                                "name": "Counter",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                    {
                        "name": "ClassicalRxFrame",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 7,
                        "can_id": 0x321,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "Status",
                                "start_bit": 0,
                                "bit_length": 1,
                                "endianness": "little",
                                "type": "boolean",
                            }
                        ],
                    },
                    {
                        "name": "FdRxFrame",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 8,
                        "can_id": 0x125,
                        "can_id_type": "standard",
                        "dlc": 64,
                        "signals": [
                            {
                                "name": "FdStatus",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(project, out_dir)

            canif_cfg = (out_dir / "CanIf_Cfg.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        # FD 与 Classical 支持都应打开（项目同时含 FD Tx 和 Classical Rx）。
        self.assertIn("#define CANIF_TX_STANDARD_FD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_STANDARD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_STANDARD_FD_CAN_SUPPORT STD_ON", canif_cfg)
        # Tx 侧没有 Classical PDU，对应宏应保持 STD_OFF。
        self.assertIn("#define CANIF_TX_STANDARD_CAN_SUPPORT STD_OFF", canif_cfg)

        # CAN FD Tx PDU 的 CanId 必须 OR 上 0x40000000；CanIdType 走 FD 枚举值；DLC 必须是 64。
        self.assertIn(".CanIfTxPduCanId = 0x40000123u", canif_pb)
        self.assertIn(".CanIfTxPduCanIdType = CANIF_TX_STANDARD_FD_CAN", canif_pb)
        self.assertIn(".CanIfTxPduDlc = 64u", canif_pb)

        # Classical Rx PDU 不能被错误标记成 FD：CanId 不带 0x40000000；CanIdType 走 Classical 枚举值。
        self.assertIn(".CanIfRxPduCanIdMasked = 0x321u", canif_pb)
        self.assertIn(".CanIfRxPduCanIdType = CANIF_RX_STANDARD_CAN", canif_pb)
        # XMen CanIf Rx 线性过滤先执行 0x7FF mask，再按 CanIdType 判断 FD 标志；
        # 配置中的 masked base id 不能携带 0x40000000，否则 CAN0 FD Rx 无法命中。
        self.assertIn(".CanIfRxPduCanIdMasked = 0x125u", canif_pb)
        self.assertIn(".CanIfRxPduCanIdType = CANIF_RX_STANDARD_FD_CAN", canif_pb)
        self.assertNotIn(".CanIfRxPduCanIdMasked = 0x40000125u", canif_pb)

    def test_acm_can0_trial_routes_canif_alias_rx_and_direct_pdur_tx(self):
        project = project_from_dict(
            {
                "project": "AcmCan0Trial",
                "controllers": [
                    {"name": "CanController_0", "controller_id": 0, "hth": 33, "hrh": 0},
                    {"name": "CanController_1", "controller_id": 1, "hth": 20, "hrh": 10},
                ],
                "pdur_tp_bridge": {"nsdu_name": "DCM_SMOKE"},
                "pdus": [
                    {
                        "name": "RRSM_St_0x555",
                        "direction": "rx",
                        "controller": "CanController_1",
                        "hardware_object": 10,
                        "can_id": 0x555,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "RRSM_CtrlSts",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                    {
                        "name": "CAN0_FD_0x001",
                        "direction": "rx",
                        "controller": "CanController_0",
                        "hardware_object": 0,
                        "can_id": 0x001,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "is_canfd": True,
                        "com_enabled": False,
                        "pdur_route_enabled": False,
                        "canif_rx_route_pdu": "RRSM_St_0x555",
                        "signals": [],
                    },
                    {
                        "name": "CAN0_FD_0x0AA",
                        "direction": "tx",
                        "controller": "CanController_0",
                        "hardware_object": 33,
                        "can_id": 0x0AA,
                        "can_id_type": "standard",
                        "dlc": 64,
                        "com_enabled": False,
                        "pdur_source_module": "canif",
                        "signals": [],
                    },
                ],
            }
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            canif_cfg = (out_dir / "CanIf_Cfg.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")
            cantp_cfg = (out_dir / "CanTp_Cfg.h").read_text(encoding="utf-8")
            pdur_cfg = (out_dir / "PduR_Cfg.h").read_text(encoding="utf-8")
            pdur_pb = (out_dir / "PduR_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define CANIF_TX_STANDARD_FD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_STANDARD_FD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RXPDU_CAN0_FD_0x001", canif_cfg)
        self.assertIn(".CanIfUpPduId = PDUR_SRCPDU_RRSM_St_0x555", canif_pb)
        self.assertIn(".CanIfRxPduCanIdMasked = 0x1u", canif_pb)
        self.assertNotIn(".CanIfRxPduCanIdMasked = 0x40000001u", canif_pb)

        self.assertIn("#define CANTP_CHANNEL_COUNT 0u", cantp_cfg)
        self.assertIn("#define CANTP_RX_NSDU_DCM_SMOKE 0u", cantp_cfg)
        self.assertIn("#define CANTP_TX_NSDU_DCM_SMOKE 0u", cantp_cfg)
        self.assertIn("#define PDUR_TP_SRCPDU_CanTpToDcm", pdur_cfg)
        self.assertIn("#define PDUR_SRCPDU_CAN0_FD_0x0AA", pdur_cfg)
        self.assertNotIn("PDUR_SRCPDU_CAN0_FD_0x001", pdur_cfg)
        self.assertIn(".BswModuleIndex = PDUR_BSW_MODULE_CANIF", pdur_pb)
        self.assertIn(".PduRSrcModulePduIndex = CANIF_TXPDU_CAN0_FD_0x0AA", pdur_pb)
        self.assertIn(".PduRDestModulePduIndex = CANIF_TXPDU_CAN0_FD_0x0AA", pdur_pb)

    def test_canif_post_build_wires_can_driver_api_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            canif_cfgtypes = (out_dir / "CanIf_CfgTypes.h").read_text(encoding="utf-8")
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("typedef struct CanIf_CanDriverApiTypeTag", canif_cfgtypes)
        self.assertIn("extern const CanIf_CanDriverApiType Can_DriverApi[CANIF_CANDRIVER_NUMBER]", canif_cfgtypes)
        self.assertIn("const CanIf_CanDriverApiType Can_DriverApi[CANIF_CANDRIVER_NUMBER]", canif_pb)
        self.assertIn(".CanWriteApi = Can_Write", canif_pb)
        self.assertIn(".CanSetControllerModeApi = Can_SetControllerMode", canif_pb)

    def test_com_post_build_contains_xmen_config_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            com_cfg = (out_dir / "Com_Cfg.h").read_text(encoding="utf-8")
            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define COM_TXTPPDU_SUPPORT STD_OFF", com_cfg)
        self.assertIn("#define COM_METADATA_SUPPORT STD_OFF", com_cfg)
        self.assertIn("static const Com_TxIPduType Com_TxIPduConfigData[]", com_pb)
        self.assertIn(".ComPduIdRef = PDUR_SRCPDU_TxStatus", com_pb)
        self.assertIn(".TxIPduBufIndex = 0u", com_pb)
        self.assertIn(".TxModeTrueRefId = 0u", com_pb)
        self.assertIn(".TxTrueModeMode = COM_TX_MODE_PERIODIC", com_pb)
        self.assertIn(".IPduSignalsRefEndId = 1u", com_pb)
        self.assertIn("static const Com_RxIPduType Com_RxIPduConfigData[]", com_pb)
        self.assertIn(".RxIPduBufIndex = 0u", com_pb)
        self.assertIn(".ComIPduSignalProcessing = COM_IMMEDIATE", com_pb)
        self.assertIn("static const Com_TxSignalType Com_TxSignalConfigData[]", com_pb)
        self.assertIn(".IpduRefIndex = COM_TXIPDU_TxStatus", com_pb)
        self.assertIn(".ComSignalType = COM_UINT8", com_pb)
        self.assertIn(".ComTransferProperty = COM_PENDING", com_pb)
        self.assertIn("static const Com_RxSignalType Com_RxSignalConfigData[]", com_pb)
        self.assertIn(".IpduRefIndex = COM_RXIPDU_RxCommand", com_pb)
        self.assertIn(".ComSignalType = COM_BOOLEAN", com_pb)
        self.assertIn("static const Com_TxIPduRunTimeStateType Com_TxIPduInitStateData[]", com_pb)
        self.assertIn("static const Com_RxIPduRunTimeStateType Com_RxIPduInitStateData[]", com_pb)
        self.assertIn("const Com_ConfigType Com_Config", com_pb)
        self.assertIn(".TxIPduPtr = Com_TxIPduConfigData", com_pb)
        self.assertIn(".RxIPduPtr = Com_RxIPduConfigData", com_pb)
        self.assertIn(".TxPduNum = 1u", com_pb)
        self.assertIn(".RxPduNum = 1u", com_pb)

    def test_com_post_build_generates_periodic_tx_mode_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(self.project(), out_dir)

            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn("static const Com_TxModePeriodType Com_TxModeTruePeriodData[]", com_pb)
        self.assertIn(".TxModeTimeOffset = 0u", com_pb)
        self.assertIn(".TxModeTimePeriod = 10u", com_pb)
        self.assertIn("static const Com_TxModeAndSignalFilterPtrType Com_TxModeAndSignalFilterConfig", com_pb)
        self.assertIn(".TxModeTruePeriod = Com_TxModeTruePeriodData", com_pb)
        self.assertIn(".TxModeAndSignalFilterPtr = &Com_TxModeAndSignalFilterConfig", com_pb)

    def test_com_post_build_uses_lsb_position_for_big_endian_signals(self):
        data = {
            "project": "BodyCan",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxDiag",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": 0x615,
                    "dlc": 8,
                    "signals": [
                        {
                            "name": "DiagNpdu",
                            "start_bit": 7,
                            "bit_length": 64,
                            "endianness": "big",
                            "type": "uint64",
                        }
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(project_from_dict(data), out_dir)

            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn(".SigLsbBytePos = 7u", com_pb)
        self.assertIn(".SignalPosInByte = 0u", com_pb)
        self.assertIn(".ComSignalByteLength = 8u", com_pb)

    def test_com_post_build_byte_length_covers_unaligned_little_endian_signal(self):
        data = {
            "project": "BodyCan",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": 0x123,
                    "dlc": 8,
                    "signals": [
                        {
                            "name": "UnalignedByte",
                            "start_bit": 4,
                            "bit_length": 8,
                            "endianness": "little",
                            "type": "uint8",
                        }
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(project_from_dict(data), out_dir)

            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")

        self.assertIn(".SigLsbBytePos = 0u", com_pb)
        self.assertIn(".SignalPosInByte = 4u", com_pb)
        self.assertIn(".ComSignalByteLength = 2u", com_pb)

    def test_com_period_uses_configured_main_function_time_base(self):
        data = {
            "project": "BodyCan",
            "com_main_tx_time_base_ms": 5,
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": 0x123,
                    "dlc": 8,
                    "cycle_time_ms": 10,
                    "signals": [
                        {
                            "name": "LampRequest",
                            "start_bit": 0,
                            "bit_length": 8,
                            "endianness": "little",
                            "type": "uint8",
                        }
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)

            generate_project(project_from_dict(data), out_dir)

            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        self.assertIn(".TxModeTimePeriod = 2u", com_pb)
        self.assertIn("ComMainTxTimeBase=5ms", report)
        self.assertIn("cycle_time_ms / com_main_tx_time_base_ms", report)

    def test_com_period_rejects_non_integral_main_function_ticks(self):
        data = {
            "project": "BodyCan",
            "com_main_tx_time_base_ms": 6,
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": 0x123,
                    "dlc": 8,
                    "cycle_time_ms": 10,
                    "signals": [
                        {
                            "name": "LampRequest",
                            "start_bit": 0,
                            "bit_length": 8,
                            "endianness": "little",
                            "type": "uint8",
                        }
                    ],
                }
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ConfigError, "cycle_time_ms 10ms cannot be represented"):
                generate_project(project_from_dict(data), Path(tmp))


class ExtendedCanIdGeneratorTests(unittest.TestCase):
    """Bug 1 回归：generator 必须按 pdu.can_id_type 输出 mask 与 CanIdType。"""

    def _extended_project(self):
        return project_from_dict(
            {
                "project": "ExtCanProject",
                "controllers": [
                    {"name": "CAN0", "controller_id": 0, "can_driver_id": 0, "hth": 0, "hrh": 1}
                ],
                "pdus": [
                    {
                        "name": "TxExt",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 0,
                        "can_id": 0x18FF1234,
                        "can_id_type": "extended",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "TxSig",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                                "transfer_property": "pending",
                            }
                        ],
                    },
                    {
                        "name": "RxExt",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 1,
                        "can_id": 0x18FF5678,
                        "can_id_type": "extended",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "RxSig",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                ],
            }
        )

    def _read(self, out_dir: Path, name: str) -> str:
        return (out_dir / name).read_text(encoding="utf-8")

    def test_extended_pdus_emit_29bit_mask_and_extended_type(self):
        project = self._extended_project()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            canif_pb = self._read(out_dir, "CanIf_PBcfg.c")
            canif_cfg = self._read(out_dir, "CanIf_Cfg.h")

        # Tx：mask 应为 29 位完整范围，type 应为 EXTENDED
        self.assertIn(".CanIfTxPduCanId = 0x18FF1234u,", canif_pb)
        self.assertIn(".CanIfTxPduCanIdMask = 0x1FFFFFFFu,", canif_pb)
        self.assertIn(".CanIfTxPduCanIdType = CANIF_TX_EXTENDED_CAN,", canif_pb)
        self.assertNotIn(".CanIfTxPduCanIdMask = 0x7FFu,", canif_pb)

        # Rx：CanIdMasked 必须保留完整 29 位 ID（不能被 0x7FF 截断到 0x678）
        self.assertIn(".CanIfRxPduCanIdMasked = 0x18FF5678u,", canif_pb)
        self.assertIn(".CanIfRxPduCanIdMask = 0x1FFFFFFFu,", canif_pb)
        self.assertIn(".CanIfRxPduCanIdType = CANIF_RX_EXTENDED_CAN", canif_pb)
        self.assertNotIn(".CanIfRxPduCanIdMasked = 0x678u,", canif_pb)

        # CanIf_Cfg.h 的 EXTENDED 支持宏应当根据输入开启
        self.assertIn("#define CANIF_TX_EXTENDED_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_EXTENDED_CAN_SUPPORT STD_ON", canif_cfg)

    def test_standard_only_project_keeps_11bit_mask_and_standard_macros(self):
        # 复用基础类的 standard 工程，确认 standard 路径未被破坏
        project = GeneratorTests().project()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            canif_pb = self._read(out_dir, "CanIf_PBcfg.c")
            canif_cfg = self._read(out_dir, "CanIf_Cfg.h")

        self.assertIn(".CanIfTxPduCanIdMask = 0x7FFu,", canif_pb)
        self.assertIn(".CanIfTxPduCanIdType = CANIF_TX_STANDARD_CAN,", canif_pb)
        self.assertIn(".CanIfRxPduCanIdMask = 0x7FFu,", canif_pb)
        self.assertIn(".CanIfRxPduCanIdType = CANIF_RX_STANDARD_CAN", canif_pb)
        self.assertIn("#define CANIF_TX_EXTENDED_CAN_SUPPORT STD_OFF", canif_cfg)
        self.assertIn("#define CANIF_RX_EXTENDED_CAN_SUPPORT STD_OFF", canif_cfg)
        self.assertIn("#define CANIF_TX_STANDARD_CAN_SUPPORT STD_ON", canif_cfg)
        self.assertIn("#define CANIF_RX_STANDARD_CAN_SUPPORT STD_ON", canif_cfg)


class HrhControllerRxPduRangeTests(unittest.TestCase):
    """Bug 5 回归：HRH 和 Controller 的 RxPdu/TxPdu 索引范围必须是子集而不是全集。"""

    def _multi_hrh_project(self):
        return project_from_dict(
            {
                "project": "MultiHrh",
                "controllers": [
                    {"name": "CAN0", "controller_id": 0, "can_driver_id": 0, "hth": 0, "hrh": 10}
                ],
                "pdus": [
                    {
                        "name": "Tx0",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 0,
                        "can_id": 0x100,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "TxSig",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                                "transfer_property": "pending",
                            }
                        ],
                    },
                    {
                        "name": "RxA",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 10,
                        "can_id": 0x200,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "Sa",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                    {
                        "name": "RxB",
                        "direction": "rx",
                        "controller": "CAN0",
                        "hardware_object": 11,
                        "can_id": 0x300,
                        "can_id_type": "standard",
                        "dlc": 8,
                        "signals": [
                            {
                                "name": "Sb",
                                "start_bit": 0,
                                "bit_length": 8,
                                "endianness": "little",
                                "type": "uint8",
                            }
                        ],
                    },
                ],
            }
        )

    def test_hrh_blocks_emit_subset_range_not_full_set(self):
        project = self._multi_hrh_project()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        # HRH 10 应只覆盖 RxA（index 0），HRH 11 应只覆盖 RxB（index 1）
        hrh_section_start = canif_pb.index("CanIf_HrhConfigData[]")
        hrh_section_end = canif_pb.index("};", hrh_section_start)
        hrh_section = canif_pb[hrh_section_start:hrh_section_end]

        self.assertIn(".CanObjectId = 10u,", hrh_section)
        self.assertIn(".CanObjectId = 11u,", hrh_section)
        # 子集范围：HRH 10 = [0,1)，HRH 11 = [1,2)
        self.assertIn(".RxPduIndexMin = 0u,", hrh_section)
        self.assertIn(".RxPduIndexMin = 1u,", hrh_section)
        self.assertIn(".RxPduIndexMaxExcluded = 1u,", hrh_section)
        self.assertIn(".RxPduIndexMaxExcluded = 2u,", hrh_section)

        # 不应该出现两个 HRH 都填全集 2u 的回归状况
        self.assertEqual(
            hrh_section.count(".RxPduIndexMaxExcluded = 2u,"),
            1,
            f"expect exactly one HRH covering up to index 2, got hrh block:\n{hrh_section}",
        )

    def test_controller_block_uses_subset_range_when_pdus_exist(self):
        project = self._multi_hrh_project()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)
            canif_pb = (out_dir / "CanIf_PBcfg.c").read_text(encoding="utf-8")

        ctrl_section_start = canif_pb.index("CanIf_CtrlPbConfigData")
        ctrl_section_end = canif_pb.index("};", ctrl_section_start)
        ctrl_section = canif_pb[ctrl_section_start:ctrl_section_end]

        # 单 controller 覆盖全部 2 个 Rx PDU 和 1 个 Tx PDU
        self.assertIn(".RxPduIndexMin = 0u,", ctrl_section)
        self.assertIn(".RxPduIndexMaxExcluded = 2u,", ctrl_section)
        self.assertIn(".TxPduIndexMin = 0u,", ctrl_section)
        self.assertIn(".TxPduIndexMaxExcluded = 1u,", ctrl_section)


if __name__ == "__main__":
    unittest.main()
