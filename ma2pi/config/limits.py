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

# ``[web]``, ``[screen_helper]``
PORT_MIN = 1
PORT_MAX = 65535
PIN_LENGTH_MIN = 4
PIN_LENGTH_MAX = 12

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
