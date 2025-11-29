SUMMARY = "The lightning-fast ASGI server"
HOMEPAGE = "https://www.uvicorn.org/"
SECTION = "devel/python"
LICENSE = "BSD-3-Clause"
LIC_FILES_CHKSUM = "file://LICENSE;md5=f6e6ce2860f9d14048c67b795139aa94"

PYPI_PACKAGE = "uvicorn"

SRC_URI[sha256sum] = "a3931177c28cea42ffcf6170cdf6b2350d25d3a1d9531603737a1a8e56c65aeb"

inherit pypi setuptools3

RDEPENDS:${PN} += " \
    python3-click \
    python3-h11 \
    python3-typing-extensions \
"

BBCLASSEXTEND = "native nonnative"
