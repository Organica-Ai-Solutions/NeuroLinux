#include "rpi_driver.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <sys/mman.h>
#include <pthread.h>
#include <vector>
#include <map>
#include <mutex>
#include <thread>

// BCM2835 peripheral addresses
#define BCM2835_PERI_BASE_PI1    0x20000000
#define BCM2835_PERI_BASE_PI2_3  0x3F000000
#define BCM2835_PERI_BASE_PI4    0xFE000000

// GPIO register offsets
#define GPIO_OFFSET     0x200000
#define GPLEV0_OFFSET   0x34    // GPIO Pin Level 0
#define GPSET0_OFFSET   0x1C    // GPIO Pin Output Set 0
#define GPCLR0_OFFSET   0x28    // GPIO Pin Output Clear 0
#define GPFSEL0_OFFSET  0x00    // GPIO Function Select 0
#define GPEDS0_OFFSET   0x40    // GPIO Pin Event Detect Status 0
#define GPREN0_OFFSET   0x4C    // GPIO Pin Rising Edge Detect Enable 0
#define GPFEN0_OFFSET   0x58    // GPIO Pin Falling Edge Detect Enable 0
#define GPHEN0_OFFSET   0x64    // GPIO Pin High Detect Enable 0
#define GPLEN0_OFFSET   0x70    // GPIO Pin Low Detect Enable 0
#define GPAREN0_OFFSET  0x7C    // GPIO Pin Async. Rising Edge Detect 0
#define GPAFEN0_OFFSET  0x88    // GPIO Pin Async. Falling Edge Detect 0
#define GPPUD_OFFSET    0x94    // GPIO Pin Pull-up/down Enable
#define GPPUDCLK0_OFFSET 0x98   // GPIO Pin Pull-up/down Enable Clock 0

// Maximum number of GPIO pins
#define RPI_MAX_GPIO_PINS 54

// Block size for memory mapping
#define BLOCK_SIZE 4096

// Structure to hold GPIO callback information
struct GpioCallback {
    void (*callback)(int, int, void*);
    void* userdata;
};

// Global state
static volatile uint32_t* gpio_map = nullptr;
static int gpio_mem_fd = -1;
static rpi_model_t detected_model = RPI_MODEL_UNKNOWN;
static uint32_t peripheral_base = 0;
static std::map<int, GpioCallback> gpio_callbacks;
static std::mutex gpio_mutex;
static std::thread gpio_polling_thread;
static bool gpio_polling_active = false;
static uint32_t gpio_last_state[2] = {0, 0}; // For pins 0-31 and 32-53

// Forward declarations
static neurohal_error_t detect_board_model();
static void* gpio_polling_function(void*);

// Initialize the Raspberry Pi GPIO
neurohal_error_t rpi_init(void) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // If already initialized, return success
    if (gpio_map != nullptr) {
        return NEUROHAL_SUCCESS;
    }
    
    // Detect board model
    neurohal_error_t err = detect_board_model();
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Open /dev/mem
    gpio_mem_fd = open("/dev/mem", O_RDWR | O_SYNC);
    if (gpio_mem_fd < 0) {
        // Try /dev/gpiomem for non-root access
        gpio_mem_fd = open("/dev/gpiomem", O_RDWR | O_SYNC);
        if (gpio_mem_fd < 0) {
            return NEUROHAL_ERROR_PERMISSION;
        }
    }
    
    // Map GPIO registers
    gpio_map = (volatile uint32_t*)mmap(
        NULL,
        BLOCK_SIZE,
        PROT_READ | PROT_WRITE,
        MAP_SHARED,
        gpio_mem_fd,
        peripheral_base + GPIO_OFFSET
    );
    
    if (gpio_map == MAP_FAILED) {
        close(gpio_mem_fd);
        gpio_mem_fd = -1;
        return NEUROHAL_ERROR_IO;
    }
    
    // Start GPIO polling thread for interrupts
    gpio_polling_active = true;
    gpio_polling_thread = std::thread(gpio_polling_function, nullptr);
    
    return NEUROHAL_SUCCESS;
}

// Shutdown the Raspberry Pi GPIO
neurohal_error_t rpi_shutdown(void) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // If not initialized, return success
    if (gpio_map == nullptr) {
        return NEUROHAL_SUCCESS;
    }
    
    // Stop GPIO polling thread
    gpio_polling_active = false;
    if (gpio_polling_thread.joinable()) {
        gpio_polling_thread.join();
    }
    
    // Unmap GPIO registers
    munmap((void*)gpio_map, BLOCK_SIZE);
    gpio_map = nullptr;
    
    // Close /dev/mem
    if (gpio_mem_fd >= 0) {
        close(gpio_mem_fd);
        gpio_mem_fd = -1;
    }
    
    // Clear callbacks
    gpio_callbacks.clear();
    
    return NEUROHAL_SUCCESS;
}

