#include "bms.h"
#include "bms_daly_a5.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>

int main(void)
{
    bms_t first, second;
    assert(!bms_device_at(bms_device_count()));
    for (size_t i = 0; i < bms_device_count(); ++i) {
        const bms_device_t *device = bms_device_at(i);
        assert(bms_init(&first, device->id));
        assert(first.device == device && device->driver);
        assert(device->protocol_key && device->protocol_key[0]);
        assert(device->max_cells <= BMS_MAX_CELLS);
        assert(bms_supports(&first, device->capabilities));
        for (int kind = BMS_REQUEST_DEVICE_INFO; kind <= BMS_REQUEST_TEMPERATURES; ++kind) {
            uint8_t buffer[BMS_MAX_REQUEST_SIZE];
            size_t length;
            bms_error_t result = bms_get_request(&first, (bms_request_t)kind,
                                                 buffer, sizeof buffer, &length);
            assert(result == BMS_ERROR_UNSUPPORTED_REQUEST ||
                   (result == BMS_ERROR_NONE && length && length <= sizeof buffer));
        }
    }
    assert(bms_init(&first, "jk-bd6a32s15p"));
    assert(!bms_init(&second, "jk-b2a16s"));
    assert(bms_process(&second, NULL, 0) == BMS_STATUS_INVALID);
    assert(bms_get_last_error(&second) == BMS_ERROR_UNSUPPORTED_PROTOCOL);
    assert(bms_init(&second, "daly-a5"));
    assert(bms_supports(&first, BMS_CAP_CELL_VOLTAGES | BMS_CAP_SOC));
    assert(!bms_supports(&second, BMS_CAP_CELL_VOLTAGES | BMS_CAP_POWER));
    assert(!bms_supports(&first, 0));
    assert(sizeof(bms_problem_t) == 2);
    uint8_t count = 42;
    bool active = false;
    bms_problem_t problem;
    bms_severity_t severity;
    uint64_t code;
    assert(!bms_get_problem_count(&first, &count) && count == 42);
    assert(!bms_get_problem_code(NULL, &code));
    assert(!bms_has_problem(&second, BMS_PROBLEM_UNKNOWN, &active));
    float value = 42;
    assert(!bms_has_data(NULL));
    assert(!bms_get_voltage(NULL, &value) && value == 42);
    assert(bms_get_events(NULL) == 0);
    assert(bms_get_last_message_type(NULL) == BMS_MESSAGE_NONE);
    assert(bms_get_last_error(NULL) == BMS_ERROR_NONE);
    assert(bms_get_message_count(NULL) == 0);
    assert(bms_get_invalid_message_count(NULL) == 0);
    assert(bms_get_checksum_error_count(NULL) == 0);
#ifdef BMS_HOST
    assert(!bms_get_device(NULL));
#endif
    uint8_t cmd[BMS_MAX_REQUEST_SIZE];
    assert(bms_get_max_request_size() == sizeof cmd);
    size_t written;
    assert(!bms_get_voltage(&first, &value) && value == 42);
    assert(bms_get_request(&first, BMS_REQUEST_START_STREAM, cmd, 19, &written)
           == BMS_ERROR_INVALID_LENGTH && written == 0);
    assert(bms_get_request(&first, BMS_REQUEST_START_STREAM, cmd, sizeof cmd, &written)
           == BMS_ERROR_NONE && written == 20 && cmd[4] == 0x96);
    uint8_t frame[300] = {0x55, 0xaa, 0xeb, 0x90, 2};
    frame[70] = 1;
    frame[6] = 0xb2;
    frame[7] = 0x0c;
    for (size_t i = 0; i < 299; ++i) frame[299] += frame[i];
    for (size_t i = 0; i < 299; ++i)
        assert(bms_process(&first, frame+i, 1) == BMS_STATUS_INCOMPLETE);
    assert(bms_process(&first, frame+299, 1) == BMS_STATUS_UPDATED);
    assert(bms_get_cell_voltage(&first, 0, &value) && value == 3.25f);
    assert(!bms_get_cell_voltage(&first, 1, &value));
    assert(bms_get_problem_count(&first, &count) && !count);
    assert(bms_get_problem_severity(&first, &severity) && severity == BMS_SEVERITY_OK);
    assert(!bms_get_problem(&first, 0, &problem));
    frame[166] = 9;
    frame[299] += 9;
    assert(bms_process(&first, frame, sizeof frame) == BMS_STATUS_UPDATED);
    assert(bms_get_events(&first) & BMS_EVENT_PROBLEMS_CHANGED);
    assert(bms_get_problem_code(&first, &code) && code == 9);
    assert(bms_get_problem_count(&first, &count) && count == 2);
    assert(bms_get_problem(&first, 1, &problem) && problem.type == BMS_PROBLEM_UNKNOWN);
    assert(bms_has_problem(&first, BMS_PROBLEM_WIRE_RESISTANCE, &active) && active);
    assert(!bms_get_problem(&first, 2, &problem));
    assert(!bms_get_problem(&first, 0, NULL));
    assert(!bms_get_cell_voltage(&first, 0, NULL));
    assert(bms_process(&first, NULL, 1) == BMS_STATUS_INVALID);
    assert(bms_get_last_error(&first) == BMS_ERROR_INVALID_LENGTH);
    bms_reset_recv_data(&first);
    assert(!bms_has_data(&first) && bms_supports(&first, BMS_CAP_SOC));
    assert(bms_init(&second, "daly-d2"));
    assert(bms_get_request(&second, BMS_REQUEST_STATUS, cmd, 7, &written)
           == BMS_ERROR_INVALID_LENGTH && written == 0);
    assert(bms_get_request(&second, BMS_REQUEST_STATUS, cmd, 8, &written)
           == BMS_ERROR_NONE && written == 8 && cmd[6] == 0xd7 && cmd[7] == 0xb9);
    assert(bms_init(&second, "daly-a5"));
    const uint8_t totals[] = {0xa5, 1, 0x90, 8, 1, 8, 0, 0, 0x75, 0x62, 3, 0x11, 0x32};
    assert(bms_process(&second, totals, sizeof totals) == BMS_STATUS_UPDATED);
    assert(bms_get_current(&second, &value) && value == -5);
    assert(bms_received_message(&second, BMS_MESSAGE_STATUS));
    assert(!bms_received_message(&second, (bms_message_t)255));
    assert(!bms_daly_a5_available(&first));
    assert(bms_daly_a5_configure(&second, 0x41, 2, 0xaa));
    assert(!bms_has_data(&second));
    assert(bms_process(&second, totals, sizeof totals) == BMS_STATUS_INVALID);
    assert(!bms_received_message(&second, BMS_MESSAGE_STATUS));
    uint32_t cycles = 777;
    assert(!bms_get_cycle_count(&second, &cycles) && cycles == 777);
    assert(!bms_init(&first, "unknown"));
    assert(!bms_supports(&first, BMS_CAP_SOC));
}
