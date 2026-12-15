/**
 * BeagleBone Driver for NeuroHAL
 * Uses sysfs GPIO, /dev/i2c-*, and PWM sysfs interfaces.
 */
#include "beaglebone_driver.h"
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/i2c-dev.h>
#include <iostream>
#include <string>
#include <fstream>

static bool g_bb_initialized = false;
static beaglebone_model_t g_bb_model = BB_MODEL_UNKNOWN;

static beaglebone_model_t detect_bb_model() {
    std::ifstream f("/proc/device-tree/model");
    if (!f.is_open()) return BB_MODEL_UNKNOWN;
    std::string model;
    std::getline(f, model);
    if (model.find("BeagleBone Blue") != std::string::npos) return BB_MODEL_BLUE;
    if (model.find("BeagleBone AI") != std::string::npos) return BB_MODEL_AI;
    if (model.find("BeagleBone Green") != std::string::npos) return BB_MODEL_GREEN;
    if (model.find("BeagleBone Black") != std::string::npos) return BB_MODEL_BLACK;
    if (model.find("BeagleBone") != std::string::npos) return BB_MODEL_BLACK;
    return BB_MODEL_UNKNOWN;
}

neurohal_error_t beaglebone_init(void) {
    if (g_bb_initialized) return NEUROHAL_SUCCESS;
    g_bb_model = detect_bb_model();
    if (g_bb_model == BB_MODEL_UNKNOWN) {
        std::cerr << "beaglebone_init: BeagleBone hardware not detected" << std::endl;
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    g_bb_initialized = true;
    std::cout << "beaglebone_init: detected " << beaglebone_get_model_name() << std::endl;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_shutdown(void) {
    g_bb_initialized = false;
    return NEUROHAL_SUCCESS;
}

beaglebone_model_t beaglebone_get_model(void) { return g_bb_model; }

const char* beaglebone_get_model_name(void) {
    switch (g_bb_model) {
        case BB_MODEL_BLACK: return "BeagleBone Black";
        case BB_MODEL_GREEN: return "BeagleBone Green";
        case BB_MODEL_BLUE:  return "BeagleBone Blue";
        case BB_MODEL_AI:    return "BeagleBone AI";
        default:             return "BeagleBone (unknown)";
    }
}

static bool bb_write_sysfs(const std::string& path, const std::string& val) {
    std::ofstream f(path);
    if (!f.is_open()) return false;
    f << val;
    return f.good();
}

neurohal_error_t beaglebone_gpio_export(int gpio_num) {
    bb_write_sysfs("/sys/class/gpio/export", std::to_string(gpio_num));
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_gpio_set_direction(int gpio_num, int output) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string path = "/sys/class/gpio/gpio" + std::to_string(gpio_num) + "/direction";
    if (!bb_write_sysfs(path, output ? "out" : "in")) return NEUROHAL_ERROR_IO;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_gpio_write(int gpio_num, int value) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string path = "/sys/class/gpio/gpio" + std::to_string(gpio_num) + "/value";
    if (!bb_write_sysfs(path, std::to_string(value & 1))) return NEUROHAL_ERROR_IO;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_gpio_read(int gpio_num, int* value) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    if (!value) return NEUROHAL_ERROR_INVALID_ARGUMENT;
    std::string path = "/sys/class/gpio/gpio" + std::to_string(gpio_num) + "/value";
    std::ifstream f(path);
    if (!f.is_open()) return NEUROHAL_ERROR_IO;
    f >> *value;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_gpio_unexport(int gpio_num) {
    bb_write_sysfs("/sys/class/gpio/unexport", std::to_string(gpio_num));
    return NEUROHAL_SUCCESS;
}

neurohal_error_t beaglebone_i2c_read(int bus, int addr, uint8_t* buf, size_t len) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string dev = "/dev/i2c-" + std::to_string(bus);
    int fd = open(dev.c_str(), O_RDWR);
    if (fd < 0) return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    if (ioctl(fd, I2C_SLAVE, addr) < 0) { close(fd); return NEUROHAL_ERROR_IO; }
    ssize_t n = read(fd, buf, len);
    close(fd);
    return (n == (ssize_t)len) ? NEUROHAL_SUCCESS : NEUROHAL_ERROR_IO;
}

neurohal_error_t beaglebone_i2c_write(int bus, int addr, const uint8_t* buf, size_t len) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string dev = "/dev/i2c-" + std::to_string(bus);
    int fd = open(dev.c_str(), O_RDWR);
    if (fd < 0) return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    if (ioctl(fd, I2C_SLAVE, addr) < 0) { close(fd); return NEUROHAL_ERROR_IO; }
    ssize_t n = write(fd, buf, len);
    close(fd);
    return (n == (ssize_t)len) ? NEUROHAL_SUCCESS : NEUROHAL_ERROR_IO;
}

neurohal_error_t beaglebone_pwm_set(int chip, int channel, int period_ns, int duty_ns) {
    if (!g_bb_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string base = "/sys/class/pwm/pwmchip" + std::to_string(chip);
    // Export channel
    bb_write_sysfs(base + "/export", std::to_string(channel));
    std::string chan = base + "/pwm" + std::to_string(channel);
    if (!bb_write_sysfs(chan + "/period", std::to_string(period_ns))) return NEUROHAL_ERROR_IO;
    if (!bb_write_sysfs(chan + "/duty_cycle", std::to_string(duty_ns))) return NEUROHAL_ERROR_IO;
    bb_write_sysfs(chan + "/enable", "1");
    return NEUROHAL_SUCCESS;
}
