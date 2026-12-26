#include "../driver.h"
#include "bms_daly_a5.h"
#include "bms_daly_modbus.h"
#include <string.h>

#if BMS_HAS_DALY

#define BMS_HAS_MODBUS (BMS_HAS_PROTOCOL_DALY_D2 || BMS_HAS_PROTOCOL_DALY_81)

enum { A5_SIZE = 13 };

static uint16_t be16(const uint8_t *p)
{
    return ((uint16_t)p[0] << 8) | p[1];
}

#if BMS_HAS_PROTOCOL_DALY_A5
static uint8_t sum8(const uint8_t *p)
{
    uint8_t sum = 0;
    for (unsigned i = 0; i < A5_SIZE - 1; ++i) sum += p[i];
    return sum;
}

#endif

#if BMS_HAS_MODBUS
static uint16_t crc16(const uint8_t *p, size_t size)
{
    uint16_t crc = 0xffff;
    while (size--) {
        crc ^= *p++;
        for (unsigned i = 0; i < 8; ++i)
            crc = (crc >> 1) ^ ((crc & 1) ? 0xa001 : 0);
    }
    return crc;
}

#endif

#if BMS_HAS_PROTOCOL_DALY_A5
static void daly_init(bms_t *b)
{
    if (b->device->protocol == BMS_PROTOCOL_DALY_A5) {
        b->config.a5.request_address = 0x80;
        b->config.a5.response_address = 1;
    }
}

bool bms_daly_a5_available(const bms_t *b)
{
    return b && b->device && b->device->protocol == BMS_PROTOCOL_DALY_A5;
}

bool bms_daly_a5_configure(bms_t *b, uint8_t request_address,
                           uint8_t response_address, uint8_t request_fill)
{
    if (!bms_daly_a5_available(b) || !response_address || response_address > 16 ||
        (request_address != 0x80 && (request_address < 0x40 || request_address > 0x4f)))
        return false;
    /* A change of address may select another battery. Discard its predecessor's data. */
    bms_reset_recv_data(b);
    b->config.a5.request_address = request_address;
    b->config.a5.response_address = response_address;
    b->config.a5.request_fill = request_fill;
    return true;
}

bool bms_daly_a5_get_mode_code(const bms_t *b, uint8_t *out)
{
    if (!out || !bms_daly_a5_available(b) || !(b->valid & BMS_CAP_CAPACITY_REMAINING))
        return false;
    *out = b->state.daly.mode_code;
    return true;
}

#endif

static bms_error_t daly_request(const bms_t *b, bms_request_t request,
                                uint8_t *out, size_t size, size_t *written)
{
    bms_protocol_t protocol = b->device->protocol;
#if BMS_HAS_PROTOCOL_DALY_A5
    if (protocol == BMS_PROTOCOL_DALY_A5) {
        uint8_t command;
        switch (request) {
        case BMS_REQUEST_STATUS: command = 0x90; break;
        case BMS_REQUEST_CAPACITY_REMAINING: command = 0x93; break;
        case BMS_REQUEST_COUNTS: command = 0x94; break;
        case BMS_REQUEST_CELL_VOLTAGES: command = 0x95; break;
        case BMS_REQUEST_TEMPERATURES: command = 0x96; break;
        default: return BMS_ERROR_UNSUPPORTED_REQUEST;
        }
        if (!out || size < A5_SIZE) return BMS_ERROR_INVALID_LENGTH;
        uint8_t frame[A5_SIZE] = {0xa5, b->config.a5.request_address, command, 8};
        memset(frame + 4, b->config.a5.request_fill, 8);
        frame[12] = sum8(frame);
        memcpy(out, frame, sizeof frame);
        *written = sizeof frame;
        return BMS_ERROR_NONE;
    }
#endif
#if BMS_HAS_MODBUS
    {
        const bool newer = protocol == BMS_PROTOCOL_DALY_81;
        if (!newer && protocol != BMS_PROTOCOL_DALY_D2) return BMS_ERROR_UNSUPPORTED_PROTOCOL;
        if (request != BMS_REQUEST_STATUS && !(newer && request == BMS_REQUEST_CAPACITY_REMAINING))
            return BMS_ERROR_UNSUPPORTED_REQUEST;
        if (!out || size < 8) return BMS_ERROR_INVALID_LENGTH;
        const bool second = request == BMS_REQUEST_CAPACITY_REMAINING;
        uint8_t frame[8] = {newer ? 0x81 : 0xd2, 3, 0, second ? 0x41 : 0, 0,
                            newer && !second ? 64 : 62};
        uint16_t crc = crc16(frame, 6);
        frame[6] = (uint8_t)crc;
        frame[7] = (uint8_t)(crc >> 8);
        memcpy(out, frame, sizeof frame);
        *written = sizeof frame;
        return BMS_ERROR_NONE;
    }
#else
    return BMS_ERROR_UNSUPPORTED_PROTOCOL;
#endif
}

