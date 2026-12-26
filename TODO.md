# Implementation backlog

## First decoder

- [ ] Measure RAM, stack and flash on a small embedded target.
- [x] Implement measurement validity, per-call updates, last message type, reset and diagnostics. Exercise mixed valid and malformed input.
- [x] Implement one explicitly selected JK02 layout. Replay independent captures before recording hardware results.
- [ ] Decide how to pass optional message IDs for CAN and GATT datasets that cannot be identified from bytes alone.
- [ ] Verify native Windows builds and compare results with Linux.

## After the first captures

- [ ] Read the target's protocol version where available. Otherwise allow explicit selection or detection from unambiguous frames. Reject ambiguity and test multiple firmware versions for one model.
- [ ] Define calculated measurements, including source precedence, validity, sample coherence, thresholds and how to identify derived values. Keep reference calculations in tests independent.
- [ ] Evaluate capability groups against a second driver. Preserve individual feature checks and existing bit assignments.
- [ ] Measure code size and RAM before and after feature switches. Verify disabled drivers and optional features are absent from both binaries and advertised capabilities.
- [ ] Compare output semantics across boards before defining a common output API. Never infer permission from a reported operating mode.
- [ ] Review balancing activity and cell-level status independently when captures are available.
- [ ] Collect active and cleared problem captures to verify JK02 classifications and map Daly codes by protocol variant.

## Hardware testing

- [ ] Run the GATT example on hardware. Compare decoded values against independent readings and document firmware, tester and tested operations.
- [ ] Add separate barebones UART, RS485 and CAN integrations as devices become available. Verify framing, addressing and request behavior on each path.
- [ ] Replace the model-wide tested flag with records keyed by model, firmware, protocol variant, transport and library version. Filter results by the actual verification scope.

## Integration follow-up

- [ ] Verify Daly current direction at idle, charge and discharge, and compare SOC with the display for each profile.
- [ ] Check reported temperature and voltage extrema against independent captures.
- [ ] Expand fixture coverage with attributed captures and test stale pages and reconnects.
- [ ] Compare experimental BatMON, aiobmsble, BSC and ESP32 monitor adapters with their existing decoders on identical inputs.
- [ ] Evaluate JBD/Xiaoxiang, JK02 24S, JK UART, JK PB RS485 and JK04 (JK-B2A16S).
- [ ] Verify the Windows wheel and Linux wheel together in the manual PyPI workflow.
- [ ] Consider ESP-IDF component registration at low priority.
