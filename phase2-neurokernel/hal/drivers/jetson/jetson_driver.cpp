/**
 * NVIDIA Jetson Driver for NeuroHAL
 * Uses Linux sysfs GPIO, /dev/i2c-*, and /dev/spidev* interfaces.
 */
#include "jetson_driver.h"
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/i2c-dev.h>
#include <linux/spi/spidev.h>
#include <iostream>
#include <string>
#include <fstream>

static bool g_jetson_initialized = false;
static jetson_model_t g_model = JETSON_MODEL_UNKNOWN;

static jetson_model_t detect_model() {
    std::ifstream model_file("/proc/device-tree/model");
    if (!model_file.is_open()) return JETSON_MODEL_UNKNOWN;
    std::string model;
    std::getline(model_file, model);
    if (model.find("Orin") != std::string::npos) return JETSON_MODEL_ORIN;
    if (model.find("AGX") != std::string::npos) return JETSON_MODEL_AGX;
    if (model.find("NX") != std::string::npos) return JETSON_MODEL_NX;
    if (model.find("TX2") != std::string::npos) return JETSON_MODEL_TX2;
    if (model.find("Nano") != std::string::npos) return JETSON_MODEL_NANO;
    if (model.find("Jetson") != std::string::npos) return JETSON_MODEL_NANO;
    return JETSON_MODEL_UNKNOWN;
}

neurohal_error_t jetson_init(void) {
    if (g_jetson_initialized) return NEUROHAL_SUCCESS;
    g_model = detect_model();
    if (g_model == JETSON_MODEL_UNKNOWN) {
        std::cerr << "jetson_init: Jetson hardware not detected" << std::endl;
        return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    }
    g_jetson_initialized = true;
    std::cout << "jetson_init: detected " << jetson_get_model_name() << std::endl;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t jetson_shutdown(void) {
    g_jetson_initialized = false;
    return NEUROHAL_SUCCESS;
}

jetson_model_t jetson_get_model(void) { return g_model; }

const char* jetson_get_model_name(void) {
    switch (g_model) {
        case JETSON_MODEL_NANO: return "Jetson Nano";
        case JETSON_MODEL_NX:   return "Jetson Xavier NX";
        case JETSON_MODEL_AGX:  return "Jetson AGX Xavier";
        case JETSON_MODEL_TX2:  return "Jetson TX2";
        case JETSON_MODEL_ORIN: return "Jetson Orin";
        default:                return "Jetson (unknown)";
    }
}

// sysfs GPIO helpers
static std::string gpio_path(int gpio_num, const char* attr) {
    return std::string("/sys/class/gpio/gpio") + std::to_string(gpio_num) + "/" + attr;
}

static bool write_sysfs(const std::string& path, const std::string& val) {
    std::ofstream f(path);
    if (!f.is_open()) return false;
    f << val;
    return f.good();
}

neurohal_error_t jetson_gpio_set_direction(int gpio_num, int output) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    // Export GPIO
    write_sysfs("/sys/class/gpio/export", std::to_string(gpio_num));
    if (!write_sysfs(gpio_path(gpio_num, "direction"), output ? "out" : "in")) {
        return NEUROHAL_ERROR_IO;
    }
    return NEUROHAL_SUCCESS;
}

neurohal_error_t jetson_gpio_write(int gpio_num, int value) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    if (!write_sysfs(gpio_path(gpio_num, "value"), std::to_string(value & 1))) {
        return NEUROHAL_ERROR_IO;
    }
    return NEUROHAL_SUCCESS;
}

neurohal_error_t jetson_gpio_read(int gpio_num, int* value) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    if (!value) return NEUROHAL_ERROR_INVALID_ARGUMENT;
    std::ifstream f(gpio_path(gpio_num, "value"));
    if (!f.is_open()) return NEUROHAL_ERROR_IO;
    f >> *value;
    return NEUROHAL_SUCCESS;
}

neurohal_error_t jetson_i2c_read(int bus, int addr, uint8_t* buf, size_t len) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string dev = "/dev/i2c-" + std::to_string(bus);
    int fd = open(dev.c_str(), O_RDWR);
    if (fd < 0) return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    if (ioctl(fd, I2C_SLAVE, addr) < 0) { close(fd); return NEUROHAL_ERROR_IO; }
    ssize_t n = read(fd, buf, len);
    close(fd);
    return (n == (ssize_t)len) ? NEUROHAL_SUCCESS : NEUROHAL_ERROR_IO;
}

neurohal_error_t jetson_i2c_write(int bus, int addr, const uint8_t* buf, size_t len) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string dev = "/dev/i2c-" + std::to_string(bus);
    int fd = open(dev.c_str(), O_RDWR);
    if (fd < 0) return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    if (ioctl(fd, I2C_SLAVE, addr) < 0) { close(fd); return NEUROHAL_ERROR_IO; }
    ssize_t n = write(fd, buf, len);
    close(fd);
    return (n == (ssize_t)len) ? NEUROHAL_SUCCESS : NEUROHAL_ERROR_IO;
}

neurohal_error_t jetson_spi_transfer(int bus, uint8_t* tx, uint8_t* rx, size_t len) {
    if (!g_jetson_initialized) return NEUROHAL_ERROR_NOT_INITIALIZED;
    std::string dev = "/dev/spidev" + std::to_string(bus) + ".0";
    int fd = open(dev.c_str(), O_RDWR);
    if (fd < 0) return NEUROHAL_ERROR_DEVICE_NOT_FOUND;
    struct spi_ioc_transfer tr = {};
    tr.tx_buf = (unsigned long)tx;
    tr.rx_buf = (unsigned long)rx;
    tr.len = len;
    tr.speed_hz = 1000000;
    tr.bits_per_word = 8;
    int ret = ioctl(fd, SPI_IOC_MESSAGE(1), &tr);
    close(fd);
    return (ret >= 0) ? NEUROHAL_SUCCESS : NEUROHAL_ERROR_IO;
}
