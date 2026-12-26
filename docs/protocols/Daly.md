# Daly read-only profiles

Choose by the protocol on the device port. A retail name, advertised BLE name
or GATT service alone cannot distinguish the three layouts. The library never
probes, sets the clock or changes settings. The application sends each query
and passes incoming bytes to the same instance, including partial frames.

| Profile | Status request | Expected response | Cell / probe limits |
| --- | --- | --- | --- |
| `daly-a5` | A5 80 90 08 … | A5 01 90 08 … | 48 / 16 |
| `daly-d2` | D2 03 00 00 00 3E D7 B9 | D2 03 7C … | 32 / 8 |
| `daly-81` | 81 03 00 00 00 40 5B FA | 51 or 81, then 03 80 … | 48 / 8 |

## Polling

| Python request | A5 | D2 | 81 |
| --- | --- | --- | --- |
| `Request.STATUS` | 90 pack totals | All readings | Pack, cells and probes |
| `Request.CAPACITY_REMAINING` | 93 remaining mAh | Included in status | Read 62 registers from 0041 |
| `Request.COUNTS` | 94 cell and sensor counts | Included in status | Included in status |
| `Request.CELL_VOLTAGES` | 95 after counts | Included in status | Included in status |
| `Request.TEMPERATURES` | 96 after counts if probes fitted | Included in status | Included in status |

Only issue separate queries where specified. Use the same names with
`BMS_REQUEST_` in C. Wait for the complete reply before sending the next
query. For Modbus, a read response omits the starting register. Pass only
the responses to these queries to the decoder. Other reads of the same
size cannot be distinguished by the response alone.

```python
from bmsbridge import BMS, Capability, Request

bms = BMS("daly-d2")
request_bytes = bms.get_request(Request.STATUS)  # send through your own writer

def received(payload):
    bms.process(payload)
    if bms.was_updated(Capability.PACK_VOLTAGE):
        print(bms.get_voltage(), bms.get_current(), bms.get_soc())
        print(bms.get_cell_voltages(), bms.get_capacity_remaining())
```

All profiles report volts, amperes, percent SOC and remaining Ah.
Current is positive for charging. The classic profile follows BatMON's
A5 convention of positive raw offsets for discharge. The Modbus profiles
use positive offsets for charge. Verify direction against a known load on
the target firmware. Probe readings use the wire offset of 40 °C.
Values of 255 or greater are treated as unavailable. Probe indices enumerate
the remaining readings. No configured capacity, power, SOH or device
identity is inferred from these frames.

## A5 addressing

The defaults are request address `0x80`, reply address `0x01` and zero fill.
Use the [product extension](../API.md#product-specific-apis) for other links.
For BatMON-style wired addressing choose request `0x3f + board`, response
`board` and fill `0xaa` for boards 1 through 16. The decoder accepts request
addresses 0x40–0x4f or 0x80 and response addresses 1–16. It rejects echoes
and ignores foreign readings. Confirm the settings for your board.

Configuration is local. A successful configure call resets cached data,
partial frames and diagnostics. Invalid settings leave the instance unchanged.
`reset_recv_data()` retains the configured addresses and fill. No device write
occurs. The application still handles bus scheduling and transport selection.

## Frame handling

- A5 uses 13-byte frames with a low-byte additive checksum. The A5
  `get_mode_code()` extension exposes byte 0 of the 0x93 payload.
- D2 returns a 16-bit cycle count at status payload offset 102. The 81
  capacity response carries it at offset 22. A5 does not advertise cycle
  count because the relevant bytes vary across firmware versions.
- A5 uses **one-based** page numbers on the wire and zero-based public
  indices. After 94, `get_cell_count()` is available. The getters publish a
  new voltage or temperature array only after all pages arrive in order.
  A new first page restarts assembly. Bad checksums and sequence errors
  discard incomplete pages. Zero-based wire page variants are unsupported.
- Modbus uses big-endian registers and CRC16-Modbus in low-byte-first order.
  D2 accepts the 62- and 65-register status blocks. The 81 profile accepts
  64 registers for status and 62 for remaining capacity.
- For BLE/GATT, see [testing](../testing.md). The live adapter uses the
  configured profile. No automatic protocol detection or physical model
  verification is performed.

## Test data and attribution

The D2 and 81 JSON fixtures adapt three response byte strings from
[aiobmsble](https://github.com/patman15/aiobmsble), file
`tests/bms/test_daly_bms.py`, copyright 2024–present Patrick Loschmidt,
[Apache 2.0](../../python/tests/captures/LICENSE.aiobmsble). The data has
been converted to hex and paired with bmsbridge expectations. The 81
fixture's 0xFF probes are excluded.

The A5 count frame (R24TK, issue 429), sample totals and capacity payloads
come from [BatMON](https://github.com/fl4p/batmon-ha),
`bmslib/test/data/daly_uart_fixtures.py`, under the
[included MIT license](../../python/tests/captures/LICENSE.batmon).
Cell and probe pages are synthetic. No physical device has been verified.

## Raw problem register

Offsets start after the three-byte Modbus response header. D2 reports a
big-endian 64-bit code at payload offset 116 in its 62-register status
reply. A valid 65-register D2 reply clears availability because its layout
is unverified. The 81 profile reports a big-endian 32-bit code at offset 88
in its 62-register capacity reply. Its ordinary status reply leaves that
code unchanged. See the [aiobmsble register definitions](https://github.com/patman15/aiobmsble/blob/4810c260021fe582ce07bf35c7751e7034ad279f/aiobmsble/bms/daly_bms.py#L66-L110).
