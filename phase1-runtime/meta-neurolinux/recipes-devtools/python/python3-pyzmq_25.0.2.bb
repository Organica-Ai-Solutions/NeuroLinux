SUMMARY = "PyZMQ: Python bindings for ZeroMQ"
DESCRIPTION = "This package contains Python bindings for ZeroMQ. ZeroMQ is a lightweight and fast messaging implementation."
HOMEPAGE = "http://zeromq.org/bindings:python"
LICENSE = "BSD-3-Clause & LGPL-3.0-or-later"
LIC_FILES_CHKSUM = "file://LICENSE.BSD;md5=1eb8a5b47ba8f15967f66a5dea5537f0 \
                    file://LICENSE.LESSER;md5=d5311495d952062e0e219b046d5e400a"

PYPI_PACKAGE = "pyzmq"

SRC_URI[sha256sum] = "6b8c1bbb70e868dc88801aa532cae6bd4e3b5233784692d56a4788d0b833cc6d"

inherit pypi setuptools3

DEPENDS += "zeromq"

RDEPENDS:${PN} += " \
    python3-json \
    python3-multiprocessing \
"

BBCLASSEXTEND = "native nonnative"
