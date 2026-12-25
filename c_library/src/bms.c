#include "bms.h"
#include "jk02.h"
#include "daly.h"
#include <string.h>

#ifndef BMS_ENABLE_JK_BD6A32S15P
#define BMS_ENABLE_JK_BD6A32S15P 1
#endif
#ifndef BMS_ENABLE_JK_B2A8S30P
#define BMS_ENABLE_JK_B2A8S30P 1
#endif
#ifndef BMS_ENABLE_JK_B2A16S
#define BMS_ENABLE_JK_B2A16S 1
#endif

#ifndef BMS_ENABLE_DALY_A5
#define BMS_ENABLE_DALY_A5 1
#endif
#ifndef BMS_ENABLE_DALY_D2
#define BMS_ENABLE_DALY_D2 1
#endif
#ifndef BMS_ENABLE_DALY_81
#define BMS_ENABLE_DALY_81 1
#endif
#define DALY_FEATURES (BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_SOC | \
                       BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES | BMS_CAP_CAPACITY_REMAINING)

#define JK02_FEATURES (BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_SOC | \
                       BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES | BMS_CAP_POWER | \
                       BMS_CAP_SOH | BMS_CAP_CAPACITY | BMS_CAP_CAPACITY_REMAINING | \
                       BMS_CAP_DEVICE_INFO | BMS_CAP_CYCLE_COUNT)


static const bms_device_t devices[] = {
#if BMS_ENABLE_JK_BD6A32S15P
    {"jk-bd6a32s15p", "JK", "JK-BD6A32S15P", "bms", JK02_FEATURES, false, BMS_PROTOCOL_JK02_32S, 32},
#endif
#if BMS_ENABLE_JK_B2A8S30P
    {"jk-b2a8s30p", "JK", "JK-B2A8S30P", "bms", JK02_FEATURES, false, BMS_PROTOCOL_JK02_32S, 8},
#endif
#if BMS_ENABLE_JK_B2A16S
    {"jk-b2a16s", "JK", "JK-B2A16S", "balancer", BMS_CAP_CELL_VOLTAGES, false, BMS_PROTOCOL_NONE, 16},
#endif
#if BMS_ENABLE_DALY_A5
    {"daly-a5", "Daly", "A5", "bms", DALY_FEATURES, false, BMS_PROTOCOL_DALY_A5, 48},
#endif
#if BMS_ENABLE_DALY_D2
    {"daly-d2", "Daly", "D2", "bms", DALY_FEATURES | BMS_CAP_CYCLE_COUNT, false, BMS_PROTOCOL_DALY_D2, 32},
#endif
#if BMS_ENABLE_DALY_81
    {"daly-81", "Daly", "81", "bms", DALY_FEATURES | BMS_CAP_CYCLE_COUNT, false, BMS_PROTOCOL_DALY_81, 48},
#endif
    {0}
};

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
            if (bms->device->protocol == BMS_PROTOCOL_DALY_A5) {
                bms->a5_config.request_address = 0x80;
                bms->a5_config.response_address = 1;
            }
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
    if (bms) *bms = (bms_t){.device = bms->device, .a5_config = bms->a5_config};
}

bms_status_t bms_process(bms_t *bms, const uint8_t *payload, size_t length)
{
    if (!bms) return BMS_STATUS_INVALID;
    bms->received = 0;
    bms->events = 0;
    bms->updated = 0;
    bms->error = BMS_ERROR_NONE;
    if (!bms->device || bms->device->protocol == BMS_PROTOCOL_NONE)
        bms->error = BMS_ERROR_UNSUPPORTED_PROTOCOL;
    else if (!payload && length)
        bms->error = BMS_ERROR_INVALID_LENGTH;
    else if (bms->device->protocol == BMS_PROTOCOL_JK02_32S)
        jk02_feed(bms, payload, length);
    else
        daly_feed(bms, payload, length);

    if (bms->events) return BMS_STATUS_UPDATED;
    return bms->error ? BMS_STATUS_INVALID : BMS_STATUS_INCOMPLETE;
}

bms_error_t bms_get_request(const bms_t *bms, bms_request_t request,
                            uint8_t *buffer, size_t capacity, size_t *written)
{
    if (!written) return BMS_ERROR_INVALID_LENGTH;
    *written = 0;
    if (!bms || !bms->device || bms->device->protocol == BMS_PROTOCOL_NONE)
        return BMS_ERROR_UNSUPPORTED_PROTOCOL;
    if (bms->device->protocol == BMS_PROTOCOL_JK02_32S)
        return jk02_request(request, buffer, capacity, written);
    return daly_request(bms, request, buffer, capacity, written);
}

bool bms_has_data(const bms_t *bms)
{
    return bms && (bms->valid & ~BMS_CAP_DEVICE_INFO);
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

uint32_t bms_get_events(const bms_t *bms) { return bms->events; }
bms_message_t bms_get_last_message_type(const bms_t *bms) { return bms->last_type; }
bms_error_t bms_get_last_error(const bms_t *bms) { return bms->error; }
uint32_t bms_get_message_count(const bms_t *bms) { return bms->messages; }
uint32_t bms_get_invalid_message_count(const bms_t *bms) { return bms->invalid; }
uint32_t bms_get_checksum_error_count(const bms_t *bms) { return bms->checksum_errors; }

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
    if (!bms || !out || (!bms->cell_count && !bms->daly.cells)) return false;
    *out = bms->cell_count ? bms->cell_count : bms->daly.cells;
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

uint32_t bms_get_abi_version(void) { return 2; }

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
const bms_device_t *bms_get_device(const bms_t *bms) { return bms->device; }
#endif
