SUMMARY = "NIS Protocol v3.2.x - Cognitive AI System for NeuroLinux"
DESCRIPTION = "Neural Intelligence System Protocol providing cognitive capabilities \
including vision, memory, reasoning, emotion, and action modules for edge robotics."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

HOMEPAGE = "https://neurolinux.org"
SECTION = "ai/cognitive"

# Point to NIS Protocol source
SRC_URI = "file://nis_protocol_v3.2.tar.gz \
           file://neurobridge.py \
           file://nis_protocol.service"

S = "${WORKDIR}"

# Runtime dependencies
RDEPENDS:${PN} = "\
    python3-core \
    python3-asyncio \
    python3-json \
    python3-pyzmq \
    python3-psutil \
    python3-fastapi \
    python3-uvicorn \
    python3-pydantic \
    python3-aiohttp \
    python3-requests \
    python3-numpy \
    python3-pillow \
    ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'systemd', '', d)} \
"

# Build dependencies
DEPENDS = "python3-native"

inherit systemd python3native

# systemd service
SYSTEMD_SERVICE:${PN} = "nis_protocol.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    # Install NIS Protocol
    install -d ${D}${libdir}/nis_protocol
    install -d ${D}${libdir}/nis_protocol/src
    install -d ${D}${libdir}/nis_protocol/config
    install -d ${D}${libdir}/nis_protocol/agents
    install -d ${D}${libdir}/nis_protocol/services
    
    # Extract and install NIS Protocol files
    # NOTE: In production, this expects nis_protocol_v3.2.tar.gz in SRC_URI
    # For development/testing without NIS Protocol source:
    if [ -f ${WORKDIR}/nis_protocol_v3.2.tar.gz ]; then
        tar -xzf ${WORKDIR}/nis_protocol_v3.2.tar.gz -C ${D}${libdir}/nis_protocol/
        bbnote "NIS Protocol extracted from tarball"
    else
        bbwarn "NIS Protocol tarball not found - installing minimal stub"
        bbwarn "For full functionality, add nis_protocol_v3.2.tar.gz to SRC_URI"
        
        # Create minimal stub structure for testing
        cat > ${D}${libdir}/nis_protocol/README.md <<'EOF'
# NIS Protocol v3.2.x - Stub Installation

This is a minimal stub installation for testing NeuroLinux without full NIS Protocol.

## Production Deployment

For production, you need the full NIS Protocol source:
1. Obtain nis_protocol_v3.2.tar.gz
2. Add to SRC_URI in this recipe
3. Rebuild the image

## Components

- Vision: Multi-modal perception
- Memory: Episodic and semantic memory
- Reasoning: KAN-based decision making
- Emotion: Affective computing
- Action: Behavior execution

EOF
        
        # Create stub Python module
        cat > ${D}${libdir}/nis_protocol/__init__.py <<'EOF'
"""NIS Protocol Stub - For Testing Only"""
__version__ = "3.2.0-stub"

class NISProtocolStub:
    """Minimal stub for testing"""
    def __init__(self):
        self.services = ["vision", "memory", "reasoning", "emotion", "action"]
    
    def start(self):
        print("NIS Protocol Stub Started")
        print("WARNING: This is a stub. Install full NIS Protocol for production.")
EOF
    fi
    
    # Install NeuroLinux bridge
    install -d ${D}${bindir}
    if [ -f ${WORKDIR}/neurobridge.py ]; then
        install -m 0755 ${WORKDIR}/neurobridge.py ${D}${bindir}/neurobridge
    else
        # Create minimal bridge script
        cat > ${D}${bindir}/neurobridge <<'EOF'
#!/usr/bin/env python3
"""NeuroLinux Bridge - Minimal Version"""
import sys
print("NeuroLinux Bridge v0.1.0")
print("Connecting to NIS Protocol...")
sys.exit(0)
EOF
        chmod 0755 ${D}${bindir}/neurobridge
    fi
    
    # Install systemd service
    if ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'true', 'false', d)}; then
        install -d ${D}${systemd_system_unitdir}
        if [ -f ${WORKDIR}/nis_protocol.service ]; then
            install -m 0644 ${WORKDIR}/nis_protocol.service ${D}${systemd_system_unitdir}/
        else
            # Create minimal systemd service
            cat > ${D}${systemd_system_unitdir}/nis_protocol.service <<'EOF'
[Unit]
Description=NIS Protocol Service
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/neurobridge
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
        fi
    fi
    
    # Configuration
    install -d ${D}${sysconfdir}/neurolinux
    cat > ${D}${sysconfdir}/neurolinux/config.toml <<'EOF'
# NeuroLinux Configuration
version = "0.1.0"

[nis_protocol]
enabled = true
path = "/usr/lib/nis_protocol"
services = ["vision", "memory", "reasoning", "emotion", "action"]

[bridge]
ipc_type = "zeromq"
port_base = 5555
max_queue_size = 1000

[monitoring]
enabled = true
interval_seconds = 5
log_level = "info"
EOF
}

FILES:${PN} += "\
    ${libdir}/nis_protocol/* \
    ${bindir}/neurobridge \
    ${systemd_system_unitdir}/nis_protocol.service \
    ${sysconfdir}/neurolinux/* \
"

# Disable QA checks for development
INSANE_SKIP:${PN} += "already-stripped dev-so"
