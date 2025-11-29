#include "neurohal.h"
#include "driver_manager.h"
#include "drivers/raspberry_pi/rpi_driver.h"
#include "drivers/arduino/arduino_driver.h"
#include <cstring>
#include <cstdlib>
#include <mutex>
#include <map>
#include <vector>

// Global state
static bool g_initialized = false;
static std::mutex g_mutex;
static std::map<neurohal_device_handle_t, neurohal_device_info_t> g_devices;
static uint32_t g_next_handle = 1;

// Initialize NeuroHAL
neurohal_error_t neurohal_init(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if already initialized
    if (g_initialized) {
        return NEUROHAL_SUCCESS;
    }
    
    // Initialize driver manager
    neurohal_error_t err = driver_manager_init();
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Auto-detect drivers
    err = driver_manager_detect_drivers();
    if (err != NEUROHAL_SUCCESS) {
        driver_manager_shutdown();
        return err;
    }
    
    g_initialized = true;
    
    return NEUROHAL_SUCCESS;
}

// Shutdown NeuroHAL
neurohal_error_t neurohal_shutdown(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_SUCCESS;
    }
    
    // Shutdown driver manager
    neurohal_error_t err = driver_manager_shutdown();
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Clear devices
    g_devices.clear();
    
    g_initialized = false;
    
    return NEUROHAL_SUCCESS;
}

// Get device count
neurohal_error_t neurohal_get_device_count(neurohal_device_type_t type, uint32_t* count) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if count is valid
    if (count == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get default driver for device type
    driver_type_t driver_type = driver_manager_get_default_driver(type);
    if (driver_type == DRIVER_TYPE_UNKNOWN) {
        *count = 0;
        return NEUROHAL_SUCCESS;
    }
    
    // Check if driver is loaded
    if (!driver_manager_is_driver_loaded(driver_type)) {
        *count = 0;
        return NEUROHAL_SUCCESS;
    }
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_RASPBERRY_PI:
            return neurohal_get_device_count(type, count);
        case DRIVER_TYPE_ARDUINO:
            // Arduino only has one device
            *count = 1;
            return NEUROHAL_SUCCESS;
        default:
            *count = 0;
            return NEUROHAL_SUCCESS;
    }
}

