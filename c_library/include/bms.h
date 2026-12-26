#ifndef BMS_H
#define BMS_H

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef uint64_t bms_capabilities_t;

#define BMS_CAP_PACK_VOLTAGE  (UINT64_C(1) << 0)
#define BMS_CAP_CURRENT       (UINT64_C(1) << 1)
#define BMS_CAP_SOC           (UINT64_C(1) << 2)
#define BMS_CAP_CELL_VOLTAGES (UINT64_C(1) << 3)
#define BMS_CAP_TEMPERATURES  (UINT64_C(1) << 4)

#define BMS_CAP_POWER              (UINT64_C(1) << 5)
#define BMS_CAP_SOH                (UINT64_C(1) << 6)
#define BMS_CAP_CAPACITY           (UINT64_C(1) << 7)
#define BMS_CAP_CAPACITY_REMAINING (UINT64_C(1) << 8)
#define BMS_CAP_DEVICE_INFO        (UINT64_C(1) << 9)

#define BMS_CAP_CYCLE_COUNT        (UINT64_C(1) << 10)

#define BMS_CAP_PROBLEMS           (UINT64_C(1) << 11)

#define BMS_MAX_CELLS 48
#define BMS_MAX_PROBES 16
#define BMS_RX_SIZE 300
#if BMS_RX_SIZE > UINT16_MAX
#error "Receive buffer size exceeds the frame counter"
#endif
#define BMS_MAX_REQUEST_SIZE 20

typedef enum {
    BMS_PROTOCOL_NONE = 0,
#define BMS_PROTOCOL(name, value, key, driver) BMS_PROTOCOL_##name = value,
#include "bms_protocols.def"
#undef BMS_PROTOCOL
} bms_protocol_t;
typedef enum {
    BMS_STATUS_INCOMPLETE = 0,
    BMS_STATUS_UPDATED = 1,
    BMS_STATUS_INVALID = 2
} bms_status_t;
typedef enum {
    BMS_MESSAGE_NONE = 0,
    BMS_MESSAGE_SETTINGS = 1,
    BMS_MESSAGE_STATUS = 2,
    BMS_MESSAGE_DEVICE_INFO = 3,
    BMS_MESSAGE_CELL_VOLTAGES = 4,
    BMS_MESSAGE_TEMPERATURES = 5,
    BMS_MESSAGE_CAPACITY = 6,
    BMS_MESSAGE_COUNTS = 7
} bms_message_t;
typedef enum {
    BMS_EVENT_MEASUREMENTS_UPDATED = 1,
    BMS_EVENT_SETTINGS_UPDATED = 2,
    BMS_EVENT_DEVICE_INFO_UPDATED = 4,
    BMS_EVENT_PROBLEMS_UPDATED = 8,
    BMS_EVENT_PROBLEMS_CHANGED = 16
} bms_event_t;
typedef enum {
    BMS_ERROR_NONE = 0,
    BMS_ERROR_INVALID_CHECKSUM = 1,
    BMS_ERROR_INVALID_LENGTH = 2,
    BMS_ERROR_INVALID_HEADER = 3,
    BMS_ERROR_UNKNOWN_MESSAGE = 4,
    BMS_ERROR_BUFFER_OVERFLOW = 5,
    BMS_ERROR_INVALID_VALUE = 6,
    BMS_ERROR_UNSUPPORTED_PROTOCOL = 7,
    BMS_ERROR_UNSUPPORTED_REQUEST = 8
} bms_error_t;
typedef enum {
    BMS_REQUEST_DEVICE_INFO = 0,
    BMS_REQUEST_START_STREAM = 1,
    BMS_REQUEST_STATUS = 2,
    BMS_REQUEST_CAPACITY_REMAINING = 3,
    BMS_REQUEST_COUNTS = 4,
    BMS_REQUEST_CELL_VOLTAGES = 5,
    BMS_REQUEST_TEMPERATURES = 6
} bms_request_t;

typedef enum {
    BMS_PROBLEM_UNKNOWN = 0,
    BMS_PROBLEM_CELL_OVERVOLTAGE = 1,
    BMS_PROBLEM_CELL_UNDERVOLTAGE = 2,
    BMS_PROBLEM_PACK_OVERVOLTAGE = 3,
    BMS_PROBLEM_PACK_UNDERVOLTAGE = 4,
    BMS_PROBLEM_CHARGE_OVERCURRENT = 5,
    BMS_PROBLEM_DISCHARGE_OVERCURRENT = 6,
    BMS_PROBLEM_SHORT_CIRCUIT = 7,
    BMS_PROBLEM_CHARGE_OVERTEMPERATURE = 8,
    BMS_PROBLEM_CHARGE_UNDERTEMPERATURE = 9,
    BMS_PROBLEM_DISCHARGE_OVERTEMPERATURE = 10,
    BMS_PROBLEM_DISCHARGE_UNDERTEMPERATURE = 11,
    BMS_PROBLEM_OUTPUT_OVERTEMPERATURE = 12,
    BMS_PROBLEM_SYSTEM_OVERTEMPERATURE = 13,
    BMS_PROBLEM_COMMUNICATION_FAILURE = 14,
    BMS_PROBLEM_OUTPUT_FAILURE = 15,
    BMS_PROBLEM_SENSOR_FAILURE = 16,
    BMS_PROBLEM_WIRE_RESISTANCE = 17,
    BMS_PROBLEM_CELL_COUNT_MISMATCH = 18,
    BMS_PROBLEM_FULLY_CHARGED = 19,
    BMS_PROBLEM_GPS_DISCONNECTED = 20,
    BMS_PROBLEM_PASSWORD_REMINDER = 21,
    BMS_PROBLEM_DISCHARGE_START_FAILURE = 22,
    BMS_PROBLEM_MODULE_ANOMALY = 23,
    BMS_PROBLEM_PROTECTION_RELEASE_FAILURE = 24,
    BMS_PROBLEM_REMOTE_LOCK = 25
} bms_problem_type_t;

