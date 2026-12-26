# SPDX-License-Identifier: MIT

if(CONFIG_ZMK_TRACKBALL_SMOOTHING)
  target_sources(app PRIVATE src/input_processor_trackball_smoothing.c)
endif()

if(CONFIG_CLINE46_DEFAULT_LAYER_SEED)
  target_sources(app PRIVATE src/default_layer_seed.c)
endif()