// Get device info
neurohal_error_t neurohal_get_device_info(neurohal_device_type_t type, uint32_t index, neurohal_device_info_t* info) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if info is valid
    if (info == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get default driver for device type
    driver_type_t driver_type = driver_manager_get_default_driver(type);
    if (driver_type == DRIVER_TYPE_UNKNOWN) {
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    
    // Check if driver is loaded
    if (!driver_manager_is_driver_loaded(driver_type)) {
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_RASPBERRY_PI:
            return neurohal_get_device_info(type, index, info);
        case DRIVER_TYPE_ARDUINO:
            // Arduino only has one device
            if (index != 0) {
                return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
            }
            
            // Get Arduino device info
            arduino_device_info_t arduino_info;
            neurohal_error_t err = arduino_get_device_info(&arduino_info);
            if (err != NEUROHAL_SUCCESS) {
                return err;
            }
            
            // Convert to NeuroHAL device info
            strncpy(info->name, "arduino", sizeof(info->name) - 1);
            strncpy(info->path, arduino_info.port, sizeof(info->path) - 1);
            strncpy(info->vendor, "Arduino", sizeof(info->vendor) - 1);
            strncpy(info->model, "Unknown", sizeof(info->model) - 1);
            strncpy(info->serial, "Unknown", sizeof(info->serial) - 1);
            info->type = type;
            info->available = true;
            
            return NEUROHAL_SUCCESS;
        default:
            return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
}

// Find device by name
neurohal_error_t neurohal_find_device_by_name(const char* name, neurohal_device_info_t* info) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if name and info are valid
    if (name == nullptr || info == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Try Raspberry Pi
    if (driver_manager_is_driver_loaded(DRIVER_TYPE_RASPBERRY_PI)) {
        neurohal_error_t err = rpi_find_device_by_name(name, info);
        if (err == NEUROHAL_SUCCESS) {
            return NEUROHAL_SUCCESS;
        }
    }
    
    // Try Arduino
    if (driver_manager_is_driver_loaded(DRIVER_TYPE_ARDUINO)) {
        if (strcmp(name, "arduino") == 0) {
            // Get Arduino device info
            arduino_device_info_t arduino_info;
            neurohal_error_t err = arduino_get_device_info(&arduino_info);
            if (err != NEUROHAL_SUCCESS) {
                return err;
            }
            
            // Convert to NeuroHAL device info
            strncpy(info->name, "arduino", sizeof(info->name) - 1);
            strncpy(info->path, arduino_info.port, sizeof(info->path) - 1);
            strncpy(info->vendor, "Arduino", sizeof(info->vendor) - 1);
            strncpy(info->model, "Unknown", sizeof(info->model) - 1);
            strncpy(info->serial, "Unknown", sizeof(info->serial) - 1);
            info->type = NEUROHAL_DEVICE_ACTUATOR;
            info->available = true;
            
            return NEUROHAL_SUCCESS;
        }
    }
    
    return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
}

// Open device
neurohal_error_t neurohal_open_device(const char* name, neurohal_device_handle_t* handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if name and handle are valid
    if (name == nullptr || handle == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get device info
    neurohal_device_info_t info;
    neurohal_error_t err = neurohal_find_device_by_name(name, &info);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Create handle
    neurohal_device_handle_t new_handle = reinterpret_cast<neurohal_device_handle_t>(g_next_handle++);
    
    // Store device info
    g_devices[new_handle] = info;
    
    // Return handle
    *handle = new_handle;
    
    return NEUROHAL_SUCCESS;
}

// Close device
neurohal_error_t neurohal_close_device(neurohal_device_handle_t handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Remove device
    g_devices.erase(it);
    
    return NEUROHAL_SUCCESS;
}

// Get device property
neurohal_error_t neurohal_get_device_property(neurohal_device_handle_t handle, const char* property, char* value, size_t value_size) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if property and value are valid
    if (property == nullptr || value == nullptr || value_size == 0) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get property
    if (strcmp(property, "name") == 0) {
        strncpy(value, it->second.name, value_size - 1);
        value[value_size - 1] = '\0';
    } else if (strcmp(property, "path") == 0) {
        strncpy(value, it->second.path, value_size - 1);
        value[value_size - 1] = '\0';
    } else if (strcmp(property, "vendor") == 0) {
        strncpy(value, it->second.vendor, value_size - 1);
        value[value_size - 1] = '\0';
    } else if (strcmp(property, "model") == 0) {
        strncpy(value, it->second.model, value_size - 1);
        value[value_size - 1] = '\0';
    } else if (strcmp(property, "serial") == 0) {
        strncpy(value, it->second.serial, value_size - 1);
        value[value_size - 1] = '\0';
    } else {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    return NEUROHAL_SUCCESS;
}

// Set device property
neurohal_error_t neurohal_set_device_property(neurohal_device_handle_t handle, const char* property, const char* value) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if property and value are valid
    if (property == nullptr || value == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Set property
    if (strcmp(property, "name") == 0) {
        strncpy(it->second.name, value, sizeof(it->second.name) - 1);
        it->second.name[sizeof(it->second.name) - 1] = '\0';
    } else if (strcmp(property, "path") == 0) {
        strncpy(it->second.path, value, sizeof(it->second.path) - 1);
        it->second.path[sizeof(it->second.path) - 1] = '\0';
    } else if (strcmp(property, "vendor") == 0) {
        strncpy(it->second.vendor, value, sizeof(it->second.vendor) - 1);
        it->second.vendor[sizeof(it->second.vendor) - 1] = '\0';
    } else if (strcmp(property, "model") == 0) {
        strncpy(it->second.model, value, sizeof(it->second.model) - 1);
        it->second.model[sizeof(it->second.model) - 1] = '\0';
    } else if (strcmp(property, "serial") == 0) {
        strncpy(it->second.serial, value, sizeof(it->second.serial) - 1);
        it->second.serial[sizeof(it->second.serial) - 1] = '\0';
    } else {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    return NEUROHAL_SUCCESS;
}

// Sensor operations
neurohal_error_t neurohal_sensor_read(neurohal_device_handle_t handle, neurohal_sensor_data_t* data) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if data is valid
    if (data == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check device type
    if (it->second.type != NEUROHAL_DEVICE_SENSOR) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get driver type for this device
    driver_type_t driver_type = driver_manager_get_default_driver(NEUROHAL_DEVICE_SENSOR);
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_RASPBERRY_PI:
            return rpi_sensor_read(handle, data);
        default:
            return NEUROHAL_ERROR_UNSUPPORTED;
    }
}

// Camera operations
neurohal_error_t neurohal_camera_capture_frame(neurohal_device_handle_t handle, neurohal_camera_frame_t* frame) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if frame is valid
    if (frame == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check device type
    if (it->second.type != NEUROHAL_DEVICE_CAMERA) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get driver type for this device
    driver_type_t driver_type = driver_manager_get_default_driver(NEUROHAL_DEVICE_CAMERA);
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_RASPBERRY_PI:
            return rpi_camera_capture_frame(handle, frame);
        default:
            return NEUROHAL_ERROR_UNSUPPORTED;
    }
}

// Actuator operations
neurohal_error_t neurohal_actuator_set_value(neurohal_device_handle_t handle, float value) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check device type
    if (it->second.type != NEUROHAL_DEVICE_ACTUATOR) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get driver type for this device
    driver_type_t driver_type = driver_manager_get_default_driver(NEUROHAL_DEVICE_ACTUATOR);
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_ARDUINO:
            // Convert name to pin number
            int pin;
            if (sscanf(it->second.name, "pin%d", &pin) != 1) {
                return NEUROHAL_ERROR_INVALID_ARGUMENT;
            }
            
            // Convert value to Arduino range (0-255)
            int arduino_value = static_cast<int>(value * 255);
            if (arduino_value < 0) arduino_value = 0;
            if (arduino_value > 255) arduino_value = 255;
            
            return arduino_analog_write(pin, arduino_value);
        default:
            return NEUROHAL_ERROR_UNSUPPORTED;
    }
}

