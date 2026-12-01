#!/usr/bin/env python3
from __future__ import annotations
from contextlib import closing
import json, os, sqlite3, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import readback as rb
CODEX_ROOT = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))

def verified_final(payload, wait_seconds=1.0):
    """Require the matching, latest completed turn and explicit final_answer phase.

    notify's last-assistant-message has no phase and can contain commentary.
    Query the local history read-only, failing silent if it cannot prove finality.
    Allow a short projection-flush delay, never treating elapsed time as proof.
    """
    thread, turn = payload.get("thread-id"), payload.get("turn-id")
    text = payload.get("last-assistant-message")
    if not all(isinstance(v, str) and v.strip() for v in (thread, turn, text)):
        return None, "missing_final_metadata"
    deadline = time.monotonic() + wait_seconds
    reason = "unverified_final"
    while True:
        for database in sorted(CODEX_ROOT.glob("thread_history_*.sqlite"), reverse=True):
            try:
                with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
                    latest_turn = db.execute(
                        "SELECT turn_id FROM thread_turns WHERE thread_id=? "
                        "ORDER BY rollout_ordinal DESC LIMIT 1", (thread,)).fetchone()
                    if latest_turn and latest_turn[0] != turn:
                        return None, "superseded_turn"
                    row = db.execute(
                        "SELECT t.status,i.item_json,u.item_json FROM thread_turns t "
                        "LEFT JOIN thread_items i ON i.thread_id=t.thread_id "
                        "AND i.turn_id=t.turn_id AND i.item_id=t.final_agent_item_id "
                        "LEFT JOIN thread_turns r ON r.thread_id=t.thread_id "
                        "AND r.turn_id=t.root_turn_id "
                        "LEFT JOIN thread_items u ON u.thread_id=t.thread_id "
                        "AND u.turn_id=CASE WHEN t.first_user_item_id IS NULL "
                        "THEN r.turn_id ELSE t.turn_id END "
                        "AND u.item_id=COALESCE(t.first_user_item_id,r.first_user_item_id) "
                        "WHERE t.thread_id=? AND t.turn_id=?", (thread, turn)).fetchone()
                if not row:
                    continue
                # Realtime hands a backend turn to us in a structured user
                # envelope; its frontend already owns the spoken response.
                # Check this turn (or its explicit root for continuations), never unrelated turns
                # or final-answer wording (e.g. COMPLETE is not a voice flag).
                if not row[2]:
                    reason = "missing_user_item"
                    continue
                user_item = json.loads(row[2])
                if user_item.get("type") != "userMessage":
                    return None, "unverified_user_item"
                if any(part.get("type") == "text"
                       and isinstance(part.get("text"), str)
                       and part["text"].lstrip().startswith("<realtime_delegation>")
                       and part["text"].rstrip().endswith("</realtime_delegation>")
                       for part in user_item.get("content", []) if isinstance(part, dict)):
                    return None, "realtime_voice_turn"
                if row[0] in ("failed", "interrupted"):
                    return None, "unfinished_turn"
                if row[0] != "completed":
                    reason = "turn_in_progress"
                    continue
                if not row[1]:
                    reason = "missing_final_item"
                    continue
                item = json.loads(row[1])
                if item.get("type") != "agentMessage" or item.get("phase") != "final_answer":
                    return None, "not_final_answer"
                final_text = item.get("text")
                if not isinstance(final_text, str) or final_text.strip() != text.strip():
                    return None, "not_matching_final_answer"
                return final_text, "verified_final_answer"
            except (OSError, sqlite3.Error, ValueError, TypeError):
                reason = "history_unavailable"
        if time.monotonic() >= deadline:
            return None, reason
        time.sleep(0.1)



def main():
    raw = sys.argv[1]; cfg = rb.load_config()
    if cfg['codex_forward_notify']:
        try: subprocess.Popen(cfg['codex_forward_notify'] + [raw], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **rb.detached())
        except Exception as exc: rb.log('codex', '', 'forward_error:' + type(exc).__name__)
    payload = json.loads(raw)
    if payload.get('type') != 'agent-turn-complete' or not cfg['enabled']: return
    session = payload.get('thread-id', ''); turn = payload.get('turn-id', '')
    text = payload.get('last-assistant-message', '')
    if list(CODEX_ROOT.glob('thread_history_*.sqlite')):
        text, reason = verified_final(payload)
        if text is None: rb.log('codex', session, reason); return
    spoken = rb.extract(text, cfg)
    if not spoken: rb.log('codex', session, 'empty'); return
    with rb.locked(rb.state() / 'codex-turns.lock'):
        path = rb.state() / 'codex-turns.json'
        try:
            seen = json.loads(path.read_text())
            if not isinstance(seen, list): seen = []
        except (OSError, ValueError): seen = []
        key = str(session) + ':' + str(turn)
        if key in seen: rb.log('codex', session, 'seen'); return
        if not rb.claim(spoken, rb.state(), session=session, cfg=cfg): rb.log('codex', session, 'duplicate'); return
        rb.speak(spoken, cfg)
        path.write_text(json.dumps((seen + [key])[-512:]))
        rb.log('codex', session, 'spoken')

if __name__ == '__main__':
    try: main()
    except Exception as exc:
        try: rb.log('codex', '', 'error:' + type(exc).__name__)
        except Exception: pass
