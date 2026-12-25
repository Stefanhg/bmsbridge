#include <bms.h>

int main(void)
{
    bms_t battery;
    if (!bms_init(&battery, "daly-d2")) return 1;
    return bms_supports(&battery, BMS_CAP_CYCLE_COUNT) ? 0 : 2;
}
