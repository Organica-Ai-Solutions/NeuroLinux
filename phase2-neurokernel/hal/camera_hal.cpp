// Camera HAL Implementation (Mock for development)
#include "neurohal.h"
#include <cstring>
#include <cstdlib>
#include <ctime>
#include <cstdio>

static bool camera_initialized = false;
static uint32_t cam_width = 0;
static uint32_t cam_height = 0;

int camera_init(const char* device, uint32_t width, uint32_t height) {
    printf("Initializing camera %s (%dx%d)\n", device, width, height);
    camera_initialized = true;
    cam_width = width;
    cam_height = height;
    return 0;
}

int camera_capture(CameraFrame* frame) {
    if (!camera_initialized) {
        return -1;
    }
    
    frame->width = cam_width;
    frame->height = cam_height;
    frame->channels = 3;  // RGB
    frame->data_size = cam_width * cam_height * 3;
    frame->data = (uint8_t*)malloc(frame->data_size);
    frame->timestamp = (double)clock() / CLOCKS_PER_SEC;
    
    // Fill with mock pattern
    for (size_t i = 0; i < frame->data_size; i++) {
        frame->data[i] = rand() % 256;
    }
    
    return 0;
}

void camera_release_frame(CameraFrame* frame) {
    if (frame->data) {
        free(frame->data);
        frame->data = nullptr;
    }
}

void camera_close() {
    camera_initialized = false;
    printf("Closed camera\n");
}