// GPIO operations
neurohal_error_t neurohal_gpio_set_direction(neurohal_device_handle_t handle, neurohal_gpio_direction_t direction) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if handle is valid
    auto it = g_devices.find(handle);
    if (it == g_devices.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check device type
    if (it->second.type != NEUROHAL_DEVICE_GPIO) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Get driver type for this device
    driver_type_t driver_type = driver_manager_get_default_driver(NEUROHAL_DEVICE_GPIO);
    
    // Call driver-specific function
    switch (driver_type) {
        case DRIVER_TYPE_RASPBERRY_PI:
            // Convert name to pin number
            int pin;
            if (sscanf(it->second.name, "gpio%d", &pin) != 1) {
                return NEUROHAL_ERROR_INVALID_ARGUMENT;
            }
            
            // Convert direction
            rpi_gpio_mode_t mode = (direction == NEUROHAL_GPIO_INPUT) ? RPI_GPIO_INPUT : RPI_GPIO_OUTPUT;
            
            return rpi_gpio_set_mode(pin, mode);
        case DRIVER_TYPE_ARDUINO:
            // Convert name to pin number
            int pin;
            if (sscanf(it->second.name, "pin%d", &pin) != 1) {
                return NEUROHAL_ERROR_INVALID_ARGUMENT;
            }
            
            // Convert direction
            arduino_pin_mode_t mode = (direction == NEUROHAL_GPIO_INPUT) ? ARDUINO_PIN_INPUT : ARDUINO_PIN_OUTPUT;
            
            return arduino_pin_mode(pin, mode);
        default:
            return NEUROHAL_ERROR_UNSUPPORTED;
    }
}

// Utility functions
const char* neurohal_error_to_string(neurohal_error_t error) {
    switch (error) {
        case NEUROHAL_SUCCESS:
            return "Success";
        case NEUROHAL_ERROR_INVALID_ARGUMENT:
            return "Invalid argument";
        case NEUROHAL_ERROR_NOT_INITIALIZED:
            return "Not initialized";
        case NEUROHAL_ERROR_DEVICE_NOT_FOUND:
            return "Device not found";
        case NEUROHAL_ERROR_IO:
            return "I/O error";
        case NEUROHAL_ERROR_TIMEOUT:
            return "Timeout";
        case NEUROHAL_ERROR_PERMISSION:
            return "Permission denied";
        case NEUROHAL_ERROR_UNSUPPORTED:
            return "Unsupported operation";
        case NEUROHAL_ERROR_RESOURCE_BUSY:
            return "Resource busy";
        case NEUROHAL_ERROR_MEMORY:
            return "Memory error";
        case NEUROHAL_ERROR_UNKNOWN:
        default:
            return "Unknown error";
    }
}

void neurohal_free_sensor_data(neurohal_sensor_data_t* data) {
    if (data && data->data) {
        free(data->data);
        data->data = nullptr;
        data->data_size = 0;
    }
}

void neurohal_free_camera_frame(neurohal_camera_frame_t* frame) {
    if (frame && frame->data) {
        free(frame->data);
        frame->data = nullptr;
        frame->data_size = 0;
    }
}
