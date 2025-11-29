use std::env;
use std::path::PathBuf;

fn main() {
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    
    // Build HAL C++ code
    println!("cargo:rerun-if-changed=hal/");
    
    // Build driver manager
    cc::Build::new()
        .cpp(true)
        .file("hal/driver_manager.cpp")
        .file("hal/neurohal.cpp")
        .include("hal")
        .flag("-std=c++14")
        .compile("neurohal");
    
    // Build Raspberry Pi drivers
    cc::Build::new()
        .cpp(true)
        .file("hal/drivers/raspberry_pi/rpi_gpio.cpp")
        .file("hal/drivers/raspberry_pi/rpi_i2c.cpp")
        .file("hal/drivers/raspberry_pi/rpi_camera.cpp")
        .include("hal")
        .flag("-std=c++14")
        .compile("rpi_drivers");
    
    // Build Arduino drivers
    cc::Build::new()
        .cpp(true)
        .file("hal/drivers/arduino/arduino_serial.cpp")
        .include("hal")
        .flag("-std=c++14")
        .compile("arduino_drivers");
    
    // Generate bindings
    let bindings = bindgen::Builder::default()
        .header("hal/neurohal.h")
        .clang_arg("-xc++")
        .clang_arg("-std=c++14")
        .allowlist_type("neurohal_.*")
        .allowlist_function("neurohal_.*")
        .allowlist_var("NEUROHAL_.*")
        .parse_callbacks(Box::new(bindgen::CargoCallbacks))
        .generate_comments(true)
        .layout_tests(false)  // Disable layout tests to avoid compilation issues
        .derive_debug(true)
        .derive_default(true)
        .generate()
        .expect("Unable to generate bindings");
    
    bindings
        .write_to_file(out_dir.join("bindings.rs"))
        .expect("Couldn't write bindings!");
    
    // Link against system libraries
    println!("cargo:rustc-link-lib=stdc++");
    
    // Add platform-specific libraries
    if cfg!(target_os = "linux") {
        println!("cargo:rustc-link-lib=rt");
    }
    
    // Make sure we link our compiled libraries
    println!("cargo:rustc-link-lib=static=neurohal");
    println!("cargo:rustc-link-lib=static=rpi_drivers");
    println!("cargo:rustc-link-lib=static=arduino_drivers");
}