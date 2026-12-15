#include "driver_manager.h"
#include "drivers/raspberry_pi/rpi_driver.h"
#include "drivers/arduino/arduino_driver.h"
#include "drivers/jetson/jetson_driver.h"
#include "drivers/beaglebone/beaglebone_driver.h"
#include <cstring>
#include <cstdlib>
#include <vector>
#include <map>
#include <mutex>
#include <string>
#include <iostream>

// Structure to hold driver information
struct DriverInfo {
    driver_type_t type;
    std::string path;
    bool loaded;
    driver_capabilities_t capabilities;
};

// Global state
static std::vector<DriverInfo> g_drivers;
static std::map<neurohal_device_type_t, driver_type_t> g_default_drivers;
static std::mutex g_mutex;
static bool g_initialized = false;

// Initialize the driver manager
neurohal_error_t driver_manager_init(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if already initialized
    if (g_initialized) {
        return NEUROHAL_SUCCESS;
    }
    
    try {
        // Clear drivers
        g_drivers.clear();
        
        // Set default drivers
        g_default_drivers[NEUROHAL_DEVICE_SENSOR] = DRIVER_TYPE_RASPBERRY_PI;
        g_default_drivers[NEUROHAL_DEVICE_CAMERA] = DRIVER_TYPE_RASPBERRY_PI;
        g_default_drivers[NEUROHAL_DEVICE_ACTUATOR] = DRIVER_TYPE_ARDUINO;
        g_default_drivers[NEUROHAL_DEVICE_GPIO] = DRIVER_TYPE_RASPBERRY_PI;
        
        g_initialized = true;
        
        return NEUROHAL_SUCCESS;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_init: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_init" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Shutdown the driver manager
neurohal_error_t driver_manager_shutdown(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_SUCCESS;
    }
    
    try {
        // Unload all drivers
        for (auto& driver : g_drivers) {
            if (driver.loaded) {
                driver_manager_unload_driver(driver.type);
            }
        }
        
        // Clear drivers
        g_drivers.clear();
        
        g_initialized = false;
        
        return NEUROHAL_SUCCESS;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_shutdown: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_shutdown" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Auto-detect available drivers
neurohal_error_t driver_manager_detect_drivers(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    try {
        // Try to detect Raspberry Pi
        neurohal_error_t err = rpi_init();
        if (err == NEUROHAL_SUCCESS) {
            // Raspberry Pi detected
            DriverInfo driver;
            driver.type = DRIVER_TYPE_RASPBERRY_PI;
            driver.path = "";
            driver.loaded = true;
            
            // Set capabilities
            driver.capabilities.has_gpio = true;
            driver.capabilities.has_i2c = true;
            driver.capabilities.has_spi = true;
            driver.capabilities.has_uart = true;
            driver.capabilities.has_camera = true;
            driver.capabilities.has_sensors = true;
            driver.capabilities.has_actuators = false;
            
            // Add to drivers list
            g_drivers.push_back(driver);
            
            std::cout << "Detected Raspberry Pi hardware" << std::endl;
        } else {
            // Shutdown Raspberry Pi driver
            rpi_shutdown();
            
            std::cout << "Raspberry Pi hardware not detected" << std::endl;
        }
        
        // Try to detect Arduino (on common serial ports)
        const char* arduino_ports[] = {
            "/dev/ttyUSB0",
            "/dev/ttyUSB1",
            "/dev/ttyACM0",
            "/dev/ttyACM1",
            "/dev/cu.usbmodem1421",
            "/dev/cu.usbserial-A9007UX1",
            nullptr
        };
        
        bool arduino_found = false;
        for (int i = 0; arduino_ports[i] != nullptr; ++i) {
            err = arduino_init(arduino_ports[i]);
            if (err == NEUROHAL_SUCCESS) {
                // Arduino detected
                DriverInfo driver;
                driver.type = DRIVER_TYPE_ARDUINO;
                driver.path = arduino_ports[i];
                driver.loaded = true;
                
                // Get device info
                arduino_device_info_t info;
                if (arduino_get_device_info(&info) == NEUROHAL_SUCCESS) {
                    // Set capabilities
                    driver.capabilities.has_gpio = true;
                    driver.capabilities.has_i2c = info.has_i2c;
                    driver.capabilities.has_spi = info.has_spi;
                    driver.capabilities.has_uart = info.has_serial;
                    driver.capabilities.has_camera = false;
                    driver.capabilities.has_sensors = true;
                    driver.capabilities.has_actuators = true;
                    
                    // Add to drivers list
                    g_drivers.push_back(driver);
                    
                    std::cout << "Detected Arduino on " << arduino_ports[i] << std::endl;
                    
                    // Only add the first Arduino found
                    arduino_found = true;
                    break;
                } else {
                    // Shutdown Arduino driver
                    arduino_shutdown();
                }
            }
        }
        
        if (!arduino_found) {
            std::cout << "Arduino hardware not detected" << std::endl;
        }

        // Try to detect Jetson
        if (jetson_init() == NEUROHAL_SUCCESS) {
            DriverInfo jetson_driver;
            jetson_driver.type = DRIVER_TYPE_JETSON;
            jetson_driver.path = "";
            jetson_driver.loaded = true;
            jetson_driver.capabilities.has_gpio = true;
            jetson_driver.capabilities.has_i2c = true;
            jetson_driver.capabilities.has_spi = true;
            jetson_driver.capabilities.has_uart = true;
            jetson_driver.capabilities.has_camera = true;
            jetson_driver.capabilities.has_sensors = true;
            jetson_driver.capabilities.has_actuators = false;
            g_drivers.push_back(jetson_driver);
            std::cout << "Detected Jetson hardware: " << jetson_get_model_name() << std::endl;
        }

        // Try to detect BeagleBone
        if (beaglebone_init() == NEUROHAL_SUCCESS) {
            DriverInfo bb_driver;
            bb_driver.type = DRIVER_TYPE_BEAGLEBONE;
            bb_driver.path = "";
            bb_driver.loaded = true;
            bb_driver.capabilities.has_gpio = true;
            bb_driver.capabilities.has_i2c = true;
            bb_driver.capabilities.has_spi = false;
            bb_driver.capabilities.has_uart = true;
            bb_driver.capabilities.has_camera = false;
            bb_driver.capabilities.has_sensors = true;
            bb_driver.capabilities.has_actuators = true;
            g_drivers.push_back(bb_driver);
            std::cout << "Detected BeagleBone hardware: " << beaglebone_get_model_name() << std::endl;
        }

        return NEUROHAL_SUCCESS;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_detect_drivers: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_detect_drivers" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Load a specific driver
neurohal_error_t driver_manager_load_driver(driver_type_t type, const char* path) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    try {
        // Check if driver is already loaded
        for (auto& driver : g_drivers) {
            if (driver.type == type && driver.loaded) {
                return NEUROHAL_SUCCESS;
            }
        }
        
        // Load driver
        neurohal_error_t err = NEUROHAL_ERROR_UNSUPPORTED;
        
        switch (type) {
            case DRIVER_TYPE_RASPBERRY_PI:
                err = rpi_init();
                break;
            case DRIVER_TYPE_ARDUINO:
                err = arduino_init(path);
                break;
            case DRIVER_TYPE_JETSON:
                err = jetson_init();
                break;
            case DRIVER_TYPE_BEAGLEBONE:
                err = beaglebone_init();
                break;
            default:
                std::cerr << "Unsupported driver type: " << type << std::endl;
                return NEUROHAL_ERROR_UNSUPPORTED;
        }

        if (err != NEUROHAL_SUCCESS) {
            std::cerr << "Failed to load driver: " << type << std::endl;
            return err;
        }
        
        // Add driver to list
        DriverInfo driver;
        driver.type = type;
        driver.path = path ? path : "";
        driver.loaded = true;
        
        // Set capabilities based on driver type
        switch (type) {
            case DRIVER_TYPE_RASPBERRY_PI:
                driver.capabilities.has_gpio = true;
                driver.capabilities.has_i2c = true;
                driver.capabilities.has_spi = true;
                driver.capabilities.has_uart = true;
                driver.capabilities.has_camera = true;
                driver.capabilities.has_sensors = true;
                driver.capabilities.has_actuators = false;
                break;
            case DRIVER_TYPE_ARDUINO:
                driver.capabilities.has_gpio = true;
                driver.capabilities.has_i2c = true;
                driver.capabilities.has_spi = true;
                driver.capabilities.has_uart = true;
                driver.capabilities.has_camera = false;
                driver.capabilities.has_sensors = true;
                driver.capabilities.has_actuators = true;
                break;
            case DRIVER_TYPE_JETSON:
                driver.capabilities.has_gpio = true;
                driver.capabilities.has_i2c = true;
                driver.capabilities.has_spi = true;
                driver.capabilities.has_uart = true;
                driver.capabilities.has_camera = true;
                driver.capabilities.has_sensors = true;
                driver.capabilities.has_actuators = false;
                break;
            case DRIVER_TYPE_BEAGLEBONE:
                driver.capabilities.has_gpio = true;
                driver.capabilities.has_i2c = true;
                driver.capabilities.has_spi = true;
                driver.capabilities.has_uart = true;
                driver.capabilities.has_camera = false;
                driver.capabilities.has_sensors = true;
                driver.capabilities.has_actuators = false;
                break;
            default:
                break;
        }
        
        g_drivers.push_back(driver);
        
        std::cout << "Successfully loaded driver: " << type << std::endl;
        
        return NEUROHAL_SUCCESS;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_load_driver: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_load_driver" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Unload a specific driver
neurohal_error_t driver_manager_unload_driver(driver_type_t type) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    try {
        // Find driver
        for (auto& driver : g_drivers) {
            if (driver.type == type && driver.loaded) {
                // Unload driver
                neurohal_error_t err = NEUROHAL_ERROR_UNSUPPORTED;
                
                switch (type) {
                    case DRIVER_TYPE_RASPBERRY_PI:
                        err = rpi_shutdown();
                        break;
                    case DRIVER_TYPE_ARDUINO:
                        err = arduino_shutdown();
                        break;
                    case DRIVER_TYPE_JETSON:
                        err = jetson_shutdown();
                        break;
                    case DRIVER_TYPE_BEAGLEBONE:
                        err = beaglebone_shutdown();
                        break;
                    default:
                        std::cerr << "Unsupported driver type: " << type << std::endl;
                        return NEUROHAL_ERROR_UNSUPPORTED;
                }
                
                if (err != NEUROHAL_SUCCESS) {
                    std::cerr << "Failed to unload driver: " << type << std::endl;
                    return err;
                }
                
                // Mark driver as unloaded
                driver.loaded = false;
                
                std::cout << "Successfully unloaded driver: " << type << std::endl;
                
                return NEUROHAL_SUCCESS;
            }
        }
        
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_unload_driver: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_unload_driver" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Get driver capabilities
neurohal_error_t driver_manager_get_capabilities(driver_type_t type, driver_capabilities_t* capabilities) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if capabilities is valid
    if (capabilities == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    try {
        // Find driver
        for (const auto& driver : g_drivers) {
            if (driver.type == type) {
                // Copy capabilities
                *capabilities = driver.capabilities;
                
                return NEUROHAL_SUCCESS;
            }
        }
        
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_get_capabilities: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_get_capabilities" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}

// Check if a driver is loaded
bool driver_manager_is_driver_loaded(driver_type_t type) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return false;
    }
    
    try {
        // Find driver
        for (const auto& driver : g_drivers) {
            if (driver.type == type && driver.loaded) {
                return true;
            }
        }
        
        return false;
    } catch (...) {
        return false;
    }
}

// Get the default driver for a device type
driver_type_t driver_manager_get_default_driver(neurohal_device_type_t device_type) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return DRIVER_TYPE_UNKNOWN;
    }
    
    try {
        // Find default driver
        auto it = g_default_drivers.find(device_type);
        if (it != g_default_drivers.end()) {
            return it->second;
        }
        
        return DRIVER_TYPE_UNKNOWN;
    } catch (...) {
        return DRIVER_TYPE_UNKNOWN;
    }
}

// Set the default driver for a device type
neurohal_error_t driver_manager_set_default_driver(neurohal_device_type_t device_type, driver_type_t driver_type) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    // Check if initialized
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    try {
        // Set default driver
        g_default_drivers[device_type] = driver_type;
        
        return NEUROHAL_SUCCESS;
    } catch (const std::exception& e) {
        std::cerr << "Error in driver_manager_set_default_driver: " << e.what() << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    } catch (...) {
        std::cerr << "Unknown error in driver_manager_set_default_driver" << std::endl;
        return NEUROHAL_ERROR_UNKNOWN;
    }
}