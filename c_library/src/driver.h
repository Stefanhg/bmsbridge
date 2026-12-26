#ifndef BMS_DRIVER_H
#define BMS_DRIVER_H
#include "bms.h"

typedef struct bms_driver {
    void (*init)(bms_t *);
    void (*process)(bms_t *, const uint8_t *, size_t);
    bms_error_t (*request)(const bms_t *, bms_request_t, uint8_t *, size_t, size_t *);
    /* Optional table indexed by wire bit. Unmapped bits remain visible. */
    const bms_problem_t *problem_bits;
    uint8_t problem_bit_count;
} bms_driver_t;

/* Publish only after validating the complete frame. */
void bms_publish_problems(bms_t *b, uint64_t code);

#include "registry_config.h"
#endif
