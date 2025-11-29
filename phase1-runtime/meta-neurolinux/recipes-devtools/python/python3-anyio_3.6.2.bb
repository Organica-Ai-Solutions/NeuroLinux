SUMMARY = "High level compatibility layer for multiple asynchronous event loop implementations"
HOMEPAGE = "https://github.com/agronholm/anyio"
SECTION = "devel/python"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=c0a769411d2af3501764b9a80dcaae03"

PYPI_PACKAGE = "anyio"

SRC_URI[sha256sum] = "25ea0d673ae30af41a0c442f81cf3b38c7e79fdc7b60335a4c14e05eb0947421"

inherit pypi setuptools3

RDEPENDS:${PN} += " \
    python3-idna \
    python3-sniffio \
"

BBCLASSEXTEND = "native nonnative"
