"""Seam: auto_speak.claim(text, state_dir) -> True only for the first caller
of a given spoken text inside the window. Two Stop fires ~0.5 s apart used to
render and play the same summary twice (17 Nov 2026)."""
import importlib.util, sys, tempfile, threading
from pathlib import Path

spec = importlib.util.spec_from_file_location("auto_speak", Path(__file__).resolve().parent.parent / "core/readback.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

d = Path(tempfile.mkdtemp())
assert m.claim("Fixed the hook.\nNext: test it.", d) is True
assert m.claim("Fixed the hook.\nNext: test it.", d) is False      # repeat fire
assert m.claim("A different reply.\nNext: nothing.", d) is True    # new text speaks

# 8 simultaneous fires of one new text: exactly one wins.
d2 = Path(tempfile.mkdtemp()); wins = []
ts = [threading.Thread(target=lambda: wins.append(m.claim("Same text.", d2))) for _ in range(8)]
[t.start() for t in ts]; [t.join() for t in ts]
assert wins.count(True) == 1, wins

# Same text later (outside the window) speaks again, e.g. /speak-again style repeats.
d3 = Path(tempfile.mkdtemp())
assert m.claim("Again.", d3, now=1000) is True
assert m.claim("Again.", d3, now=1029) is False   # inside 30 s
assert m.claim("Again.", d3, now=1031) is True    # window passed
print("ok")
