/**
 * BeagleBone Driver for NeuroHAL
 */
#ifndef BEAGLEBONE_DRIVER_H
#define BEAGLEBONE_DRIVER_H

#include "../../neurohal.h"
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    BB_SUCCESS = 0,
    BB_ERROR_NOT_DETECTED = -300,
    BB_ERROR_GPIO = -301,
    BB_ERROR_I2C = -302,
    BB_ERROR_SPI = -303,
    BB_ERROR_UART = -304,
    BB_ERROR_PWM = -305,
} beaglebone_error_t;

typedef enum {
    BB_MODEL_UNKNOWN = 0,
    BB_MODEL_BLACK = 1,
    BB_MODEL_GREEN = 2,
    BB_MODEL_BLUE = 3,
    BB_MODEL_AI = 4,
} beaglebone_model_t;

neurohal_error_t beaglebone_init(void);
neurohal_error_t beaglebone_shutdown(void);
beaglebone_model_t beaglebone_get_model(void);
const char* beaglebone_get_model_name(void);

neurohal_error_t beaglebone_gpio_export(int gpio_num);
neurohal_error_t beaglebone_gpio_set_direction(int gpio_num, int output);
neurohal_error_t beaglebone_gpio_write(int gpio_num, int value);
neurohal_error_t beaglebone_gpio_read(int gpio_num, int* value);
neurohal_error_t beaglebone_gpio_unexport(int gpio_num);

neurohal_error_t beaglebone_i2c_read(int bus, int addr, uint8_t* buf, size_t len);
neurohal_error_t beaglebone_i2c_write(int bus, int addr, const uint8_t* buf, size_t len);

neurohal_error_t beaglebone_pwm_set(int chip, int channel, int period_ns, int duty_ns);

#ifdef __cplusplus
}
#endif

#endif /* BEAGLEBONE_DRIVER_H */
