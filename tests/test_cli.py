import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def test_generate_command_writes_outputs(self):
        config = {
            "project": "BodyCan",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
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
                }
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = root / "config.json"
            out_dir = root / "generated"
            config_path.write_text(json.dumps(config), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, "-m", "bsw_config_tool", "generate", str(config_path), "--out", str(out_dir)],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out_dir / "manifest.json").exists())
            self.assertIn("CanIf_Cfg.h", result.stdout)

    def test_generate_command_overrides_com_main_tx_time_base(self):
        config = {
            "project": "BodyCan",
            "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
            "pdus": [
                {
                    "name": "TxStatus",
                    "direction": "tx",
                    "controller": "CAN0",
                    "can_id": "0x123",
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
            root = Path(tmp)
            config_path = root / "config.json"
            out_dir = root / "generated"
            config_path.write_text(json.dumps(config), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "bsw_config_tool",
                    "generate",
                    str(config_path),
                    "--out",
                    str(out_dir),
                    "--com-main-tx-time-base-ms",
                    "5",
                ],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            com_pb = (out_dir / "Com_PBcfg.c").read_text(encoding="utf-8")
            report = (out_dir / "generation_report.md").read_text(encoding="utf-8")
            self.assertIn(".TxModeTimePeriod = 2u", com_pb)
            self.assertIn("ComMainTxTimeBase=5ms", report)


if __name__ == "__main__":
    unittest.main()
