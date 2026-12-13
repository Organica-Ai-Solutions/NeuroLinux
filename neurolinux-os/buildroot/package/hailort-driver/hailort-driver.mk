################################################################################
#
# hailort-driver — Hailo PCIe kernel module + firmware
#
# Source: https://github.com/hailo-ai/hailort-drivers  (GPL-2.0)
#
# Keep this version in sync with package/hailort/hailort.mk — the userspace
# runtime and the kernel module speak a versioned ABI and mismatches cause
# hailortcli to refuse to open /dev/hailo0.
#
################################################################################

HAILORT_DRIVER_VERSION = 4.24.0
HAILORT_DRIVER_SITE = $(call github,hailo-ai,hailort-drivers,v$(HAILORT_DRIVER_VERSION))
HAILORT_DRIVER_LICENSE = GPL-2.0
HAILORT_DRIVER_LICENSE_FILES = LICENSE

# Build only the PCIe module — that's what the AI HAT+ uses on Pi 5.
# The vdma module (used on Hailo-15 M.2 modules) is not needed.
HAILORT_DRIVER_MODULE_SUBDIRS = linux/pcie

# Ship the NPU firmware .bin so hailo_pci can load it via request_firmware()
# on device open. Firmware ships in-tree with the driver repo.
define HAILORT_DRIVER_INSTALL_FIRMWARE
	$(INSTALL) -d $(TARGET_DIR)/lib/firmware/hailo
	if [ -d $(@D)/linux/pcie/firmware ]; then \
		cp -a $(@D)/linux/pcie/firmware/*.bin $(TARGET_DIR)/lib/firmware/hailo/ 2>/dev/null || true; \
	fi
	if [ -d $(@D)/hailo_pcie_firmware ]; then \
		cp -a $(@D)/hailo_pcie_firmware/*.bin $(TARGET_DIR)/lib/firmware/hailo/ 2>/dev/null || true; \
	fi
endef

# Auto-load hailo_pci at boot so /dev/hailo0 exists when userspace comes up.
define HAILORT_DRIVER_INSTALL_MODULES_LOAD
	$(INSTALL) -d $(TARGET_DIR)/etc/modules-load.d
	printf '%s\n' 'hailo_pci' > $(TARGET_DIR)/etc/modules-load.d/hailo.conf
endef

HAILORT_DRIVER_POST_INSTALL_TARGET_HOOKS += HAILORT_DRIVER_INSTALL_FIRMWARE
HAILORT_DRIVER_POST_INSTALL_TARGET_HOOKS += HAILORT_DRIVER_INSTALL_MODULES_LOAD

$(eval $(kernel-module))
$(eval $(generic-package))
