SUMMARY = "NeuroStore - Package registry for NeuroLinux"
DESCRIPTION = "Package registry and marketplace for NeuroLinux agents and applications"
HOMEPAGE = "https://github.com/Organica-Ai-Solutions/NeuroLinux"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = "file://neurostore-${PV}.tar.gz \
           file://neurostore.service \
           file://default.ini \
          "

S = "${WORKDIR}/neurostore-${PV}"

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
    python3-aiofiles \
    python3-python-multipart \
"

do_install:append() {
    # Install systemd service
    if ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'true', 'false', d)}; then
        install -d ${D}${systemd_system_unitdir}
        install -m 0644 ${WORKDIR}/neurostore.service ${D}${systemd_system_unitdir}/
    fi
    
    # Install configuration
    install -d ${D}${sysconfdir}/neurostore
    install -m 0644 ${WORKDIR}/default.ini ${D}${sysconfdir}/neurostore/
    
    # Install web frontend
    install -d ${D}${datadir}/neurostore/static
    if [ -d ${S}/static ]; then
        cp -R ${S}/static/* ${D}${datadir}/neurostore/static/
    fi
    
    # Create required directories
    install -d ${D}${localstatedir}/lib/neurostore
    install -d ${D}${localstatedir}/log/neurostore
    install -d ${D}${localstatedir}/lib/neurostore/packages
}

FILES:${PN} += "${sysconfdir}/neurostore/*"
FILES:${PN} += "${datadir}/neurostore/*"
FILES:${PN} += "${localstatedir}/lib/neurostore"
FILES:${PN} += "${localstatedir}/log/neurostore"
FILES:${PN} += "${localstatedir}/lib/neurostore/packages"

# Enable systemd if available
SYSTEMD_SERVICE:${PN} = "neurostore.service"
inherit ${@bb.utils.contains('DISTRO_FEATURES', 'systemd', 'systemd', '', d)}
