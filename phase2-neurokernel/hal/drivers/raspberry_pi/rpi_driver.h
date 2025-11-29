/**
 * Raspberry Pi Driver for NeuroHAL
 * 
 * This header defines the interface for Raspberry Pi hardware access.
 */

#ifndef RPI_DRIVER_H
#define RPI_DRIVER_H

#include "../../neurohal.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Raspberry Pi specific error codes
 */
typedef enum {
    RPI_SUCCESS = 0,
    RPI_ERROR_BOARD_NOT_DETECTED = -100,
    RPI_ERROR_GPIO_INVALID = -101,
    RPI_ERROR_I2C_FAILED = -102,
    RPI_ERROR_SPI_FAILED = -103,
    RPI_ERROR_CAMERA_FAILED = -104,
    RPI_ERROR_PERMISSION_DENIED = -105,
} rpi_error_t;

/**
 * Raspberry Pi board models
 */
typedef enum {
    RPI_MODEL_UNKNOWN = 0,
    RPI_MODEL_A = 1,
    RPI_MODEL_B = 2,
    RPI_MODEL_A_PLUS = 3,
    RPI_MODEL_B_PLUS = 4,
    RPI_MODEL_2B = 5,
    RPI_MODEL_3B = 6,
    RPI_MODEL_3B_PLUS = 7,
    RPI_MODEL_3A_PLUS = 8,
    RPI_MODEL_4B = 9,
    RPI_MODEL_ZERO = 10,
    RPI_MODEL_ZERO_W = 11,
    RPI_MODEL_400 = 12,
    RPI_MODEL_CM4 = 13,
} rpi_model_t;

/**
 * GPIO pin modes
 */
typedef enum {
    RPI_GPIO_INPUT = 0,
    RPI_GPIO_OUTPUT = 1,
    RPI_GPIO_ALT0 = 4,
    RPI_GPIO_ALT1 = 5,
    RPI_GPIO_ALT2 = 6,
    RPI_GPIO_ALT3 = 7,
    RPI_GPIO_ALT4 = 3,
    RPI_GPIO_ALT5 = 2,
} rpi_gpio_mode_t;

/**
 * GPIO pull-up/down resistor configuration
 */
typedef enum {
    RPI_GPIO_PUD_OFF = 0,
    RPI_GPIO_PUD_DOWN = 1,
    RPI_GPIO_PUD_UP = 2,
} rpi_gpio_pud_t;

/**
 * I2C bus configuration
 */
typedef struct {
    int bus_id;
    int address;
    int clock_speed;
} rpi_i2c_config_t;

/**
 * SPI bus configuration
 */
typedef struct {
    int bus_id;
    int chip_select;
    int speed_hz;
    int mode;
} rpi_spi_config_t;

/**
 * Camera configuration
 */
typedef struct {
    int width;
    int height;
    int framerate;
    int rotation;
    bool hflip;
    bool vflip;
} rpi_camera_config_t;

/**
 * Initialize the Raspberry Pi driver
 */
neurohal_error_t rpi_init(void);

/**
 * Shutdown the Raspberry Pi driver
 */
neurohal_error_t rpi_shutdown(void);

/**
 * Get the Raspberry Pi model
 */
rpi_model_t rpi_get_model(void);

/**
 * Get the Raspberry Pi model name as a string
 */
const char* rpi_get_model_name(void);

/**
 * GPIO functions
 */
neurohal_error_t rpi_gpio_set_mode(int pin, rpi_gpio_mode_t mode);
neurohal_error_t rpi_gpio_get_mode(int pin, rpi_gpio_mode_t* mode);
neurohal_error_t rpi_gpio_set_pullupdown(int pin, rpi_gpio_pud_t pud);
neurohal_error_t rpi_gpio_write(int pin, int value);
neurohal_error_t rpi_gpio_read(int pin, int* value);
neurohal_error_t rpi_gpio_set_interrupt(int pin, void (*callback)(int pin, int value, void* userdata), void* userdata);

/**
 * I2C functions
 */
neurohal_error_t rpi_i2c_init(rpi_i2c_config_t* config);
neurohal_error_t rpi_i2c_read(int bus_id, int address, uint8_t* buffer, size_t length);
neurohal_error_t rpi_i2c_write(int bus_id, int address, const uint8_t* buffer, size_t length);
neurohal_error_t rpi_i2c_read_register(int bus_id, int address, uint8_t reg, uint8_t* buffer, size_t length);
neurohal_error_t rpi_i2c_write_register(int bus_id, int address, uint8_t reg, const uint8_t* buffer, size_t length);

/**
 * SPI functions
 */
neurohal_error_t rpi_spi_init(rpi_spi_config_t* config);
neurohal_error_t rpi_spi_transfer(int bus_id, uint8_t* tx_buffer, uint8_t* rx_buffer, size_t length);

/**
 * Camera functions
 */
neurohal_error_t rpi_camera_init(rpi_camera_config_t* config);
neurohal_error_t rpi_camera_capture_image(uint8_t* buffer, size_t* length);
neurohal_error_t rpi_camera_start_video(void (*callback)(uint8_t* frame, size_t length, void* userdata), void* userdata);
neurohal_error_t rpi_camera_stop_video(void);

#ifdef __cplusplus
}
#endif

#endif /* RPI_DRIVER_H */
