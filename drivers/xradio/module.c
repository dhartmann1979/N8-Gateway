#include <linux/module.h>

#include "xradio.h"
#include "debug.h"
#include "sdio.h"

MODULE_AUTHOR("XRadioTech");
MODULE_DESCRIPTION("XRadioTech WLAN driver core");
MODULE_LICENSE("GPL");
MODULE_ALIAS("xradio_core");
MODULE_VERSION("n8-1");

/* N8 Gateway: module parameters (set in /etc/modprobe.d/n8-xradio.conf) */
bool xradio_power_save = true;
module_param_named(power_save, xradio_power_save, bool, 0644);
MODULE_PARM_DESC(power_save,
	"Allow 802.11 power save (default 1). 0 keeps the radio awake: "
	"fewer lost/delayed frames for continuous audio streams, ~0.5 W more");

char *xradio_macaddr;
module_param_named(macaddr, xradio_macaddr, charp, 0444);
MODULE_PARM_DESC(macaddr,
	"Fixed MAC address xx:xx:xx:xx:xx:xx (default: device tree, "
	"else derived from the SoC serial number, else random)");

int xradio_init_retries = 3;
module_param_named(init_retries, xradio_init_retries, int, 0644);
MODULE_PARM_DESC(init_retries,
	"Attempts to bring up the chip at probe, with SDIO reset in between (1-10, default 3)");

/* Init Module function -> Called by insmod */
static int __init xradio_core_entry(void)
{
	int ret = 0;
	ret = xradio_sdio_register();
	return ret;
}

/* Called at Driver Unloading */
static void __exit xradio_core_exit(void)
{
	xradio_sdio_unregister();
}

module_init(xradio_core_entry);
module_exit(xradio_core_exit);
