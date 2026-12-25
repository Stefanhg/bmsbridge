# Third-party references and fixture inventory

The following revisions identify the local snapshots used for the integration
review. The decoder runs without these projects installed. Keep the fixture
notices with any copies of the test data.

## License review

The upstream terms below apply to the identified material. Keep the corresponding
license files with redistributed fixtures. Each JSON file records its upstream
revision, copyright, license and changes.

| Snapshot | Terms found | Use in bmsbridge |
| --- | --- | --- |
| aiobmsble | [Apache-2.0](https://github.com/patman15/aiobmsble/blob/4810c260021fe582ce07bf35c7751e7034ad279f/LICENSE) | Three Daly Modbus test responses. No upstream NOTICE file was present in this snapshot. |
| BatMON | [MIT](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/LICENSE) plus a separate [LGPL-2.1 text for BMS_BLE-HA](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/LICENSE_BMS_BLE-HA) | JK and Daly captures. No BMS_BLE-HA component code was identified in the imported fixtures. Check [fixture origins](https://github.com/fl4p/batmon-ha/blob/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0/bmslib/test/data/SOURCES.md) individually before adding more. |
| Battery Safety Controller | [MIT](https://github.com/shining-man/bsc_fw/blob/366782cffe2e6f4ecffa4fd070efc524471571db/LICENSE), copyright 2022 tobias. Bundled libraries have separate terms. | Design reference only. |
| ESP32 BMS Monitor | [README says MIT-style](https://github.com/adamrunner/esp32-bms-monitor/blob/cfedae470626155f17ac1443a985b6732df17bd8/README.md#license). No root license text. | Design reference only. Confirm terms with the author before importing files. |

## Material included in tests

- [aiobmsble, Patrick Loschmidt](https://github.com/patman15/aiobmsble/tree/4810c260021fe582ce07bf35c7751e7034ad279f)
  · [Apache 2.0 notice and terms](python/tests/captures/LICENSE.aiobmsble).
  The three Modbus responses in `daly-d2.json` and `daly-81.json` are hex
  conversions of byte strings in `tests/bms/test_daly_bms.py`. Expected
  fields are expressed in the bmsbridge test format. The D2 frame in
  BatMON has this same origin and is counted once.
- [BatMON, Fabian Schlieper and contributors](https://github.com/fl4p/batmon-ha/tree/b38401ef96c587e2c233d6bf30f3ada8a4b6b8a0)
  · [MIT notice and terms](python/tests/captures/LICENSE.batmon).
  Source directory `bmslib/test/data/`. The four JK frames in
  `jk-bd6a32s15p.json` and `jk-b2a8s30p.json` preserve the binary files
  named by each case with extension `.bin`. The two BD6A32S frames trace to
  [BatMON discussion 432](https://github.com/fl4p/batmon-ha/discussions/432). The two A5 status payloads
  in `daly-a5.json` come from `STATUS_DSG_ON` and `STATUS_DSG_OFF` in
  `daly_fixtures.py`. Their 13-byte envelopes and checksums were constructed
  locally. The case names preserve upstream labels, not verified output states.
  See also [A5 test sources](docs/protocols/Daly.md#test-data-and-attribution)
  for the R24TK count frame and synthetic tests. BatMON carries additional
  component-specific licensing. Review individual files before importing more.

[test_daly.py](python/tests/test_daly.py) also uses the R24TK count frame
from [BatMON issue 429](https://github.com/fl4p/batmon-ha/issues/429) via
`daly_uart_fixtures.py`, along with sample totals and capacity payloads.
Keep the BatMON notice with these tests.

The JSON files live in [python/tests/captures](python/tests/captures/).
The PlatformIO library export excludes them.

## Design references

- [Battery Safety Controller](https://github.com/shining-man/bsc_fw/tree/366782cffe2e6f4ecffa4fd070efc524471571db)
  · MIT at this revision. Reviewed `src/devices/DalyBms.cpp` and serial dispatch.
- [ESP32 BMS Monitor](https://github.com/adamrunner/esp32-bms-monitor/tree/cfedae470626155f17ac1443a985b6732df17bd8)
  · Reviewed `include/bms_interface.h` and the Daly component. The snapshot
  describes itself as MIT-style without a root license file. No fixture
  from that project is included.

See the [reference review](docs/design/reference-review.md) for design context.