// Get the Raspberry Pi model
rpi_model_t rpi_get_model(void) {
    if (detected_model == RPI_MODEL_UNKNOWN) {
        detect_board_model();
    }
    return detected_model;
}

// Get the Raspberry Pi model name as a string
const char* rpi_get_model_name(void) {
    switch (detected_model) {
        case RPI_MODEL_A:        return "Raspberry Pi Model A";
        case RPI_MODEL_B:        return "Raspberry Pi Model B";
        case RPI_MODEL_A_PLUS:   return "Raspberry Pi Model A+";
        case RPI_MODEL_B_PLUS:   return "Raspberry Pi Model B+";
        case RPI_MODEL_2B:       return "Raspberry Pi 2 Model B";
        case RPI_MODEL_3B:       return "Raspberry Pi 3 Model B";
        case RPI_MODEL_3B_PLUS:  return "Raspberry Pi 3 Model B+";
        case RPI_MODEL_3A_PLUS:  return "Raspberry Pi 3 Model A+";
        case RPI_MODEL_4B:       return "Raspberry Pi 4 Model B";
        case RPI_MODEL_ZERO:     return "Raspberry Pi Zero";
        case RPI_MODEL_ZERO_W:   return "Raspberry Pi Zero W";
        case RPI_MODEL_400:      return "Raspberry Pi 400";
        case RPI_MODEL_CM4:      return "Raspberry Pi Compute Module 4";
        default:                 return "Unknown Raspberry Pi Model";
    }
}

// Set GPIO pin mode
neurohal_error_t rpi_gpio_set_mode(int pin, rpi_gpio_mode_t mode) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // Calculate register and bit position
    int reg_offset = (pin / 10) * 4;
    int shift = (pin % 10) * 3;
    
    // Clear the 3 bits for this pin
    *(gpio_map + (GPFSEL0_OFFSET / 4) + reg_offset) &= ~(7 << shift);
    
    // Set the mode
    *(gpio_map + (GPFSEL0_OFFSET / 4) + reg_offset) |= (mode << shift);
    
    return NEUROHAL_SUCCESS;
}

// Get GPIO pin mode
neurohal_error_t rpi_gpio_get_mode(int pin, rpi_gpio_mode_t* mode) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // Validate mode pointer
    if (mode == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Calculate register and bit position
    int reg_offset = (pin / 10) * 4;
    int shift = (pin % 10) * 3;
    
    // Read the mode
    uint32_t value = *(gpio_map + (GPFSEL0_OFFSET / 4) + reg_offset);
    *mode = static_cast<rpi_gpio_mode_t>((value >> shift) & 7);
    
    return NEUROHAL_SUCCESS;
}

// Set GPIO pull-up/down resistor
neurohal_error_t rpi_gpio_set_pullupdown(int pin, rpi_gpio_pud_t pud) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // Set the pull-up/down mode
    *(gpio_map + (GPPUD_OFFSET / 4)) = pud;
    
    // Wait for at least 150 cycles
    usleep(10);
    
    // Clock the control signal into the GPIO pin
    *(gpio_map + (GPPUDCLK0_OFFSET / 4) + (pin / 32)) = 1 << (pin % 32);
    
    // Wait for at least 150 cycles
    usleep(10);
    
    // Remove the control signal and clock
    *(gpio_map + (GPPUD_OFFSET / 4)) = 0;
    *(gpio_map + (GPPUDCLK0_OFFSET / 4) + (pin / 32)) = 0;
    
    return NEUROHAL_SUCCESS;
}

// Write to GPIO pin
neurohal_error_t rpi_gpio_write(int pin, int value) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // Set or clear the pin
    if (value) {
        *(gpio_map + (GPSET0_OFFSET / 4) + (pin / 32)) = 1 << (pin % 32);
    } else {
        *(gpio_map + (GPCLR0_OFFSET / 4) + (pin / 32)) = 1 << (pin % 32);
    }
    
    return NEUROHAL_SUCCESS;
}

// Read from GPIO pin
neurohal_error_t rpi_gpio_read(int pin, int* value) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // Validate value pointer
    if (value == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Read the pin
    *value = (*(gpio_map + (GPLEV0_OFFSET / 4) + (pin / 32)) >> (pin % 32)) & 1;
    
    return NEUROHAL_SUCCESS;
}

