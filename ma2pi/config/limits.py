"""Named limits shared by the config parsers and the field catalog.

Leaf module: it imports nothing.  A bound lives here exactly once; the parsers
check against it and ``config/catalog`` publishes it, so UI and validation
cannot drift apart (ADR-0029).  Fields whose lower bound is exclusive
(``> 0``) have no constant here; the catalog marks them ``min_exclusive``.
"""

from __future__ import annotations

# MIDI
MIDI_NOTE_MIN = 0
MIDI_NOTE_MAX = 127
MIDI_CHANNEL_MIN = 1
MIDI_CHANNEL_MAX = 16

# ``[led]``
LED_NOTE_MIN = 1
LED_NOTE_MAX = 127
LED_LEVEL_MIN = 0
LED_LEVEL_MAX = 127
LED_COLOR_MIN = 0
LED_COLOR_MAX = 127

# ``[feedback]``
FEEDBACK_INTERVAL_MS_MIN = 100
FEEDBACK_INTERVAL_MS_MAX = 2000

# ``led_feedback`` of a profile
FRAME_INTERVAL_MS_MIN = 1
FRAME_INTERVAL_MS_MAX = 500
#: ``0`` switches the refresh off; any other value has to be inside the range.
REFRESH_INTERVAL_MS_MIN = 200
REFRESH_INTERVAL_MS_MAX = 60000
BANK_INDICATOR_MS_MIN = 0
BANK_INDICATOR_MS_MAX = 10000

# ``[web]``, ``[screen_helper]``, ``[osc]``
PORT_MIN = 1
PORT_MAX = 65535
PIN_LENGTH_MIN = 4
PIN_LENGTH_MAX = 12
OSC_PORT_DEFAULT = 8000
MSC_PORT_MIN = 6000
MSC_PORT_MAX = 6100
MSC_PORT_DEFAULT = 6004
OSC_OUT_PORT_DEFAULT = 6005

# ``[power]``
POWER_CONFIRM_PRESSES_MIN = 1
POWER_CONFIRM_PRESSES_MAX = 5

# ``[mapping]``
ENCODER_SLOT_MIN = 1
ENCODER_SLOT_MAX = 8
SCREEN_SLOT_MIN = 1
SCREEN_SLOT_MAX = 4
SCREEN_ENCODER_MIN = 5
SCREEN_ENCODER_MAX = 10

# Acceleration
ACCELERATION_MULTIPLIER_MIN = 1.0
VALUE_SLOW_RATE_MIN = 1

# ``schema_version``
SCHEMA_VERSIONS = frozenset({1, 2})

# ``[graphs.*]`` (signal graph)
GRAPH_ID_MAX_LENGTH = 48
#: Reserved id of the standard graph.  Without ``[graphs.standard]`` the built-in graph runs.
GRAPH_STANDARD_ID = "standard"
CLOCK_INTERVAL_MS_MIN = 50
CLOCK_INTERVAL_MS_MAX = 3_600_000
DELAY_MS_MAX = 3_600_000
LOGIC_INPUTS_MIN = 2
LOGIC_INPUTS_MAX = 8
CYCLE_COUNT_MIN = 2
CYCLE_COUNT_MAX = 16
SWITCH_OUTPUTS_MIN = 2
SWITCH_OUTPUTS_MAX = 8
TABLE_VALUES_MAX = 16
#: One evaluation may step through at most ``factor * nodes`` node evaluations.
GRAPH_STEP_FACTOR = 10
#: Presses, commands and values one effect output may send per second.
EFFECT_RATE_PER_SECOND = 10
EXECUTOR_MIN = 1
EXECUTOR_MAX = 999
PLAYBACK_PAGE_MIN = 1
PLAYBACK_PAGE_MAX = 999
