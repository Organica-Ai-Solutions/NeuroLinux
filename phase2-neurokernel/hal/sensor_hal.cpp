#include "neurohal.h"
#include <cstring>
#include <ctime>
#include <cstdio>
#include <cstdlib>

static bool sensor_initialized[5] = {false};

int sensor_init(SensorType type, const char* device) {
    sensor_initialized[type] = true;
    return 0;
}

int sensor_read(SensorType type, SensorData* data) {
    if (!sensor_initialized[type]) return -1;
    data->timestamp = (double)clock() / CLOCKS_PER_SEC;
    data->count = 3;
    for (uint32_t i = 0; i < data->count; i++) {
        data->values[i] = ((float)std::rand() / RAND_MAX) * 2.0f - 1.0f;
    }
    return 0;
}

void sensor_close(SensorType type) {
    sensor_initialized[type] = false;
}
