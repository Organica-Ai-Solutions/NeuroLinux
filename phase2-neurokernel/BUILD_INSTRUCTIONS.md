# NeuroKernel Build Instructions

## Prerequisites

### Install Rust (if not already installed)

**Windows (PowerShell)**:
```powershell
# Download and run rustup installer
Invoke-WebRequest -Uri https://win.rustup.rs/x86_64 -OutFile rustup-init.exe
.\rustup-init.exe
```

Or visit: https://rustup.rs/

**Verify Installation**:
```powershell
rustc --version
cargo --version
```

### Install ZeroMQ (Required Dependency)

**Windows**:
1. Download vcpkg:
```powershell
git clone https://github.com/Microsoft/vcpkg.git
cd vcpkg
.\bootstrap-vcpkg.bat
.\vcpkg integrate install
```

2. Install ZeroMQ:
```powershell
.\vcpkg install zeromq:x64-windows
```

**Alternative**: Use pre-built binaries from https://zeromq.org/download/

### Install C++ Build Tools (for build.rs)

Download and install: https://visualstudio.microsoft.com/visual-cpp-build-tools/

Select "Desktop development with C++"

## Building NeuroKernel

### Option 1: Quick Build (Debug)
```powershell
cd C:\Users\DiegoTorres\Desktop\NeuroLinux\phase2-neurokernel
cargo build
```

Binary location: `target\debug\neurokernel.exe`

### Option 2: Optimized Build (Release)
```powershell
cd C:\Users\DiegoTorres\Desktop\NeuroLinux\phase2-neurokernel
cargo build --release
```

Binary location: `target\release\neurokernel.exe`

### Option 3: Build with Specific Features
```powershell
# Build without ZeroMQ (if having issues)
cargo build --release --no-default-features

# Build with all features
cargo build --release --all-features
```

## Running NeuroKernel

### Basic Run:
```powershell
.\target\release\neurokernel.exe
```

### With Debug Logging:
```powershell
.\target\release\neurokernel.exe --debug
```

### With Custom Config:
```powershell
.\target\release\neurokernel.exe --config path\to\config.toml
```

## Testing

### Run Unit Tests:
```powershell
cargo test
```

### Run Integration Tests:
```powershell
cargo test --test integration_tests
```

### Run Benchmarks:
```powershell
cargo bench
```

## Troubleshooting

### Error: "linker 'link.exe' not found"
**Solution**: Install Visual Studio Build Tools (see prerequisites)

### Error: "failed to run custom build command for `zmq-sys`"
**Solutions**:
1. Install ZeroMQ via vcpkg (see above)
2. Or build without ZeroMQ: `cargo build --no-default-features`
3. Set environment variable:
   ```powershell
   $env:LIBZMQ_PREFIX = "C:\path\to\zeromq"
   ```

### Error: "could not find system library 'zmq'"
**Solution**: 
```powershell
# Option 1: Use vcpkg
.\vcpkg install zeromq:x64-windows
.\vcpkg integrate install

# Option 2: Download pre-built binaries
# Place libzmq.dll in system PATH
```

### Build is Very Slow
**Solution**: Use release mode with fewer codegen units:
```powershell
cargo build --release -j 4
```

## Expected Output

Successful build should show:
```
   Compiling neurokernel v0.1.0
    Finished release [optimized] target(s) in 2m 34s
```

Binary size: ~1-2 MB (release mode with strip=true)

## Next Steps

After successful build:
1. Test the binary: `.\target\release\neurokernel.exe --help`
2. Create sample config file
3. Run with test agents
4. Monitor logs

## Build Artifacts

- **Debug binary**: `target\debug\neurokernel.exe` (~10-20 MB)
- **Release binary**: `target\release\neurokernel.exe` (~1-2 MB)
- **Dependencies**: `target\release\deps\`
- **Build cache**: `target\release\build\`
