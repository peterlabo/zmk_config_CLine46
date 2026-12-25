/*
 * SPDX-License-Identifier: MIT
 *
 * Host test for the trackball smoothing logic.
 * Build and run: cc -std=c11 -Wall -Wextra -o /tmp/test_smoothing test_smoothing.c && /tmp/test_smoothing
 */
#include <stdio.h>
#include <stdlib.h>

#include "../src/trackball_smoothing_logic.h"

static int failures;

static void check_steady(int32_t input) {
    struct smoothing_axis_state state;
    smoothing_axis_prime(&state, input);
    long sum = 0;
    const int steps = 400;
    for (int i = 0; i < steps; i++) {
        sum += smoothing_axis_step(&state, input);
    }
    long expected = (long)input * steps;
    long diff = labs(sum - expected);
    printf("steady input %d: sum %ld, expected %ld\n", input, sum, expected);
    if (diff > 2) {
        printf("FAIL: steady-state gain is not 1 for input %d\n", input);
        failures++;
    }
}

static void check_step(void) {
    struct smoothing_axis_state state;
    smoothing_axis_reset(&state);
    long sum = 0;
    const int steps = 400;
    for (int i = 0; i < steps; i++) {
        sum += smoothing_axis_step(&state, 2);
    }
    printf("step 0->2: sum %ld, expected about %d\n", sum, 2 * steps);
    if (labs(sum - 2L * steps) > 4) {
        printf("FAIL: step response loses counts\n");
        failures++;
    }
}

static void check_alternating(void) {
    struct smoothing_axis_state state;
    smoothing_axis_reset(&state);
    long sum = 0;
    for (int i = 0; i < 400; i++) {
        sum += smoothing_axis_step(&state, i % 2 ? -1 : 1);
    }
    printf("alternating +/-1: sum %ld, expected about 0\n", sum);
    if (labs(sum) > 2) {
        printf("FAIL: alternating input does not cancel\n");
        failures++;
    }
}

int main(void) {
    check_steady(1);
    check_steady(-1);
    check_steady(2);
    check_steady(3);
    check_steady(-3);
    check_step();
    check_alternating();
    if (failures) {
        printf("%d failure(s)\n", failures);
        return 1;
    }
    printf("all tests passed\n");
    return 0;
}
