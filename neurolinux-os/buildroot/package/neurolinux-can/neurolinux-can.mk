################################################################################
#
# neurolinux-can
#
################################################################################

NEUROLINUX_CAN_VERSION = 1.0.0
NEUROLINUX_CAN_SITE = $(BR2_EXTERNAL_NEUROLINUX_PATH)/package/neurolinux-can/src
NEUROLINUX_CAN_SITE_METHOD = local
NEUROLINUX_CAN_LICENSE = Apache-2.0

NEUROLINUX_CAN_DEPENDENCIES = python3 python-serial

define NEUROLINUX_CAN_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/opt/neurolinux/can
	cp -r $(@D)/*.py $(TARGET_DIR)/opt/neurolinux/can/
	# Install udev rule for Arduino
	mkdir -p $(TARGET_DIR)/etc/udev/rules.d
	echo 'SUBSYSTEM=="tty", ATTRS{idVendor}=="2341", ATTRS{idProduct}=="0043", SYMLINK+="neurolinux-can", MODE="0666"' \
		> $(TARGET_DIR)/etc/udev/rules.d/99-neurolinux-can.rules
endef

$(eval $(generic-package))
