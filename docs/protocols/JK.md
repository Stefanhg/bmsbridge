# JK02_32S

The first decoder targets the modern 300-byte JK02 layout. Both
`jk-bd6a32s15p` and `jk-b2a8s30p` select it explicitly through their registry
entries. The decoder does not detect firmware variants. Select a matching
device before supplying bytes. Legacy JK02_24S, JK04, JK-PB bus framing and
the separate UART register protocol are outside this implementation.

## Read requests

`get_request(Request.DEVICE_INFO)` builds command 0x97.
`get_request(Request.START_STREAM)` builds command 0x96. The host can subscribe
to notifications, send the former, await device info, then send the latter
for settings and streamed status. The host owns all timing and writes.
Each 20-byte request starts with AA 55 90 EB and the command, followed by
14 zero bytes and the low byte of the sum of the preceding 19 bytes.

## Receive layout

Frames start with 55 AA EB 90. Byte 4 identifies the dataset and byte 299
is the low byte of the sum over bytes 0 through 298. Offsets are zero-based
from the header. Multi-byte numbers are little endian.

| Type | Offset | Field |
| --- | --- | --- |
| 01 | 114, 130 | Cell count for validation, configured capacity (u32 mAh) |
| 02 | 6, 70 | Up to 32 u16 cell voltages in mV, u32 presence mask |
| 02 | 150, 154, 158 | Pack voltage (u32 mV), reported power magnitude (u32 mW), signed current (i32 mA, positive charging) |
| 02 | 162, 164, 254, 256, 258 | Probe temperatures (i16 tenths °C). Ignore −2000 and require presence bits 3–5 at byte 294 for the last three channels. |
| 02 | 166 | Problem mask (little-endian u32) |
| 02 | 173, 174, 190 | SOC (%), remaining capacity (u32 mAh), SOH (%) |
| 02 | 182 | Cycle count (u32) |
| 03 | 6, 30 | Model (16 bytes), firmware (8 bytes) |

Status requires a nonempty contiguous cell mask starting at bit zero.
The maximum is 32 or 8 cells according to the selected model. Reject
percentages above 100. Probe indices enumerate fitted channels in order
and may shift if a probe disappears. No physical cell mapping is assumed.
The channel at 254 is treated as T3 per BatMON when flagged. Verify its
role on each firmware before relying on that channel.

The [aiobmsble JK02 definitions](https://github.com/patman15/aiobmsble/blob/4810c260021fe582ce07bf35c7751e7034ad279f/aiobmsble/bms/jikong_bms.py#L59-L102)
provide the register and bit meanings. The [driver table](../../c_library/src/drivers/jk02.c)
assigns BMSBridge categories and severities. Bits 3 and 29–31 are unknown.
The BD6A32S15P status capture has bit 19 set (password reminder, INFO).

## Capture provenance

The [test datasets](../../python/tests/captures/) reproduce BatMON
(`fl4p/batmon-ha`, `bmslib/test/data/`) binary frames in hex under the
[included license](../../python/tests/captures/LICENSE.batmon).
The case names match their original filenames without the .bin extension.
The JK-BD6A32S15P status and settings come from discussion 432, firmware
20.19. JK-B2A8S30P settings cover 15.26 and 17.06. The latter model's
status path has synthetic coverage only. Device info uses synthetic bytes.
Expected readings use the reference layout and captured values, including
the wire current sign. BatMON's own output uses the opposite sign.
These fixtures do not certify a physical installation.
