/*
 * SPDX-License-Identifier: MIT
 */

#define DT_DRV_COMPAT zmk_input_processor_trackball_smoothing

#include <zephyr/device.h>
#include <zephyr/kernel.h>
#include <zephyr/input/input.h>
#include <zephyr/sys/util.h>
#include <drivers/input_processor.h>
#include <stdlib.h>

#include "trackball_smoothing_logic.h"

#if DT_HAS_COMPAT_STATUS_OKAY(DT_DRV_COMPAT)

struct smoothing_config {
    int32_t deadzone;
    int32_t smooth_max;
};

struct smoothing_data {
    struct smoothing_axis_state axis_x;
    struct smoothing_axis_state axis_y;
    int32_t acc_x;
    int32_t acc_y;
    int32_t last_raw_x;
    int32_t last_raw_y;
    bool primed;
    int64_t last_ms;
};

#define ACC_TIMEOUT_MS 150

static int handle_event(const struct device *dev, struct input_event *event) {
    const struct smoothing_config *cfg = dev->config;
    struct smoothing_data *data = dev->data;

    if (event->type != INPUT_EV_REL ||
        (event->code != INPUT_REL_X && event->code != INPUT_REL_Y)) {
        return 0;
    }

    int64_t now = k_uptime_get();
    if (data->last_ms != 0 && now - data->last_ms > ACC_TIMEOUT_MS) {
        data->acc_x = 0;
        data->acc_y = 0;
        smoothing_axis_reset(&data->axis_x);
        smoothing_axis_reset(&data->axis_y);
        data->last_raw_x = 0;
        data->last_raw_y = 0;
        data->primed = false;
    }
    data->last_ms = now;

    bool is_x = event->code == INPUT_REL_X;
    if (is_x) {
        data->last_raw_x = event->value;
    } else {
        data->last_raw_y = event->value;
    }

    /* Vector magnitude gate: diagonal motion is judged as a whole, so one
     * axis is not held back while the other passes (which skews direction). */
    int32_t mag2 = data->last_raw_x * data->last_raw_x + data->last_raw_y * data->last_raw_y;
    int32_t value = event->value;
    if (mag2 <= cfg->smooth_max * cfg->smooth_max) {
        if (!data->primed) {
            smoothing_axis_prime(&data->axis_x, data->last_raw_x);
            smoothing_axis_prime(&data->axis_y, data->last_raw_y);
            data->primed = true;
        }
        value = smoothing_axis_step(is_x ? &data->axis_x : &data->axis_y, value);
    } else {
        smoothing_axis_reset(&data->axis_x);
        smoothing_axis_reset(&data->axis_y);
        data->primed = false;
    }

    if (is_x) {
        data->acc_x += value;
    } else {
        data->acc_y += value;
    }

    int32_t acc2 = data->acc_x * data->acc_x + data->acc_y * data->acc_y;
    if (acc2 < cfg->deadzone * cfg->deadzone) {
        event->value = 0;
    } else if (is_x) {
        event->value = data->acc_x;
        data->acc_x = 0;
    } else {
        event->value = data->acc_y;
        data->acc_y = 0;
    }

    if (event->value == 0 && !event->sync) {
        return ZMK_INPUT_PROC_STOP;
    }
    return 0;
}

static const struct zmk_input_processor_driver_api driver_api = {
    .handle_event = handle_event,
};

#define SMOOTHING_INST(n)                                                                          \
    static struct smoothing_data smoothing_data_##n;                                               \
    static const struct smoothing_config smoothing_config_##n = {                                  \
        .deadzone = DT_INST_PROP_OR(n, deadzone, 2),                                               \
        .smooth_max = DT_INST_PROP_OR(n, smooth_max, 3),                                           \
    };                                                                                             \
    DEVICE_DT_INST_DEFINE(n, NULL, NULL, &smoothing_data_##n, &smoothing_config_##n,               \
                          POST_KERNEL, CONFIG_KERNEL_INIT_PRIORITY_DEFAULT, &driver_api);

DT_INST_FOREACH_STATUS_OKAY(SMOOTHING_INST)

#endif
