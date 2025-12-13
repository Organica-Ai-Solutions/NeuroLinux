################################################################################
#
# neurohub-ui
#
################################################################################

NEUROHUB_UI_VERSION = 0.1.0
NEUROHUB_UI_SITE = $(BR2_EXTERNAL_NEUROLINUX_PATH)/../../phase4-distributed/neurohub-ui
NEUROHUB_UI_SITE_METHOD = local
NEUROHUB_UI_LICENSE = Apache-2.0

# Pre-built during host build phase
define NEUROHUB_UI_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/opt/neurolinux/neurohub-ui
	# Copy pre-built Next.js standalone output
	if [ -d "$(@D)/.next/standalone" ]; then \
		cp -r $(@D)/.next/standalone/* $(TARGET_DIR)/opt/neurolinux/neurohub-ui/; \
		cp -r $(@D)/.next/static $(TARGET_DIR)/opt/neurolinux/neurohub-ui/.next/; \
		cp -r $(@D)/public $(TARGET_DIR)/opt/neurolinux/neurohub-ui/; \
	fi
endef

$(eval $(generic-package))
