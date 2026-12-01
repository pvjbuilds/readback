#!/usr/bin/env python3
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import readback as rb

def woken_turn(transcript: Path) -> bool:
    """True when the prompt that started this turn did not come from the user
    (side-session note, reminder, task notification, cross-session message)."""
    try:
        lines = transcript.read_text(errors="replace").splitlines()
    except OSError:
        return False
    for raw in reversed(lines):
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
            continue
        c = rec.get("message", {}).get("content")
        if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
            continue
        return (rec.get("origin") or {}).get("kind") != "human"
    return False


def last_assistant_text(transcript: Path) -> str:
    """Walk backwards for the newest assistant turn that has real prose."""
    try:
        lines = transcript.read_text(errors="replace").splitlines()
    except OSError:
        return ""
    for raw in reversed(lines):
        try:
            rec = json.loads(raw)
        except ValueError:
            continue
        if rec.get("type") != "assistant" or rec.get("isSidechain"):
            continue
        content = rec.get("message", {}).get("content", [])
        if isinstance(content, str):
            return content
        parts = [c.get("text", "") for c in content
                 if isinstance(c, dict) and c.get("type") == "text"]
        text = "\n".join(p for p in parts if p.strip())
        if text.strip():
            return text
    return ""



def main():
    cfg = rb.load_config()
    if not cfg['enabled']: return
    payload = json.load(sys.stdin)
    if payload.get('stop_hook_active') or not payload.get('transcript_path'): return
    transcript = Path(payload['transcript_path']).expanduser()
    session = payload.get('session_id', '')
    spoken = rb.extract(last_assistant_text(transcript), cfg)
    if not spoken: rb.log('claude-code', session, 'empty'); return
    won = rb.claim(spoken, rb.state(), session=session, woken=woken_turn(transcript), cfg=cfg)
    rb.log('claude-code', session, 'spoken' if won else 'duplicate')
    if won: rb.speak(spoken, cfg)

if __name__ == '__main__':
    try: main()
    except Exception as exc:
        try: rb.log('claude-code', '', 'error:' + type(exc).__name__)
        except Exception: pass
