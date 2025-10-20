// Build script for compiling C++ HAL

fn main() {
    cc::Build::new()
        .cpp(true)
        .file("hal/sensor_hal.cpp")
        .file("hal/camera_hal.cpp")
        .file("hal/actuator_hal.cpp")
        .include("hal")
        .compile("neurohal");
    
    println!("cargo:rerun-if-changed=hal/sensor_hal.cpp");
    println!("cargo:rerun-if-changed=hal/camera_hal.cpp");
    println!("cargo:rerun-if-changed=hal/actuator_hal.cpp");
    println!("cargo:rerun-if-changed=hal/neurohal.h");
}
