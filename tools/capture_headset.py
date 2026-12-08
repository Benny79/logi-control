"""capture_headset.py - [capture] Record PRO X 2 settings from G HUB"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.capture import run
STEPS = [
    ("baseline", "Do nothing for 5 seconds"),
    ("hs-sidetone-low", "Headset: set SIDETONE to its lowest value (skip if you cannot find it)"),
    ("hs-sidetone-high", "Headset: set SIDETONE to its highest value"),
    ("hs-eq-preset", "Headset: switch the EQ to a different preset"),
    ("hs-eq-band", "Headset: move ONE EQ slider a lot, then press Enter"),
    ("hs-mic-gain", "Headset: change the microphone volume/gain"),
    ("hs-lighting-red", "Headset: set lighting to solid RED (skip if none)"),
    ("hs-lighting-blue", "Headset: set lighting to solid BLUE"),
    ("hs-restore", "Headset: put the settings back how you like them"),
]
run(STEPS, "ghub-capture-headset.json", "Record PRO X 2 settings from G HUB")
