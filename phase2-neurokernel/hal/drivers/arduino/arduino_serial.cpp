#include "arduino_driver.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <termios.h>
#include <sys/ioctl.h>
#include <mutex>
#include <thread>
#include <atomic>
#include <vector>
#include <chrono>
#include <algorithm>

// Arduino protocol constants
#define ARDUINO_PROTOCOL_START_BYTE 0xAA
#define ARDUINO_PROTOCOL_END_BYTE   0x55
#define ARDUINO_PROTOCOL_TIMEOUT_MS 1000

// Arduino command codes
#define CMD_GET_INFO        0x01
#define CMD_PIN_MODE        0x02
#define CMD_DIGITAL_WRITE   0x03
#define CMD_DIGITAL_READ    0x04
#define CMD_ANALOG_WRITE    0x05
#define CMD_ANALOG_READ     0x06
#define CMD_I2C_BEGIN       0x07
#define CMD_I2C_END         0x08
#define CMD_I2C_WRITE       0x09
#define CMD_I2C_READ        0x0A
#define CMD_SPI_BEGIN       0x0B
#define CMD_SPI_END         0x0C
#define CMD_SPI_TRANSFER    0x0D
#define CMD_INTERRUPT       0x0E
#define CMD_RESET           0xFF

// Global state
static int arduino_fd = -1;
static arduino_device_info_t device_info;
static std::mutex arduino_mutex;
static std::thread arduino_thread;
static std::atomic<bool> arduino_running(false);
static std::vector<std::pair<int, void(*)(int, int, void*)>> pin_callbacks;
static std::vector<void*> pin_userdata;

// Forward declarations
static neurohal_error_t send_command(uint8_t cmd, const uint8_t* data, size_t length);
static neurohal_error_t receive_response(uint8_t* buffer, size_t* length, uint8_t expected_cmd);
static void arduino_thread_function();
static speed_t baud_rate_to_speed_t(int baud_rate);

