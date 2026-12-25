#ifndef BMS_DRIVER_H
#define BMS_DRIVER_H
#include "bms.h"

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

#define BMS_HAS_JK02 (BMS_ENABLE_JK_BD6A32S15P || BMS_ENABLE_JK_B2A8S30P)
#define BMS_HAS_DALY (BMS_ENABLE_DALY_A5 || BMS_ENABLE_DALY_D2 || BMS_ENABLE_DALY_81)

typedef struct bms_driver {
    void (*init)(bms_t *);
    void (*process)(bms_t *, const uint8_t *, size_t);
    bms_error_t (*request)(const bms_t *, bms_request_t, uint8_t *, size_t, size_t *);
} bms_driver_t;

#endif
