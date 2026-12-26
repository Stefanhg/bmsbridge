# BMSBridge API

The [JK02_32S](protocols/JK.md) and [Daly](protocols/Daly.md)
decoders share this API. Check capabilities before accessing optional fields.
See [Architecture](ARCHITECTURE.md) for implementation details.

## How the libraries work

Both languages use the same C registry and protocol drivers. Each decoder has its own measurement cache.
Create one decoder per battery and keep it alive across reads. Your application
owns the connection and decides when to send requests or handle notifications.

- [C library](#c-library) · Allocate an instance, build a request and process replies.
- [Python library](#python-library) · Use the same decoder through a Python object.
- [Receive processing](#receive-processing) · Interpret partial, invalid and combined messages.

### C library

Include [bms.h](../c_library/include/bms.h) and allocate a `bms_t` in your
application. Call `bms_init` once with a registered device ID. If it returns
false, select another profile before processing data. Caller-owned instances
can use static storage and require no heap allocation or destroy call.

This example shows a Daly D2 status poll. For a device that already streams
data, start the receive loop after initialization.

```mermaid
sequenceDiagram
    participant App as C application
    participant Core as C library
    participant Transport as Application transport
    App->>Core: bms_init with device ID
    Core-->>App: Profile selected
    opt Device requires polling
        App->>Core: bms_get_request with STATUS
        Core-->>App: Request bytes and length
        App->>Transport: Send request bytes
    end
    loop Each incoming chunk
        Transport-->>App: Bytes and length
        App->>Core: bms_process
        Core-->>App: Processing status
        App->>Core: bms_was_updated for pack voltage
        Core-->>App: true or false
        alt Voltage received
            App->>Core: bms_get_voltage
            Core-->>App: Success and voltage in volts
        else No new voltage
            App->>App: Wait for more data
        end
    end
```

The application supplies the request buffer. Send only the number of bytes
in `written` after a successful call. The functions below can be called from
your own polling loop and receive handler.

```c
#include "bms.h"
#include <stdio.h>

static bms_t battery;

bool start_battery(void)
{
    return bms_init(&battery, "daly-d2");
}

bool make_poll(uint8_t *buffer, size_t capacity, size_t *written)
{
    return bms_get_request(&battery, BMS_REQUEST_STATUS,
                           buffer, capacity, written) == BMS_ERROR_NONE;
}

void on_bytes(const uint8_t *data, size_t length)
{
    bms_process(&battery, data, length);
    float volts;
    if (bms_was_updated(&battery, BMS_CAP_PACK_VOLTAGE) &&
        bms_get_voltage(&battery, &volts)) {
        printf("%.1f V\n", volts);
    }
}
```

### Python library

The [BMS class](../python/bmsbridge/bms.py) accepts a device ID or a registry
entry. The [ctypes bindings](../python/bmsbridge/_bindings.py) load the native
library on first use and check its ABI version. Each Python instance holds
an opaque handle to a C decoder. Python arranges for `bms_destroy` to release
the native instance when the handle is collected.

```mermaid
sequenceDiagram
    participant App as Python application
    participant API as BMS object
    participant C as Native C library
    App->>API: BMS("daly-d2")
    API->>C: bms_create
    C-->>API: Decoder handle
    App->>API: get_request(Request.STATUS)
    API->>C: bms_get_request
    C-->>API: Request buffer and length
    API-->>App: bytes
    Note over App: Send and receive using your own transportVV
    loop Each incoming chunk
        App->>API: process(payload)
        API->>C: bms_process
        C-->>API: Status code
        API-->>App: Status enum
        App->>API: was_updated(Capability.PACK_VOLTAGE)
        API->>C: bms_was_updated
        C-->>API: Update flag
        API-->>App: True or False
        opt New voltage available
        App->>API: get_voltage()
        API->>C: bms_get_voltage
        C-->>API: Availability and value
        API-->>App: Voltage in volts
        end
    end
```

This is the same Daly D2 poll in Python. Call `make_poll()` whenever your
application needs another sample and pass each incoming chunk to `on_bytes()`.

```python
from bmsbridge import BMS, Capability, Request

battery = BMS("daly-d2")

def make_poll():
    return battery.get_request(Request.STATUS)

def on_bytes(payload):
    status = battery.process(payload)
    if battery.was_updated(Capability.PACK_VOLTAGE):
        print(f"{battery.get_voltage():.1f} V")
    return status
```

### Receive processing

One call can contain part of a frame, one complete frame or several frames.
The driver keeps partial data between calls. It validates each frame before
updating the cache. For multipart readings such as Daly A5 cell voltages, it
waits for the complete set of pages before publishing the new array.

```mermaid
flowchart TD
    A["Process incoming bytes"] --> B["Clear per-call flags and last error"]
    B --> C["Decode available frames and retain partial data"]
    C --> D{"Any dataset published?"}
    D -->|Yes| E["UPDATED"]
    D -->|No| F{"Any input rejected?"}
    F -->|Yes| G["INVALID"]
    F -->|No| H["INCOMPLETE"]
```

For example, split a valid 129-byte D2 status reply after byte 20. The first
call returns `INCOMPLETE`. The next 109 bytes complete the frame and return
`UPDATED`. A later incomplete call leaves that voltage available, but
`was_updated()` is false for voltage. A call that accepts one frame and
rejects another returns `UPDATED` with a [diagnostic](#diagnostics-and-freshness).

Read [message flags and events](#last-message-and-events) before processing
the next chunk. On reconnect, use `bms_reset_recv_data(&battery)` in C or
`battery.reset_recv_data()` in Python to discard old readings and partial
frames while retaining the selected profile and local A5 addressing.

## Device selection

Use `list_bms(category="bms")` for a BMS configuration menu. Without filters
`list_bms()` returns all enabled profiles with a decoder. Optional filters include
`manufacturer`, `category`, `model` (case-insensitive exact matches) and
`hardware_tested=True` (verified profiles only). `list_bms_manufacturer("JK")`
is shorthand for `list_bms(manufacturer="JK")`.

```python
from bmsbridge import BMS, Capability, list_bms

# A configuration screen displays the labels and persists the selected ID.
choices = {d.id: d.model for d in list_bms(category="bms")}
for device_id, label in choices.items():
    print(device_id, label)

# Restore the saved ID, or use a constant for a fixed product.
bms = BMS("jk-bd6a32s15p")
print(bms.device.model)
print(bms.device.protocol)  # jk02_32s
```

`BMS(device)` also accepts an entry returned by `list_bms()`. Only its ID
selects the profile. IDs are case-sensitive and stable across list reorderings.
Handle empty lists in the application. Unknown or disabled IDs raise
`ValueError` in Python and return false from `bms_init` in C.

`device.protocol` is the stable key for the selected wire format, such as
`jk02_32s` or `daly_a5`. Multiple models can share this key. It describes the
decoder selected by the application. The application still chooses the transport
and is responsible for matching the actual firmware. C exposes the same string
as `device->protocol_key` alongside the numeric `device->protocol`.

In C iterate from zero to `bms_device_count() - 1` using `bms_device_at(i)`.
Save the selected entry's `id`. A fixed product can skip enumeration entirely.

## Capabilities

Every driver must declare the features it implements for each device variant.
Check support immediately after initialization, even before receiving data.
The answer stays constant for that instance. A supported measurement can
still be unavailable until a valid payload arrives.

```python
if bms.supports(Capability.CELL_VOLTAGES):
    print("Cell voltage readings supported")
```

```c
#include "bms.h"

bool example(void) {
    bms_t bms;
    return bms_init(&bms, "jk-bd6a32s15p") &&
           bms_supports(&bms, BMS_CAP_CELL_VOLTAGES);
}
```

Both interfaces accept flags joined with `|`. All requested features must
be declared. An empty request returns false. The flags are
`PACK_VOLTAGE`, `CURRENT`, `SOC`, `CELL_VOLTAGES`, `TEMPERATURES`, `POWER`,
`SOH`, `CAPACITY`, `CAPACITY_REMAINING`, `CYCLE_COUNT`, `DEVICE_INFO` and `PROBLEMS`.
C names use the prefix `BMS_CAP_`. Keep bit assignments stable across releases.

## Device problems

Both JK02 profiles support `Capability.PROBLEMS`. A valid status frame can
report device problems while `get_last_error()` remains `Error.NONE`.
The latter describes decoding errors.

| Python | C | Value when the report is clear |
| --- | --- | --- |
| `get_problem_count()` | `bms_get_problem_count(&bms, &count)` | 0 |
| `get_problem(i)` | `bms_get_problem(&bms, i, &problem)` | No valid index |
| `get_problems()` | Iterate from zero to count − 1 | `[]` |
| `has_problem(kind)` | `bms_has_problem(&bms, kind, &active)` | False in the output value |
| `get_problem_severity()` | `bms_get_problem_severity(&bms, &severity)` | `Severity.OK` |
| `get_problem_code()` | `bms_get_problem_code(&bms, &code)` | 0 |

Before the first report, after `reset_recv_data()` or on an unsupported
profile, Python returns `None` and C returns `false` without changing the
output. An invalid index behaves the same way. Partial, rejected and
unrelated frames preserve the latest valid report.

```python
from bmsbridge import BMS, Event

bms = BMS("jk-bd6a32s15p")

def on_payload(payload):
    bms.process(payload)
    if bms.get_events() & Event.PROBLEMS_UPDATED:
        for problem in bms.get_problems():
            print(problem.type.name, problem.severity.name)
```

```c
/* After bms_process(), handle changes since the first valid report. */
if (bms_get_events(&bms) & BMS_EVENT_PROBLEMS_CHANGED) {
    uint8_t count;
    bms_problem_t problem;
    if (bms_get_problem_count(&bms, &count)) {
        for (size_t i = 0; i < count; ++i) {
            if (bms_get_problem(&bms, i, &problem)) {
                /* Use problem.type and problem.severity here. */
            }
        }
    }
}
```

Every valid report sets `PROBLEMS_UPDATED` and marks `PROBLEMS` in
`was_updated()`. The first establishes a baseline. Each subsequent change
in the raw mask also sets `PROBLEMS_CHANGED`, including a return to zero.
Within a single call, flags accumulate across frames and getters return
the last report. A change and reversal can therefore set the change flag.

Each set bit produces one entry in ascending bit order. Categories can
repeat. Unmapped bits produce `UNKNOWN` with `WARNING` severity. Keep the
raw code to distinguish bits. The highest severity wins, ordered from
`OK` through `INFO`, `WARNING`, `PROTECTION` and `FAULT`. These are library
classifications. They do not determine whether an output is enabled.

## Product-specific APIs

Use `bms.product` for operations that only make sense on a particular
profile. JK02 returns `None`. All state belongs to the same decoder instance.

Daly D2 and 81 expose `bms.product.get_problem_code()` through
[`bms_daly_modbus_get_problem_code`](../c_library/include/bms_daly_modbus.h).
Only [known register layouts](protocols/Daly.md#raw-problem-register) return
a value. These profiles have no common problem mapping or problem events.

Daly A5 exposes local addressing and the mode code.

```python
from bmsbridge import BMS, Request

bms = BMS("daly-a5")
a5 = bms.product
a5.configure(request_address=0x41, response_address=2, request_fill=0xAA)
query = bms.get_request(Request.CAPACITY_REMAINING)
# Send query and pass incoming bytes to bms.process() in the application.
mode = a5.get_mode_code()  # None until a valid 0x93 reply
```

C applications can include [bms_daly_a5.h](../c_library/include/bms_daly_a5.h)
and call `bms_daly_a5_available`, `bms_daly_a5_configure` and
`bms_daly_a5_get_mode_code`. These functions return false on other profiles.
The mode code is the raw board-reported byte. The library makes no inference
about output state or permission to charge or discharge. See [A5 addressing](protocols/Daly.md#a5-addressing).

## Naming and indexing

Use the same names in Python and C, adding the `bms_` prefix in C.
Use `get_cell_*` and `set_cell_*` for cell measurements and operations.
Pack-level getters omit `cell_`. A plural noun returns a collection.
Use `_idx` for an index and `_count` for a quantity.

Use zero-based indices in both languages. For example,
`get_cell_voltage(0)` corresponds to the first element of `get_cell_voltages()`
and physical cell 1. Convert to hardware labels for display only.

## Units and sign conventions

Drivers return volts (V), amperes (A), watts (W), ampere-hours (Ah),
watt-hours (Wh), ohms (Ω), degrees Celsius (°C) and seconds. SOC and SOH
use 0–100 percent. Pack current is positive during charging and negative
during discharging. Normalize vendor conventions before exposing readings.

## Measurements and receive state

| Python method | Meaning |
| --- | --- |
| `reset_recv_data()` | Clear cached readings, validity flags and partial frames. Keep device selection and capabilities. Send nothing to the BMS. |
| `get_capacity()` | Configured full pack capacity in Ah. |
| `get_capacity_remaining()` | Remaining charge in Ah. |
| `get_cell_count()` | Number of active cells. |
| `get_cell_voltage(cell_idx)` | Voltage of one cell in V. |
| `get_cell_voltages()` | Cell voltages in index order. |
| Planned · `get_cell_voltage_min()`, `get_cell_voltage_max()` | Lowest and highest cell voltages in V. |
| Planned · `get_cell_voltage_avg()`, `get_cell_voltage_delta()` | Mean and max minus min in V. |
| Planned · `get_cell_voltage_min_idx()`, `get_cell_voltage_max_idx()` | Indices of the lowest and highest voltage cells. |
| Planned · `get_cell_resistance(cell_idx)` | Reported connection resistance in ohms. |
| `get_cell_temperature_count()` | Number of present cell temperature probes, excluding MOSFET and controller sensors. |
| Planned · `get_cell_temperature(cell_idx)` | Temperature in °C for a cell with a known probe mapping. Return no value if unmapped. |

A probe can cover several cells. JK reports probe channels without identifying
their physical cell placement. For these readings use
`get_cell_temperature_probe(probe_idx)` with `get_cell_temperature_count()`.
Never infer cell placement from probe order. Reserve `Capability.TEMPERATURES`
for probe readings and add a separate capability for mapped per-cell readings
when a driver provides them. MOSFET temperature is outside the initial API.

## Communication and decoding

Create one decoder per physical BMS with `BMS(device)`. The application owns
all I/O, including connections, polling, writes, subscriptions and retries.
Neither the Python nor C API accepts a transport object or I/O callbacks.
The application routes incoming bytes to the correct instance.

```python
bms = BMS("jk-bd6a32s15p")
print(bms.get_cell_voltage(0))  # None before the first valid cell reading

while True:
    payload = SomeReader.read()
    status = bms.process(payload)
    print(f"Status: {status}")
    print(bms.get_cell_voltage(0))  # e.g. 3.25 volts
```

A GATT notification handler can pass a characteristic value containing all
cell voltages directly to `bms.process(payload)`. One decoded dataset can
update several getters. If the bytes alone cannot identify the dataset,
the application must preserve the characteristic identity when routing it.
One option under consideration is `process(payload, message_id=...)`.
An incoming identifier routes bytes to a decoder. The last message type
describes the decoded content. Ordinary byte streams need no identifier.

## Processing status and availability

`process(payload)` consumes bytes in arrival order and retains partial frames.
Return `Status.UPDATED` if any message was decoded, even if its values repeated.
Otherwise return `Status.INVALID` if bytes were rejected or `Status.INCOMPLETE`
if more input is needed. C uses `BMS_STATUS_*` constants.

Getters return cached data. A missing value yields `None` in Python. C getters
report availability separately from the value. Zero is a valid measurement.
Invalid or partial input leaves previous readings intact. The application
tracks freshness.

## Diagnostics and freshness

`get_last_error()` describes the most recent rejection in this processing
call, or `Error.NONE` when nothing was rejected. A valid frame and a rejected
frame in the same call yield `UPDATED` with a diagnostic. Incomplete input
alone is not an error. Empty input yields `INCOMPLETE` without discarding
buffered bytes.

Receive errors include `INVALID_CHECKSUM`, `INVALID_LENGTH`, `INVALID_HEADER`,
`UNKNOWN_MESSAGE`, `BUFFER_OVERFLOW`, `INVALID_VALUE` and `UNSUPPORTED_PROTOCOL`.
Request builders report `UNSUPPORTED_REQUEST` separately from receive errors.
Expose `get_message_count()`, `get_invalid_message_count()` and
`get_checksum_error_count()` per instance. Count decoded or rejected complete frames,
not fragments. Checksum failures are a subset of rejected frames.
`reset_recv_data()` clears these counters and receive diagnostics.

`was_updated(Capability.PACK_VOLTAGE)` indicates that
the latest call supplied a valid pack voltage, even if unchanged. The caller
can timestamp just the fields it needs. A getter returning a value only
establishes that a valid reading has been received since reset.

## Last message and events

Use `get_last_message_type()` to identify the most recent successfully decoded
message. Use `get_events()` to see what happened during the latest `process()`
call. Both getters are read-only and can be called repeatedly.

| Python | C | Result |
| --- | --- | --- |
| `bms.get_last_message_type()` | `bms_get_last_message_type(&bms)` | One `MessageType` value |
| `bms.received_message(MessageType.STATUS)` | `bms_received_message(&bms, BMS_MESSAGE_STATUS)` | Whether this call completed at least one status message |
| `bms.get_events()` | `bms_get_events(&bms)` | Combined `Event` flags for this call |

Message types are `NONE`, `STATUS`, `SETTINGS` and
`DEVICE_INFO`. Daly also uses `COUNTS`, `CAPACITY`, `CELL_VOLTAGES` and
`TEMPERATURES`. C uses `BMS_MESSAGE_*`. Event flags include
`MEASUREMENTS_UPDATED`, `DEVICE_INFO_UPDATED`, `SETTINGS_UPDATED`,
`PROBLEMS_UPDATED` and `PROBLEMS_CHANGED`.
C uses `BMS_EVENT_*`.

```python
def on_payload(payload):
    status = bms.process(payload)
    if bms.get_events() & Event.MEASUREMENTS_UPDATED:
        update_display(bms)
    if status == Status.UPDATED:
        log_message(bms.get_last_message_type())
```

Initialization and receive reset clear events and set the type to `NONE`.
Each processing call clears events before decoding. Invalid or partial input
alone preserves the last successful type. If status and device information
arrive together, both event flags are set and the last type is `DEVICE_INFO`.
Both types can be queried with `received_message()` until the next call or reset.
An incomplete multipart response does not mark its type as received.
Flags preserve neither order nor counts.

## Other operations

| Methods | Meaning |
| --- | --- |
| `get_request(request)` | Build request bytes for the caller to transmit. |
| `has_data()` | Whether a measurement is currently cached. Device identity, settings, counts and empty probe lists alone return false. |
| `get_voltage()`, `get_current()`, `get_power()` | Pack voltage in V, signed current in A and reported power magnitude in W. |
| `get_cycle_count()` | Unsigned cycle count on JK02 status, Daly D2 status and Daly 81 capacity. Unavailable on A5. |
| `get_soc()`, `get_soh()` | State of charge and health in percent. |
| `get_model()`, `get_firmware_version()` | Device identification when reported. |

For Daly, `Request.STATUS` builds an 8-byte Modbus read or 13-byte A5 query.
See the [polling table](protocols/Daly.md) for additional requests.
For JK, `Request.DEVICE_INFO` and `Request.START_STREAM` return 20 bytes.
Python sizes its request buffer with `bms_get_max_request_size()` and raises
`ValueError` on request failure. In C, `uint8_t buffer[BMS_MAX_REQUEST_SIZE]`
fits every supported request. Pass its size and a length pointer to
`bms_get_request`. Only send the reported length after `BMS_ERROR_NONE`.

With a null instance, C measurement getters return false, pointer getters
return NULL and counters, event flags and array lengths return zero.
The last message and error default to `BMS_MESSAGE_NONE` and `BMS_ERROR_NONE`.
Processing a null instance returns `BMS_STATUS_INVALID`.

C numeric getters return a boolean and write to the output pointer only
on success. Invalid indices return false in C and `None` in Python.
`bms_get_cell_voltages` copies into caller storage and returns the cell
count or zero if unavailable or too small. C string getters return borrowed
pointers valid until the next update or reset. Do not retain them after
the instance is destroyed.
