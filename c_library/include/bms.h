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

#define BMS_MAX_CELLS 48
#define BMS_MAX_PROBES 16
#define BMS_RX_SIZE 300

typedef enum { BMS_PROTOCOL_NONE, BMS_PROTOCOL_JK02_32S, BMS_PROTOCOL_DALY_A5,
               BMS_PROTOCOL_DALY_D2, BMS_PROTOCOL_DALY_81 } bms_protocol_t;
typedef enum { BMS_STATUS_INCOMPLETE, BMS_STATUS_UPDATED, BMS_STATUS_INVALID } bms_status_t;
typedef enum { BMS_MESSAGE_NONE, BMS_MESSAGE_SETTINGS, BMS_MESSAGE_STATUS,
               BMS_MESSAGE_DEVICE_INFO, BMS_MESSAGE_CELL_VOLTAGES,
               BMS_MESSAGE_TEMPERATURES, BMS_MESSAGE_CAPACITY, BMS_MESSAGE_COUNTS } bms_message_t;
typedef enum { BMS_EVENT_MEASUREMENTS_UPDATED = 1, BMS_EVENT_SETTINGS_UPDATED = 2,
               BMS_EVENT_DEVICE_INFO_UPDATED = 4 } bms_event_t;
typedef enum { BMS_ERROR_NONE, BMS_ERROR_INVALID_CHECKSUM, BMS_ERROR_INVALID_LENGTH,
               BMS_ERROR_INVALID_HEADER, BMS_ERROR_UNKNOWN_MESSAGE,
               BMS_ERROR_BUFFER_OVERFLOW, BMS_ERROR_INVALID_VALUE,
               BMS_ERROR_UNSUPPORTED_PROTOCOL, BMS_ERROR_UNSUPPORTED_REQUEST } bms_error_t;
typedef enum { BMS_REQUEST_DEVICE_INFO, BMS_REQUEST_START_STREAM, BMS_REQUEST_STATUS,
               BMS_REQUEST_CAPACITY_REMAINING, BMS_REQUEST_COUNTS,
               BMS_REQUEST_CELL_VOLTAGES, BMS_REQUEST_TEMPERATURES } bms_request_t;

typedef struct {
    const char *id;
    const char *manufacturer;
    const char *model;
    const char *category;
    bms_capabilities_t capabilities;
    bool hardware_tested;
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
    uint8_t rx[BMS_RX_SIZE];
    size_t used;
    union {
        struct { uint8_t probes, next_cell, next_probe, mode_code; } daly;
    } state;
    uint8_t announced_cells;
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
bms_error_t bms_get_request(const bms_t *bms, bms_request_t request,
                            uint8_t *buffer, size_t capacity, size_t *written);
bool bms_has_data(const bms_t *bms);
bool bms_was_updated(const bms_t *bms, bms_capabilities_t fields);
bool bms_received_message(const bms_t *bms, bms_message_t type);
uint32_t bms_get_events(const bms_t *bms);
bms_message_t bms_get_last_message_type(const bms_t *bms);
bms_error_t bms_get_last_error(const bms_t *bms);
uint32_t bms_get_message_count(const bms_t *bms);
uint32_t bms_get_invalid_message_count(const bms_t *bms);
uint32_t bms_get_checksum_error_count(const bms_t *bms);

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
