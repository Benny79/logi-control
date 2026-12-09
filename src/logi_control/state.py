"""Remembers what we last sent to the keyboard so the tray icon can show its main colour.
The device cannot be asked for its current colours, so this is 'last applied by logi-control'."""
import json, os, time
from collections import Counter

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "state.json")


def path():
    return _PATH


def _load():
    try:
        with open(_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(d):
    try:
        tmp = _PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, _PATH)
    except OSError:
        pass          # never let bookkeeping break a lighting command


def keyboard_set(base=None, keys=None, merge=False):
    """base: (r,g,b) or None to keep; keys: {id: (r,g,b)}; merge=True adds to the stored keys instead of replacing."""
    d = _load()
    kb = d.get("keyboard", {"base": [0, 0, 0], "keys": {}})
    if base is not None:
        kb["base"] = [int(c) for c in base]
    if keys is not None:
        cur = kb.get("keys", {}) if merge else {}
        cur.update({str(k): [int(c) for c in v] for k, v in keys.items()})
        kb["keys"] = cur
    kb["t"] = time.time()
    d["keyboard"] = kb
    _save(d)


def mtime():
    try:
        return os.path.getmtime(_PATH)
    except OSError:
        return 0.0


def keyboard_majority(total_keys=None):
    """The colour most keys currently show (rest of the keys count as the base colour). None if never set."""
    kb = _load().get("keyboard")
    if not kb:
        return None
    if total_keys is None:
        try:
            from .keyboard_layout import ID_OF
            total_keys = len(ID_OF)
        except Exception:  # noqa: BLE001
            total_keys = 100
    base = tuple(kb.get("base", [0, 0, 0]))
    cnt = Counter(tuple(v) for v in kb.get("keys", {}).values())
    cnt[base] += max(0, total_keys - sum(cnt.values()))
    best = max(cnt.items(), key=lambda kv: (kv[1], kv[0] == base))
    return best[0]


def keyboard_forget():
    """Colours are unknown again (keyboard handed back to its own memory, or an animated effect started)."""
    d = _load()
    if "keyboard" in d:
        del d["keyboard"]
        _save(d)


def keyboard_colors(all_ids):
    """What each key is showing, {id: (r,g,b)}, from the last colours we sent. None if unknown.
    Keys showing black are left out (the preview draws those dark)."""
    kb = _load().get("keyboard")
    if not kb:
        return None
    base = tuple(kb.get("base", [0, 0, 0]))
    out = {int(k): tuple(v) for k, v in kb.get("keys", {}).items()}
    if base != (0, 0, 0):
        for i in all_ids:
            out.setdefault(i, base)
    return {i: c for i, c in out.items() if c != (0, 0, 0)}