typedef enum {
    BMS_SEVERITY_OK = 0,
    BMS_SEVERITY_INFO = 1,
    BMS_SEVERITY_WARNING = 2,
    BMS_SEVERITY_PROTECTION = 3,
    BMS_SEVERITY_FAULT = 4
} bms_severity_t;

/* Fixed-width fields hold bms_problem_type_t and bms_severity_t values. */
typedef struct {
    uint8_t type;
    uint8_t severity;
} bms_problem_t;

typedef struct {
    const char *id;
    const char *manufacturer;
    const char *model;
    const char *category;
    bms_capabilities_t capabilities;
    bool hardware_tested;
    const char *protocol_key;
    bms_protocol_t protocol;
    uint8_t max_cells;
    const struct bms_driver *driver;
} bms_device_t;

typedef struct {
    const bms_device_t *device;
    /* Configuration survives reset. Receive state belongs to the active driver. */
    union {
        struct { uint8_t request_address, response_address, request_fill; } a5;
    } config;
    uint8_t announced_cells;
    bool daly_code_valid;
    uint8_t rx[BMS_RX_SIZE];
    uint16_t used;
    union {
        struct { uint8_t probes, next_cell, next_probe, mode_code; } daly;
        uint64_t problem_code;
    } state;
    bms_capabilities_t valid, updated;
    uint32_t events, messages, invalid, checksum_errors, cycle_count, received;
    bms_message_t last_type;
    bms_error_t error;
    float voltage, current, power, soc, soh, capacity, capacity_remaining;
    float cells[BMS_MAX_CELLS], probes[BMS_MAX_PROBES];
    uint8_t cell_count, probe_count;
    char model[17], firmware[9];
} bms_t;

/* Read-only registry entries live for the lifetime of the library. */
size_t bms_device_count(void);
const bms_device_t *bms_device_at(size_t index);

/* An unknown or disabled ID leaves the instance unselected. */
bool bms_init(bms_t *bms, const char *id);

/* True when every requested feature is declared. Empty requests return false. */
bool bms_supports(const bms_t *bms, bms_capabilities_t requested);

void bms_reset_recv_data(bms_t *bms);
bms_status_t bms_process(bms_t *bms, const uint8_t *payload, size_t length);
size_t bms_get_max_request_size(void);
bms_error_t bms_get_request(const bms_t *bms, bms_request_t request,
                            uint8_t *buffer, size_t capacity, size_t *written);
/* True when at least one measurement is currently available. */
bool bms_has_data(const bms_t *bms);
bool bms_was_updated(const bms_t *bms, bms_capabilities_t fields);
bool bms_received_message(const bms_t *bms, bms_message_t type);
/* NULL instances have zero counters and events, and no last message or error. */
uint32_t bms_get_events(const bms_t *bms);
bms_message_t bms_get_last_message_type(const bms_t *bms);
bms_error_t bms_get_last_error(const bms_t *bms);
uint32_t bms_get_message_count(const bms_t *bms);
uint32_t bms_get_invalid_message_count(const bms_t *bms);
uint32_t bms_get_checksum_error_count(const bms_t *bms);

/* A false return leaves out unchanged. A valid clear report has count 0 and severity OK. */
bool bms_get_problem_count(const bms_t *bms, uint8_t *out);
bool bms_get_problem(const bms_t *bms, size_t index, bms_problem_t *out);
bool bms_has_problem(const bms_t *bms, bms_problem_type_t type, bool *out);
bool bms_get_problem_severity(const bms_t *bms, bms_severity_t *out);
bool bms_get_problem_code(const bms_t *bms, uint64_t *out);

bool bms_get_voltage(const bms_t *bms, float *out);
bool bms_get_current(const bms_t *bms, float *out);
bool bms_get_power(const bms_t *bms, float *out);
bool bms_get_soc(const bms_t *bms, float *out);
bool bms_get_soh(const bms_t *bms, float *out);
bool bms_get_capacity(const bms_t *bms, float *out);
bool bms_get_capacity_remaining(const bms_t *bms, float *out);
bool bms_get_cycle_count(const bms_t *bms, uint32_t *out);
bool bms_get_cell_count(const bms_t *bms, uint8_t *out);
bool bms_get_cell_voltage(const bms_t *bms, size_t index, float *out);
/* Copy the complete array. Returns zero if unavailable or too small. */
size_t bms_get_cell_voltages(const bms_t *bms, float *out, size_t capacity);
bool bms_get_cell_temperature_count(const bms_t *bms, uint8_t *out);
bool bms_get_cell_temperature_probe(const bms_t *bms, size_t index, float *out);
const char *bms_get_model(const bms_t *bms);
const char *bms_get_firmware_version(const bms_t *bms);

#ifdef BMS_HOST
uint32_t bms_get_abi_version(void);
bms_t *bms_create(const char *id);
void bms_destroy(bms_t *bms);
const bms_device_t *bms_get_device(const bms_t *bms);
#endif

#ifdef __cplusplus
}
#endif
#endif
