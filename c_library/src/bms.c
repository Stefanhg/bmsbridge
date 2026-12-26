#include "bms.h"
#include "driver.h"
#include <string.h>

#define DALY_FEATURES (BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_SOC | \
                       BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES | BMS_CAP_CAPACITY_REMAINING)

#define JK02_FEATURES (BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_SOC | \
                       BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES | BMS_CAP_POWER | \
                       BMS_CAP_SOH | BMS_CAP_CAPACITY | BMS_CAP_CAPACITY_REMAINING | \
                       BMS_CAP_DEVICE_INFO | BMS_CAP_CYCLE_COUNT | BMS_CAP_PROBLEMS)


/* The registry is compiled into constant descriptors. Coverage text stays on the host. */
#define BMS_INCLUDE_0(...)
#define BMS_INCLUDE_1(...) __VA_ARGS__
#define BMS_INCLUDE_IMPL(enabled, ...) BMS_INCLUDE_##enabled(__VA_ARGS__)
#define BMS_INCLUDE(enabled, ...) BMS_INCLUDE_IMPL(enabled, __VA_ARGS__)
#define BMS_PROFILE(symbol, id, make, model, category, protocol, cells, features, coverage) \
    BMS_INCLUDE(BMS_ENABLE_##symbol, \
        {id, make, model, category, features, false, BMS_KEY_##protocol, \
         BMS_PROTOCOL_##protocol, cells, &BMS_DRIVER_##protocol},)
static const bms_device_t devices[] = {
#include "profiles.def"
    {0}
};
#undef BMS_PROFILE
#undef BMS_INCLUDE
#undef BMS_INCLUDE_IMPL
#undef BMS_INCLUDE_1
#undef BMS_INCLUDE_0

size_t bms_device_count(void)
{
    return sizeof devices / sizeof devices[0] - 1;
}

const bms_device_t *bms_device_at(size_t index)
{
    return index < bms_device_count() ? &devices[index] : NULL;
}

bool bms_init(bms_t *bms, const char *id)
{
    if (!bms) return false;
    *bms = (bms_t){0};
    if (!id) return false;
    for (size_t i = 0; i < bms_device_count(); ++i) {
        if (strcmp(devices[i].id, id) == 0) {
            bms->device = &devices[i];
            const bms_driver_t *driver = bms->device->driver;
            if (driver && driver->init) driver->init(bms);
            return true;
        }
    }
    return false;
}

bool bms_supports(const bms_t *bms, bms_capabilities_t requested)
{
    return bms && bms->device && requested &&
           (bms->device->capabilities & requested) == requested;
}

void bms_reset_recv_data(bms_t *bms)
{
    if (bms) *bms = (bms_t){.device = bms->device, .config = bms->config};
}

bms_status_t bms_process(bms_t *bms, const uint8_t *payload, size_t length)
{
    if (!bms) return BMS_STATUS_INVALID;
    bms->received = 0;
    bms->events = 0;
    bms->updated = 0;
    bms->error = BMS_ERROR_NONE;
    if (!bms->device || !bms->device->driver)
        bms->error = BMS_ERROR_UNSUPPORTED_PROTOCOL;
    else if (!payload && length)
        bms->error = BMS_ERROR_INVALID_LENGTH;
    else
        bms->device->driver->process(bms, payload, length);

    if (bms->events) return BMS_STATUS_UPDATED;
    return bms->error ? BMS_STATUS_INVALID : BMS_STATUS_INCOMPLETE;
}

size_t bms_get_max_request_size(void) { return BMS_MAX_REQUEST_SIZE; }

bms_error_t bms_get_request(const bms_t *bms, bms_request_t request,
                            uint8_t *buffer, size_t capacity, size_t *written)
{
    if (!written) return BMS_ERROR_INVALID_LENGTH;
    *written = 0;
    if (!bms || !bms->device || !bms->device->driver)
        return BMS_ERROR_UNSUPPORTED_PROTOCOL;
    if (!bms->device->driver->request) return BMS_ERROR_UNSUPPORTED_REQUEST;
    return bms->device->driver->request(bms, request, buffer, capacity, written);
}

bool bms_has_data(const bms_t *bms)
{
    if (!bms) return false;
    /* Settings, identity and a known empty probe list are metadata. */
    return bms->probe_count > 0 ||
           (bms->valid & ~(BMS_CAP_DEVICE_INFO | BMS_CAP_CAPACITY | BMS_CAP_TEMPERATURES | BMS_CAP_PROBLEMS));
}

bool bms_was_updated(const bms_t *bms, bms_capabilities_t fields)
{
    return bms && fields && (bms->updated & fields) == fields;
}

bool bms_received_message(const bms_t *bms, bms_message_t type)
{
    return bms && type > BMS_MESSAGE_NONE && type <= BMS_MESSAGE_COUNTS &&
           (bms->received & (UINT32_C(1) << type));
}

uint32_t bms_get_events(const bms_t *bms) { return bms ? bms->events : 0; }
bms_message_t bms_get_last_message_type(const bms_t *bms) { return bms ? bms->last_type : BMS_MESSAGE_NONE; }
bms_error_t bms_get_last_error(const bms_t *bms) { return bms ? bms->error : BMS_ERROR_NONE; }
uint32_t bms_get_message_count(const bms_t *bms) { return bms ? bms->messages : 0; }
uint32_t bms_get_invalid_message_count(const bms_t *bms) { return bms ? bms->invalid : 0; }
uint32_t bms_get_checksum_error_count(const bms_t *bms) { return bms ? bms->checksum_errors : 0; }

void bms_publish_problems(bms_t *b, uint64_t code)
{
    if (!bms_supports(b, BMS_CAP_PROBLEMS)) return;
    if ((b->valid & BMS_CAP_PROBLEMS) && b->state.problem_code != code)
        b->events |= BMS_EVENT_PROBLEMS_CHANGED;
    b->state.problem_code = code;
    b->valid |= BMS_CAP_PROBLEMS;
    b->updated |= BMS_CAP_PROBLEMS;
    b->events |= BMS_EVENT_PROBLEMS_UPDATED;
}

bool bms_get_problem_code(const bms_t *b, uint64_t *out)
{
    if (!out || !bms_supports(b, BMS_CAP_PROBLEMS) || !(b->valid & BMS_CAP_PROBLEMS))
        return false;
    *out = b->state.problem_code;
    return true;
}

/* Return active bits in ascending order, including unrecognized vendor bits. */
static bms_problem_t problem_at_bit(const bms_t *b, unsigned bit)
{
    const bms_driver_t *driver = b->device->driver;
    if (driver && bit < driver->problem_bit_count && driver->problem_bits[bit].type)
        return driver->problem_bits[bit];
    return (bms_problem_t){BMS_PROBLEM_UNKNOWN, BMS_SEVERITY_WARNING};
}

bool bms_get_problem_count(const bms_t *b, uint8_t *out)
{
    uint64_t code;
    if (!out || !bms_get_problem_code(b, &code)) return false;
    uint8_t count = 0;
    for (; code; code &= code - 1) ++count;
    *out = count;
    return true;
}

bool bms_get_problem(const bms_t *b, size_t index, bms_problem_t *out)
{
    uint64_t code;
    if (!out || !bms_get_problem_code(b, &code)) return false;
    for (unsigned bit = 0; code; ++bit, code >>= 1) {
        if (!(code & 1)) continue;
        if (index == 0) {
            *out = problem_at_bit(b, bit);
            return true;
        }
        --index;
    }
    return false;
}

bool bms_has_problem(const bms_t *b, bms_problem_type_t type, bool *out)
{
    uint64_t code;
    if (!out || (unsigned)type > BMS_PROBLEM_REMOTE_LOCK ||
        !bms_get_problem_code(b, &code)) return false;
    for (unsigned bit = 0; code; ++bit, code >>= 1) {
        if ((code & 1) && problem_at_bit(b, bit).type == type) {
            *out = true;
            return true;
        }
    }
    *out = false;
    return true;
}

bool bms_get_problem_severity(const bms_t *b, bms_severity_t *out)
{
    uint64_t code;
    if (!out || !bms_get_problem_code(b, &code)) return false;
    bms_severity_t worst = BMS_SEVERITY_OK;
    for (unsigned bit = 0; code; ++bit, code >>= 1) {
        if (!(code & 1)) continue;
        bms_problem_t problem = problem_at_bit(b, bit);
        if (problem.severity > worst) worst = (bms_severity_t)problem.severity;
    }
    *out = worst;
    return true;
}

#define GET_VALUE(name, field, flag, type) \
    bool bms_get_##name(const bms_t *bms, type *out) { \
        if (!bms || !out || !(bms->valid & (flag))) return false; \
        *out = bms->field; \
        return true; \
    }

GET_VALUE(cycle_count, cycle_count, BMS_CAP_CYCLE_COUNT, uint32_t)
GET_VALUE(voltage, voltage, BMS_CAP_PACK_VOLTAGE, float)
GET_VALUE(current, current, BMS_CAP_CURRENT, float)
GET_VALUE(power, power, BMS_CAP_POWER, float)
GET_VALUE(soc, soc, BMS_CAP_SOC, float)
GET_VALUE(soh, soh, BMS_CAP_SOH, float)
GET_VALUE(capacity, capacity, BMS_CAP_CAPACITY, float)
GET_VALUE(capacity_remaining, capacity_remaining, BMS_CAP_CAPACITY_REMAINING, float)
/* A5 announces its cell count before the cell voltage pages arrive. */
bool bms_get_cell_count(const bms_t *bms, uint8_t *out)
{
    if (!bms || !out || (!bms->cell_count && !bms->announced_cells)) return false;
    *out = bms->cell_count ? bms->cell_count : bms->announced_cells;
    return true;
}
GET_VALUE(cell_temperature_count, probe_count, BMS_CAP_TEMPERATURES, uint8_t)

bool bms_get_cell_voltage(const bms_t *bms, size_t index, float *out)
{
    if (!bms || !out || index >= bms->cell_count) return false;
    *out = bms->cells[index];
    return true;
}

size_t bms_get_cell_voltages(const bms_t *bms, float *out, size_t capacity)
{
    if (!bms || !out || capacity < bms->cell_count) return 0;
    memcpy(out, bms->cells, bms->cell_count * sizeof *out);
    return bms->cell_count;
}

bool bms_get_cell_temperature_probe(const bms_t *bms, size_t index, float *out)
{
    if (!bms || !out || index >= bms->probe_count) return false;
    *out = bms->probes[index];
    return true;
}

const char *bms_get_model(const bms_t *bms)
{
    return bms && bms->model[0] ? bms->model : NULL;
}

const char *bms_get_firmware_version(const bms_t *bms)
{
    return bms && bms->firmware[0] ? bms->firmware : NULL;
}

#ifdef BMS_HOST
#include <stdlib.h>

uint32_t bms_get_abi_version(void) { return 6; }

bms_t *bms_create(const char *id)
{
    bms_t *instance = malloc(sizeof *instance);
    if (!bms_init(instance, id)) {
        free(instance);
        return NULL;
    }
    return instance;
}

void bms_destroy(bms_t *bms) { free(bms); }
const bms_device_t *bms_get_device(const bms_t *bms) { return bms ? bms->device : NULL; }
#endif