// Initialize the Arduino driver
neurohal_error_t arduino_init(const char* port) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if already initialized
    if (arduino_fd >= 0) {
        return NEUROHAL_SUCCESS;
    }
    
    // Check if port is valid
    if (port == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Open serial port
    arduino_fd = open(port, O_RDWR | O_NOCTTY | O_NDELAY);
    if (arduino_fd < 0) {
        return ARDUINO_ERROR_DEVICE_NOT_FOUND;
    }
    
    // Configure serial port
    struct termios tty;
    memset(&tty, 0, sizeof(tty));
    
    // Get current attributes
    if (tcgetattr(arduino_fd, &tty) != 0) {
        close(arduino_fd);
        arduino_fd = -1;
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Set baud rate (115200 baud)
    cfsetospeed(&tty, B115200);
    cfsetispeed(&tty, B115200);
    
    // 8N1 (8 bits, no parity, 1 stop bit)
    tty.c_cflag &= ~PARENB;
    tty.c_cflag &= ~CSTOPB;
    tty.c_cflag &= ~CSIZE;
    tty.c_cflag |= CS8;
    
    // No hardware flow control
    tty.c_cflag &= ~CRTSCTS;
    
    // Enable receiver, ignore modem control lines
    tty.c_cflag |= CREAD | CLOCAL;
    
    // Raw input mode
    tty.c_lflag &= ~(ICANON | ECHO | ECHOE | ISIG);
    
    // Raw output mode
    tty.c_oflag &= ~OPOST;
    
    // No software flow control
    tty.c_iflag &= ~(IXON | IXOFF | IXANY);
    
    // No special handling of bytes
    tty.c_iflag &= ~(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL);
    
    // Set read timeout
    tty.c_cc[VTIME] = 10;  // 1 second timeout
    tty.c_cc[VMIN] = 0;    // No minimum bytes to read
    
    // Apply attributes
    if (tcsetattr(arduino_fd, TCSANOW, &tty) != 0) {
        close(arduino_fd);
        arduino_fd = -1;
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Flush serial port
    tcflush(arduino_fd, TCIOFLUSH);
    
    // Reset Arduino
    uint8_t reset_cmd = CMD_RESET;
    if (send_command(CMD_RESET, &reset_cmd, 1) != NEUROHAL_SUCCESS) {
        close(arduino_fd);
        arduino_fd = -1;
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Wait for Arduino to reset
    usleep(2000000);  // 2 seconds
    
    // Get device information
    if (arduino_get_device_info(&device_info) != NEUROHAL_SUCCESS) {
        close(arduino_fd);
        arduino_fd = -1;
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Start monitoring thread
    arduino_running = true;
    arduino_thread = std::thread(arduino_thread_function);
    
    return NEUROHAL_SUCCESS;
}

// Shutdown the Arduino driver
neurohal_error_t arduino_shutdown(void) {
    // Stop monitoring thread
    arduino_running = false;
    
    // Wait for thread to finish
    if (arduino_thread.joinable()) {
        arduino_thread.join();
    }
    
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_SUCCESS;
    }
    
    // Close serial port
    close(arduino_fd);
    arduino_fd = -1;
    
    // Clear callbacks
    pin_callbacks.clear();
    pin_userdata.clear();
    
    return NEUROHAL_SUCCESS;
}

// Get Arduino device information
neurohal_error_t arduino_get_device_info(arduino_device_info_t* info) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if info is valid
    if (info == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command to get device information
    if (send_command(CMD_GET_INFO, nullptr, 0) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[256];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_GET_INFO) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Parse response
    if (length < 10) {
        return ARDUINO_ERROR_PROTOCOL;
    }
    
    // Copy device information
    info->type = static_cast<arduino_type_t>(buffer[0]);
    strncpy(info->firmware_version, reinterpret_cast<char*>(&buffer[1]), sizeof(info->firmware_version) - 1);
    info->firmware_version[sizeof(info->firmware_version) - 1] = '\0';
    info->digital_pins = buffer[5];
    info->analog_pins = buffer[6];
    info->pwm_pins = buffer[7];
    info->has_i2c = buffer[8] != 0;
    info->has_spi = buffer[9] != 0;
    info->has_serial = buffer[10] != 0;
    
    // Store device information
    device_info = *info;
    
    return NEUROHAL_SUCCESS;
}

// Set Arduino pin mode
neurohal_error_t arduino_pin_mode(int pin, arduino_pin_mode_t mode) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.digital_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command
    uint8_t data[2];
    data[0] = static_cast<uint8_t>(pin);
    data[1] = static_cast<uint8_t>(mode);
    
    if (send_command(CMD_PIN_MODE, data, sizeof(data)) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[16];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_PIN_MODE) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Write digital value to Arduino pin
neurohal_error_t arduino_digital_write(int pin, int value) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.digital_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command
    uint8_t data[2];
    data[0] = static_cast<uint8_t>(pin);
    data[1] = value ? 1 : 0;
    
    if (send_command(CMD_DIGITAL_WRITE, data, sizeof(data)) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[16];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_DIGITAL_WRITE) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Read digital value from Arduino pin
neurohal_error_t arduino_digital_read(int pin, int* value) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.digital_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Validate value pointer
    if (value == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command
    uint8_t data[1];
    data[0] = static_cast<uint8_t>(pin);
    
    if (send_command(CMD_DIGITAL_READ, data, sizeof(data)) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[16];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_DIGITAL_READ) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Parse response
    if (length < 1) {
        return ARDUINO_ERROR_PROTOCOL;
    }
    
    *value = buffer[0] != 0;
    
    return NEUROHAL_SUCCESS;
}

// Write analog value to Arduino pin
neurohal_error_t arduino_analog_write(int pin, int value) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.digital_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Validate value
    if (value < 0 || value > 255) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command
    uint8_t data[2];
    data[0] = static_cast<uint8_t>(pin);
    data[1] = static_cast<uint8_t>(value);
    
    if (send_command(CMD_ANALOG_WRITE, data, sizeof(data)) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[16];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_ANALOG_WRITE) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Read analog value from Arduino pin
neurohal_error_t arduino_analog_read(int pin, int* value) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.analog_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Validate value pointer
    if (value == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Send command
    uint8_t data[1];
    data[0] = static_cast<uint8_t>(pin);
    
    if (send_command(CMD_ANALOG_READ, data, sizeof(data)) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Receive response
    uint8_t buffer[16];
    size_t length = sizeof(buffer);
    if (receive_response(buffer, &length, CMD_ANALOG_READ) != NEUROHAL_SUCCESS) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Parse response
    if (length < 2) {
        return ARDUINO_ERROR_PROTOCOL;
    }
    
    *value = (buffer[0] << 8) | buffer[1];
    
    return NEUROHAL_SUCCESS;
}

// Set up pin interrupt
neurohal_error_t arduino_pin_interrupt(int pin, void (*callback)(int, int, void*), void* userdata) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= device_info.digital_pins) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // If callback is null, remove the interrupt
    if (callback == nullptr) {
        // Send command to disable interrupt
        uint8_t data[2];
        data[0] = static_cast<uint8_t>(pin);
        data[1] = 0;  // Disable
        
        if (send_command(CMD_INTERRUPT, data, sizeof(data)) != NEUROHAL_SUCCESS) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        // Receive response
        uint8_t buffer[16];
        size_t length = sizeof(buffer);
        if (receive_response(buffer, &length, CMD_INTERRUPT) != NEUROHAL_SUCCESS) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        // Remove callback
        for (size_t i = 0; i < pin_callbacks.size(); ++i) {
            if (pin_callbacks[i].first == pin) {
                pin_callbacks.erase(pin_callbacks.begin() + i);
                pin_userdata.erase(pin_userdata.begin() + i);
                break;
            }
        }
    } else {
        // Send command to enable interrupt
        uint8_t data[2];
        data[0] = static_cast<uint8_t>(pin);
        data[1] = 1;  // Enable
        
        if (send_command(CMD_INTERRUPT, data, sizeof(data)) != NEUROHAL_SUCCESS) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        // Receive response
        uint8_t buffer[16];
        size_t length = sizeof(buffer);
        if (receive_response(buffer, &length, CMD_INTERRUPT) != NEUROHAL_SUCCESS) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        // Store callback
        bool found = false;
        for (size_t i = 0; i < pin_callbacks.size(); ++i) {
            if (pin_callbacks[i].first == pin) {
                pin_callbacks[i].second = callback;
                pin_userdata[i] = userdata;
                found = true;
                break;
            }
        }
        
        if (!found) {
            pin_callbacks.push_back(std::make_pair(pin, callback));
            pin_userdata.push_back(userdata);
        }
    }
    
    return NEUROHAL_SUCCESS;
}

// Begin serial communication
neurohal_error_t arduino_serial_begin(int baud_rate) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Get current attributes
    struct termios tty;
    if (tcgetattr(arduino_fd, &tty) != 0) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Set baud rate
    speed_t speed = baud_rate_to_speed_t(baud_rate);
    cfsetospeed(&tty, speed);
    cfsetispeed(&tty, speed);
    
    // Apply attributes
    if (tcsetattr(arduino_fd, TCSANOW, &tty) != 0) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// End serial communication
neurohal_error_t arduino_serial_end(void) {
    // Nothing to do here, as we keep the serial port open
    return NEUROHAL_SUCCESS;
}

// Write data to Arduino
neurohal_error_t arduino_serial_write(const uint8_t* data, size_t length) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if data is valid
    if (data == nullptr || length == 0) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Write data
    ssize_t bytes_written = write(arduino_fd, data, length);
    if (bytes_written != static_cast<ssize_t>(length)) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Flush output
    tcdrain(arduino_fd);
    
    return NEUROHAL_SUCCESS;
}

// Read data from Arduino
neurohal_error_t arduino_serial_read(uint8_t* data, size_t* length) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if data and length are valid
    if (data == nullptr || length == nullptr || *length == 0) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Read data
    ssize_t bytes_read = read(arduino_fd, data, *length);
    if (bytes_read < 0) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Update length
    *length = bytes_read;
    
    return NEUROHAL_SUCCESS;
}

