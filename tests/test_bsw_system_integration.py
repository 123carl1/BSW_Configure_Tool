import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class BswSystemIntegrationTests(unittest.TestCase):
    def project(self):
        return project_from_dict(
            {
                "project": "BswSystem",
                "com_main_tx_time_base_ms": 5,
                "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
                "pdus": [
                    {
                        "name": "TxStatus",
                        "direction": "tx",
                        "controller": "CAN0",
                        "hardware_object": 0,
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
                        "hardware_object": 1,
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

    def test_model_accepts_configured_ecum_sequences_and_wakeup_sources(self):
        data = self.project_dict()
        data["system"] = {
            "ecum": {
                "init_sequence": ["Det", "CanIf", "BswM", "PduR", "Com"],
                "shutdown_sequence": ["PduR", "CanIf"],
                "wakeup_sources": [
                    {
                        "source": "0x40",
                        "bswm_mode": "ECUM_WAKEUP",
                        "validation_timeout_ticks": 25,
                    }
                ],
            }
        }

        project = project_from_dict(data)

        self.assertEqual(project.system.ecum_init_sequence, ("Det", "CanIf", "BswM", "PduR", "Com"))
        self.assertEqual(project.system.ecum_shutdown_sequence, ("PduR", "CanIf"))
        self.assertEqual(project.system.ecum_wakeup_sources[0].wakeup_source, 0x40)
        self.assertEqual(project.system.ecum_wakeup_sources[0].bswm_mode, "ECUM_WAKEUP")
        self.assertEqual(project.system.ecum_wakeup_sources[0].validation_timeout_ticks, 25)

    def test_model_rejects_unknown_ecum_sequence_stage(self):
        data = self.project_dict()
        data["system"] = {"ecum": {"init_sequence": ["Det", "UnknownStage"]}}

        with self.assertRaisesRegex(ConfigError, "unknown EcuM init stage"):
            project_from_dict(data)

    def test_model_accepts_configured_bswm_action_lists_and_mode_rules(self):
        data = self.project_dict()
        data["system"] = {
            "bswm": {
                "action_lists": [
                    {"name": "Startup", "actions": ["InitCommunication"]},
                    {"name": "DiagRun", "actions": ["InitCommunication", "EnableCommunication"]},
                    {"name": "Wakeup", "actions": ["ValidateWakeup"]},
                    {"name": "Shutdown", "actions": ["PrepareShutdown"]},
                ],
                "mode_rules": [
                    {"requested_mode": "ECUM_STARTUP", "action_list": "Startup", "priority": 10},
                    {"requested_mode": "ECUM_RUN", "action_list": "Shutdown", "priority": 5},
                    {"requested_mode": "ECUM_RUN", "action_list": "DiagRun", "priority": 80},
                    {"requested_mode": "ECUM_WAKEUP", "action_list": "Wakeup", "priority": 30},
                    {"requested_mode": "ECUM_SHUTDOWN", "action_list": "Shutdown", "priority": 90},
                ],
            }
        }

        project = project_from_dict(data)

        self.assertEqual(project.system.bswm_action_lists[1].name, "DiagRun")
        self.assertEqual(project.system.bswm_action_lists[1].actions, ("InitCommunication", "EnableCommunication"))
        self.assertEqual(project.system.bswm_mode_rules[2].requested_mode, "ECUM_RUN")
        self.assertEqual(project.system.bswm_mode_rules[2].action_list, "DiagRun")
        self.assertEqual(project.system.bswm_mode_rules[2].priority, 80)

    def test_model_rejects_bswm_rule_unknown_action_list(self):
        data = self.project_dict()
        data["system"] = {
            "bswm": {
                "action_lists": [{"name": "Startup", "actions": ["InitCommunication"]}],
                "mode_rules": [{"requested_mode": "ECUM_RUN", "action_list": "Missing", "priority": 1}],
            }
        }

        with self.assertRaisesRegex(ConfigError, "references unknown BswM action_list"):
            project_from_dict(data)

    def test_generator_emits_configured_bswm_action_lists_and_mode_rules(self):
        data = self.project_dict()
        data["system"] = {
            "bswm": {
                "action_lists": [
                    {"name": "Startup", "actions": ["InitCommunication"]},
                    {"name": "DiagRun", "actions": ["InitCommunication", "EnableCommunication"]},
                    {"name": "Wakeup", "actions": ["ValidateWakeup"]},
                    {"name": "Shutdown", "actions": ["PrepareShutdown"]},
                ],
                "mode_rules": [
                    {"requested_mode": "ECUM_STARTUP", "action_list": "Startup", "priority": 10},
                    {"requested_mode": "ECUM_RUN", "action_list": "Shutdown", "priority": 5},
                    {"requested_mode": "ECUM_RUN", "action_list": "DiagRun", "priority": 80},
                    {"requested_mode": "ECUM_WAKEUP", "action_list": "Wakeup", "priority": 30},
                    {"requested_mode": "ECUM_SHUTDOWN", "action_list": "Shutdown", "priority": 90},
                ],
            }
        }
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)

            bswm_cfg = (out_dir / "BswM_Cfg.h").read_text(encoding="utf-8")
            bswm_lcfg = (out_dir / "BswM_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define BSWM_ACTION_LIST_DIAG_RUN 1u", bswm_cfg)
        self.assertIn("#define BSWM_ACTION_LIST_COUNT 4u", bswm_cfg)
        self.assertIn("#define BSWM_ACTION_LIST_ITEM_COUNT 5u", bswm_cfg)
        self.assertIn("#define BSWM_MODE_RULE_COUNT 5u", bswm_cfg)
        self.assertIn(
            "{.ActionListId = BSWM_ACTION_LIST_DIAG_RUN, .FirstItemIndex = 1u, .ItemCount = 2u",
            bswm_lcfg,
        )
        self.assertIn(
            ".RequestedMode = BSWM_MODE_ECUM_RUN, .ActionListId = BSWM_ACTION_LIST_DIAG_RUN, .Priority = 80u",
            bswm_lcfg,
        )

    def test_generator_emits_configured_ecum_sequences_and_wakeup_sources(self):
        data = self.project_dict()
        data["system"] = {
            "ecum": {
                "init_sequence": ["Det", "CanIf", "BswM", "PduR", "Com"],
                "shutdown_sequence": ["PduR", "CanIf"],
                "wakeup_sources": [
                    {
                        "source": "0x40",
                        "bswm_mode": "ECUM_WAKEUP",
                        "validation_timeout_ticks": 25,
                    }
                ],
            }
        }
        project = project_from_dict(data)

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            generate_project(project, out_dir)

            ecum_cfg = (out_dir / "EcuM_Cfg.h").read_text(encoding="utf-8")
            ecum_lcfg = (out_dir / "EcuM_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define ECUM_INIT_STAGE_COUNT 5u", ecum_cfg)
        self.assertIn("#define ECUM_SHUTDOWN_STAGE_COUNT 2u", ecum_cfg)
        self.assertIn("#define ECUM_WAKEUP_SOURCE_COUNT 1u", ecum_cfg)
        self.assertLess(ecum_lcfg.index('{ECUM_INIT_STAGE_DET, "Det_Init"}'), ecum_lcfg.index('{ECUM_INIT_STAGE_CANIF, "CanIf_Init"}'))
        self.assertLess(ecum_lcfg.index('{ECUM_INIT_STAGE_CANIF, "CanIf_Init"}'), ecum_lcfg.index('{ECUM_INIT_STAGE_BSWM, "BswM_Init"}'))
        self.assertIn('{ECUM_SHUTDOWN_STAGE_PDUR, "PduR_DeInit"}', ecum_lcfg)
        self.assertIn('{ECUM_SHUTDOWN_STAGE_CANIF, "CanIf_DeInit"}', ecum_lcfg)
        self.assertIn("{0x40u, BSWM_MODE_ECUM_WAKEUP, 25u}", ecum_lcfg)

    def test_generates_ecum_bswm_schm_os_boundary_configs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            files = generate_project(self.project(), out_dir)
            names = {path.name for path in files}

            for expected in (
                "Os_Cfg.h",
                "Os_Cfg.c",
                "SchM_Cfg.h",
                "SchM_Cfg.c",
                "EcuM_Cfg.h",
                "EcuM_Lcfg.h",
                "EcuM_Lcfg.c",
                "EcuM.h",
                "EcuM.c",
                "BswM_Cfg.h",
                "BswM_Lcfg.h",
                "BswM_Lcfg.c",
                "BswM.h",
                "BswM.c",
                "Bsw_System.h",
                "Bsw_System.c",
                "Det_Lcfg.h",
                "Det_Lcfg.c",
            ):
                self.assertIn(expected, names)

            os_cfg = (out_dir / "Os_Cfg.h").read_text(encoding="utf-8")
            os_lcfg = (out_dir / "Os_Cfg.c").read_text(encoding="utf-8")
            schm_cfg = (out_dir / "SchM_Cfg.c").read_text(encoding="utf-8")
            ecum_lcfg = (out_dir / "EcuM_Lcfg.c").read_text(encoding="utf-8")
            ecum_h = (out_dir / "EcuM.h").read_text(encoding="utf-8")
            ecum_c = (out_dir / "EcuM.c").read_text(encoding="utf-8")
            bswm_cfg = (out_dir / "BswM_Cfg.h").read_text(encoding="utf-8")
            bswm_h = (out_dir / "BswM.h").read_text(encoding="utf-8")
            bswm_c = (out_dir / "BswM.c").read_text(encoding="utf-8")
            bswm_lcfg_h = (out_dir / "BswM_Lcfg.h").read_text(encoding="utf-8")
            bswm_lcfg = (out_dir / "BswM_Lcfg.c").read_text(encoding="utf-8")
            bsw_system_h = (out_dir / "Bsw_System.h").read_text(encoding="utf-8")
            bsw_system = (out_dir / "Bsw_System.c").read_text(encoding="utf-8")
            det_cfg = (out_dir / "Det_Cfg.h").read_text(encoding="utf-8")
            det_lcfg_h = (out_dir / "Det_Lcfg.h").read_text(encoding="utf-8")
            det_lcfg = (out_dir / "Det_Lcfg.c").read_text(encoding="utf-8")

        self.assertIn("#define OS_TASK_BSW_MAINFUNCTION_PERIOD_MS 5u", os_cfg)
        self.assertIn("#define OS_BSW_TASK_COUNT 1u", os_cfg)
        self.assertIn("#define OS_ALARM_BSW_MAINFUNCTION 0u", os_cfg)
        self.assertIn("Os_BswTaskScheduleConfigType", os_cfg)
        self.assertIn("Os_BswTaskSchedule[OS_BSW_TASK_COUNT]", os_lcfg)
        self.assertIn(".TaskId = OS_TASK_BSW_MAINFUNCTION", os_lcfg)
        self.assertIn(".AlarmId = OS_ALARM_BSW_MAINFUNCTION", os_lcfg)
        self.assertIn("SuspendAllInterrupts();", schm_cfg)
        self.assertIn("ResumeAllInterrupts();", schm_cfg)
        self.assertLess(ecum_lcfg.index("ECUM_INIT_STAGE_DET"), ecum_lcfg.index("ECUM_INIT_STAGE_BSWM"))
        self.assertLess(ecum_lcfg.index("ECUM_INIT_STAGE_BSWM"), ecum_lcfg.index("ECUM_INIT_STAGE_CANIF"))
        self.assertIn("EcuM_BswMainFunctionSchedule", ecum_lcfg)
        self.assertIn("void EcuM_ClearWakeupValidation(void);", ecum_h)
        self.assertIn("void EcuM_StartWakeupValidation(uint32 wakeupSource, uint16 validationTicks);", ecum_h)
        self.assertIn("Std_ReturnType EcuM_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr);", ecum_h)
        self.assertIn("void EcuM_MainFunction(void);", ecum_h)
        self.assertIn("Std_ReturnType EcuM_GetMainFunctionCount(uint16* countPtr);", ecum_h)
        self.assertIn("void EcuM_Init(void);", ecum_h)
        self.assertIn("void EcuM_Shutdown(void);", ecum_h)
        self.assertIn("Std_ReturnType EcuM_RequestReset(uint8 resetType);", ecum_h)
        self.assertIn("Std_ReturnType EcuM_GetResetRequest(boolean* requestedPtr, uint8* resetTypePtr);", ecum_h)
        self.assertIn("Std_ReturnType EcuM_GetState(uint8* statePtr);", ecum_h)
        self.assertIn("static uint8 EcuM_State = ECUM_STATE_UNINIT;", ecum_c)
        self.assertIn("static uint32 EcuM_WakeupValidationSource;", ecum_c)
        self.assertIn("static uint16 EcuM_WakeupValidationTicks;", ecum_c)
        self.assertIn("static uint16 EcuM_MainFunctionCallCount;", ecum_c)
        self.assertIn("static boolean EcuM_ResetRequested;", ecum_c)
        self.assertIn("static uint8 EcuM_ResetType = ECUM_RESET_TYPE_NONE;", ecum_c)
        self.assertIn("void EcuM_Init(void)", ecum_c)
        self.assertIn("void EcuM_Shutdown(void)", ecum_c)
        self.assertIn("Std_ReturnType EcuM_RequestReset(uint8 resetType)", ecum_c)
        self.assertIn("Std_ReturnType EcuM_GetResetRequest(boolean* requestedPtr, uint8* resetTypePtr)", ecum_c)
        self.assertIn("EcuM_State = ECUM_STATE_STARTUP;", ecum_c)
        self.assertIn("EcuM_State = ECUM_STATE_RUN;", ecum_c)
        self.assertIn("EcuM_State = ECUM_STATE_SHUTDOWN;", ecum_c)
        self.assertIn("void EcuM_StartWakeupValidation(uint32 wakeupSource, uint16 validationTicks)", ecum_c)
        self.assertIn("void EcuM_MainFunction(void)", ecum_c)
        self.assertIn("EcuM_MainFunctionCallCount++;", ecum_c)
        self.assertIn("EcuM_WakeupValidationTicks--;", ecum_c)
        self.assertIn("BSWM_ACTION_ENABLE_COMMUNICATION", bswm_lcfg)
        self.assertIn("BSWM_ACTION_PREPARE_SHUTDOWN", bswm_lcfg)
        self.assertIn("static uint8 SchM_BswSystemExclusiveAreaDepth;", schm_cfg)
        self.assertIn("Std_ReturnType SchM_GetBswSystemExclusiveAreaDepth(uint8* depthPtr)", schm_cfg)
        self.assertIn("Std_ReturnType SchM_CheckBswSystemExclusiveAreaBalanced(void)", schm_cfg)
        self.assertIn("Det_ReportError(DET_MODULE_ID_SCHM", schm_cfg)
        self.assertIn("if (SchM_BswSystemExclusiveAreaDepth == 0u) {", schm_cfg)
        self.assertIn("BswM_ActionListType", bswm_lcfg)
        self.assertIn("BswM_ActionLists[BSWM_ACTION_LIST_COUNT]", bswm_lcfg)
        self.assertIn("BswM_ActionListItemType", bswm_lcfg)
        self.assertIn("BswM_ActionListItems[BSWM_ACTION_LIST_ITEM_COUNT]", bswm_lcfg)
        self.assertIn("BSWM_ACTION_LIST_RUN", bswm_lcfg)
        self.assertIn(".ActionListId = BSWM_ACTION_LIST_RUN", bswm_lcfg)
        self.assertIn(".Priority = 30u", bswm_lcfg)
        self.assertIn(".ActionListId = BSWM_ACTION_LIST_SHUTDOWN, .Priority = 1u", bswm_lcfg)
        self.assertIn(".FirstItemIndex = 0u", bswm_lcfg)
        self.assertIn(".ItemCount = 2u", bswm_lcfg)
        self.assertIn("typedef struct BswM_ConfigTypeTag", bswm_lcfg_h)
        self.assertIn("extern const BswM_ConfigType BswM_Config;", bswm_lcfg_h)
        self.assertIn("const BswM_ConfigType BswM_Config", bswm_lcfg)
        self.assertIn("void BswM_Init(const BswM_ConfigType* configPtr);", bswm_h)
        self.assertIn("void BswM_MainFunction(void);", bswm_h)
        self.assertIn("Std_ReturnType BswM_IsInitialized(boolean* initializedPtr);", bswm_h)
        self.assertIn("Std_ReturnType BswM_GetMainFunctionCount(uint16* countPtr);", bswm_h)
        self.assertIn("Std_ReturnType BswM_EvaluateEcuMMode(uint8 requestedMode, uint8* actionPtr);", bswm_h)
        self.assertIn("Std_ReturnType BswM_GetLastExecutedAction(uint8* actionListPtr, uint8* actionPtr);", bswm_h)
        self.assertIn(
            "Std_ReturnType BswM_GetActionState(boolean* communicationInitializedPtr, boolean* communicationEnabledPtr, boolean* wakeupValidatedPtr, boolean* shutdownPreparedPtr);",
            bswm_h,
        )
        self.assertIn(
            "Std_ReturnType BswM_GetExecutedActionHistory(uint8* countPtr, uint8* actionsPtr, uint8 maxActions);",
            bswm_h,
        )
        self.assertIn(
            "Std_ReturnType BswM_GetExecutedActionListHistory(uint8* countPtr, uint8* actionListsPtr, uint8 maxActionLists);",
            bswm_h,
        )
        self.assertIn("static const BswM_ConfigType* BswM_ActiveConfigPtr = &BswM_Config;", bswm_c)
        self.assertIn("BswM_ActiveConfigPtr = configPtr;", bswm_c)
        self.assertIn("BswM_MainFunctionCallCount++;", bswm_c)
        self.assertIn("static uint8 BswM_ExecutedActionListHistory[BSWM_ACTION_LIST_HISTORY_CAPACITY];", bswm_c)
        self.assertIn("static boolean BswM_CommunicationInitialized;", bswm_c)
        self.assertIn("static boolean BswM_CommunicationEnabled;", bswm_c)
        self.assertIn("static boolean BswM_WakeupValidated;", bswm_c)
        self.assertIn("static boolean BswM_ShutdownPrepared;", bswm_c)
        self.assertIn("static Std_ReturnType BswM_ApplyAction(uint8 action);", bswm_c)
        self.assertIn("if (BswM_ApplyAction(lastAction) != E_OK)", bswm_c)
        self.assertIn("case BSWM_ACTION_INIT_COMMUNICATION:", bswm_c)
        self.assertIn("case BSWM_ACTION_ENABLE_COMMUNICATION:", bswm_c)
        self.assertIn("case BSWM_ACTION_VALIDATE_WAKEUP:", bswm_c)
        self.assertIn("case BSWM_ACTION_PREPARE_SHUTDOWN:", bswm_c)
        self.assertIn("Std_ReturnType BswM_GetActionState", bswm_c)
        self.assertIn("Std_ReturnType BswM_GetExecutedActionListHistory", bswm_c)
        self.assertIn("static Std_ReturnType BswM_ExecuteActionList(uint8 actionListId, uint8* actionPtr);", bswm_c)
        self.assertIn("BswM_ActiveConfigPtr->ModeRules[index].ActionListId", bswm_c)
        self.assertIn("BswM_ActiveConfigPtr->ModeRules[index].Priority", bswm_c)
        self.assertIn("selectedPriority", bswm_c)
        self.assertIn("BswM_ExecuteActionList(selectedActionList, actionPtr)", bswm_c)
        self.assertIn("static void BswM_ReportUnhandledMode(void);", bswm_c)
        self.assertIn("static void BswM_ReportInvalidActionList(void);", bswm_c)
        self.assertIn("static void BswM_ReportInvalidAction(void);", bswm_c)
        self.assertIn("BswM_ReportInvalidActionList();", bswm_c)
        self.assertIn("BswM_ReportInvalidAction();", bswm_c)
        self.assertIn("BSWM_E_INVALID_ACTION_LIST", bswm_c)
        self.assertIn("BSWM_E_INVALID_ACTION", bswm_c)
        self.assertIn("Det_ReportError(DET_MODULE_ID_BSWM", bswm_c)
        self.assertIn("void Bsw_System_Init(void);", bsw_system_h)
        self.assertIn("void Bsw_System_MainFunctionTick(uint16 elapsedMs);", bsw_system_h)
        self.assertIn("void Bsw_System_OsTick(uint16 elapsedMs);", bsw_system_h)
        self.assertIn("#define BSW_SYSTEM_STATE_UNINIT 0u", bsw_system_h)
        self.assertIn("#define BSW_SYSTEM_STATE_RUN 2u", bsw_system_h)
        self.assertIn("Std_ReturnType Bsw_System_GetState(uint8* statePtr);", bsw_system_h)
        self.assertIn("Std_ReturnType Bsw_System_RunOsTask(uint8 taskId);", bsw_system_h)
        self.assertIn(
            "Std_ReturnType Bsw_System_GetWakeupValidation(uint32* wakeupSourcePtr, uint16* ticksRemainingPtr);",
            bsw_system_h,
        )
        self.assertNotIn("Std_ReturnType BswM_EvaluateEcuMMode(uint8 requestedMode, uint8* actionPtr);", bsw_system_h)
        self.assertIn("#define BSWM_ACTION_LIST_HISTORY_CAPACITY", bswm_cfg)
        self.assertIn("static uint8 Bsw_SystemState = BSW_SYSTEM_STATE_UNINIT;", bsw_system)
        self.assertIn('#include "BswM.h"', bsw_system)
        self.assertIn('#include "EcuM.h"', bsw_system)
        self.assertIn("EcuM_ClearWakeupValidation();", bsw_system)
        self.assertNotIn("static uint8 BswM_ExecutedActionListHistory", bsw_system)
        self.assertNotIn("static boolean BswM_CommunicationInitialized;", bsw_system)
        self.assertNotIn("static boolean BswM_CommunicationEnabled;", bsw_system)
        self.assertNotIn("static Std_ReturnType BswM_ApplyAction(uint8 action);", bsw_system)
        self.assertNotIn("Std_ReturnType BswM_GetActionState", bsw_system)
        self.assertNotIn("Std_ReturnType BswM_GetExecutedActionListHistory", bsw_system)
        self.assertIn("Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_SHUTDOWN);", bsw_system)
        self.assertIn("Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_MAINFUNCTION_TICK);", bsw_system)
        self.assertIn("Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_OS_TICK);", bsw_system)
        self.assertIn("#define BSW_SYSTEM_E_UNKNOWN_OS_TASK 0x03u", det_lcfg_h)
        self.assertIn('"ECUM_RUN_OS_TASK_UNKNOWN_TASK"', det_lcfg)
        self.assertIn("static void Bsw_SystemReportUnknownOsTask(void);", bsw_system)
        self.assertIn("Bsw_SystemReportUnknownOsTask();", bsw_system)
        self.assertNotIn("BswM_ActionLists[index].FirstItemIndex", bsw_system)
        self.assertNotIn("BswM_ActionListItems[itemIndex].Action", bsw_system)
        self.assertIn('#include "SchM_Cfg.h"', bsw_system)
        self.assertIn("SchM_Enter_BswSystem_ExclusiveArea();", bsw_system)
        self.assertIn("SchM_Exit_BswSystem_ExclusiveArea();", bsw_system)
        self.assertNotIn("static Std_ReturnType BswM_ExecuteActionList(uint8 actionListId, uint8* actionPtr);", bsw_system)
        self.assertNotIn("BswM_ModeRules[index].ActionListId", bsw_system)
        self.assertNotIn("BswM_ExecuteActionList(selectedActionList, actionPtr)", bsw_system)
        self.assertNotIn("static void BswM_ReportUnhandledMode(void);", bsw_system)
        self.assertNotIn("static void BswM_ReportInvalidActionList(void);", bsw_system)
        self.assertNotIn("Det_ReportError(DET_MODULE_ID_BSWM", bsw_system)
        self.assertIn("Bsw_SystemReportInvalidState(BSW_SYSTEM_API_ID_VALIDATE_WAKEUP);", bsw_system)
        self.assertIn("if (Bsw_SystemEvaluateWakeup(wakeupSource, &action) != E_OK)", bsw_system)
        self.assertIn("EcuM_StartWakeupValidation(", bsw_system)
        self.assertIn("EcuM_WakeupSources[index].ValidationTimeoutTicks);", bsw_system)
        self.assertIn("return EcuM_GetWakeupValidation(wakeupSourcePtr, ticksRemainingPtr);", bsw_system)
        self.assertIn("EcuM_MainFunction();", bsw_system)
        self.assertIn("static uint16 Bsw_SystemMainFunctionElapsed[ECUM_BSW_MAINFUNCTION_COUNT];", bsw_system)
        self.assertIn("static const Bsw_SystemMainFunctionType Bsw_SystemMainFunctionHandlers[OS_BSW_MAINFUNCTION_COUNT]", bsw_system)
        self.assertIn("EcuM_BswMainFunctionSchedule[index].FunctionId", bsw_system)
        self.assertIn("EcuM_BswMainFunctionSchedule[index].PeriodMs", bsw_system)
        self.assertIn("Bsw_SystemMainFunctionHandlers[functionId]();", bsw_system)
        self.assertNotIn("typedef struct Bsw_SystemScheduleRuntimeTypeTag", bsw_system)
        self.assertNotIn("Bsw_SystemSchedule[]", bsw_system)
        self.assertNotIn("legacy stage helpers kept for reference", bsw_system)
        self.assertNotIn("CanIf_Init(NULL_PTR)", bsw_system)
        self.assertNotIn("PduR_Init(NULL_PTR)", bsw_system)
        self.assertNotIn("Com_Init(NULL_PTR)", bsw_system)
        self.assertNotIn("static void Bsw_SystemUpdateWakeupValidation(void);", bsw_system)
        self.assertIn("static void Bsw_SystemDispatchDueMainFunctions(uint16 elapsedMs);", bsw_system)
        self.assertIn("Bsw_SystemDispatchDueMainFunctions(OS_TASK_BSW_MAINFUNCTION_PERIOD_MS);", bsw_system)
        self.assertIn("static boolean Bsw_SystemShouldShutdownForReset(void);", bsw_system)
        self.assertIn("EcuM_GetResetRequest(&resetRequested, &resetType)", bsw_system)
        self.assertIn("Bsw_SystemShouldShutdownForReset() == TRUE", bsw_system)
        self.assertIn("static Std_ReturnType Bsw_SystemEvaluateWakeup(uint32 wakeupSource, uint8* actionPtr);", bsw_system)
        self.assertNotIn("static void Bsw_SystemExecuteInitStage(uint8 stage);", bsw_system)
        self.assertNotIn("static void Bsw_SystemExecuteShutdownStage(uint8 stage);", bsw_system)
        self.assertIn("static void EcuM_ExecuteInitStage(uint8 stage);", ecum_c)
        self.assertIn("static void EcuM_ExecuteShutdownStage(uint8 stage);", ecum_c)
        self.assertIn("EcuM_ExecuteInitStage(EcuM_BswInitSequence[index].Stage);", ecum_c)
        self.assertIn("EcuM_ExecuteShutdownStage(EcuM_BswShutdownSequence[index].Stage);", ecum_c)
        self.assertIn("extern const CanIf_ConfigType CanIf_Config;", ecum_c)
        self.assertIn("extern const PduR_PBConfigType PduR_Config;", ecum_c)
        self.assertIn("extern const Com_ConfigType Com_Config;", ecum_c)
        self.assertIn("CanIf_Init(&CanIf_Config);", ecum_c)
        self.assertIn("PduR_Init(&PduR_Config);", ecum_c)
        self.assertIn("Com_Init(&Com_Config);", ecum_c)
        self.assertNotIn("CanIf_Init(NULL_PTR)", ecum_c)
        self.assertNotIn("PduR_Init(NULL_PTR)", ecum_c)
        self.assertNotIn("Com_Init(NULL_PTR)", ecum_c)
        self.assertIn("Bsw_System_RunOsTask(Os_BswTaskSchedule[index].TaskId);", bsw_system)
        self.assertIn("case OS_TASK_BSW_MAINFUNCTION:", bsw_system)
        self.assertIn("EcuM_WakeupSources[index].WakeupSource", bsw_system)
        self.assertIn("EcuM_WakeupSources[index].BswMMode", bsw_system)
        self.assertIn("Det_Init(&Det_Config);", ecum_c)
        self.assertIn("BswM_Init(&BswM_Config);", ecum_c)
        self.assertIn("EcuM_Init();", bsw_system)
        self.assertIn("EcuM_Shutdown();", bsw_system)
        self.assertIn("BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_STARTUP, &action);", bsw_system)
        self.assertIn("BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_RUN", bsw_system)
        self.assertLess(
            bsw_system.index("BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_STARTUP, &action);"),
            bsw_system.index("EcuM_Init();"),
        )
        self.assertLess(
            bsw_system.index("EcuM_Init();"),
            bsw_system.index("BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_RUN, &action);"),
        )
        self.assertLess(
            bsw_system.index("BswM_EvaluateEcuMMode(BSWM_MODE_ECUM_SHUTDOWN, &action);"),
            bsw_system.index("EcuM_Shutdown();"),
        )
        self.assertIn("Bsw_System_MainFunctionTick", bsw_system)
        self.assertIn("typedef struct Det_EventConfigTypeTag", det_cfg)
        self.assertIn("const Det_EventConfigType* EventConfigs;", det_cfg)
        self.assertIn("uint8 EventCount;", det_cfg)
        self.assertIn("Det_EventConfigs", det_lcfg)
        self.assertIn("#define DET_EVENT_COUNT 12u", det_lcfg_h)
        self.assertIn("#define BSWM_E_INVALID_ACTION_LIST 0x02u", det_lcfg_h)
        self.assertIn("#define BSWM_E_INVALID_ACTION 0x03u", det_lcfg_h)
        self.assertIn('BSWM_E_INVALID_ACTION_LIST, "BSWM_INVALID_ACTION_LIST"', det_lcfg)
        self.assertIn('BSWM_E_INVALID_ACTION, "BSWM_INVALID_ACTION"', det_lcfg)
        self.assertIn("const Det_ConfigType Det_Config", det_lcfg)
        self.assertIn(".EventConfigs = Det_EventConfigs", det_lcfg)
        self.assertIn(".EventCount = DET_EVENT_COUNT", det_lcfg)
        self.assertIn("Det_ErrorRecordType", det_lcfg)
        self.assertIn("void Det_Init(const Det_ConfigType* configPtr);", det_lcfg_h)
        self.assertIn("Std_ReturnType Det_IsInitialized(boolean* initializedPtr);", det_lcfg_h)
        self.assertIn("static boolean Det_Initialized = FALSE;", det_lcfg)
        self.assertIn("static const Det_ConfigType* Det_ActiveConfigPtr = &Det_Config;", det_lcfg)
        self.assertIn("void Det_Init(const Det_ConfigType* configPtr)", det_lcfg)
        self.assertIn("Det_ActiveConfigPtr = configPtr;", det_lcfg)
        self.assertIn("Std_ReturnType Det_IsInitialized(boolean* initializedPtr)", det_lcfg)
        self.assertIn("Std_ReturnType Det_ReportError", det_lcfg)
        self.assertIn("Std_ReturnType Det_GetLastError", det_lcfg)
        self.assertIn("Det_ActiveConfigPtr->EventConfigs[index].ModuleId", det_lcfg)

    def test_bsw_system_host_smoke_verifies_sequence_arbitration_and_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "bsw_system.json"
            generated = root / "generated"
            verify_out = root / "verify"
            config.write_text(json.dumps(self.project_dict(), indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

            verify_result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_bsw_system_smoke.ps1",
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
            combined = verify_result.stderr + verify_result.stdout
            self.assertEqual(verify_result.returncode, 0, combined)
            self.assertNotIn("warning:", combined.lower())
            audit = json.loads((verify_out / "bsw_system_smoke_audit.json").read_text(encoding="utf-8"))
            passed = {item["id"] for item in audit["success_criteria"] if item["status"] == "pass"}
            self.assertIn("ecum_init_shutdown_wakeup_order", passed)
            self.assertIn("bswm_mode_arbitration", passed)
            self.assertIn("bswm_generated_runtime_init", passed)
            self.assertIn("bswm_priority_arbitration", passed)
            self.assertIn("bswm_unhandled_mode_det_report", passed)
            self.assertIn("bswm_invalid_action_det_report", passed)
            self.assertIn("bswm_action_list_execution", passed)
            self.assertIn("bswm_action_side_effects", passed)
            self.assertIn("bswm_ordered_action_list_items", passed)
            self.assertIn("bswm_multi_action_sequence_execution", passed)
            self.assertIn("schm_os_critical_section", passed)
            self.assertIn("schm_nested_exclusive_area", passed)
            self.assertIn("schm_unbalanced_exit_det_report", passed)
            self.assertIn("schm_mainfunction_exclusive_area", passed)
            self.assertIn("schm_os_task_frame_exclusive_area", passed)
            self.assertIn("schm_runtime_guard", passed)
            self.assertIn("det_event_config", passed)
            self.assertIn("det_config_driven_report_error", passed)
            self.assertIn("det_generated_init_state", passed)
            self.assertIn("det_report_error_configured_event", passed)
            self.assertIn("os_mainfunction_schedule", passed)
            self.assertIn("os_task_alarm_table", passed)
            self.assertIn("bsw_system_os_task_dispatch", passed)
            self.assertIn("bsw_system_init_call_path", passed)
            self.assertIn("ecum_init_generated_config_pointers", passed)
            self.assertIn("ecum_init_comm_config_pointers_source", passed)
            self.assertIn("bsw_system_shutdown_call_path", passed)
            self.assertIn("ecum_init_sequence_table_driven", passed)
            self.assertIn("ecum_shutdown_sequence_table_driven", passed)
            self.assertIn("ecum_wakeup_sequence_table_driven", passed)
            self.assertIn("ecum_wakeup_validation_timeout_runtime", passed)
            self.assertIn("bswm_generated_arbitration_api", passed)
            self.assertIn("bswm_priority_arbitration_source", passed)
            self.assertIn("bswm_invalid_action_det_source", passed)
            self.assertIn("ecum_validate_wakeup_invalid_source_det_report", passed)
            self.assertIn("bsw_system_mainfunction_tick_runtime", passed)
            self.assertIn("bsw_system_mainfunction_tick_catchup", passed)
            self.assertIn("bsw_system_mainfunction_tick_remainder", passed)
            self.assertIn("bsw_system_mainfunction_schedule_source", passed)
            self.assertIn("bsw_system_os_tick_catchup", passed)
            self.assertIn("ecum_state_transition_runtime", passed)
            self.assertIn("ecum_wakeup_validation_cleared_on_shutdown", passed)
            self.assertIn("ecum_invalid_state_det_report", passed)
            self.assertIn("ecum_preinit_mainfunction_blocked", passed)
            self.assertIn("ecum_preinit_os_tick_blocked", passed)
            self.assertIn("ecum_runtime_state_guard", passed)

    def test_bsw_system_host_smoke_derives_schedule_without_com_tx_pdu(self):
        data = json.loads(Path("examples/security_routine_dcm.json").read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "diagnostics_only_bsw_system.json"
            generated = root / "generated"
            verify_out = root / "verify"
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

            verify_result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_bsw_system_smoke.ps1",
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
            combined = verify_result.stderr + verify_result.stdout
            self.assertEqual(verify_result.returncode, 0, combined)
            audit = json.loads((verify_out / "bsw_system_smoke_audit.json").read_text(encoding="utf-8"))
            passed = {item["id"] for item in audit["success_criteria"] if item["status"] == "pass"}
            self.assertIn("os_mainfunction_schedule", passed)
            self.assertIn("bsw_system_mainfunction_tick_runtime", passed)
            self.assertIn("bsw_system_os_task_dispatch", passed)

    def test_bsw_system_host_smoke_accepts_zero_wakeup_validation_timeout(self):
        data = self.project_dict()
        data["system"] = {
            "ecum": {
                "wakeup_sources": [
                    {
                        "source": "0x40",
                        "bswm_mode": "ECUM_WAKEUP",
                        "validation_timeout_ticks": 0,
                    }
                ]
            }
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "bsw_system_zero_wakeup_timeout.json"
            generated = root / "generated"
            verify_out = root / "verify"
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

            verify_result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_bsw_system_smoke.ps1",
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
            combined = verify_result.stderr + verify_result.stdout
            self.assertEqual(verify_result.returncode, 0, combined)
            audit = json.loads((verify_out / "bsw_system_smoke_audit.json").read_text(encoding="utf-8"))
            passed = {item["id"] for item in audit["success_criteria"] if item["status"] == "pass"}
            self.assertIn("ecum_startup_mode_before_init_sequence", passed)
            self.assertIn("ecum_shutdown_mode_before_shutdown_sequence", passed)
            self.assertIn("ecum_wakeup_validation_timeout_runtime", passed)

    def test_bsw_system_host_smoke_uses_configured_bswm_tables(self):
        data = self.project_dict()
        data["system"] = {
            "bswm": {
                "action_lists": [
                    {"name": "Startup", "actions": ["InitCommunication"]},
                    {"name": "DiagRun", "actions": ["InitCommunication", "EnableCommunication"]},
                    {"name": "Wakeup", "actions": ["ValidateWakeup"]},
                    {"name": "Shutdown", "actions": ["PrepareShutdown"]},
                ],
                "mode_rules": [
                    {"requested_mode": "ECUM_STARTUP", "action_list": "Startup", "priority": 10},
                    {"requested_mode": "ECUM_RUN", "action_list": "Shutdown", "priority": 5},
                    {"requested_mode": "ECUM_RUN", "action_list": "DiagRun", "priority": 80},
                    {"requested_mode": "ECUM_WAKEUP", "action_list": "Wakeup", "priority": 30},
                    {"requested_mode": "ECUM_SHUTDOWN", "action_list": "Shutdown", "priority": 90},
                ],
            }
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "bsw_system_custom_bswm.json"
            generated = root / "generated"
            verify_out = root / "verify"
            config.write_text(json.dumps(data, indent=2), encoding="utf-8")

            generate_result = subprocess.run(
                ["python", "-m", "bsw_config_tool", "generate", str(config), "--out", str(generated)],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
            )
            self.assertEqual(generate_result.returncode, 0, generate_result.stderr)

            verify_result = subprocess.run(
                [
                    "pwsh",
                    "-NoLogo",
                    "-NoProfile",
                    "-File",
                    "tools\\verify_bsw_system_smoke.ps1",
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
            combined = verify_result.stderr + verify_result.stdout
            self.assertEqual(verify_result.returncode, 0, combined)
            audit = json.loads((verify_out / "bsw_system_smoke_audit.json").read_text(encoding="utf-8"))
            passed = {item["id"] for item in audit["success_criteria"] if item["status"] == "pass"}
            self.assertIn("bswm_mode_arbitration", passed)
            self.assertIn("ecum_startup_mode_before_init_sequence", passed)
            self.assertIn("ecum_shutdown_mode_before_shutdown_sequence", passed)
            self.assertIn("bswm_priority_arbitration", passed)
            self.assertIn("bswm_action_list_execution", passed)
            self.assertIn("bswm_multi_action_sequence_execution", passed)

    def project_dict(self):
        return {
            "project": "BswSystem",
            "com_main_tx_time_base_ms": 5,
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "hardware_object": 0,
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
                    "hardware_object": 1,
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


if __name__ == "__main__":
    unittest.main()
