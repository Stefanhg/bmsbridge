"""Host-only capture replay. One independent unittest per payload."""
import json
import math
import unittest
from pathlib import Path

from bmsbridge import BMS


def expected_values(scales, readings, *, statistics=False):
    """Reference values come from the capture author, independently of the driver."""
    if not readings:
        raise ValueError("Each capture needs at least one reference reading")
    for field, raw in readings.items():
        factor = scales[field]
        if not math.isfinite(factor) or factor <= 0:
            raise ValueError(f"Invalid scale for {field}")
        values = raw if isinstance(raw, list) else [raw]
        if not values:
            raise ValueError(f"Empty readings for {field}")
        scaled = [value * factor for value in values]
        if not all(map(math.isfinite, scaled)):
            raise ValueError(f"Invalid reference for {field}")
        if isinstance(raw, list):
            for idx, value in enumerate(scaled):
                yield field, (idx,), value
            if field == "cell_voltage":
                yield "cell_count", (), len(scaled)
                if not statistics:
                    continue
                yield "cell_voltage_min", (), min(scaled)
                yield "cell_voltage_max", (), max(scaled)
                yield "cell_voltage_avg", (), math.fsum(scaled) / len(scaled)
                yield "cell_voltage_delta", (), max(scaled) - min(scaled)
        else:
            yield field, (), scaled[0]


def replay(test, decoder, case, scales, chunk_size=None):
    payload = bytes.fromhex(case["hex"])
    if not payload:
        raise ValueError("Empty payload")
    step = chunk_size or len(payload)
    for start in range(0, len(payload), step):
        status = decoder.process(payload[start:start + step])
        expected = "UPDATED" if start + step >= len(payload) else "INCOMPLETE"
        test.assertEqual(status.name, expected)
    for field, args, expected in expected_values(scales, case["raw"], statistics=case.get("statistics", False)):
        with test.subTest(field=field, args=args):
            actual = getattr(decoder, "get_" + field)(*args)
            test.assertIsNotNone(actual)
            test.assertTrue(math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6),
                            f"got {actual}, expected {expected}")


class CaptureTests(unittest.TestCase):
    """Cases registered below from capture files."""


def capture_test(device, case, scales):
    def run(self):
        for size in (None, 20, 1):
            with self.subTest(chunk_size=size):
                replay(self, BMS(device), case, scales, size)
    return run


for path in sorted(Path(__file__).with_name("captures").glob("*.json")):
    dataset = json.loads(path.read_text())
    if not dataset["cases"]:
        raise ValueError(f"No cases in {path}")
    for index, case in enumerate(dataset["cases"]):
        name = f"test_{path.stem}_{index}_{case['name']}"
        setattr(CaptureTests, name, capture_test(dataset["device"], case, dataset["scale"]))
