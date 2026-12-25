#ifndef BMS_DALY_H
#define BMS_DALY_H
#include "bms.h"

void daly_feed(bms_t *b, const uint8_t *data, size_t length);
bms_error_t daly_request(const bms_t *b, bms_request_t request,
                         uint8_t *out, size_t size, size_t *written);
#endif
