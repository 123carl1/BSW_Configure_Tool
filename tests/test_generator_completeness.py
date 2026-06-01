"""Generator 输出完整性测试。

约束 generator 不再出现「_CfgTypes.h 里用了 _Cfg.h 的宏却没 #include」、
「extern 引用的类型没在任何已 include 的头里 typedef」这类下游编译失败。
"""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from bsw_config_tool.generator import generate_project
from bsw_config_tool.model import project_from_dict


def _minimal_project_dict() -> dict:
    return {
        "project": "Completeness",
        "controllers": [{"name": "CAN0", "controller_id": 0, "hth": 0, "hrh": 1}],
        "pdus": [
            {
                "name": "TxA",
                "direction": "tx",
                "controller": "CAN0",
                "hardware_object": 5,
                "can_id": 0x100,
                "can_id_type": "standard",
                "cycle_time_ms": 10,
                "dlc": 8,
                "signals": [
                    {
                        "name": "SigA",
                        "start_bit": 0,
                        "bit_length": 8,
                        "endianness": "little",
                        "type": "uint8",
                    }
                ],
            },
            {
                "name": "RxA",
                "direction": "rx",
                "controller": "CAN0",
                "hardware_object": 7,
                "can_id": 0x200,
                "can_id_type": "standard",
                "dlc": 8,
                "signals": [
                    {
                        "name": "SigB",
                        "start_bit": 0,
                        "bit_length": 1,
                        "endianness": "little",
                        "type": "boolean",
                    }
                ],
            },
        ],
    }


_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.MULTILINE)
_DEFINE_RE = re.compile(r'^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)', re.MULTILINE)


def _includes(text: str) -> set[str]:
    return set(_INCLUDE_RE.findall(text))


def _defines(text: str) -> set[str]:
    return set(_DEFINE_RE.findall(text))


class GeneratorCompletenessTests(unittest.TestCase):
    """对 generator 输出做跨文件一致性约束。"""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        out_dir = Path(cls._tmp.name)
        project = project_from_dict(_minimal_project_dict())
        generate_project(project, out_dir)
        cls.out_dir = out_dir
        cls.files = {p.name: p.read_text(encoding="utf-8") for p in out_dir.iterdir()}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    # ---- Det_Cfg.h ----------------------------------------------------------
    def test_det_cfg_emitted(self):
        self.assertIn("Det_Cfg.h", self.files, "Det_Cfg.h 必须由 generator 输出")

    def test_det_cfg_provides_required_symbols(self):
        text = self.files["Det_Cfg.h"]
        # Det_ConfigType: bsw_static Det.h 用 const Det_ConfigType*
        self.assertIn("Det_ConfigType", text)
        # DET_PARAM_UNUSED: bsw_static Det.c 用作 unused 参数抑制宏
        self.assertIn("DET_PARAM_UNUSED", text)
        # Det_EndlessLoop: bsw_static Det.c 在 fatal 时调用的 halt 钩子
        self.assertIn("Det_EndlessLoop", text)

    # ---- CanIf_CfgTypes.h ---------------------------------------------------
    def test_canif_cfgtypes_includes_cfg_and_types(self):
        """CanIf_CfgTypes.h 必须 #include CanIf_Cfg.h 和 CanIf_Types.h。

        否则 _CfgTypes.h 里用到的 CANIF_*_NUMBER 宏和 CanIf_UpConfirmTxPduType
        等类型在编译时不可见，下游编 .c 时会失败。
        """
        text = self.files["CanIf_CfgTypes.h"]
        inc = _includes(text)
        self.assertIn("CanIf_Cfg.h", inc, "CanIf_CfgTypes.h 必须 include CanIf_Cfg.h")
        self.assertIn("CanIf_Types.h", inc, "CanIf_CfgTypes.h 必须 include CanIf_Types.h")

    def test_canif_cfgtypes_number_macros_resolve_in_cfg(self):
        """CanIf_CfgTypes.h 中引用的所有 CANIF_*_NUMBER 必须在 CanIf_Cfg.h 已定义。

        排除 CanIf_CfgTypes.h 自身 #define 的同名 function-like 宏。
        """
        cfgtypes = self.files["CanIf_CfgTypes.h"]
        cfg_defines = _defines(self.files["CanIf_Cfg.h"])
        own_defines = _defines(cfgtypes)
        used = set(re.findall(r"\bCANIF_[A-Z0-9_]+_NUMBER\b", cfgtypes))
        missing = sorted(used - cfg_defines - own_defines)
        self.assertFalse(
            missing,
            f"CanIf_CfgTypes.h 用到但 CanIf_Cfg.h 未定义的宏: {missing}",
        )


if __name__ == "__main__":
    unittest.main()
