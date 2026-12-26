/*
 * SPDX-License-Identifier: MIT
 *
 * Firmware-registered initial values for zmk-feature-default-layer.
 * The module itself only defaults every entry to UNSET and exposes no
 * Kconfig/devicetree initial value, so seed unset entries once the
 * persisted custom settings have been loaded. Entries the user has
 * already configured (persisted) are never overwritten; an entry the
 * user explicitly returns to UNSET is seeded again on the next boot.
 *
 * Seeding writes persisted settings and reapplies layers, so it is
 * deferred to a delayable work item instead of running inside the
 * settings-initialized event. Running it inline burdened early RPC
 * responses right after boot/connection.
 */

#include <zephyr/kernel.h>

#include <cormoran/default-layer/default_layer.h>
#include <cormoran/os-detection/os_detection.h>
#include <cormoran/zmk/custom_settings.h>
#include <zmk/endpoints.h>
#include <zmk/event_manager.h>

#define CLINE46_WINDOWS_DEFAULT_LAYER 6
#define CLINE46_SEED_DELAY_MS 5000

static void cline46_default_layer_seed_work(struct k_work *work) {
    ARG_UNUSED(work);

    for (uint8_t i = 0; i < ZMK_ENDPOINT_COUNT; i++) {
        if (zmk_default_layer_get_endpoint(i) == ZMK_DEFAULT_LAYER_UNSET) {
            zmk_default_layer_set_endpoint(i, ZMK_DEFAULT_LAYER_OS_DETECTION, "cline46-seed");
        }
    }

    if (zmk_default_layer_get_os(ZMK_OS_WINDOWS) == ZMK_DEFAULT_LAYER_UNSET) {
        zmk_default_layer_set_os(ZMK_OS_WINDOWS, CLINE46_WINDOWS_DEFAULT_LAYER, "cline46-seed");
    }
}

static K_WORK_DELAYABLE_DEFINE(cline46_default_layer_seed_dwork, cline46_default_layer_seed_work);

static int cline46_default_layer_seed_listener(const zmk_event_t *eh) {
    if (!as_zmk_custom_settings_initialized(eh)) {
        return ZMK_EV_EVENT_BUBBLE;
    }

    k_work_schedule(&cline46_default_layer_seed_dwork, K_MSEC(CLINE46_SEED_DELAY_MS));

    return ZMK_EV_EVENT_BUBBLE;
}

ZMK_LISTENER(cline46_default_layer_seed, cline46_default_layer_seed_listener);
ZMK_SUBSCRIPTION(cline46_default_layer_seed, zmk_custom_settings_initialized);
