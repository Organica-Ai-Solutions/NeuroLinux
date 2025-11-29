SUMMARY = "Data validation and settings management using Python type hints"
HOMEPAGE = "https://github.com/pydantic/pydantic"
SECTION = "devel/python"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=2c02ea30650b91528657db64baea1757"

PYPI_PACKAGE = "pydantic"

SRC_URI[sha256sum] = "cfc83c0678b6ba51b0532bea66860617c4cd4251ecf76e9846fa5a9f3454e97e"

inherit pypi setuptools3

RDEPENDS:${PN} += " \
    python3-typing-extensions \
"

BBCLASSEXTEND = "native nonnative"
