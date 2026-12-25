#include <bms_daly_a5.h>

int main()
{
    bms_t battery{};
    if (!bms_init(&battery, "daly-a5")) return 1;
    if (!bms_daly_a5_configure(&battery, 0x41, 2, 0xaa)) return 2;
    uint8_t bytes[13];
    size_t written;
    if (bms_get_request(&battery, BMS_REQUEST_STATUS, bytes, sizeof bytes, &written)
        != BMS_ERROR_NONE) return 3;
    return written == sizeof bytes && bytes[1] == 0x41 ? 0 : 4;
}
