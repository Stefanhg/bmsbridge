#ifndef BMS_DALY_MODBUS_H
#define BMS_DALY_MODBUS_H

#include "bms.h"

#ifdef __cplusplus
extern "C" {
#endif

bool bms_daly_modbus_available(const bms_t *bms);
/* Raw vendor register only. Zero is distinct from an unavailable register. */
bool bms_daly_modbus_get_problem_code(const bms_t *bms, uint64_t *out);

#ifdef __cplusplus
}
#endif
#endif
