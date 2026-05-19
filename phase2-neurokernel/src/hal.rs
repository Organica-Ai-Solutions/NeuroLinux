//! Hardware Abstraction Layer
//! In hal-mock mode, all types and functions are stubbed out.

#[cfg(not(feature = "hal-mock"))]
use std::ffi::{CStr, CString};
#[cfg(not(feature = "hal-mock"))]
use std::os::raw::{c_char, c_int, c_uint, c_void};
#[cfg(not(feature = "hal-mock"))]
use std::ptr;

#[cfg(not(feature = "hal-mock"))]
include!(concat!(env!("OUT_DIR"), "/bindings.rs"));

// ── Mock type definitions ────────────────────────────────────────────────────
#[cfg(feature = "hal-mock")]
pub type neurohal_device_type_t = u32;
#[cfg(feature = "hal-mock")]
pub const neurohal_device_type_t_NEUROHAL_DEVICE_SENSOR: neurohal_device_type_t = 0;
#[cfg(feature = "hal-mock")]
pub const neurohal_device_type_t_NEUROHAL_DEVICE_CAMERA: neurohal_device_type_t = 1;
#[cfg(feature = "hal-mock")]
pub type neurohal_error_t = u32;
#[cfg(feature = "hal-mock")]
pub const neurohal_error_t_NEUROHAL_SUCCESS: neurohal_error_t = 0;
#[cfg(feature = "hal-mock")]
pub type neurohal_device_handle_t = *mut std::ffi::c_void;
#[cfg(feature = "hal-mock")]
pub type neurohal_gpio_direction_t = u32;

#[cfg(feature = "hal-mock")]
#[derive(Debug, Clone, Copy)]
pub struct neurohal_device_info_t {
    pub name: [std::os::raw::c_char; 64],
    pub vendor: [std::os::raw::c_char; 64],
    pub model: [std::os::raw::c_char; 64],
}

#[cfg(feature = "hal-mock")]
impl Default for neurohal_device_info_t {
    fn default() -> Self {
        Self {
            name: [0; 64],
            vendor: [0; 64],
            model: [0; 64],
        }
    }
}

// ── NeuroHAL wrapper ─────────────────────────────────────────────────────────

pub struct NeuroHAL;

