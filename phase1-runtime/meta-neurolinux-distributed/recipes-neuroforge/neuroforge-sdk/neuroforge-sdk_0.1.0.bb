SUMMARY = "NeuroForge SDK - Development kit for NeuroLinux"
DESCRIPTION = "Software Development Kit for building custom agents and applications for NeuroLinux"
HOMEPAGE = "https://github.com/Organica-Ai-Solutions/NeuroLinux"
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = "file://neuroforge-sdk-${PV}.tar.gz"

S = "${WORKDIR}/neuroforge-sdk-${PV}"

inherit setuptools3

RDEPENDS:${PN} += " \
    python3-core \
    python3-pip \
    python3-setuptools \
    python3-wheel \
    python3-venv \
"

do_install:append() {
    # Install SDK tools
    install -d ${D}${bindir}
    install -m 0755 ${S}/bin/neuroforge ${D}${bindir}/
    
    # Install SDK templates and libraries
    install -d ${D}${datadir}/neuroforge-sdk
    cp -R ${S}/templates ${D}${datadir}/neuroforge-sdk/
    cp -R ${S}/libs ${D}${datadir}/neuroforge-sdk/
    
    # Install documentation
    install -d ${D}${docdir}/neuroforge-sdk
    cp -R ${S}/docs/* ${D}${docdir}/neuroforge-sdk/
}

FILES:${PN} += "${bindir}/neuroforge"
FILES:${PN} += "${datadir}/neuroforge-sdk/*"
FILES:${PN} += "${docdir}/neuroforge-sdk/*"
