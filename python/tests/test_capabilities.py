import re
import unittest
from pathlib import Path

from bmsbridge import BMS, Capability, list_bms, list_bms_manufacturer


class TestCapabilities(unittest.TestCase):
    def test_before_input(self):
        cells = Capability.CELL_VOLTAGES
        first = BMS("jk-bd6a32s15p")
        second = BMS("jk-b2a16s")
        self.assertTrue(first.supports(cells))
        self.assertTrue(first.supports(cells | Capability.SOC))
        self.assertFalse(second.supports(cells | Capability.CURRENT))
        self.assertTrue(second.supports(cells))
        self.assertFalse(first.supports(Capability(0)))
        self.assertFalse(first.supports(Capability(1 << 63)))
        with self.assertRaises(ValueError):
            first.supports(Capability(1 << 64) | cells)

    def test_c_and_python_flags_match(self):
        header = Path(__file__).resolve().parents[2] / "c_library/include/bms.h"
        flags = re.findall(r"#define BMS_CAP_(\w+)\s+\(UINT64_C\(1\) << (\d+)\)", header.read_text())
        self.assertEqual({name: 1 << int(bit) for name, bit in flags},
                         dict(Capability.__members__))

    def test_selection(self):
        devices = list_bms()
        self.assertEqual(len({d.id for d in devices}), len(devices))
        for device in devices:
            self.assertEqual(BMS(device).device, BMS(device.id).device)
            self.assertIn(device, list_bms_manufacturer(device.manufacturer.lower()))
        self.assertEqual(list_bms(hardware_tested=True), [])
        self.assertEqual(len(list_bms(category="bms", manufacturer="JK")), 2)
        self.assertEqual(list_bms(model="JK-B2A16S"), list_bms(category="balancer"))
        for invalid in ("unknown", "jk-b2a16s\0bad", ""):
            with self.assertRaises(ValueError):
                BMS(invalid)
        with self.assertRaises(TypeError):
            BMS(Capability.SOC)
