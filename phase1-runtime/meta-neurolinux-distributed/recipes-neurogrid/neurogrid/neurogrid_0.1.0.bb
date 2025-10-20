SUMMARY = "NeuroGrid - Distributed communication system for NeuroLinux"
DESCRIPTION = "Distributed peer-to-peer communication system with mesh networking, consensus algorithms, and DHT"
HOMEPAGE = "https://github.com/Organica-Ai-Solutions/NeuroLinux"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = "file://neurogrid-${PV}.tar.gz \
           file://neurogrid.service \
           file://default.toml \
          "

S = "${WORKDIR}/neurogrid-${PV}"

inherit cargo

# Dependencies required for building
DEPENDS += "openssl"
RDEPENDS:${PN} += "openssl"

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${B}/target/release/neurogrid ${D}${bindir}/neurogrid
    
    # Install systemd service
    if ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'true', 'false', d)}; then
        install -d ${D}${systemd_system_unitdir}
        install -m 0644 ${WORKDIR}/neurogrid.service ${D}${systemd_system_unitdir}/
    fi
    
    # Install configuration
    install -d ${D}${sysconfdir}/neurogrid
    install -m 0644 ${WORKDIR}/default.toml ${D}${sysconfdir}/neurogrid/
    
    # Create log directory
    install -d ${D}${localstatedir}/log/neurogrid
}

FILES:${PN} += "${bindir}/neurogrid"
FILES:${PN} += "${sysconfdir}/neurogrid/*"
FILES:${PN} += "${localstatedir}/log/neurogrid"

# Enable systemd if available
SYSTEMD_SERVICE:${PN} = "neurogrid.service"
inherit ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'systemd', '', d)}
