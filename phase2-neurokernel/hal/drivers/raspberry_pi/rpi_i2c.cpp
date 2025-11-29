#include "rpi_driver.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <mutex>
#include <map>

// I2C device paths
#define I2C_DEVICE_0 "/dev/i2c-0"
#define I2C_DEVICE_1 "/dev/i2c-1"

// Maximum number of I2C buses
#define RPI_MAX_I2C_BUSES 2

// Global state
static std::map<int, int> i2c_fds;
static std::mutex i2c_mutex;

// Initialize I2C bus
neurohal_error_t rpi_i2c_init(rpi_i2c_config_t* config) {
    std::lock_guard<std::mutex> lock(i2c_mutex);
    
    // Check if config is valid
    if (config == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Validate bus ID
    if (config->bus_id < 0 || config->bus_id >= RPI_MAX_I2C_BUSES) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Close existing file descriptor if open
    auto it = i2c_fds.find(config->bus_id);
    if (it != i2c_fds.end()) {
        close(it->second);
        i2c_fds.erase(it);
    }
    
    // Open I2C device
    const char* device_path = (config->bus_id == 0) ? I2C_DEVICE_0 : I2C_DEVICE_1;
    int fd = open(device_path, O_RDWR);
    if (fd < 0) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Store file descriptor
    i2c_fds[config->bus_id] = fd;
    
    return NEUROHAL_SUCCESS;
}

// Read from I2C device
neurohal_error_t rpi_i2c_read(int bus_id, int address, uint8_t* buffer, size_t length) {
    std::lock_guard<std::mutex> lock(i2c_mutex);
    
    // Check if buffer is valid
    if (buffer == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if bus is initialized
    auto it = i2c_fds.find(bus_id);
    if (it == i2c_fds.end()) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Set I2C slave address
    if (ioctl(it->second, I2C_SLAVE, address) < 0) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Read data
    if (read(it->second, buffer, length) != static_cast<ssize_t>(length)) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Write to I2C device
neurohal_error_t rpi_i2c_write(int bus_id, int address, const uint8_t* buffer, size_t length) {
    std::lock_guard<std::mutex> lock(i2c_mutex);
    
    // Check if buffer is valid
    if (buffer == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if bus is initialized
    auto it = i2c_fds.find(bus_id);
    if (it == i2c_fds.end()) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Set I2C slave address
    if (ioctl(it->second, I2C_SLAVE, address) < 0) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Write data
    if (write(it->second, buffer, length) != static_cast<ssize_t>(length)) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Read from I2C register
neurohal_error_t rpi_i2c_read_register(int bus_id, int address, uint8_t reg, uint8_t* buffer, size_t length) {
    std::lock_guard<std::mutex> lock(i2c_mutex);
    
    // Check if buffer is valid
    if (buffer == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if bus is initialized
    auto it = i2c_fds.find(bus_id);
    if (it == i2c_fds.end()) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Set up I2C messages
    struct i2c_msg messages[2];
    struct i2c_rdwr_ioctl_data ioctl_data;
    
    // First message: Write register address
    messages[0].addr = address;
    messages[0].flags = 0;
    messages[0].len = 1;
    messages[0].buf = &reg;
    
    // Second message: Read data
    messages[1].addr = address;
    messages[1].flags = I2C_M_RD;
    messages[1].len = length;
    messages[1].buf = buffer;
    
    // Set up ioctl data
    ioctl_data.msgs = messages;
    ioctl_data.nmsgs = 2;
    
    // Perform combined write/read transaction
    if (ioctl(it->second, I2C_RDWR, &ioctl_data) < 0) {
        return RPI_ERROR_I2C_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Write to I2C register
neurohal_error_t rpi_i2c_write_register(int bus_id, int address, uint8_t reg, const uint8_t* buffer, size_t length) {
    std::lock_guard<std::mutex> lock(i2c_mutex);
    
    // Check if buffer is valid
    if (buffer == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if bus is initialized
    auto it = i2c_fds.find(bus_id);
    if (it == i2c_fds.end()) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Allocate buffer for combined data
    uint8_t* combined_buffer = new uint8_t[length + 1];
    if (!combined_buffer) {
        return NEUROHAL_ERROR_MEMORY;
    }
    
    // Prepare combined data (register + data)
    combined_buffer[0] = reg;
    memcpy(combined_buffer + 1, buffer, length);
    
    // Set I2C slave address
    if (ioctl(it->second, I2C_SLAVE, address) < 0) {
        delete[] combined_buffer;
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Write data
    if (write(it->second, combined_buffer, length + 1) != static_cast<ssize_t>(length + 1)) {
        delete[] combined_buffer;
        return RPI_ERROR_I2C_FAILED;
    }
    
    // Clean up
    delete[] combined_buffer;
    
    return NEUROHAL_SUCCESS;
}
