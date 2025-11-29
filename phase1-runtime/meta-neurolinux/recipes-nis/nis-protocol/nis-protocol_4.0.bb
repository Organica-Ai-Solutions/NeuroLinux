SUMMARY = "NIS Protocol v4.0 - Production-Ready Multi-Agent Consciousness System"
DESCRIPTION = "Neural Intelligence System Protocol v4.0 providing cognitive capabilities \
including 3 embodiment agents, NASA-grade redundancy, autonomous evolution, \
dynamic agent genesis, and secure code execution for edge robotics."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

HOMEPAGE = "https://neurolinux.org"
SECTION = "ai/cognitive"

# NIS Protocol v4.0 version
PV = "4.0.0"

# Point to NIS Protocol source
SRC_URI = "file://nis_protocol_v4.0.tar.gz \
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

inherit systemd python3native useradd

# systemd service
SYSTEMD_SERVICE:${PN} = "nis_protocol.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

# Create nis user and group
USERADD_PACKAGES = "${PN}"
GROUPADD_PARAM:${PN} = "nis"
USERADD_PARAM:${PN} = "--system --home /usr/lib/nis_protocol --no-create-home --shell /bin/false --gid nis nis"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    # Install NIS Protocol
    install -d ${D}${libdir}/nis_protocol
    install -d ${D}${libdir}/nis_protocol/src
    install -d ${D}${libdir}/nis_protocol/config
    
    # Copy NIS Protocol files (in production, extract from tar.gz)
    # For now, create placeholder
    echo "# NIS Protocol v4.0" > ${D}${libdir}/nis_protocol/README
    echo "# Production-Ready Multi-Agent Consciousness System" >> ${D}${libdir}/nis_protocol/README
    echo "# Features: 3 Embodiment Agents, NASA-Grade Redundancy, Autonomous Evolution" >> ${D}${libdir}/nis_protocol/README
    
    # Install NeuroLinux bridge
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/neurobridge.py ${D}${bindir}/neurobridge
    
    # Install systemd service
    if ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'true', 'false', d)}; then
        install -d ${D}${systemd_system_unitdir}
        install -m 0644 ${WORKDIR}/nis_protocol.service ${D}${systemd_system_unitdir}/
    fi
    
    # Configuration
    install -d ${D}${sysconfdir}/neurolinux
    echo "# NeuroLinux Configuration" > ${D}${sysconfdir}/neurolinux/config.toml
    echo "version = \"0.1.0\"" >> ${D}${sysconfdir}/neurolinux/config.toml
    
    # Create log and cache directories
    install -d ${D}/var/log/neurolinux
    install -d ${D}/var/cache/neurolinux
    chown -R nis:nis ${D}/var/log/neurolinux ${D}/var/cache/neurolinux
    chmod 755 ${D}/var/log/neurolinux ${D}/var/cache/neurolinux
}

FILES:${PN} += "\
    ${libdir}/nis_protocol/* \
    ${bindir}/neurobridge \
    ${systemd_system_unitdir}/nis_protocol.service \
    ${sysconfdir}/neurolinux/* \
    /var/log/neurolinux \
    /var/cache/neurolinux \
"

# Disable QA checks for development
INSANE_SKIP:${PN} += "already-stripped dev-so"