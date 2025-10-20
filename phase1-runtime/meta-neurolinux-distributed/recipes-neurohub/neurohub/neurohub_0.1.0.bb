SUMMARY = "NeuroHub - Cloud controller for NeuroLinux"
DESCRIPTION = "Cloud-based controller for managing distributed NeuroLinux systems"
HOMEPAGE = "https://github.com/Organica-Ai-Solutions/NeuroLinux"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = "file://neurohub-${PV}.tar.gz \
           file://neurohub.service \
           file://default.ini \
          "

S = "${WORKDIR}/neurohub-${PV}"

inherit setuptools3

RDEPENDS:${PN} += " \
    python3-fastapi \
    python3-uvicorn \
    python3-sqlalchemy \
    python3-psycopg2 \
    python3-asyncpg \
    python3-alembic \
    python3-redis \
    python3-pydantic \
"

do_install:append() {
    # Install systemd service
    if ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'true', 'false', d)}; then
        install -d ${D}${systemd_system_unitdir}
        install -m 0644 ${WORKDIR}/neurohub.service ${D}${systemd_system_unitdir}/
    fi
    
    # Install configuration
    install -d ${D}${sysconfdir}/neurohub
    install -m 0644 ${WORKDIR}/default.ini ${D}${sysconfdir}/neurohub/
    
    # Create required directories
    install -d ${D}${localstatedir}/lib/neurohub
    install -d ${D}${localstatedir}/log/neurohub
    install -d ${D}${localstatedir}/lib/neurohub/storage
}

FILES:${PN} += "${sysconfdir}/neurohub/*"
FILES:${PN} += "${localstatedir}/lib/neurohub"
FILES:${PN} += "${localstatedir}/log/neurohub"
FILES:${PN} += "${localstatedir}/lib/neurohub/storage"

# Enable systemd if available
SYSTEMD_SERVICE:${PN} = "neurohub.service"
inherit ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'systemd', '', d)}
