#include "rpi_driver.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/videodev2.h>
#include <mutex>
#include <thread>
#include <vector>
#include <atomic>

// V4L2 device path for Raspberry Pi camera
#define RPI_CAMERA_DEVICE "/dev/video0"

// Buffer count for video streaming
#define BUFFER_COUNT 4

// Structure to hold V4L2 buffer information
struct Buffer {
    void* start;
    size_t length;
};

// Global state
static int camera_fd = -1;
static rpi_camera_config_t current_config;
static std::vector<Buffer> buffers;
static std::mutex camera_mutex;
static std::thread camera_thread;
static std::atomic<bool> camera_running(false);
static void (*frame_callback)(uint8_t*, size_t, void*) = nullptr;
static void* frame_userdata = nullptr;

// Forward declarations
static void camera_thread_function();
static neurohal_error_t init_mmap();
static neurohal_error_t start_capturing();
static neurohal_error_t stop_capturing();

// Initialize the Raspberry Pi camera
neurohal_error_t rpi_camera_init(rpi_camera_config_t* config) {
    std::lock_guard<std::mutex> lock(camera_mutex);
    
    // Check if config is valid
    if (config == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Close existing camera if open
    if (camera_fd >= 0) {
        close(camera_fd);
        camera_fd = -1;
    }
    
    // Open camera device
    camera_fd = open(RPI_CAMERA_DEVICE, O_RDWR);
    if (camera_fd < 0) {
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Check if it's a video capture device
    struct v4l2_capability cap;
    if (ioctl(camera_fd, VIDIOC_QUERYCAP, &cap) < 0) {
        close(camera_fd);
        camera_fd = -1;
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    if (!(cap.capabilities & V4L2_CAP_VIDEO_CAPTURE)) {
        close(camera_fd);
        camera_fd = -1;
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Set video format
    struct v4l2_format fmt;
    memset(&fmt, 0, sizeof(fmt));
    fmt.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    fmt.fmt.pix.width = config->width;
    fmt.fmt.pix.height = config->height;
    fmt.fmt.pix.pixelformat = V4L2_PIX_FMT_YUYV;
    fmt.fmt.pix.field = V4L2_FIELD_NONE;
    
    if (ioctl(camera_fd, VIDIOC_S_FMT, &fmt) < 0) {
        close(camera_fd);
        camera_fd = -1;
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Set framerate
    struct v4l2_streamparm parm;
    memset(&parm, 0, sizeof(parm));
    parm.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    parm.parm.capture.timeperframe.numerator = 1;
    parm.parm.capture.timeperframe.denominator = config->framerate;
    
    if (ioctl(camera_fd, VIDIOC_S_PARM, &parm) < 0) {
        close(camera_fd);
        camera_fd = -1;
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Initialize memory mapping
    neurohal_error_t err = init_mmap();
    if (err != NEUROHAL_SUCCESS) {
        close(camera_fd);
        camera_fd = -1;
        return err;
    }
    
    // Store configuration
    current_config = *config;
    
    return NEUROHAL_SUCCESS;
}

// Capture a single image from the camera
neurohal_error_t rpi_camera_capture_image(uint8_t* buffer, size_t* length) {
    std::lock_guard<std::mutex> lock(camera_mutex);
    
    // Check if camera is initialized
    if (camera_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if buffer is valid
    if (buffer == nullptr || length == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Start capturing
    neurohal_error_t err = start_capturing();
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Queue a buffer
    struct v4l2_buffer buf;
    memset(&buf, 0, sizeof(buf));
    buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    buf.memory = V4L2_MEMORY_MMAP;
    buf.index = 0;
    
    if (ioctl(camera_fd, VIDIOC_QBUF, &buf) < 0) {
        stop_capturing();
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Start streaming
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    if (ioctl(camera_fd, VIDIOC_STREAMON, &type) < 0) {
        stop_capturing();
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Dequeue a buffer
    memset(&buf, 0, sizeof(buf));
    buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    buf.memory = V4L2_MEMORY_MMAP;
    
    if (ioctl(camera_fd, VIDIOC_DQBUF, &buf) < 0) {
        stop_capturing();
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Copy the image data
    size_t image_size = buf.bytesused;
    if (image_size > *length) {
        image_size = *length;
    }
    memcpy(buffer, buffers[buf.index].start, image_size);
    *length = image_size;
    
    // Stop streaming
    if (ioctl(camera_fd, VIDIOC_STREAMOFF, &type) < 0) {
        stop_capturing();
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Stop capturing
    stop_capturing();
    
    return NEUROHAL_SUCCESS;
}

// Start video streaming
neurohal_error_t rpi_camera_start_video(void (*callback)(uint8_t*, size_t, void*), void* userdata) {
    std::lock_guard<std::mutex> lock(camera_mutex);
    
    // Check if camera is initialized
    if (camera_fd < 0) {
        return NEUROHAL_ERROR_NOT_INITIALIZED;
    }
    
    // Check if callback is valid
    if (callback == nullptr) {
        return NEUROHAL_ERROR_INVALID_ARGUMENT;
    }
    
    // Check if already streaming
    if (camera_running) {
        return NEUROHAL_SUCCESS;
    }
    
    // Store callback
    frame_callback = callback;
    frame_userdata = userdata;
    
    // Start capturing
    neurohal_error_t err = start_capturing();
    if (err != NEUROHAL_SUCCESS) {
        return err;
    }
    
    // Start streaming
    camera_running = true;
    camera_thread = std::thread(camera_thread_function);
    
    return NEUROHAL_SUCCESS;
}

// Stop video streaming
neurohal_error_t rpi_camera_stop_video() {
    // Stop streaming thread
    camera_running = false;
    
    // Wait for thread to finish
    if (camera_thread.joinable()) {
        camera_thread.join();
    }
    
    std::lock_guard<std::mutex> lock(camera_mutex);
    
    // Stop capturing
    stop_capturing();
    
    return NEUROHAL_SUCCESS;
}

// Initialize memory mapping
static neurohal_error_t init_mmap() {
    // Request buffers
    struct v4l2_requestbuffers req;
    memset(&req, 0, sizeof(req));
    req.count = BUFFER_COUNT;
    req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    req.memory = V4L2_MEMORY_MMAP;
    
    if (ioctl(camera_fd, VIDIOC_REQBUFS, &req) < 0) {
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    if (req.count < 2) {
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    // Map buffers
    buffers.resize(req.count);
    
    for (size_t i = 0; i < req.count; ++i) {
        struct v4l2_buffer buf;
        memset(&buf, 0, sizeof(buf));
        buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buf.memory = V4L2_MEMORY_MMAP;
        buf.index = i;
        
        if (ioctl(camera_fd, VIDIOC_QUERYBUF, &buf) < 0) {
            return RPI_ERROR_CAMERA_FAILED;
        }
        
        buffers[i].length = buf.length;
        buffers[i].start = mmap(
            NULL,
            buf.length,
            PROT_READ | PROT_WRITE,
            MAP_SHARED,
            camera_fd,
            buf.m.offset
        );
        
        if (buffers[i].start == MAP_FAILED) {
            return RPI_ERROR_CAMERA_FAILED;
        }
    }
    
    return NEUROHAL_SUCCESS;
}

// Start capturing
static neurohal_error_t start_capturing() {
    // Queue all buffers
    for (size_t i = 0; i < buffers.size(); ++i) {
        struct v4l2_buffer buf;
        memset(&buf, 0, sizeof(buf));
        buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buf.memory = V4L2_MEMORY_MMAP;
        buf.index = i;
        
        if (ioctl(camera_fd, VIDIOC_QBUF, &buf) < 0) {
            return RPI_ERROR_CAMERA_FAILED;
        }
    }
    
    // Start streaming
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    if (ioctl(camera_fd, VIDIOC_STREAMON, &type) < 0) {
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Stop capturing
static neurohal_error_t stop_capturing() {
    // Stop streaming
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    if (ioctl(camera_fd, VIDIOC_STREAMOFF, &type) < 0) {
        return RPI_ERROR_CAMERA_FAILED;
    }
    
    return NEUROHAL_SUCCESS;
}

// Camera thread function
static void camera_thread_function() {
    while (camera_running) {
        // Dequeue a buffer
        struct v4l2_buffer buf;
        memset(&buf, 0, sizeof(buf));
        buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
        buf.memory = V4L2_MEMORY_MMAP;
        
        int result = ioctl(camera_fd, VIDIOC_DQBUF, &buf);
        if (result < 0) {
            // Error occurred, exit thread
            break;
        }
        
        // Call the callback with the frame data
        if (frame_callback) {
            frame_callback(
                static_cast<uint8_t*>(buffers[buf.index].start),
                buf.bytesused,
                frame_userdata
            );
        }
        
        // Queue the buffer again
        if (ioctl(camera_fd, VIDIOC_QBUF, &buf) < 0) {
            // Error occurred, exit thread
            break;
        }
    }
}
