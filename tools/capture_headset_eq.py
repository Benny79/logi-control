"""capture_headset_eq.py - [capture] Slow single-slider EQ steps to decode the filter data"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.capture import run
# First click the preset 'Flat' and SAVE nothing. Move ONLY the slider named, one notch at a time, waiting 2 seconds after each.
STEPS = [
    ("start-flat", "Click preset 'Flat' and wait 3 seconds"),
    ("80hz-plus1", "80 Hz slider: set exactly +1 dB"),
    ("80hz-plus2", "80 Hz slider: set exactly +2 dB"),
    ("80hz-plus3", "80 Hz slider: set exactly +3 dB"),
    ("80hz-plus6", "80 Hz slider: set exactly +6 dB"),
    ("80hz-minus6", "80 Hz slider: set exactly -6 dB"),
    ("80hz-zero", "80 Hz slider: back to 0 dB"),
    ("240hz-plus6", "240 Hz slider: set exactly +6 dB"),
    ("240hz-zero", "240 Hz slider: back to 0 dB"),
    ("750hz-plus6", "750 Hz slider: set exactly +6 dB"),
    ("750hz-zero", "750 Hz slider: back to 0 dB"),
    ("2200hz-plus6", "2200 Hz slider: set exactly +6 dB"),
    ("2200hz-zero", "2200 Hz slider: back to 0 dB"),
    ("6600hz-plus6", "6600 Hz slider: set exactly +6 dB"),
    ("6600hz-zero", "6600 Hz slider: back to 0 dB"),
    ("restore", "Click preset 'MOBA' again"),
]
run(STEPS, "ghub-capture-headset-eq.json", "Slow single-slider EQ capture")
