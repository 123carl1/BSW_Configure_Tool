import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import project_from_dict


class MemIfMvpTests(unittest.TestCase):
    def memif_project_data(self):
        return {
            "project": "MemIfNvm",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [],
            "nvm_blocks": [
                {
                    "name": "VehicleConfig",
                    "block_id": 2,
                    "length": 8,
                    "management_type": "native",
                    "ram_block_symbol": "NvM_RamBlock_VehicleConfig",
                    "rom_block_symbol": "NvM_RomBlock_VehicleConfig",
                    "nv_block_symbol": "NvM_NvBlock_VehicleConfig",
                    "rom_default": "0x0102030405060708",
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

    def test_generator_emits_memif_fee_configuration(self):
        project = project_from_dict(self.memif_project_data())

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            files = generate_project(project, out_dir)
            generated_names = sorted(path.name for path in files)

            memif_cfg = (out_dir / "MemIf_Cfg.h").read_text(encoding="utf-8")
            memif_types = (out_dir / "MemIf_Types.h").read_text(encoding="utf-8")
            fee_cfg = (out_dir / "Fee_Cfg.h").read_text(encoding="utf-8")
            fee_lcfg_h = (out_dir / "Fee_Lcfg.h").read_text(encoding="utf-8")
            fee_lcfg = (out_dir / "Fee_Lcfg.c").read_text(encoding="utf-8")
            nvm_lcfg_h = (out_dir / "NvM_Lcfg.h").read_text(encoding="utf-8")
            nvm_lcfg = (out_dir / "NvM_Lcfg.c").read_text(encoding="utf-8")
            manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")

        for expected in ("MemIf_Cfg.h", "MemIf_Types.h", "Fee_Cfg.h", "Fee_Lcfg.h", "Fee_Lcfg.c"):
            self.assertIn(expected, generated_names)
        self.assertIn("#define MEMIF_NUMBER_OF_DEVICES 1u", memif_cfg)
        self.assertIn("#define MEMIF_DEVICE_INDEX_FEE 0u", memif_cfg)
        self.assertIn("MEMIF_IDLE", memif_types)
        self.assertIn("MEMIF_JOB_PENDING", memif_types)
        self.assertIn("#define FEE_BLOCK_VehicleConfig NVM_BLOCK_VehicleConfig", fee_cfg)
        self.assertIn("typedef struct Fee_BlockConfigTypeTag", fee_lcfg_h)
        self.assertIn(".BlockNumber = FEE_BLOCK_VehicleConfig", fee_lcfg)
        self.assertIn(".NvBlockDataAddress = NvM_NvBlock_VehicleConfig", fee_lcfg)
        self.assertIn("MemIf_DeviceIndexType MemIfDeviceIndex;", nvm_lcfg_h)
        self.assertIn("uint16 MemIfBlockNumber;", nvm_lcfg_h)
        self.assertIn(".MemIfDeviceIndex = MEMIF_DEVICE_INDEX_FEE", nvm_lcfg)
        self.assertIn(".MemIfBlockNumber = FEE_BLOCK_VehicleConfig", nvm_lcfg)
        self.assertIn("MemIf", manifest["target_modules"])
        self.assertIn("Fee", manifest["target_modules"])
        self.assertIn("NvM -> MemIf -> Fee mock", report)

    def test_nvm_smoke_uses_memif_fee_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "memif_nvm.json"
            generated = root / "generated"
            verify_out = Path("build") / "verify_memif_nvm_unittest"
            config.write_text(json.dumps(self.memif_project_data(), indent=2), encoding="utf-8")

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
            audit = json.loads((verify_out / "nvm_completion_audit.json").read_text(encoding="utf-8"))
            criteria = {item["id"]: item["status"] for item in audit["success_criteria"]}
            for expected in (
                "memif_write_job_ok",
                "memif_read_job_ok",
                "nvm_uses_memif_backend",
                "nvm_write_reboot_readback",
                "host_compile",
            ):
                self.assertEqual(criteria.get(expected), "pass", combined)
