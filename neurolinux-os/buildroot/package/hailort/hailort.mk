################################################################################
#
# hailort — Hailo-8 / Hailo-8L NPU userspace runtime
#
# Source: https://github.com/hailo-ai/hailort  (MIT)
# Kernel module: package/hailort-driver (separate — pulls from hailort-drivers)
#
################################################################################

HAILORT_VERSION = 4.24.0
HAILORT_SITE = $(call github,hailo-ai,hailort,v$(HAILORT_VERSION))
HAILORT_LICENSE = MIT
HAILORT_LICENSE_FILES = LICENSE

HAILORT_DEPENDENCIES = host-cmake

# HailoRT ships as a super-repo. The userspace lib + CLI live under
# hailort/libhailort/ and hailort/hailortcli/. Point CMake at the
# top-level so its subproject includes resolve.
HAILORT_SUBDIR = hailort

HAILORT_CONF_OPTS = \
	-DHAILO_BUILD_SERVICE=OFF \
	-DHAILO_BUILD_PYBIND=OFF \
	-DHAILO_BUILD_EXAMPLES=OFF \
	-DHAILO_BUILD_GSTREAMER=OFF \
	-DHAILO_OFFLINE_COMPILATION=ON

# Firmware .bin ships in-tree at hailort/hailort/prebuilt/. Install it so
# HailoRT can load it into the NPU on device open. If a newer firmware
# lands via OTA, drop it in /lib/firmware/hailo/ and it wins.
define HAILORT_INSTALL_FIRMWARE
	$(INSTALL) -d $(TARGET_DIR)/lib/firmware/hailo
	if [ -d $(@D)/hailort/prebuilt ]; then \
		cp -a $(@D)/hailort/prebuilt/*.bin $(TARGET_DIR)/lib/firmware/hailo/ 2>/dev/null || true; \
	fi
endef

# Udev rule so /dev/hailo0 is readable by the `video` group (matches how
# NeuroLinux already grants the neuro user access to camera/gpio devices).
define HAILORT_INSTALL_UDEV
	$(INSTALL) -d $(TARGET_DIR)/etc/udev/rules.d
	printf '%s\n' \
	  'KERNEL=="hailo[0-9]*", GROUP="video", MODE="0660"' \
	  > $(TARGET_DIR)/etc/udev/rules.d/60-hailo.rules
endef

HAILORT_POST_INSTALL_TARGET_HOOKS += HAILORT_INSTALL_FIRMWARE
HAILORT_POST_INSTALL_TARGET_HOOKS += HAILORT_INSTALL_UDEV

$(eval $(cmake-package))
