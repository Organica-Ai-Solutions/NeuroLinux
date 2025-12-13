################################################################################
#
# nis-protocol
#
################################################################################

NIS_PROTOCOL_VERSION = 4.0.0
NIS_PROTOCOL_SITE = $(BR2_EXTERNAL_NEUROLINUX_PATH)/../../phase4-distributed/nis-integration
NIS_PROTOCOL_SITE_METHOD = local
NIS_PROTOCOL_LICENSE = Apache-2.0
NIS_PROTOCOL_LICENSE_FILES = LICENSE

NIS_PROTOCOL_DEPENDENCIES = python3 python-numpy

define NIS_PROTOCOL_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/opt/neurolinux/nis_protocol
	cp -r $(@D)/NIS_Protocol/src/* $(TARGET_DIR)/opt/neurolinux/nis_protocol/ 2>/dev/null || \
	cp -r $(@D)/src/* $(TARGET_DIR)/opt/neurolinux/nis_protocol/ 2>/dev/null || true
endef

$(eval $(generic-package))
