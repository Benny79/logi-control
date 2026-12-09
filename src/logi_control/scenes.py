"""Scenes: one name applies lighting to the keyboard and the mouse together. Stored as scenes/*.json."""
import json, os, glob
from . import lighting as lt

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scenes")

def list_scenes():
    out = {}
    for f in sorted(glob.glob(os.path.join(DIR, "*.json"))):
        out[os.path.splitext(os.path.basename(f))[0]] = json.load(open(f))
    return out

def save_scene(name, scene):
    os.makedirs(DIR, exist_ok=True)
    json.dump(scene, open(os.path.join(DIR, name + ".json"), "w"), indent=2)

def apply(scene, keyboard, mouse, say=print):
    """scene: {"keyboard": {"rgb":[r,g,b]}|{"off":true}, "mouse": {...}}. keyboard/mouse may be None."""
    steps = []
    if "keyboard" in scene: steps.append(("keyboard", keyboard, scene["keyboard"]))
    if "mouse" in scene: steps.append(("mouse", mouse, scene["mouse"]))
    for i, (label, dev, cfg) in enumerate(steps, 1):
        if dev is None:
            say(f"[{i}/{len(steps)}] {label}: not found (wake it with a key press / mouse move, then rescan), skipped"); continue
        try:
            if label == "keyboard":
                lt.host_mode(dev)
                if cfg.get("keys"):
                    lt.set_frame(dev, {int(k): tuple(v) for k, v in cfg["keys"].items()}, tuple(cfg.get("base", (0, 0, 0))))
                else:
                    lt.off(dev) if cfg.get("off") else lt.solid(dev, *cfg["rgb"])
            else:
                lt.mouse_off(dev) if cfg.get("off") else lt.mouse_solid(dev, *cfg["rgb"])
            say(f"[{i}/{len(steps)}] {label}: OK")
        except Exception as e:
            say(f"[{i}/{len(steps)}] {label}: FAILED ({e})")
