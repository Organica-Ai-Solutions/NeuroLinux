/**
 * NVIDIA Jetson Driver for NeuroHAL
 */
#ifndef JETSON_DRIVER_H
#define JETSON_DRIVER_H

#include "../../neurohal.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    JETSON_SUCCESS = 0,
    JETSON_ERROR_NOT_DETECTED = -200,
    JETSON_ERROR_GPIO = -201,
    JETSON_ERROR_I2C = -202,
    JETSON_ERROR_SPI = -203,
    JETSON_ERROR_CAMERA = -204,
    JETSON_ERROR_PERMISSION = -205,
} jetson_error_t;

typedef enum {
    JETSON_MODEL_UNKNOWN = 0,
    JETSON_MODEL_NANO = 1,
    JETSON_MODEL_NX = 2,
    JETSON_MODEL_AGX = 3,
    JETSON_MODEL_TX2 = 4,
    JETSON_MODEL_ORIN = 5,
} jetson_model_t;

neurohal_error_t jetson_init(void);
neurohal_error_t jetson_shutdown(void);
jetson_model_t jetson_get_model(void);
const char* jetson_get_model_name(void);

neurohal_error_t jetson_gpio_set_direction(int gpio_num, int output);
neurohal_error_t jetson_gpio_write(int gpio_num, int value);
neurohal_error_t jetson_gpio_read(int gpio_num, int* value);

neurohal_error_t jetson_i2c_read(int bus, int addr, uint8_t* buf, size_t len);
neurohal_error_t jetson_i2c_write(int bus, int addr, const uint8_t* buf, size_t len);

neurohal_error_t jetson_spi_transfer(int bus, uint8_t* tx, uint8_t* rx, size_t len);

#ifdef __cplusplus
}
#endif

#endif /* JETSON_DRIVER_H */
