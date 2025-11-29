SUMMARY = "FastAPI framework, high performance, easy to learn, fast to code, ready for production"
HOMEPAGE = "https://github.com/tiangolo/fastapi"
SECTION = "devel/python"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=63677e56293eed1a328dca5b6025a896"

PYPI_PACKAGE = "fastapi"

SRC_URI[sha256sum] = "99d4fdb10e9e257358c553042e193e732b28a6e87c7a2f115b27a4f251c679d1"

inherit pypi setuptools3

RDEPENDS:${PN} += " \
    python3-starlette \
    python3-pydantic \
    python3-typing-extensions \
"

BBCLASSEXTEND = "native nonnative"
