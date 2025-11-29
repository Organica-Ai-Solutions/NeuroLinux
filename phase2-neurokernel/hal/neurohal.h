/**
 * NeuroHAL - Hardware Abstraction Layer for NeuroLinux
 * 
 * This header defines the C/C++ interface for hardware access in NeuroLinux.
 * It provides abstractions for sensors, cameras, actuators, and GPIO.
 */

#ifndef NEUROHAL_H
#define NEUROHAL_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Error codes
 */
typedef enum {
    NEUROHAL_SUCCESS = 0,
    NEUROHAL_ERROR_INVALID_ARGUMENT = -1,
    NEUROHAL_ERROR_NOT_INITIALIZED = -2,
    NEUROHAL_ERROR_DEVICE_NOT_FOUND = -3,
    NEUROHAL_ERROR_IO = -4,
    NEUROHAL_ERROR_TIMEOUT = -5,
    NEUROHAL_ERROR_PERMISSION = -6,
    NEUROHAL_ERROR_UNSUPPORTED = -7,
    NEUROHAL_ERROR_RESOURCE_BUSY = -8,
    NEUROHAL_ERROR_MEMORY = -9,
    NEUROHAL_ERROR_UNKNOWN = -10
} neurohal_error_t;

/**
 * Device types
 */
typedef enum {
    NEUROHAL_DEVICE_SENSOR = 0,
    NEUROHAL_DEVICE_CAMERA = 1,
    NEUROHAL_DEVICE_ACTUATOR = 2,
    NEUROHAL_DEVICE_GPIO = 3
} neurohal_device_type_t;

/**
 * Sensor types
 */
typedef enum {
    NEUROHAL_SENSOR_IMU = 0,
    NEUROHAL_SENSOR_GPS = 1,
    NEUROHAL_SENSOR_LIDAR = 2,
    NEUROHAL_SENSOR_TEMPERATURE = 3,
    NEUROHAL_SENSOR_HUMIDITY = 4,
    NEUROHAL_SENSOR_PRESSURE = 5,
    NEUROHAL_SENSOR_LIGHT = 6,
    NEUROHAL_SENSOR_PROXIMITY = 7,
    NEUROHAL_SENSOR_SOUND = 8,
    NEUROHAL_SENSOR_CUSTOM = 9
} neurohal_sensor_type_t;

/**
 * Camera types
 */
typedef enum {
    NEUROHAL_CAMERA_RGB = 0,
    NEUROHAL_CAMERA_DEPTH = 1,
    NEUROHAL_CAMERA_IR = 2,
    NEUROHAL_CAMERA_THERMAL = 3,
    NEUROHAL_CAMERA_CUSTOM = 4
} neurohal_camera_type_t;

/**
 * Actuator types
 */
typedef enum {
    NEUROHAL_ACTUATOR_MOTOR = 0,
    NEUROHAL_ACTUATOR_SERVO = 1,
    NEUROHAL_ACTUATOR_RELAY = 2,
    NEUROHAL_ACTUATOR_LED = 3,
    NEUROHAL_ACTUATOR_CUSTOM = 4
} neurohal_actuator_type_t;

/**
 * GPIO directions
 */
typedef enum {
    NEUROHAL_GPIO_INPUT = 0,
    NEUROHAL_GPIO_OUTPUT = 1
} neurohal_gpio_direction_t;

/**
 * Device info structure
 */
typedef struct {
    char name[64];
    char path[256];
    char vendor[64];
    char model[64];
    char serial[64];
    neurohal_device_type_t type;
    union {
        neurohal_sensor_type_t sensor_type;
        neurohal_camera_type_t camera_type;
        neurohal_actuator_type_t actuator_type;
    };
    bool available;
} neurohal_device_info_t;

/**
 * Device handle
 */
typedef struct neurohal_device* neurohal_device_handle_t;

/**
 * Sensor data structure
 */
typedef struct {
    uint64_t timestamp;
    size_t data_size;
    uint8_t* data;
} neurohal_sensor_data_t;

/**
 * Camera frame structure
 */
typedef struct {
    uint64_t timestamp;
    uint32_t width;
    uint32_t height;
    uint32_t stride;
    uint32_t format;
    size_t data_size;
    uint8_t* data;
} neurohal_camera_frame_t;

/**
 * Initialization and cleanup
 */
neurohal_error_t neurohal_init(void);
neurohal_error_t neurohal_shutdown(void);

/**
 * Device enumeration
 */
neurohal_error_t neurohal_get_device_count(neurohal_device_type_t type, uint32_t* count);
neurohal_error_t neurohal_get_device_info(neurohal_device_type_t type, uint32_t index, neurohal_device_info_t* info);
neurohal_error_t neurohal_find_device_by_name(const char* name, neurohal_device_info_t* info);

/**
 * Device management
 */
neurohal_error_t neurohal_open_device(const char* name, neurohal_device_handle_t* handle);
neurohal_error_t neurohal_close_device(neurohal_device_handle_t handle);
neurohal_error_t neurohal_get_device_property(neurohal_device_handle_t handle, const char* property, char* value, size_t value_size);
neurohal_error_t neurohal_set_device_property(neurohal_device_handle_t handle, const char* property, const char* value);

/**
 * Sensor operations
 */
neurohal_error_t neurohal_sensor_read(neurohal_device_handle_t handle, neurohal_sensor_data_t* data);
neurohal_error_t neurohal_sensor_start_streaming(neurohal_device_handle_t handle);
neurohal_error_t neurohal_sensor_stop_streaming(neurohal_device_handle_t handle);
neurohal_error_t neurohal_sensor_set_callback(neurohal_device_handle_t handle, void (*callback)(neurohal_sensor_data_t*, void*), void* user_data);

/**
 * Camera operations
 */
neurohal_error_t neurohal_camera_capture_frame(neurohal_device_handle_t handle, neurohal_camera_frame_t* frame);
neurohal_error_t neurohal_camera_start_streaming(neurohal_device_handle_t handle);
neurohal_error_t neurohal_camera_stop_streaming(neurohal_device_handle_t handle);
neurohal_error_t neurohal_camera_set_callback(neurohal_device_handle_t handle, void (*callback)(neurohal_camera_frame_t*, void*), void* user_data);

/**
 * Actuator operations
 */
neurohal_error_t neurohal_actuator_set_value(neurohal_device_handle_t handle, float value);
neurohal_error_t neurohal_actuator_get_value(neurohal_device_handle_t handle, float* value);
neurohal_error_t neurohal_actuator_set_range(neurohal_device_handle_t handle, float min, float max);
neurohal_error_t neurohal_actuator_get_range(neurohal_device_handle_t handle, float* min, float* max);

/**
 * GPIO operations
 */
neurohal_error_t neurohal_gpio_set_direction(neurohal_device_handle_t handle, neurohal_gpio_direction_t direction);
neurohal_error_t neurohal_gpio_get_direction(neurohal_device_handle_t handle, neurohal_gpio_direction_t* direction);
neurohal_error_t neurohal_gpio_write(neurohal_device_handle_t handle, bool value);
neurohal_error_t neurohal_gpio_read(neurohal_device_handle_t handle, bool* value);
neurohal_error_t neurohal_gpio_set_interrupt(neurohal_device_handle_t handle, void (*callback)(bool value, void*), void* user_data);

/**
 * Utility functions
 */
const char* neurohal_error_to_string(neurohal_error_t error);
void neurohal_free_sensor_data(neurohal_sensor_data_t* data);
void neurohal_free_camera_frame(neurohal_camera_frame_t* frame);

#ifdef __cplusplus
}
#endif

#endif /* NEUROHAL_H */