static void publish(bms_t *b, bms_message_t type, bms_capabilities_t fields)
{
    b->valid |= fields;
    b->updated |= fields;
    b->received |= UINT32_C(1) << type;
    b->last_type = type;
    b->events |= type == BMS_MESSAGE_COUNTS ? BMS_EVENT_SETTINGS_UPDATED
                                            : BMS_EVENT_MEASUREMENTS_UPDATED;
}

#define TOTALS (BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_SOC)

#if BMS_HAS_MODBUS
#if BMS_RX_SIZE < 135 || BMS_MAX_CELLS < 48 || BMS_MAX_PROBES < 8
#error "Insufficient buffer or measurement storage for Daly Modbus"
#endif
bool bms_daly_modbus_available(const bms_t *b)
{
    return b && b->device && (b->device->protocol == BMS_PROTOCOL_DALY_D2 ||
                              b->device->protocol == BMS_PROTOCOL_DALY_81);
}

bool bms_daly_modbus_get_problem_code(const bms_t *b, uint64_t *out)
{
    if (!out || !bms_daly_modbus_available(b) || !b->daly_code_valid) return false;
    *out = b->state.problem_code;
    return true;
}

static void store_code(bms_t *b, const uint8_t *p, unsigned bytes)
{
    uint64_t code = 0;
    for (unsigned i = 0; i < bytes; ++i) code = (code << 8) | p[i];
    b->state.problem_code = code;
    b->daly_code_valid = true;
}

static bms_error_t modbus(bms_t *b, const uint8_t *p)
{
    const bool newer = b->device->protocol == BMS_PROTOCOL_DALY_81;
    if (newer && b->rx[2] == 124) {
        b->capacity_remaining = be16(p + 20) / 10.0f;
        b->cycle_count = be16(p + 22);
        store_code(b, p + 88, 4);
        publish(b, BMS_MESSAGE_CAPACITY, BMS_CAP_CAPACITY_REMAINING | BMS_CAP_CYCLE_COUNT);
        return BMS_ERROR_NONE;
    }
    const unsigned base = newer ? 112 : 80;
    const unsigned cells = be16(p + (newer ? 120 : 98));
    const unsigned probes = be16(p + (newer ? 122 : 100));
    const unsigned soc = be16(p + base + 4);
    if (!cells || cells > b->device->max_cells || cells > (newer ? 48u : 32u) ||
        probes > 8 || soc > 1000)
        return BMS_ERROR_INVALID_VALUE;
    b->voltage = be16(p + base) / 10.0f;
    b->current = ((int32_t)be16(p + base + 2) - 30000) / 10.0f;
    b->soc = soc / 10.0f;
    b->cell_count = (uint8_t)cells;
    for (unsigned i = 0; i < cells; ++i)
        b->cells[i] = be16(p + 2*i) / 1000.0f;
    b->probe_count = 0;
    for (unsigned i = 0; i < probes; ++i) {
        uint16_t raw = be16(p + base - 16 + 2*i);
        if (raw < 255) b->probes[b->probe_count++] = (int)raw - 40;
    }
    bms_capabilities_t fields = TOTALS | BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES;
    if (!newer) {
        b->capacity_remaining = be16(p + 96) / 10.0f;
        b->cycle_count = be16(p + 102);
        /* Only the 62-register layout has a verified problem register offset. */
        if (b->rx[2] == 124) store_code(b, p + 116, 8);
        else b->daly_code_valid = false;
        fields |= BMS_CAP_CAPACITY_REMAINING | BMS_CAP_CYCLE_COUNT;
    }
    publish(b, BMS_MESSAGE_STATUS, fields);
    return BMS_ERROR_NONE;
}

