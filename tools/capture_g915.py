"""capture_g915.py - [capture] Record G915 lighting from G HUB"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.capture import run
STEPS = [
    ("baseline", "Do nothing for 5 seconds"),
    ("g915-solid-red", "G915 lighting: solid RED"),
    ("g915-solid-blue", "G915 lighting: solid BLUE"),
    ("g915-effect-wave", "G915 lighting: choose a wave effect"),
]
run(STEPS, "ghub-capture-g915.json", "Record G915 lighting from G HUB")
