import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from logi_control import state

def test_majority(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "_PATH", str(tmp_path / "s.json"))
    assert state.keyboard_majority(100) is None
    state.keyboard_set(base=(0, 0, 255), keys={})
    assert state.keyboard_majority(100) == (0, 0, 255)
    state.keyboard_set(base=(0, 0, 255), keys={i: (255, 0, 0) for i in range(1, 61)})   # 60 red keys vs 40 blue
    assert state.keyboard_majority(100) == (255, 0, 0)
    state.keyboard_set(keys={200: (0, 255, 0)}, merge=True)   # merge keeps the red ones
    assert state.keyboard_majority(100) == (255, 0, 0)
    state.keyboard_set(base=(9, 9, 9), keys={})               # solid replaces everything
    assert state.keyboard_majority(100) == (9, 9, 9)

def test_preview_colors(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "_PATH", str(tmp_path / "s.json"))
    assert state.keyboard_colors([1, 2, 3]) is None
    state.keyboard_set(base=(0, 0, 255), keys={2: (255, 0, 0)})
    assert state.keyboard_colors([1, 2, 3]) == {1: (0, 0, 255), 2: (255, 0, 0), 3: (0, 0, 255)}
    state.keyboard_set(base=(0, 0, 0), keys={5: (1, 2, 3)})
    assert state.keyboard_colors([1, 2, 3]) == {5: (1, 2, 3)}
    state.keyboard_forget()
    assert state.keyboard_colors([1]) is None
