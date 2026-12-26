import re
import unittest
from pathlib import Path

from bmsbridge import ProblemType, Severity
from bmsbridge import BMS, Capability, Error, Event, MessageType, Request, Status, list_bms, list_bms_manufacturer


class TestCapabilities(unittest.TestCase):
    def test_before_input(self):
        cells = Capability.CELL_VOLTAGES
        first = BMS("jk-bd6a32s15p")
        second = BMS("daly-a5")
        self.assertTrue(first.supports(cells))
        self.assertTrue(first.supports(cells | Capability.SOC))
        self.assertFalse(second.supports(cells | Capability.POWER))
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

    def test_c_and_python_enums_match(self):
        header = (Path(__file__).resolve().parents[2] / "c_library/include/bms.h").read_text()
        for prefix, enum in (("STATUS", Status), ("ERROR", Error), ("REQUEST", Request),
                             ("EVENT", Event), ("MESSAGE", MessageType),
                             ("PROBLEM", ProblemType), ("SEVERITY", Severity)):
            with self.subTest(enum=enum.__name__):
                name = "problem_type" if prefix == "PROBLEM" else prefix.lower()
                body = re.search(r"typedef enum\s*\{([^{}]*)\}\s*bms_" + name + "_t;", header)
                self.assertIsNotNone(body)
                values = {}
                for item in body[1].strip().rstrip(",").split(","):
                    name, value = item.split("=")
                    self.assertTrue(name.strip().startswith(f"BMS_{prefix}_"))
                    values[name.strip().removeprefix(f"BMS_{prefix}_")] = int(value.strip(), 0)
                self.assertEqual(values, dict(enum.__members__))

    def test_selection(self):
        devices = list_bms()
        self.assertEqual(len({d.id for d in devices}), len(devices))
        for device in devices:
            self.assertTrue(device.protocol)
            self.assertEqual(BMS(device).device, device)
            self.assertIn(device, list_bms_manufacturer(device.manufacturer.lower()))
        self.assertEqual(list_bms(hardware_tested=True), [])
        jk = {d.id for d in list_bms(category="bms", manufacturer="JK")}
        self.assertTrue({"jk-bd6a32s15p", "jk-b2a8s30p"} <= jk)
        self.assertEqual(BMS("jk-bd6a32s15p").device.protocol, "jk02_32s")
        self.assertEqual(list_bms(model="JK-B2A16S"), [])
        for invalid in ("unknown", "jk-b2a16s", "daly-a5\0bad", ""):
            with self.assertRaises(ValueError):
                BMS(invalid)
        with self.assertRaises(TypeError):
            BMS(Capability.SOC)
