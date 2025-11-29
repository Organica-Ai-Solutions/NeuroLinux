/**
 * Driver Manager for NeuroHAL
 * 
 * This header defines the interface for managing hardware drivers.
 */

#ifndef DRIVER_MANAGER_H
#define DRIVER_MANAGER_H

#include "neurohal.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Driver types
 */
typedef enum {
    DRIVER_TYPE_UNKNOWN = 0,
    DRIVER_TYPE_RASPBERRY_PI = 1,
    DRIVER_TYPE_ARDUINO = 2,
    DRIVER_TYPE_JETSON = 3,
    DRIVER_TYPE_BEAGLEBONE = 4,
    DRIVER_TYPE_CUSTOM = 5,
} driver_type_t;

/**
 * Driver capabilities
 */
typedef struct {
    bool has_gpio;
    bool has_i2c;
    bool has_spi;
    bool has_uart;
    bool has_camera;
    bool has_sensors;
    bool has_actuators;
} driver_capabilities_t;

/**
 * Initialize the driver manager
 */
neurohal_error_t driver_manager_init(void);

/**
 * Shutdown the driver manager
 */
neurohal_error_t driver_manager_shutdown(void);

/**
 * Auto-detect available drivers
 */
neurohal_error_t driver_manager_detect_drivers(void);

/**
 * Load a specific driver
 */
neurohal_error_t driver_manager_load_driver(driver_type_t type, const char* path);

/**
 * Unload a specific driver
 */
neurohal_error_t driver_manager_unload_driver(driver_type_t type);

/**
 * Get driver capabilities
 */
neurohal_error_t driver_manager_get_capabilities(driver_type_t type, driver_capabilities_t* capabilities);

/**
 * Check if a driver is loaded
 */
bool driver_manager_is_driver_loaded(driver_type_t type);

/**
 * Get the default driver for a device type
 */
driver_type_t driver_manager_get_default_driver(neurohal_device_type_t device_type);

/**
 * Set the default driver for a device type
 */
neurohal_error_t driver_manager_set_default_driver(neurohal_device_type_t device_type, driver_type_t driver_type);

#ifdef __cplusplus
}
#endif

#endif /* DRIVER_MANAGER_H */
