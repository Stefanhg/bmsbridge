#include "jk02.h"
#include <string.h>

#if BMS_HAS_JK02

enum { FRAME_SIZE = 300, REQUEST_SIZE = 20 };
#if BMS_RX_SIZE < 300 || BMS_MAX_PROBES < 5
#error "JK02 requires a 300-byte receive buffer and five probe slots"
#endif
static const uint8_t header[] = {0x55, 0xaa, 0xeb, 0x90};

static uint16_t le16(const uint8_t *p)
{
    return p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t le32(const uint8_t *p)
{
    return le16(p) | ((uint32_t)le16(p + 2) << 16);
}

static uint8_t sum8(const uint8_t *data, size_t length)
{
    uint8_t sum = 0;
    for (size_t i = 0; i < length; ++i) sum += data[i];
    return sum;
}

static bms_error_t jk02_request(const bms_t *b, bms_request_t request, uint8_t *out, size_t size, size_t *written)
{
    (void)b;
    if (request != BMS_REQUEST_DEVICE_INFO && request != BMS_REQUEST_START_STREAM)
        return BMS_ERROR_UNSUPPORTED_REQUEST;
    if (!out || size < REQUEST_SIZE) return BMS_ERROR_INVALID_LENGTH;
    uint8_t cmd[REQUEST_SIZE] = {0xaa, 0x55, 0x90, 0xeb};
    cmd[4] = request == BMS_REQUEST_DEVICE_INFO ? 0x97 : 0x96;
    cmd[19] = sum8(cmd, 19);
    memcpy(out, cmd, sizeof cmd);
    *written = sizeof cmd;
    return BMS_ERROR_NONE;
}

static bms_error_t decode_status(bms_t *b, const uint8_t *f)
{
    uint32_t mask = le32(f + 70);
    /* Only contiguous packs starting at cell 1 have an unambiguous index map. */
    if (!mask || (mask & (mask + 1u)) || f[173] > 100 || f[190] > 100)
        return BMS_ERROR_INVALID_VALUE;
    uint8_t count = 0;
    for (; mask; mask >>= 1) ++count;
    if (count > b->device->max_cells || count > BMS_MAX_CELLS)
        return BMS_ERROR_INVALID_VALUE;

    /* All validation precedes updates. JK reports positive charge current. */
    b->cell_count = count;
    for (unsigned i = 0; i < count; ++i)
        b->cells[i] = le16(f + 6 + 2*i) / 1000.0f;
    b->voltage = le32(f + 150) / 1000.0f;
    b->power = le32(f + 154) / 1000.0f;
    uint32_t current = le32(f + 158);
    b->current = (current > INT32_MAX ? -(float)(0u - current) : (float)current) / 1000.0f;
    b->soc = f[173];
    b->capacity_remaining = le32(f + 174) / 1000.0f;
    b->cycle_count = le32(f + 182);
    b->soh = f[190];

    /* Compact fitted probes in channel order. Offset 144 is the MOSFET. */
    static const uint16_t offsets[] = {162, 164, 254, 256, 258};
    b->probe_count = 0;
    for (unsigned i = 0; i < sizeof offsets / sizeof offsets[0]; ++i) {
        if (i >= 2 && !(f[294] & (1u << (i + 1)))) continue;
        int32_t raw = le16(f + offsets[i]);
        if (raw > INT16_MAX) raw -= 65536;
        if (raw != -2000) b->probes[b->probe_count++] = raw / 10.0f;
    }
    b->updated |= BMS_CAP_PACK_VOLTAGE | BMS_CAP_CURRENT | BMS_CAP_POWER |
                  BMS_CAP_SOC | BMS_CAP_SOH | BMS_CAP_CYCLE_COUNT | BMS_CAP_CAPACITY_REMAINING |
                  BMS_CAP_CELL_VOLTAGES | BMS_CAP_TEMPERATURES;
    b->events |= BMS_EVENT_MEASUREMENTS_UPDATED;
    b->last_type = BMS_MESSAGE_STATUS;
    return BMS_ERROR_NONE;
}

static bms_error_t decode(bms_t *b)
{
    const uint8_t *f = b->rx;
    switch (f[4]) {
    case 1:
        if (!f[114] || f[114] > b->device->max_cells) return BMS_ERROR_INVALID_VALUE;
        b->capacity = le32(f + 130) / 1000.0f;
        b->updated |= BMS_CAP_CAPACITY;
        b->events |= BMS_EVENT_SETTINGS_UPDATED;
        b->last_type = BMS_MESSAGE_SETTINGS;
        return BMS_ERROR_NONE;
    case 2:
        return decode_status(b, f);
    case 3:
        memcpy(b->model, f + 6, sizeof b->model - 1);
        memcpy(b->firmware, f + 30, sizeof b->firmware - 1);
        b->updated |= BMS_CAP_DEVICE_INFO;
        b->events |= BMS_EVENT_DEVICE_INFO_UPDATED;
        b->last_type = BMS_MESSAGE_DEVICE_INFO;
        return BMS_ERROR_NONE;
    default:
        return BMS_ERROR_UNKNOWN_MESSAGE;
    }
}

static void jk02_feed(bms_t *b, const uint8_t *data, size_t length)
{
    for (size_t i = 0; i < length; ++i) {
        if (b->used < sizeof header && data[i] != header[b->used]) {
            b->error = BMS_ERROR_INVALID_HEADER;
            b->used = data[i] == header[0] ? 1 : 0;
            b->rx[0] = header[0];
            continue;
        }
        b->rx[b->used++] = data[i];
        if (b->used < FRAME_SIZE) continue;

        if (sum8(b->rx, FRAME_SIZE - 1) != b->rx[FRAME_SIZE - 1]) {
            ++b->invalid;
            ++b->checksum_errors;
            b->error = BMS_ERROR_INVALID_CHECKSUM;
            /* A truncated frame may have swallowed the start of the next. */
            size_t skip = 1;
            for (; skip < FRAME_SIZE; ++skip) {
                size_t n = FRAME_SIZE - skip;
                if (n > sizeof header) n = sizeof header;
                if (!memcmp(b->rx + skip, header, n)) break;
            }
            b->used -= skip;
            memmove(b->rx, b->rx + skip, b->used);
            continue;
        }
        b->used = 0;
        bms_error_t error = decode(b);
        if (error) {
            b->error = error;
            ++b->invalid;
        } else {
            b->received |= UINT32_C(1) << b->last_type;
            b->valid |= b->updated;
            ++b->messages;
        }
    }
}

const bms_driver_t jk02_driver = {
    .process = jk02_feed,
    .request = jk02_request,
};
#endif
