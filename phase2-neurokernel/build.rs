use std::env;
use std::path::PathBuf;

fn main() {
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());

    // When hal-mock feature is active, skip all HAL compilation and binding
    // generation that requires external C++ tooling and bindgen.
    let hal_mock = env::var("CARGO_FEATURE_HAL_MOCK").is_ok();
    if hal_mock {
        // Write an empty bindings stub so that src/hal/mod.rs can still
        // include!(concat!(env!("OUT_DIR"), "/bindings.rs")) without error.
        let stub = out_dir.join("bindings.rs");
        std::fs::write(&stub, "// hal-mock: no real bindings generated\n")
            .expect("Couldn't write stub bindings");
        return;
    }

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

    // Generate bindings (requires bindgen build-dependency)
    // bindgen is not listed as a build-dep so this path is only reachable
    // when the full HAL build is intended.
    // let bindings = bindgen::Builder::default()
    //     .header("hal/neurohal.h")
    //     ...
    //     .generate()
    //     .expect("Unable to generate bindings");
    // bindings
    //     .write_to_file(out_dir.join("bindings.rs"))
    //     .expect("Couldn't write bindings!");

    // Link against system libraries
    println!("cargo:rustc-link-lib=stdc++");

    if cfg!(target_os = "linux") {
        println!("cargo:rustc-link-lib=rt");
    }

    println!("cargo:rustc-link-lib=static=neurohal");
    println!("cargo:rustc-link-lib=static=rpi_drivers");
    println!("cargo:rustc-link-lib=static=arduino_drivers");
}
