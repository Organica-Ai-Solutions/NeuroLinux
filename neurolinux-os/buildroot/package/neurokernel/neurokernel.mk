################################################################################
#
# neurokernel
#
################################################################################

NEUROKERNEL_VERSION = 0.5.0
NEUROKERNEL_SITE = $(BR2_EXTERNAL_NEUROLINUX_PATH)/../../phase2-neurokernel
NEUROKERNEL_SITE_METHOD = local
NEUROKERNEL_LICENSE = Apache-2.0
NEUROKERNEL_LICENSE_FILES = LICENSE

NEUROKERNEL_DEPENDENCIES = python3 python-numpy python-pillow

define NEUROKERNEL_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/opt/neurolinux/neurokernel
	cp -r $(@D)/src/* $(TARGET_DIR)/opt/neurolinux/neurokernel/
	mkdir -p $(TARGET_DIR)/usr/bin
	echo '#!/bin/bash' > $(TARGET_DIR)/usr/bin/neuroctl
	echo 'python3 -m neurokernel.cli "$$@"' >> $(TARGET_DIR)/usr/bin/neuroctl
	chmod +x $(TARGET_DIR)/usr/bin/neuroctl
endef

$(eval $(generic-package))
