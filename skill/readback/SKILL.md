---
name: readback
description: "Spoken summaries for this agent: change the voice or speed, turn auto-speak on or off, fix it when it stops speaking, or install readback on a new machine."
---

Run `{{PY}} {{READBACK}} status` to inspect settings and the last event.
Use `on`, `off`, `again`, or `stop` to control playback.
Use `voice [name]`, `voices`, `speed [0.5–2.0]`, or `set <key> <value>` to configure it.
Pipe text to `{{PY}} {{READBACK}} speak`, or add `--raw` for already prepared speech.
Audition before switching voices. Male voices include am_adam, am_echo, am_eric, am_fenrir, am_liam, am_michael, am_onyx, am_puck, am_santa, bm_daniel, bm_fable, bm_george and bm_lewis; `voices` lists all voices.
The readback repo is the folder that contains `core/` in {{READBACK}}. Its `AGENTS.md` is the full guide (install, settings, fixes).
To diagnose: `python3 install.py verify` in the repo, then read the end of `~/.readback/state/fires.log` (one line per hook call: spoken, or why not).
When it talks too often after background tasks: `set wake_quiet_seconds 600`. To skip more short replies: `set min_chars 200`.
Avoid bracket directives: they are read aloud. Render before chime. Keep leading digits in extracted text. Never commit models.
Readback works best when replies start with the result and end with the next step.
