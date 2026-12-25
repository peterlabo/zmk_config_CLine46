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

#if DT_HAS_COMPAT_STATUS_OKAY(DT_DRV_COMPAT)

struct smoothing_config {
    int32_t deadzone;
    int32_t smooth_max;
};

struct smoothing_data {
    int32_t ema_x;
    int32_t ema_y;
    int32_t acc_x;
    int32_t acc_y;
    bool primed_x;
    bool primed_y;
    int64_t last_x_ms;
    int64_t last_y_ms;
};

#define ACC_TIMEOUT_MS 150

static int32_t process_axis(const struct smoothing_config *cfg, int32_t *ema, int32_t *acc,
                            bool *primed, int64_t *last_ms, int32_t value) {
    int64_t now = k_uptime_get();
    if (*last_ms != 0 && now - *last_ms > ACC_TIMEOUT_MS) {
        *acc = 0;
        *ema = 0;
        *primed = false;
    }
    *last_ms = now;
    int32_t smoothed;
    if (abs(value) <= cfg->smooth_max) {
        if (!*primed) {
            *ema = value * 256;
            *primed = true;
        } else {
            *ema += (value * 256 - *ema) / 2;
        }
        smoothed = *ema / 256;
        *ema -= smoothed * 256;
    } else {
        *ema = 0;
        *primed = false;
        smoothed = value;
    }

    *acc += smoothed;
    if (abs(*acc) < cfg->deadzone) {
        return 0;
    }
    int32_t out = *acc;
    *acc = 0;
    return out;
}

static int handle_event(const struct device *dev, struct input_event *event) {
    const struct smoothing_config *cfg = dev->config;
    struct smoothing_data *data = dev->data;

    if (event->type != INPUT_EV_REL) {
        return 0;
    }
    if (event->code == INPUT_REL_X) {
        event->value = process_axis(cfg, &data->ema_x, &data->acc_x, &data->primed_x,
                                    &data->last_x_ms, event->value);
    } else if (event->code == INPUT_REL_Y) {
        event->value = process_axis(cfg, &data->ema_y, &data->acc_y, &data->primed_y,
                                    &data->last_y_ms, event->value);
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
