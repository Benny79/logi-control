"""capture_g502.py - [capture] Record G502 lighting from G HUB"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from logi_control.capture import run
STEPS = [
    ("baseline", "Do nothing for 5 seconds"),
    ("g502-solid-red", "G502 lighting: set a SOLID color, pure RED (255,0,0)"),
    ("g502-solid-blue", "G502 lighting: set a SOLID color, pure BLUE (0,0,255)"),
    ("g502-solid-green", "G502 lighting: set a SOLID color, pure GREEN (0,255,0)"),
    ("g502-off", "G502 lighting: turn the lighting OFF"),
    ("g502-cycle", "G502 lighting: choose the Color cycle effect"),
    ("g502-restore", "G502 lighting: put it back how you like it"),
]
run(STEPS, "ghub-capture-g502.json", "Record G502 lighting from G HUB")
