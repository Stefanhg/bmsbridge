import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from test_captures import expected_values, replay


class TestCaptureRunner(unittest.TestCase):
    def test_cells(self):
        values = list(expected_values({"cell_voltage": 0.001},
                                      {"cell_voltage": [3250, 3500, 3250]}, statistics=True))
        self.assertEqual(values[:3], [("cell_voltage", (0,), 3.25),
                                      ("cell_voltage", (1,), 3.5),
                                      ("cell_voltage", (2,), 3.25)])
        self.assertEqual(values[3:], [("cell_count", (), 3),
                                      ("cell_voltage_min", (), 3.25),
                                      ("cell_voltage_max", (), 3.5),
                                      ("cell_voltage_avg", (), 10 / 3),
                                      ("cell_voltage_delta", (), 0.25)])

    def test_repeated_payloads(self):
        scales = {"current": 0.001}
        for raw, expected in [(-1250, -1.25), (0, 0), (500, 0.5)]:
            decoder = Mock()
            decoder.process.return_value = SimpleNamespace(name="UPDATED")
            decoder.get_current.return_value = expected
            replay(self, decoder, {"hex": "01 ab", "raw": {"current": raw}}, scales)
            decoder.process.assert_called_once_with(bytes.fromhex("01 ab"))
            decoder.get_current.assert_called_once_with()

    def test_missing_references(self):
        with self.assertRaises(ValueError):
            list(expected_values({}, {}))
        with self.assertRaises(KeyError):
            list(expected_values({}, {"voltage": 12}))
