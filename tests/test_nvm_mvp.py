import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import ConfigError, project_from_dict


class NvMMvpTests(unittest.TestCase):
    def nvm_project_data(self):
        return {
            "project": "BodyCan",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [],
            "nvm_blocks": [
                {
                    "name": "VehicleConfig",
                    "block_id": 2,
                    "length": 4,
                    "ram_block_symbol": "NvM_RamBlock_VehicleConfig",
                    "rom_default": [1, 2, 3, 4],
                    "crc": True,
                    "write_protected": False,
                    "immediate_write": True,
                },
                {
                    "name": "ReadOnlyCal",
                    "block_id": 3,
                    "length": 2,
                    "ram_block_symbol": "NvM_RamBlock_ReadOnlyCal",
                    "rom_default": "0xAA55",
                    "crc": False,
                    "write_protected": True,
                    "immediate_write": False,
                },
            ],
        }

    def test_model_accepts_nvm_blocks_with_required_mvp_fields(self):
        project = project_from_dict(self.nvm_project_data())

        self.assertEqual(len(project.nvm_blocks), 2)
        self.assertEqual(project.nvm_blocks[0].block_id, 2)
        self.assertEqual(project.nvm_blocks[0].length, 4)
        self.assertEqual(project.nvm_blocks[0].ram_block_symbol, "NvM_RamBlock_VehicleConfig")
        self.assertEqual(project.nvm_blocks[0].rom_default, (1, 2, 3, 4))
        self.assertTrue(project.nvm_blocks[0].crc)
        self.assertFalse(project.nvm_blocks[0].write_protected)
        self.assertTrue(project.nvm_blocks[0].immediate_write)
        self.assertEqual(project.nvm_blocks[1].rom_default, (0xAA, 0x55))

    def test_model_rejects_nvm_block_length_mismatch(self):
        data = self.nvm_project_data()
        data["nvm_blocks"][0]["rom_default"] = [1, 2, 3]

        with self.assertRaisesRegex(ConfigError, "nvm_blocks\\[0\\].rom_default length must match length"):
            project_from_dict(data)

    def test_model_rejects_duplicate_nvm_ram_block_symbol(self):
        data = self.nvm_project_data()
        data["nvm_blocks"][1]["ram_block_symbol"] = "NvM_RamBlock_VehicleConfig"

        with self.assertRaisesRegex(ConfigError, "duplicate NvM ram_block_symbol"):
            project_from_dict(data)

    def test_model_rejects_reserved_nvm_block_ids(self):
        data = self.nvm_project_data()
        data["nvm_blocks"][0]["block_id"] = 1

        with self.assertRaisesRegex(ConfigError, "nvm_blocks\\[0\\].block_id must be 2..65535"):
            project_from_dict(data)

    def test_generator_emits_nvm_config_files_manifest_and_report(self):
        project = project_from_dict(self.nvm_project_data())

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            files = generate_project(project, out_dir)

            generated_names = sorted(path.name for path in files)
            self.assertIn("NvM_Cfg.h", generated_names)
            self.assertIn("NvM_Lcfg.h", generated_names)
            self.assertIn("NvM_Lcfg.c", generated_names)

            nvm_cfg = (out_dir / "NvM_Cfg.h").read_text(encoding="utf-8")
            nvm_lcfg_h = (out_dir / "NvM_Lcfg.h").read_text(encoding="utf-8")
            nvm_lcfg_c = (out_dir / "NvM_Lcfg.c").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        self.assertIn("#define NVM_BLOCK_NUM_ALL 2u", nvm_cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig 2u", nvm_cfg)
        self.assertIn("#define NVM_BLOCK_LENGTH_VehicleConfig 4u", nvm_cfg)
        self.assertIn("#define NVM_BLOCK_VehicleConfig_CRC STD_ON", nvm_cfg)
        self.assertIn("#define NVM_BLOCK_ReadOnlyCal_WRITE_PROTECTED STD_ON", nvm_cfg)
        self.assertIn("#define NVM_BLOCK_ReadOnlyCal_IMMEDIATE_WRITE STD_OFF", nvm_cfg)
        self.assertIn("typedef struct NvM_BlockDescriptorTypeTag", nvm_lcfg_h)
        self.assertIn("extern uint8 NvM_RamBlock_VehicleConfig[4u]", nvm_lcfg_h)
        self.assertIn("const NvM_BlockDescriptorType NvM_BlockDescriptor[NVM_BLOCK_NUM_ALL]", nvm_lcfg_c)
        self.assertIn(".BlockId = NVM_BLOCK_VehicleConfig", nvm_lcfg_c)
        self.assertIn(".BlockLength = 4u", nvm_lcfg_c)
        self.assertIn(".NvmRamBlockDataAddress = NvM_RamBlock_VehicleConfig", nvm_lcfg_c)
        self.assertIn(".NvmRomBlockDataAddress = NvM_RomBlock_VehicleConfig", nvm_lcfg_c)
        self.assertIn(".UseCrc = TRUE", nvm_lcfg_c)
        self.assertIn(".WriteProtected = TRUE", nvm_lcfg_c)
        self.assertIn(".ImmediateWrite = FALSE", nvm_lcfg_c)
        self.assertEqual(manifest["counts"]["nvm_blocks"], 2)
        self.assertIn("NvM", manifest["target_modules"])
        self.assertIn("| VehicleConfig | 2 | 4 | NvM_RamBlock_VehicleConfig | STD_ON | STD_OFF | STD_ON |", report)

    def test_nvm_host_smoke_compiles_and_verifies_api_persistence_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "nvm_config.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_nvm_mvp_unittest"
            config.write_text(json.dumps(self.nvm_project_data(), indent=2), encoding="utf-8")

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
            self.assertTrue((verify_out / "nvm_host_smoke.exe").exists())
            report = (verify_out / "nvm_host_smoke_report.md").read_text(encoding="utf-8")
            audit = json.loads((verify_out / "nvm_completion_audit.json").read_text(encoding="utf-8"))
            self.assertIn("default_restore: pass", combined)
            self.assertIn("reboot_recovery: pass", combined)
            self.assertIn("crc_corruption: pass", combined)
            self.assertIn("illegal_block: pass", combined)
            self.assertIn("null_ptr: pass", combined)
            self.assertIn("busy: pass", combined)
            self.assertIn("write_protected: pass", combined)
            self.assertIn("NVM_REQ_INTEGRITY_FAILED", report)
            self.assertIn("状态：host_smoke_passed", report)
            self.assertTrue(all(item["status"] == "pass" for item in audit["success_criteria"]))
