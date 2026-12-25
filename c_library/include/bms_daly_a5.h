#ifndef BMS_DALY_A5_H
#define BMS_DALY_A5_H

#include "bms.h"

#ifdef __cplusplus
extern "C" {
#endif

/* Optional local decoder settings. These functions never command the battery. */
bool bms_daly_a5_available(const bms_t *bms);
bool bms_daly_a5_configure(bms_t *bms, uint8_t request_address,
                           uint8_t response_address, uint8_t request_fill);
/* Uninterpreted byte 0 of the last valid 0x93 reply. */
bool bms_daly_a5_get_mode_code(const bms_t *bms, uint8_t *out);

#ifdef __cplusplus
}
#endif
#endif
