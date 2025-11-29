#include "neurohal.h"
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <vector>
#include <string>
#include <unordered_map>
#include <mutex>
#include <thread>
#include <chrono>

// Mock actuator device implementation for development/testing
struct ActuatorDevice {
    std::string name;
    std::string path;
    std::string vendor;
    std::string model;
    std::string serial;
    neurohal_actuator_type_t type;
    bool available;
    float current_value;
    float min_value;
    float max_value;
    std::mutex mutex;
};

// Global state
static bool g_initialized = false;
static std::vector<ActuatorDevice> g_actuators;
static std::unordered_map<neurohal_device_handle_t, size_t> g_handles;
static std::mutex g_mutex;

// Helper functions
static neurohal_error_t validate_actuator_handle(neurohal_device_handle_t handle, size_t* index) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    auto it = g_handles.find(handle);
    if (it == g_handles.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (it->second >= g_actuators.size()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (!g_actuators[it->second].available) {
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    
    if (index) {
        *index = it->second;
    }
    
    return NEUROHAL_SUCCESS;
}

// Implementation of actuator-related functions

extern "C" {

// These are implemented in sensor_hal.cpp
extern neurohal_error_t neurohal_init(void);
extern neurohal_error_t neurohal_shutdown(void);

neurohal_error_t neurohal_get_device_count(neurohal_device_type_t type, uint32_t* count) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        // Initialize if not already done
        neurohal_init();
        g_initialized = true;
        
        // Create some mock actuators
        g_actuators.clear();
        
        // Motor actuator
        ActuatorDevice motor;
        motor.name = "motor0";
        motor.path = "/dev/motor0";
        motor.vendor = "NeuroActuate";
        motor.model = "MOTOR-DC";
        motor.serial = "NA-MOTOR-001";
        motor.type = NEUROHAL_ACTUATOR_MOTOR;
        motor.available = true;
        motor.current_value = 0.0f;
        motor.min_value = -1.0f;
        motor.max_value = 1.0f;
        g_actuators.push_back(motor);
        
        // Servo actuator
        ActuatorDevice servo;
        servo.name = "servo0";
        servo.path = "/dev/servo0";
        servo.vendor = "NeuroActuate";
        servo.model = "SERVO-180";
        servo.serial = "NA-SERVO-001";
        servo.type = NEUROHAL_ACTUATOR_SERVO;
        servo.available = true;
        servo.current_value = 0.5f;
        servo.min_value = 0.0f;
        servo.max_value = 1.0f;
        g_actuators.push_back(servo);
        
        // LED actuator
        ActuatorDevice led;
        led.name = "led0";
        led.path = "/dev/led0";
        led.vendor = "NeuroActuate";
        led.model = "LED-RGB";
        led.serial = "NA-LED-001";
        led.type = NEUROHAL_ACTUATOR_LED;
        led.available = true;
        led.current_value = 0.0f;
        led.min_value = 0.0f;
        led.max_value = 1.0f;
        g_actuators.push_back(led);
    }
    
    if (!count) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (type != NEUROHAL_DEVICE_ACTUATOR) {
        *count = 0;
        return NEUROHAL_SUCCESS;
    }
    
    *count = static_cast<uint32_t>(g_actuators.size());
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_get_device_info(neurohal_device_type_t type, uint32_t index, neurohal_device_info_t* info) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        uint32_t count;
        neurohal_get_device_count(type, &count);  // This will initialize
    }
    
    if (!info) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (type != NEUROHAL_DEVICE_ACTUATOR) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (index >= g_actuators.size()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    const ActuatorDevice& actuator = g_actuators[index];
    
    strncpy(info->name, actuator.name.c_str(), sizeof(info->name) - 1);
    strncpy(info->path, actuator.path.c_str(), sizeof(info->path) - 1);
    strncpy(info->vendor, actuator.vendor.c_str(), sizeof(info->vendor) - 1);
    strncpy(info->model, actuator.model.c_str(), sizeof(info->model) - 1);
    strncpy(info->serial, actuator.serial.c_str(), sizeof(info->serial) - 1);
    info->type = NEUROHAL_DEVICE_ACTUATOR;
    info->actuator_type = actuator.type;
    info->available = actuator.available;
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_open_device(const char* name, neurohal_device_handle_t* handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        uint32_t count;
        neurohal_get_device_count(NEUROHAL_DEVICE_ACTUATOR, &count);  // This will initialize
    }
    
    if (!name || !handle) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    for (size_t i = 0; i < g_actuators.size(); i++) {
        if (g_actuators[i].name == name) {
            if (!g_actuators[i].available) {
                return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
            }
            
            // Create a new handle
            neurohal_device_handle_t new_handle = reinterpret_cast<neurohal_device_handle_t>(new ActuatorDevice());
            g_handles[new_handle] = i;
            *handle = new_handle;
            
            return NEUROHAL_SUCCESS;
        }
    }
    
    return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
}

neurohal_error_t neurohal_close_device(neurohal_device_handle_t handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    auto it = g_handles.find(handle);
    if (it == g_handles.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Remove the handle
    g_handles.erase(it);
    
    // Delete the handle
    delete reinterpret_cast<ActuatorDevice*>(handle);
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_actuator_set_value(neurohal_device_handle_t handle, float value) {
    size_t index = 0;
    neurohal_error_t err = validate_actuator_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_actuators[index].mutex);
    
    // Clamp value to range
    value = std::max(g_actuators[index].min_value, std::min(value, g_actuators[index].max_value));
    
    // Set the value
    g_actuators[index].current_value = value;
    
    // In a real implementation, we would send the command to the hardware here
    printf("Actuator %s set to %.2f\n", g_actuators[index].name.c_str(), value);
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_actuator_get_value(neurohal_device_handle_t handle, float* value) {
    if (!value) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    size_t index = 0;
    neurohal_error_t err = validate_actuator_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_actuators[index].mutex);
    
    *value = g_actuators[index].current_value;
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_actuator_set_range(neurohal_device_handle_t handle, float min, float max) {
    if (min >= max) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    size_t index = 0;
    neurohal_error_t err = validate_actuator_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_actuators[index].mutex);
    
    g_actuators[index].min_value = min;
    g_actuators[index].max_value = max;
    
    // Clamp current value to new range
    g_actuators[index].current_value = std::max(min, std::min(g_actuators[index].current_value, max));
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_actuator_get_range(neurohal_device_handle_t handle, float* min, float* max) {
    if (!min || !max) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    size_t index = 0;
    neurohal_error_t err = validate_actuator_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_actuators[index].mutex);
    
    *min = g_actuators[index].min_value;
    *max = g_actuators[index].max_value;
    
    return NEUROHAL_SUCCESS;
}

} // extern "C"