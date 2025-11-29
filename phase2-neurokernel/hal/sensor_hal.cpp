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

// Mock sensor device implementation for development/testing
struct SensorDevice {
    std::string name;
    std::string path;
    std::string vendor;
    std::string model;
    std::string serial;
    neurohal_sensor_type_t type;
    bool available;
    bool streaming;
    std::thread streaming_thread;
    void (*callback)(neurohal_sensor_data_t*, void*);
    void* user_data;
    std::mutex mutex;
};

// Global state
static bool g_initialized = false;
static std::vector<SensorDevice> g_sensors;
static std::unordered_map<neurohal_device_handle_t, size_t> g_handles;
static std::mutex g_mutex;

// Helper functions
static neurohal_error_t validate_sensor_handle(neurohal_device_handle_t handle, size_t* index) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    auto it = g_handles.find(handle);
    if (it == g_handles.end()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (it->second >= g_sensors.size()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (!g_sensors[it->second].available) {
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    
    if (index) {
        *index = it->second;
    }
    
    return NEUROHAL_SUCCESS;
}

// Mock data generation for different sensor types
static void generate_sensor_data(neurohal_sensor_type_t type, uint8_t* data, size_t size) {
    switch (type) {
        case NEUROHAL_SENSOR_IMU: {
            // Generate mock IMU data (accelerometer + gyroscope + magnetometer)
            if (size >= 36) {
                float* values = reinterpret_cast<float*>(data);
                // Accelerometer (x, y, z)
                values[0] = (rand() % 2000 - 1000) / 1000.0f;  // -1.0 to 1.0
                values[1] = (rand() % 2000 - 1000) / 1000.0f;
                values[2] = (rand() % 2000 - 1000) / 1000.0f;
                // Gyroscope (x, y, z)
                values[3] = (rand() % 2000 - 1000) / 100.0f;   // -10.0 to 10.0
                values[4] = (rand() % 2000 - 1000) / 100.0f;
                values[5] = (rand() % 2000 - 1000) / 100.0f;
                // Magnetometer (x, y, z)
                values[6] = (rand() % 2000 - 1000) / 10.0f;    // -100.0 to 100.0
                values[7] = (rand() % 2000 - 1000) / 10.0f;
                values[8] = (rand() % 2000 - 1000) / 10.0f;
            }
            break;
        }
        case NEUROHAL_SENSOR_GPS: {
            // Generate mock GPS data (latitude, longitude, altitude, speed)
            if (size >= 16) {
                float* values = reinterpret_cast<float*>(data);
                values[0] = 37.7749f + (rand() % 1000 - 500) / 100000.0f;  // Latitude
                values[1] = -122.4194f + (rand() % 1000 - 500) / 100000.0f; // Longitude
                values[2] = 10.0f + (rand() % 100) / 10.0f;                // Altitude
                values[3] = (rand() % 300) / 10.0f;                        // Speed
            }
            break;
        }
        case NEUROHAL_SENSOR_TEMPERATURE: {
            // Generate mock temperature data
            if (size >= 4) {
                float* value = reinterpret_cast<float*>(data);
                *value = 20.0f + (rand() % 100) / 10.0f;  // 20.0 to 30.0 degrees
            }
            break;
        }
        default:
            // For other sensors, just fill with random data
            for (size_t i = 0; i < size; i++) {
                data[i] = rand() % 256;
            }
            break;
    }
}

// Streaming thread function
static void streaming_thread_func(size_t sensor_index) {
    SensorDevice& sensor = g_sensors[sensor_index];
    
    while (true) {
        {
            std::lock_guard<std::mutex> lock(sensor.mutex);
            if (!sensor.streaming) {
                break;
            }
            
            if (sensor.callback) {
                // Create sensor data
                neurohal_sensor_data_t data;
                data.timestamp = std::chrono::duration_cast<std::chrono::milliseconds>(
                    std::chrono::system_clock::now().time_since_epoch()
                ).count();
                
                // Allocate data buffer based on sensor type
                size_t data_size = 0;
                switch (sensor.type) {
                    case NEUROHAL_SENSOR_IMU:
                        data_size = 36;  // 9 floats (3 for accel, 3 for gyro, 3 for mag)
                        break;
                    case NEUROHAL_SENSOR_GPS:
                        data_size = 16;  // 4 floats (lat, lon, alt, speed)
                        break;
                    case NEUROHAL_SENSOR_TEMPERATURE:
                    case NEUROHAL_SENSOR_HUMIDITY:
                    case NEUROHAL_SENSOR_PRESSURE:
                    case NEUROHAL_SENSOR_LIGHT:
                        data_size = 4;   // 1 float
                        break;
                    default:
                        data_size = 64;  // Default size
                        break;
                }
                
                data.data_size = data_size;
                data.data = static_cast<uint8_t*>(malloc(data_size));
                
                // Generate mock data
                generate_sensor_data(sensor.type, data.data, data_size);
                
                // Call the callback
                sensor.callback(&data, sensor.user_data);
                
                // Free the data (should be done by the callback, but just in case)
                free(data.data);
            }
        }
        
        // Sleep for a while
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
}

// Implementation of sensor-related functions

extern "C" {

neurohal_error_t neurohal_init(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (g_initialized) {
        return NEUROHAL_SUCCESS;
    }
    
    // Initialize random seed
    srand(time(nullptr));
    
    // Create some mock sensors
    g_sensors.clear();
    g_handles.clear();
    
    // IMU sensor
    SensorDevice imu;
    imu.name = "imu0";
    imu.path = "/dev/imu0";
    imu.vendor = "NeuroSense";
    imu.model = "IMU-9DOF";
    imu.serial = "NS-IMU-001";
    imu.type = NEUROHAL_SENSOR_IMU;
    imu.available = true;
    imu.streaming = false;
    imu.callback = nullptr;
    imu.user_data = nullptr;
    g_sensors.push_back(imu);
    
    // GPS sensor
    SensorDevice gps;
    gps.name = "gps0";
    gps.path = "/dev/gps0";
    gps.vendor = "NeuroSense";
    gps.model = "GPS-5";
    gps.serial = "NS-GPS-001";
    gps.type = NEUROHAL_SENSOR_GPS;
    gps.available = true;
    gps.streaming = false;
    gps.callback = nullptr;
    gps.user_data = nullptr;
    g_sensors.push_back(gps);
    
    // Temperature sensor
    SensorDevice temp;
    temp.name = "temp0";
    temp.path = "/dev/temp0";
    temp.vendor = "NeuroSense";
    temp.model = "TEMP-1";
    temp.serial = "NS-TEMP-001";
    temp.type = NEUROHAL_SENSOR_TEMPERATURE;
    temp.available = true;
    temp.streaming = false;
    temp.callback = nullptr;
    temp.user_data = nullptr;
    g_sensors.push_back(temp);
    
    g_initialized = true;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_shutdown(void) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Stop all streaming sensors
    for (auto& sensor : g_sensors) {
        if (sensor.streaming) {
            sensor.streaming = false;
            if (sensor.streaming_thread.joinable()) {
                sensor.streaming_thread.join();
            }
        }
    }
    
    g_sensors.clear();
    g_handles.clear();
    g_initialized = false;
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_get_device_count(neurohal_device_type_t type, uint32_t* count) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    if (!count) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (type != NEUROHAL_DEVICE_SENSOR) {
        *count = 0;
        return NEUROHAL_SUCCESS;
    }
    
    *count = static_cast<uint32_t>(g_sensors.size());
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_get_device_info(neurohal_device_type_t type, uint32_t index, neurohal_device_info_t* info) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    if (!info) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (type != NEUROHAL_DEVICE_SENSOR) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    if (index >= g_sensors.size()) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    const SensorDevice& sensor = g_sensors[index];
    
    strncpy(info->name, sensor.name.c_str(), sizeof(info->name) - 1);
    strncpy(info->path, sensor.path.c_str(), sizeof(info->path) - 1);
    strncpy(info->vendor, sensor.vendor.c_str(), sizeof(info->vendor) - 1);
    strncpy(info->model, sensor.model.c_str(), sizeof(info->model) - 1);
    strncpy(info->serial, sensor.serial.c_str(), sizeof(info->serial) - 1);
    info->type = NEUROHAL_DEVICE_SENSOR;
    info->sensor_type = sensor.type;
    info->available = sensor.available;
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_find_device_by_name(const char* name, neurohal_device_info_t* info) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    if (!name || !info) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    for (size_t i = 0; i < g_sensors.size(); i++) {
        if (g_sensors[i].name == name) {
            return neurohal_get_device_info(NEUROHAL_DEVICE_SENSOR, static_cast<uint32_t>(i), info);
        }
    }
    
    return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
}

neurohal_error_t neurohal_open_device(const char* name, neurohal_device_handle_t* handle) {
    std::lock_guard<std::mutex> lock(g_mutex);
    
    if (!g_initialized) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    if (!name || !handle) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    for (size_t i = 0; i < g_sensors.size(); i++) {
        if (g_sensors[i].name == name) {
            if (!g_sensors[i].available) {
                return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
            }
            
            // Create a new handle
            neurohal_device_handle_t new_handle = reinterpret_cast<neurohal_device_handle_t>(new SensorDevice());
            g_handles[new_handle] = i;
            *handle = new_handle;
            
            return NEUROHAL_SUCCESS;
        }
    }
    
    return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
}

neurohal_error_t neurohal_close_device(neurohal_device_handle_t handle) {
    neurohal_error_t err = NEUROHAL_SUCCESS;
    size_t index = 0;
    
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        
        if (!g_initialized) {
            return NEUROHAL_ERROR_NOT_INITIALIZED;
        }
        
        err = validate_sensor_handle(handle, &index);
        if (err != NEUROHAL_SUCCESS) {
            return err;
        }
        
        // Stop streaming if active
        if (g_sensors[index].streaming) {
            g_sensors[index].streaming = false;
        }
        
        // Remove the handle
        g_handles.erase(handle);
    }
    
    // Join the streaming thread if it exists
    if (g_sensors[index].streaming_thread.joinable()) {
        g_sensors[index].streaming_thread.join();
    }
    
    // Delete the handle
    delete reinterpret_cast<SensorDevice*>(handle);
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_sensor_read(neurohal_device_handle_t handle, neurohal_sensor_data_t* data) {
    if (!data) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    size_t index = 0;
    neurohal_error_t err = validate_sensor_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_sensors[index].mutex);
    
    // Determine data size based on sensor type
    size_t data_size = 0;
    switch (g_sensors[index].type) {
        case NEUROHAL_SENSOR_IMU:
            data_size = 36;  // 9 floats (3 for accel, 3 for gyro, 3 for mag)
            break;
        case NEUROHAL_SENSOR_GPS:
            data_size = 16;  // 4 floats (lat, lon, alt, speed)
            break;
        case NEUROHAL_SENSOR_TEMPERATURE:
        case NEUROHAL_SENSOR_HUMIDITY:
        case NEUROHAL_SENSOR_PRESSURE:
        case NEUROHAL_SENSOR_LIGHT:
            data_size = 4;   // 1 float
            break;
        default:
            data_size = 64;  // Default size
            break;
    }
    
    // Allocate data buffer
    data->data_size = data_size;
    data->data = static_cast<uint8_t*>(malloc(data_size));
    if (!data->data) {
        return NEUROHAL_ERROR_MEMORY;
    }
    
    // Set timestamp
    data->timestamp = std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::system_clock::now().time_since_epoch()
    ).count();
    
    // Generate mock data
    generate_sensor_data(g_sensors[index].type, data->data, data_size);
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_sensor_start_streaming(neurohal_device_handle_t handle) {
    size_t index = 0;
    neurohal_error_t err = validate_sensor_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_sensors[index].mutex);
    
    if (g_sensors[index].streaming) {
        return NEUROHAL_SUCCESS;  // Already streaming
    }
    
    if (!g_sensors[index].callback) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;  // No callback set
    }
    
    g_sensors[index].streaming = true;
    g_sensors[index].streaming_thread = std::thread(streaming_thread_func, index);
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_sensor_stop_streaming(neurohal_device_handle_t handle) {
    size_t index = 0;
    neurohal_error_t err = validate_sensor_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    {
        std::lock_guard<std::mutex> lock(g_sensors[index].mutex);
        
        if (!g_sensors[index].streaming) {
            return NEUROHAL_SUCCESS;  // Not streaming
        }
        
        g_sensors[index].streaming = false;
    }
    
    // Join the streaming thread
    if (g_sensors[index].streaming_thread.joinable()) {
        g_sensors[index].streaming_thread.join();
    }
    
    return NEUROHAL_SUCCESS;
}

neurohal_error_t neurohal_sensor_set_callback(neurohal_device_handle_t handle, void (*callback)(neurohal_sensor_data_t*, void*), void* user_data) {
    size_t index = 0;
    neurohal_error_t err = validate_sensor_handle(handle, &index);
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    std::lock_guard<std::mutex> lock(g_sensors[index].mutex);
    
    g_sensors[index].callback = callback;
    g_sensors[index].user_data = user_data;
    
    return NEUROHAL_SUCCESS;
}

void neurohal_free_sensor_data(neurohal_sensor_data_t* data) {
    if (data && data->data) {
        free(data->data);
        data->data = nullptr;
        data->data_size = 0;
    }
}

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

} // extern "C"