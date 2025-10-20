// Actuator HAL Implementation (Mock for development)
#include "neurohal.h"
#include <cstdio>

static bool actuator_initialized[3] = {false};
static float actuator_values[3] = {0.0f};

int actuator_init(ActuatorType type, const char* device) {
    printf("Initializing actuator type %d on device %s\n", type, device);
    actuator_initialized[type] = true;
    return 0;
}

int actuator_set(ActuatorType type, float value) {
    if (!actuator_initialized[type]) {
        return -1;
    }
    
    actuator_values[type] = value;
    printf("Actuator %d set to %.2f\n", type, value);
    return 0;
}

void actuator_close(ActuatorType type) {
    actuator_initialized[type] = false;
    actuator_values[type] = 0.0f;
    printf("Closed actuator type %d\n", type);
}