impl NeuroHAL {
    pub fn init() -> Result<Self, String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(NeuroHAL)
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_init() };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(NeuroHAL)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn shutdown(&self) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_shutdown() };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn get_device_count(&self, _device_type: neurohal_device_type_t) -> Result<u32, String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(0)
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let mut count: c_uint = 0;
            let result = unsafe { neurohal_get_device_count(_device_type, &mut count) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(count)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn get_device_info(
        &self,
        _device_type: neurohal_device_type_t,
        _index: u32,
    ) -> Result<neurohal_device_info_t, String> {
        #[cfg(feature = "hal-mock")]
        {
            Err("hal-mock: no real devices".to_string())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let mut info = unsafe { std::mem::zeroed::<neurohal_device_info_t>() };
            let result = unsafe { neurohal_get_device_info(_device_type, _index, &mut info) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(info)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn find_device_by_name(&self, _name: &str) -> Result<neurohal_device_info_t, String> {
        #[cfg(feature = "hal-mock")]
        {
            Err("hal-mock: no real devices".to_string())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let c_name = CString::new(_name).unwrap();
            let mut info = unsafe { std::mem::zeroed::<neurohal_device_info_t>() };
            let result = unsafe { neurohal_find_device_by_name(c_name.as_ptr(), &mut info) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(info)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn open_device(&self, _name: &str) -> Result<neurohal_device_handle_t, String> {
        #[cfg(feature = "hal-mock")]
        {
            Err("hal-mock: no real devices".to_string())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let c_name = CString::new(_name).unwrap();
            let mut handle = ptr::null_mut();
            let result = unsafe { neurohal_open_device(c_name.as_ptr(), &mut handle) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(handle)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn close_device(&self, _handle: neurohal_device_handle_t) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_close_device(_handle) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn get_device_property(
        &self,
        _handle: neurohal_device_handle_t,
        _property: &str,
    ) -> Result<String, String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(String::new())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let c_property = CString::new(_property).unwrap();
            let mut buffer = vec![0u8; 256];
            let result = unsafe {
                neurohal_get_device_property(
                    _handle,
                    c_property.as_ptr(),
                    buffer.as_mut_ptr() as *mut c_char,
                    buffer.len(),
                )
            };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                let c_str = unsafe { CStr::from_ptr(buffer.as_ptr() as *const c_char) };
                Ok(c_str.to_string_lossy().to_string())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn set_device_property(
        &self,
        _handle: neurohal_device_handle_t,
        _property: &str,
        _value: &str,
    ) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let c_property = CString::new(_property).unwrap();
            let c_value = CString::new(_value).unwrap();
            let result = unsafe {
                neurohal_set_device_property(_handle, c_property.as_ptr(), c_value.as_ptr())
            };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn sensor_read(
        &self,
        _handle: neurohal_device_handle_t,
    ) -> Result<Vec<u8>, String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(Vec::new())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let mut data = unsafe { std::mem::zeroed::<neurohal_sensor_data_t>() };
            let result = unsafe { neurohal_sensor_read(_handle, &mut data) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                let buffer = unsafe {
                    if data.data.is_null() || data.data_size == 0 {
                        Vec::new()
                    } else {
                        std::slice::from_raw_parts(data.data, data.data_size as usize).to_vec()
                    }
                };
                unsafe { neurohal_free_sensor_data(&mut data) };
                Ok(buffer)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn camera_capture_frame(
        &self,
        _handle: neurohal_device_handle_t,
    ) -> Result<(u32, u32, Vec<u8>), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok((0, 0, Vec::new()))
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let mut frame = unsafe { std::mem::zeroed::<neurohal_camera_frame_t>() };
            let result = unsafe { neurohal_camera_capture_frame(_handle, &mut frame) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                let width = frame.width;
                let height = frame.height;
                let buffer = unsafe {
                    if frame.data.is_null() || frame.data_size == 0 {
                        Vec::new()
                    } else {
                        std::slice::from_raw_parts(frame.data, frame.data_size as usize).to_vec()
                    }
                };
                unsafe { neurohal_free_camera_frame(&mut frame) };
                Ok((width, height, buffer))
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn actuator_set_value(
        &self,
        _handle: neurohal_device_handle_t,
        _value: f32,
    ) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_actuator_set_value(_handle, _value) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn gpio_set_direction(
        &self,
        _handle: neurohal_device_handle_t,
        _direction: neurohal_gpio_direction_t,
    ) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_gpio_set_direction(_handle, _direction) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn gpio_write(
        &self,
        _handle: neurohal_device_handle_t,
        _value: bool,
    ) -> Result<(), String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(())
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let result = unsafe { neurohal_gpio_write(_handle, _value as c_int) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(())
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    pub fn gpio_read(&self, _handle: neurohal_device_handle_t) -> Result<bool, String> {
        #[cfg(feature = "hal-mock")]
        {
            Ok(false)
        }
        #[cfg(not(feature = "hal-mock"))]
        {
            let mut value: c_int = 0;
            let result = unsafe { neurohal_gpio_read(_handle, &mut value) };
            if result == neurohal_error_t_NEUROHAL_SUCCESS {
                Ok(value != 0)
            } else {
                Err(Self::error_to_string(result))
            }
        }
    }

    #[cfg(not(feature = "hal-mock"))]
    fn error_to_string(error: neurohal_error_t) -> String {
        let c_str = unsafe { CStr::from_ptr(neurohal_error_to_string(error)) };
        c_str.to_string_lossy().to_string()
    }
}

impl Drop for NeuroHAL {
    fn drop(&mut self) {
        #[cfg(not(feature = "hal-mock"))]
        unsafe {
            neurohal_shutdown();
        }
    }
}

// Safe wrapper for device handle
pub struct DeviceHandle {
    handle: neurohal_device_handle_t,
    hal: NeuroHAL,
}

impl DeviceHandle {
    pub fn new(hal: &NeuroHAL, name: &str) -> Result<Self, String> {
        let handle = hal.open_device(name)?;
        Ok(DeviceHandle {
            handle,
            hal: NeuroHAL,
        })
    }

    pub fn get_property(&self, property: &str) -> Result<String, String> {
        self.hal.get_device_property(self.handle, property)
    }

    pub fn set_property(&self, property: &str, value: &str) -> Result<(), String> {
        self.hal.set_device_property(self.handle, property, value)
    }

    pub fn sensor_read(&self) -> Result<Vec<u8>, String> {
        self.hal.sensor_read(self.handle)
    }

    pub fn camera_capture_frame(&self) -> Result<(u32, u32, Vec<u8>), String> {
        self.hal.camera_capture_frame(self.handle)
    }

    pub fn actuator_set_value(&self, value: f32) -> Result<(), String> {
        self.hal.actuator_set_value(self.handle, value)
    }

    pub fn gpio_set_direction(&self, direction: neurohal_gpio_direction_t) -> Result<(), String> {
        self.hal.gpio_set_direction(self.handle, direction)
    }

    pub fn gpio_write(&self, value: bool) -> Result<(), String> {
        self.hal.gpio_write(self.handle, value)
    }

    pub fn gpio_read(&self) -> Result<bool, String> {
        self.hal.gpio_read(self.handle)
    }
}

impl Drop for DeviceHandle {
    fn drop(&mut self) {
        let _ = self.hal.close_device(self.handle);
    }
}
