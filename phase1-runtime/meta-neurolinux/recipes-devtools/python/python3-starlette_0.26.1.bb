SUMMARY = "The little ASGI framework that shines"
HOMEPAGE = "https://github.com/encode/starlette"
SECTION = "devel/python"
LICENSE = "BSD-3-Clause"
LIC_FILES_CHKSUM = "file://LICENSE.md;md5=11e8c8dbfd5fa373c703de492140ff7a"

PYPI_PACKAGE = "starlette"

SRC_URI[sha256sum] = "41af14416d5ccb4321e2b2f8a78c4ca83e03e2d2ad6ae5c8912c19fe61fb7364"

inherit pypi setuptools3

RDEPENDS:${PN} += " \
    python3-anyio \
    python3-typing-extensions \
"

BBCLASSEXTEND = "native nonnative"