// Check if data is available
neurohal_error_t arduino_serial_available(int* count) {
    std::lock_guard<std::mutex> lock(arduino_mutex);
    
    // Check if initialized
    if (arduino_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if count is valid
    if (count == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if data is available
    int bytes_available;
    if (ioctl(arduino_fd, FIONREAD, &bytes_available) < 0) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    *count = bytes_available;
    
    return NEUROHAL_SUCCESS;
}

// Send command to Arduino
static neurohal_error_t send_command(uint8_t cmd, const uint8_t* data, size_t length) {
    // Check if data is valid
    if (data == nullptr && length > 0) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Allocate buffer for command
    uint8_t* buffer = new uint8_t[length + 4];
    if (!buffer) {
        return NEUROHAL_ERROR_MEMORY;
    }
    
    // Build command
    buffer[0] = ARDUINO_PROTOCOL_START_BYTE;
    buffer[1] = cmd;
    buffer[2] = static_cast<uint8_t>(length);
    
    if (length > 0) {
        memcpy(&buffer[3], data, length);
    }
    
    buffer[length + 3] = ARDUINO_PROTOCOL_END_BYTE;
    
    // Write command
    ssize_t bytes_written = write(arduino_fd, buffer, length + 4);
    
    // Clean up
    delete[] buffer;
    
    // Check if write was successful
    if (bytes_written != static_cast<ssize_t>(length + 4)) {
        return ARDUINO_ERROR_COMMUNICATION_FAILED;
    }
    
    // Flush output
    tcdrain(arduino_fd);
    
    return NEUROHAL_SUCCESS;
}

// Receive response from Arduino
static neurohal_error_t receive_response(uint8_t* buffer, size_t* length, uint8_t expected_cmd) {
    // Check if buffer and length are valid
    if (buffer == nullptr || length == nullptr || *length == 0) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Wait for response with timeout
    auto start_time = std::chrono::steady_clock::now();
    bool start_byte_received = false;
    uint8_t cmd = 0;
    uint8_t len = 0;
    size_t bytes_received = 0;
    size_t total_length = 0;
    
    while (true) {
        // Check timeout
        auto current_time = std::chrono::steady_clock::now();
        auto elapsed_time = std::chrono::duration_cast<std::chrono::milliseconds>(current_time - start_time).count();
        if (elapsed_time > ARDUINO_PROTOCOL_TIMEOUT_MS) {
            return ARDUINO_ERROR_TIMEOUT;
        }
        
        // Check if data is available
        int bytes_available;
        if (ioctl(arduino_fd, FIONREAD, &bytes_available) < 0) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        if (bytes_available == 0) {
            // No data available, wait a bit
            usleep(10000);  // 10ms
            continue;
        }
        
        // Read one byte
        uint8_t byte;
        ssize_t bytes_read = read(arduino_fd, &byte, 1);
        if (bytes_read != 1) {
            return ARDUINO_ERROR_COMMUNICATION_FAILED;
        }
        
        // Process byte
        if (!start_byte_received) {
            if (byte == ARDUINO_PROTOCOL_START_BYTE) {
                start_byte_received = true;
            }
        } else if (cmd == 0) {
            cmd = byte;
            if (cmd != expected_cmd) {
                return ARDUINO_ERROR_PROTOCOL;
            }
        } else if (len == 0) {
            len = byte;
            total_length = len + 4;  // Start byte + cmd + len + data + end byte
            bytes_received = 3;  // Start byte + cmd + len
        } else if (bytes_received < total_length - 1) {
            // Receive data
            if (bytes_received - 3 < *length) {
                buffer[bytes_received - 3] = byte;
            }
            bytes_received++;
        } else {
            // End byte
            if (byte != ARDUINO_PROTOCOL_END_BYTE) {
                return ARDUINO_ERROR_PROTOCOL;
            }
            
            // Update length
            *length = (len < *length) ? len : *length;
            
            return NEUROHAL_SUCCESS;
        }
    }
    
    return ARDUINO_ERROR_TIMEOUT;
}

// Arduino thread function
static void arduino_thread_function() {
    while (arduino_running) {
        // Check if data is available
        int bytes_available;
        if (ioctl(arduino_fd, FIONREAD, &bytes_available) < 0) {
            // Error occurred, exit thread
            break;
        }
        
        if (bytes_available > 0) {
            // Read data
            uint8_t buffer[256];
            ssize_t bytes_read = read(arduino_fd, buffer, sizeof(buffer));
            
            if (bytes_read > 0) {
                // Simple framing: 0xAA 0x01 <pin> <value> 0x55
                static uint8_t parse_buf[256];
                static size_t parse_len = 0;

                // Append new bytes to parse buffer
                size_t to_copy = std::min((size_t)bytes_read, sizeof(parse_buf) - parse_len);
                memcpy(parse_buf + parse_len, buffer, to_copy);
                parse_len += to_copy;

                // Scan for complete frames
                size_t i = 0;
                while (i + 4 < parse_len) {
                    if (parse_buf[i] == 0xAA && parse_buf[i+1] == 0x01 && parse_buf[i+4] == 0x55) {
                        int pin = parse_buf[i+2];
                        int value = parse_buf[i+3];
                        // Dispatch interrupt callback if registered for this pin
                        for (size_t j = 0; j < pin_callbacks.size(); ++j) {
                            if (pin_callbacks[j].first == pin && pin_callbacks[j].second != nullptr) {
                                pin_callbacks[j].second(pin, value, pin_userdata[j]);
                            }
                        }
                        i += 5;  // Consumed one frame
                    } else {
                        i++;  // Skip to next byte and retry
                    }
                }

                // Keep unconsumed bytes
                if (i > 0) {
                    memmove(parse_buf, parse_buf + i, parse_len - i);
                    parse_len -= i;
                }
            }
        }
        
        // Sleep for a short time
        usleep(10000);  // 10ms
    }
}

// Convert baud rate to speed_t
static speed_t baud_rate_to_speed_t(int baud_rate) {
    switch (baud_rate) {
        case 50:     return B50;
        case 75:     return B75;
        case 110:    return B110;
        case 134:    return B134;
        case 150:    return B150;
        case 200:    return B200;
        case 300:    return B300;
        case 600:    return B600;
        case 1200:   return B1200;
        case 1800:   return B1800;
        case 2400:   return B2400;
        case 4800:   return B4800;
        case 9600:   return B9600;
        case 19200:  return B19200;
        case 38400:  return B38400;
        case 57600:  return B57600;
        case 115200: return B115200;
        case 230400: return B230400;
        default:     return B9600;
    }
}
