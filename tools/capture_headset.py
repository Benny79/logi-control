"""capture_headset.py - [capture] Record PRO X 2 EQ and mic settings from G HUB"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.capture import run
# Each step is one change on the Headphones > Acoustics page in G HUB.
STEPS = [
    ("baseline", "Do nothing for 5 seconds"),
    ("eq-preset-flat", "EQ: click the preset 'Flat'"),
    ("eq-preset-bass", "EQ: click the preset 'Bass Boost'"),
    ("eq-preset-fps", "EQ: click the preset 'FPS'"),
    ("eq-band-80-up", "EQ: drag the 80 Hz slider to the very top (+12 dB), then SAVE"),
    ("eq-band-80-down", "EQ: drag the 80 Hz slider to the very bottom (-12 dB), then SAVE"),
    ("eq-band-6600-up", "EQ: drag the 6600 Hz slider to the very top (+12 dB), then SAVE"),
    ("eq-update-dac", "Click 'UPDATE ON-BOARD MEMORY (DAC)'"),
    ("mic-0", "MIC slider: drag to 0"),
    ("mic-100", "MIC slider: drag to 100"),
    ("mic-41", "MIC slider: set it back to 41"),
    ("surround-toggle", "Click the SURROUND SOUND tab and switch it on (or off, whichever it is not)"),
    ("restore", "Put EQ back to MOBA, mic 41, surround back how it was"),
]
run(STEPS, "ghub-capture-headset.json", "Record PRO X 2 EQ and mic settings from G HUB")
