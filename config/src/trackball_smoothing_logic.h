/*
 * SPDX-License-Identifier: MIT
 *
 * Pure smoothing logic, shared by the input processor and the host test
 * (config/tests/test_smoothing.c).
 */
#ifndef TRACKBALL_SMOOTHING_LOGIC_H
#define TRACKBALL_SMOOTHING_LOGIC_H

#include <stdint.h>

struct smoothing_axis_state {
    int32_t ema;   /* Q8 exponential moving average of the input */
    int32_t carry; /* Q8 output remainder, kept in [0, 256) */
};

static inline void smoothing_axis_reset(struct smoothing_axis_state *state) {
    state->ema = 0;
    state->carry = 0;
}

static inline void smoothing_axis_prime(struct smoothing_axis_state *state, int32_t value) {
    state->ema = value * 256;
    state->carry = 0;
}

/*
 * One EMA step (coefficient 1/2) with error-diffusion output.
 *
 * The EMA state itself is never reduced by the emitted integer; the
 * fractional part is carried separately. For a constant input the EMA
 * converges to the input and the average output equals the input
 * (steady-state gain 1), including inputs of +/-1 count.
 */
static inline int32_t smoothing_axis_step(struct smoothing_axis_state *state, int32_t value) {
    state->ema += (value * 256 - state->ema) / 2;
    int32_t total = state->carry + state->ema;
    int32_t out = total >= 0 ? total / 256 : -((-total + 255) / 256);
    state->carry = total - out * 256;
    return out;
}

#endif