#endif

#if BMS_HAS_PROTOCOL_DALY_A5
/* A5 consumes 13 bytes at a time. Stage the two multipart datasets in the
 * unused tail of the same instance's RX buffer until all pages arrive. */
#if BMS_MAX_CELLS < 48 || BMS_MAX_PROBES < 16
#error "Daly profiles require 48 cell slots and 16 probe slots"
#endif
#if BMS_RX_SIZE < 13 + 2 * BMS_MAX_CELLS + BMS_MAX_PROBES
#error "Receive buffer too small for Daly frames"
#endif
static bms_error_t page(bms_t *b, const uint8_t *p, bool cells)
{
    unsigned count = cells ? b->announced_cells : b->state.daly.probes;
    unsigned per_page = cells ? 3 : 7;
    uint8_t *next = cells ? &b->state.daly.next_cell : &b->state.daly.next_probe;
    uint8_t *stage = b->rx + A5_SIZE + (cells ? 0 : 2 * BMS_MAX_CELLS);
    if (p[0] == 1) *next = 1;
    if (!count || !*next || p[0] != *next) {
        *next = 0;
        return BMS_ERROR_INVALID_VALUE;
    }
    unsigned start = (*next - 1u) * per_page;
    if (start >= count) return BMS_ERROR_INVALID_VALUE;
    unsigned n = count - start;
    if (n > per_page) n = per_page;
    unsigned width = cells ? 2 : 1;
    memcpy(stage + start * width, p + 1, n * width);
    if (start + n < count) {
        ++*next;
        return BMS_ERROR_NONE;
    }
    *next = 0;
    if (cells) {
        b->cell_count = (uint8_t)count;
        for (unsigned i = 0; i < count; ++i)
            b->cells[i] = be16(stage + 2*i) / 1000.0f;
        publish(b, BMS_MESSAGE_CELL_VOLTAGES, BMS_CAP_CELL_VOLTAGES);
    } else {
        b->probe_count = 0;
        for (unsigned i = 0; i < count; ++i)
            if (stage[i] != 255) b->probes[b->probe_count++] = (int)stage[i] - 40;
        publish(b, BMS_MESSAGE_TEMPERATURES, BMS_CAP_TEMPERATURES);
    }
    return BMS_ERROR_NONE;
}

static bms_error_t classic(bms_t *b, const uint8_t *p)
{
    switch (b->rx[2]) {
    case 0x90:
        if (be16(p + 6) > 1000) return BMS_ERROR_INVALID_VALUE;
        b->voltage = be16(p) / 10.0f;
        b->current = (30000 - (int32_t)be16(p + 4)) / 10.0f;
        b->soc = be16(p + 6) / 10.0f;
        publish(b, BMS_MESSAGE_STATUS, TOTALS);
        break;
    case 0x93:
        b->state.daly.mode_code = p[0];
        b->capacity_remaining = (((uint32_t)be16(p + 4) << 16) | be16(p + 6)) / 1000.0f;
        publish(b, BMS_MESSAGE_CAPACITY, BMS_CAP_CAPACITY_REMAINING);
        break;
    case 0x94:
        if (!p[0] || p[0] > b->device->max_cells || p[0] > BMS_MAX_CELLS || p[1] > BMS_MAX_PROBES)
            return BMS_ERROR_INVALID_VALUE;
        if (p[0] != b->announced_cells) {
            b->cell_count = 0;
            b->valid &= ~BMS_CAP_CELL_VOLTAGES;
            b->updated &= ~BMS_CAP_CELL_VOLTAGES;
        }
        if (p[1] != b->state.daly.probes) {
            b->probe_count = 0;
            b->valid &= ~BMS_CAP_TEMPERATURES;
            b->updated &= ~BMS_CAP_TEMPERATURES;
        }
        b->announced_cells = p[0];
        b->state.daly.probes = p[1];
        b->state.daly.next_cell = b->state.daly.next_probe = 0;
        publish(b, BMS_MESSAGE_COUNTS, p[1] ? 0 : BMS_CAP_TEMPERATURES);
        break;
    case 0x95: return page(b, p, true);
    case 0x96: return page(b, p, false);
    default: return BMS_ERROR_UNKNOWN_MESSAGE;
    }
    return BMS_ERROR_NONE;
}