// Set GPIO interrupt
neurohal_error_t rpi_gpio_set_interrupt(int pin, void (*callback)(int, int, void*), void* userdata) {
    std::lock_guard<std::mutex> lock(gpio_mutex);
    
    // Check if initialized
    if (gpio_map == nullptr) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Validate pin number
    if (pin < 0 || pin >= RPI_MAX_GPIO_PINS) {
        return RPI_ERROR_GPIO_INVALID;
    }
    
    // If callback is null, remove the interrupt
    if (callback == nullptr) {
        // Disable all edge detections for this pin
        *(gpio_map + (GPREN0_OFFSET / 4) + (pin / 32)) &= ~(1 << (pin % 32));
        *(gpio_map + (GPFEN0_OFFSET / 4) + (pin / 32)) &= ~(1 << (pin % 32));
        
        // Remove callback
        gpio_callbacks.erase(pin);
    } else {
        // Store callback
        GpioCallback cb;
        cb.callback = callback;
        cb.userdata = userdata;
        gpio_callbacks[pin] = cb;
        
        // Enable both rising and falling edge detection
        *(gpio_map + (GPREN0_OFFSET / 4) + (pin / 32)) |= (1 << (pin % 32));
        *(gpio_map + (GPFEN0_OFFSET / 4) + (pin / 32)) |= (1 << (pin % 32));
        
        // Clear any pending events
        *(gpio_map + (GPEDS0_OFFSET / 4) + (pin / 32)) = (1 << (pin % 32));
    }
    
    return NEUROHAL_SUCCESS;
}

// Detect Raspberry Pi board model
static neurohal_error_t detect_board_model() {
    FILE* fp = fopen("/proc/cpuinfo", "r");
    if (fp == nullptr) {
        return RPI_ERROR_BOARD_NOT_DETECTED;
    }
    
    char line[256];
    char hardware[256] = {0};
    char revision[256] = {0};
    
    while (fgets(line, sizeof(line), fp)) {
        if (strncmp(line, "Hardware", 8) == 0) {
            char* value = strchr(line, ':');
            if (value) {
                sscanf(value + 1, "%255s", hardware);
            }
        } else if (strncmp(line, "Revision", 8) == 0) {
            char* value = strchr(line, ':');
            if (value) {
                sscanf(value + 1, "%255s", revision);
            }
        }
    }
    
    fclose(fp);
    
    // Check if it's a Raspberry Pi
    if (strncmp(hardware, "BCM", 3) != 0) {
        return RPI_ERROR_BOARD_NOT_DETECTED;
    }
    
    // Determine model based on revision code
    // This is a simplified version - in a real implementation, we would check more revisions
    if (revision[0] == '0' || revision[0] == '1') {
        // Original models
        detected_model = RPI_MODEL_B;
        peripheral_base = BCM2835_PERI_BASE_PI1;
    } else if (revision[0] == '2' || revision[0] == '3') {
        // Raspberry Pi 2 or 3
        detected_model = RPI_MODEL_3B;
        peripheral_base = BCM2835_PERI_BASE_PI2_3;
    } else {
        // Assume Raspberry Pi 4
        detected_model = RPI_MODEL_4B;
        peripheral_base = BCM2835_PERI_BASE_PI4;
    }
    
    return NEUROHAL_SUCCESS;
}

// GPIO polling function for interrupts
static void* gpio_polling_function(void*) {
    uint32_t current_state[2];
    
    while (gpio_polling_active) {
        {
            std::lock_guard<std::mutex> lock(gpio_mutex);
            
            if (gpio_map == nullptr) {
                break;
            }
            
            // Read current GPIO state
            current_state[0] = *(gpio_map + (GPLEV0_OFFSET / 4));
            current_state[1] = *(gpio_map + (GPLEV0_OFFSET / 4) + 1);
            
            // Check for events
            for (const auto& entry : gpio_callbacks) {
                int pin = entry.first;
                int bank = pin / 32;
                int bit = pin % 32;
                
                // Check if state changed
                if (((current_state[bank] ^ gpio_last_state[bank]) >> bit) & 1) {
                    int value = (current_state[bank] >> bit) & 1;
                    entry.second.callback(pin, value, entry.second.userdata);
                }
            }
            
            // Update last state
            gpio_last_state[0] = current_state[0];
            gpio_last_state[1] = current_state[1];
        }
        
        // Sleep for a short time
        usleep(10000); // 10ms
    }
    
    return nullptr;
}
