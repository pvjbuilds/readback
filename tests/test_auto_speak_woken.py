"""Seam: claim(..., session, woken) and woken_turn(transcript).
1 Dec 2026: a session woken by automated messages (side-session notes,
reminders) wrote near-identical status replies 40-60 s apart and each was
spoken, so the user heard the same update twice."""
import importlib.util, json, tempfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("auto_speak", Path(__file__).resolve().parent.parent / "adapters/claude_code_stop.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

m.claim = m.rb.claim
# woken turn right after this session spoke -> silent; a human turn still speaks.
d = Path(tempfile.mkdtemp())
assert m.claim("Status A.", d, now=1000, session="s1") is True
assert m.claim("No change. Status B.", d, now=1057, session="s1", woken=True) is False
assert m.claim("Human asked, answer C.", d, now=1060, session="s1") is True
# woken turn long after the last speech -> speaks (real result from a background job).
assert m.claim("Render done.", d, now=1060 + 300 + 1, session="s1", woken=True) is True
# another session's speech does not silence this one.
assert m.claim("Other session.", d, now=5000, session="s2") is True
assert m.claim("Woken s3.", d, now=5010, session="s3", woken=True) is True
# old one-line state file is read without crashing.
d2 = Path(tempfile.mkdtemp()); (d2 / ".claim").write_text("abc 1796099253.1")
assert m.claim("x y z.", d2, now=1) is True

def tx(*recs):
    p = Path(tempfile.mkdtemp()) / "t.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in recs)); return p
human = {"type": "user", "origin": {"kind": "human"}, "message": {"content": "do it"}}
note = {"type": "user", "message": {"content": "<system-reminder>\nThe session ..."}}
task = {"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>"}}
tool = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}}
meta = {"type": "user", "isMeta": True, "message": {"content": "Base directory"}}
reply = {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"}]}}
assert m.woken_turn(tx(human, reply, tool, reply)) is False
assert m.woken_turn(tx(human, reply, note, reply, tool, reply)) is True
assert m.woken_turn(tx(human, reply, task, meta, reply)) is True
assert m.woken_turn(tx(note, reply, human, meta, reply)) is False
print("ok")
