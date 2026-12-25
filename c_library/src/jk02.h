#ifndef JK02_H
#define JK02_H
#include "bms.h"

void jk02_feed(bms_t *bms, const uint8_t *data, size_t length);
bms_error_t jk02_request(bms_request_t request, uint8_t *out, size_t size, size_t *written);

#endif