#endif

static void reject(bms_t *b, bms_error_t error)
{
    b->error = error;
    ++b->invalid;
    if (error == BMS_ERROR_INVALID_CHECKSUM) ++b->checksum_errors;
#if BMS_HAS_PROTOCOL_DALY_A5
    if (b->device->protocol == BMS_PROTOCOL_DALY_A5)
        b->state.daly.next_cell = b->state.daly.next_probe = 0;
#endif
}

/* Return false only on checksum failure so the caller can resynchronize. */
static bool accept_frame(bms_t *b, size_t size)
{
    const uint8_t *f = b->rx;
    bms_error_t error;
#if BMS_HAS_PROTOCOL_DALY_A5
    if (b->device->protocol == BMS_PROTOCOL_DALY_A5) {
        if (sum8(f) != f[12]) return false;
        if (f[1] != b->config.a5.response_address) {
            /* Consume the entire echo or foreign reply, including embedded A5 bytes. */
            b->error = BMS_ERROR_INVALID_HEADER;
            return true;
        }
        error = classic(b, f + 4);
    } else
#endif
    {
#if BMS_HAS_MODBUS
        if (crc16(f, size - 2) != (uint16_t)(f[size - 2] | ((uint16_t)f[size - 1] << 8)))
            return false;
        error = modbus(b, f + 3);
#else
        (void)size;
        error = BMS_ERROR_UNSUPPORTED_PROTOCOL;
#endif
    }
    if (error) reject(b, error);
    else ++b->messages;
    return true;
}

static void daly_feed(bms_t *b, const uint8_t *data, size_t length)
{
    bool a5 = b->device->protocol == BMS_PROTOCOL_DALY_A5;
    bool d2 = b->device->protocol == BMS_PROTOCOL_DALY_D2;
    uint8_t address = a5 ? 0xa5 : d2 ? 0xd2 : 0x51;
    for (size_t i = 0; i < length; ++i) {
        b->rx[b->used++] = data[i];
        while (b->used) {
            uint8_t *f = b->rx;
            size_t size = A5_SIZE;
            bool matches = f[0] == address ||
                           (b->device->protocol == BMS_PROTOCOL_DALY_81 && f[0] == 0x81);
            if (!matches || (!a5 && b->used > 1 && f[1] != 3)) {
                if (!b->error) b->error = BMS_ERROR_INVALID_HEADER;
            } else if (b->used < (a5 ? 4u : 3u)) {
                break;
            } else if (a5 ? f[3] != 8 : !(f[2] == 124 || (d2 ? f[2] == 130 : f[2] == 128))) {
                reject(b, BMS_ERROR_INVALID_LENGTH);
            } else {
                if (!a5) size = 5u + f[2];
                if (b->used < size) break;
                if (accept_frame(b, size)) {
                    b->used -= size;
                    memmove(f, f + size, b->used);
                    continue;
                }
                reject(b, BMS_ERROR_INVALID_CHECKSUM);
            }
            /* Retain a possible header embedded in a truncated frame. */
            --b->used;
            memmove(f, f + 1, b->used);
        }
    }
}

const bms_driver_t daly_driver = {
#if BMS_HAS_PROTOCOL_DALY_A5
    .init = daly_init,
#endif
    .process = daly_feed,
    .request = daly_request,
};
#endif
