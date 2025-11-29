/**
 * Arduino Driver for NeuroHAL
 * 
 * This header defines the interface for Arduino hardware access.
 */

#ifndef ARDUINO_DRIVER_H
#define ARDUINO_DRIVER_H

#include "../../neurohal.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Arduino specific error codes
 */
typedef enum {
    ARDUINO_SUCCESS = 0,
    ARDUINO_ERROR_DEVICE_NOT_FOUND = -100,
    ARDUINO_ERROR_COMMUNICATION_FAILED = -101,
    ARDUINO_ERROR_TIMEOUT = -102,
    ARDUINO_ERROR_PROTOCOL = -103,
    ARDUINO_ERROR_FIRMWARE = -104,
} arduino_error_t;

/**
 * Arduino board types
 */
typedef enum {
    ARDUINO_TYPE_UNKNOWN = 0,
    ARDUINO_TYPE_UNO = 1,
    ARDUINO_TYPE_MEGA = 2,
    ARDUINO_TYPE_NANO = 3,
    ARDUINO_TYPE_LEONARDO = 4,
    ARDUINO_TYPE_DUE = 5,
    ARDUINO_TYPE_ESP32 = 6,
    ARDUINO_TYPE_ESP8266 = 7,
    ARDUINO_TYPE_MICRO = 8,
    ARDUINO_TYPE_MINI = 9,
    ARDUINO_TYPE_PRO_MICRO = 10,
    ARDUINO_TYPE_PRO_MINI = 11,
    ARDUINO_TYPE_ZERO = 12,
    ARDUINO_TYPE_MKR1000 = 13,
    ARDUINO_TYPE_CUSTOM = 14,
} arduino_type_t;

/**
 * Arduino pin modes
 */
typedef enum {
    ARDUINO_PIN_INPUT = 0,
    ARDUINO_PIN_OUTPUT = 1,
    ARDUINO_PIN_INPUT_PULLUP = 2,
    ARDUINO_PIN_ANALOG_INPUT = 3,
    ARDUINO_PIN_PWM_OUTPUT = 4,
    ARDUINO_PIN_SERVO = 5,
    ARDUINO_PIN_I2C = 6,
    ARDUINO_PIN_SPI = 7,
    ARDUINO_PIN_SERIAL = 8,
} arduino_pin_mode_t;

/**
 * Arduino device information
 */
typedef struct {
    char port[256];
    arduino_type_t type;
    char firmware_version[32];
    int digital_pins;
    int analog_pins;
    int pwm_pins;
    bool has_i2c;
    bool has_spi;
    bool has_serial;
} arduino_device_info_t;

/**
 * Arduino pin configuration
 */
typedef struct {
    int pin;
    arduino_pin_mode_t mode;
} arduino_pin_config_t;

/**
 * Arduino I2C configuration
 */
typedef struct {
    int address;
    int clock_speed;
} arduino_i2c_config_t;

/**
 * Arduino SPI configuration
 */
typedef struct {
    int clock_speed;
    int mode;
    int bit_order;
    int chip_select;
} arduino_spi_config_t;

/**
 * Initialize the Arduino driver
 */
neurohal_error_t arduino_init(const char* port);

/**
 * Shutdown the Arduino driver
 */
neurohal_error_t arduino_shutdown(void);

/**
 * Get Arduino device information
 */
neurohal_error_t arduino_get_device_info(arduino_device_info_t* info);

/**
 * Upload firmware to Arduino
 */
neurohal_error_t arduino_upload_firmware(const char* firmware_path);

/**
 * Digital I/O functions
 */
neurohal_error_t arduino_pin_mode(int pin, arduino_pin_mode_t mode);
neurohal_error_t arduino_digital_write(int pin, int value);
neurohal_error_t arduino_digital_read(int pin, int* value);
neurohal_error_t arduino_analog_write(int pin, int value);
neurohal_error_t arduino_analog_read(int pin, int* value);
neurohal_error_t arduino_pin_interrupt(int pin, void (*callback)(int pin, int value, void* userdata), void* userdata);

/**
 * I2C functions
 */
neurohal_error_t arduino_i2c_begin(arduino_i2c_config_t* config);
neurohal_error_t arduino_i2c_end(void);
neurohal_error_t arduino_i2c_write(uint8_t address, const uint8_t* data, size_t length);
neurohal_error_t arduino_i2c_read(uint8_t address, uint8_t* data, size_t length);
neurohal_error_t arduino_i2c_write_register(uint8_t address, uint8_t reg, const uint8_t* data, size_t length);
neurohal_error_t arduino_i2c_read_register(uint8_t address, uint8_t reg, uint8_t* data, size_t length);

/**
 * SPI functions
 */
neurohal_error_t arduino_spi_begin(arduino_spi_config_t* config);
neurohal_error_t arduino_spi_end(void);
neurohal_error_t arduino_spi_transfer(const uint8_t* tx_data, uint8_t* rx_data, size_t length);
neurohal_error_t arduino_spi_write(const uint8_t* data, size_t length);
neurohal_error_t arduino_spi_read(uint8_t* data, size_t length);

/**
 * Serial functions
 */
neurohal_error_t arduino_serial_begin(int baud_rate);
neurohal_error_t arduino_serial_end(void);
neurohal_error_t arduino_serial_write(const uint8_t* data, size_t length);
neurohal_error_t arduino_serial_read(uint8_t* data, size_t* length);
neurohal_error_t arduino_serial_available(int* count);

#ifdef __cplusplus
}
#endif

#endif /* ARDUINO_DRIVER_H */
