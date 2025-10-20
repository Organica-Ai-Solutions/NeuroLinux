// NeuroHAL - Hardware Abstraction Layer for NeuroLinux
#ifndef NEUROHAL_H
#define NEUROHAL_H

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum { SENSOR_IMU, SENSOR_GPS, SENSOR_LIDAR, SENSOR_TEMPERATURE, SENSOR_ULTRASONIC } SensorType;

typedef struct {
    double timestamp;
    float values[16];
    uint32_t count;
} SensorData;

typedef struct {
    uint32_t width;
    uint32_t height;
    uint32_t channels;
    uint8_t* data;
    size_t data_size;
    double timestamp;
} CameraFrame;

typedef enum { ACTUATOR_MOTOR, ACTUATOR_SERVO, ACTUATOR_LED } ActuatorType;

int sensor_init(SensorType type, const char* device);
int sensor_read(SensorType type, SensorData* data);
void sensor_close(SensorType type);

int camera_init(const char* device, uint32_t width, uint32_t height);
int camera_capture(CameraFrame* frame);
void camera_release_frame(CameraFrame* frame);
void camera_close();

int actuator_init(ActuatorType type, const char* device);
int actuator_set(ActuatorType type, float value);
void actuator_close(ActuatorType type);

#ifdef __cplusplus
}
#endif

#endif
