# AGENTS.md: installing and running readback

You are an AI coding agent working in the readback repository. readback speaks a
two-line summary of each agent reply aloud, offline. This file tells you how to
install it for the user, change its settings and fix it. Plain commands only;
nothing here needs an API key.

## Install (when the user asks you to)

1. Check the requirements and tell the user about anything missing before you install:
   - `python3 --version` must be 3.9 or newer.
   - `uv --version` must work. If it doesn't, show the user the official
     install command from https://docs.astral.sh/uv/ and let them run it.
   - Linux only: one of `paplay`, `aplay` or `ffplay` must exist.
2. Tell the user the install downloads a 349 MB voice model from GitHub
   (kokoro-onnx release `model-files-v1.0`, checksums in MODELS.md). Continue
   when they agree.
3. Run `python3 install.py`. It is safe to run again. By default it connects
   every agent whose folder exists (`~/.claude`, `~/.codex`). To choose, use
   `--agents claude`, `--agents codex` or `--agents claude,codex`.
4. Run `python3 install.py verify` and report each line to the user.
5. Auto-speak starts off. Ask the user if they want every reply spoken; if yes,
   run `python3 core/readback.py on`.
6. Claude Code loads new hooks and commands in a new session. Codex loads its
   `notify` setting on the next start. Tell the user to restart the agent.

**If the installer says "codex: manual step needed":** the user's Codex config
already has a `notify` program. Don't remove it. Show the user the two steps
the installer printed (save the old program in readback's settings so readback
forwards every notification to it, then point `notify` at readback) and do them
only after the user agrees.

## Change settings

All through `python3 core/readback.py` (run from the repo, or with its full path):

| User says | Run |
|---|---|
| "turn it on / off" | `on` / `off` |
| "say that again" | `again` |
| "stop talking" | `stop` |
| "what voices are there" | `voices` |
| "use voice X" | `voice X` (play a sample first: `echo "Sample line." \| … speak --raw`) |
| "slower / faster" | `speed 1.1` (0.5 to 2.0, default 1.3) |
| "it talks too much after background tasks" | `set wake_quiet_seconds 600` |
| "skip short replies" | `set min_chars 200` |
| "don't read out my status line" | `set skip_lines '["^STATUS:"]'` (regexes; a matching line is dropped) |
| "what's the setup" | `status` |

Voice is a matter of taste: when the user wants a different voice, play two
or three candidates on the same sentence and let them choose.

## Fix it when it stops speaking

1. `python3 install.py verify` to find a missing or broken part.
2. `python3 core/readback.py status` to check that it's enabled and see the last event.
3. Read the end of `~/.readback/state/fires.log`: each hook call is one line
   saying whether it spoke and why not.
4. Run `echo "Testing readback now." | python3 core/readback.py speak --raw`.
   Silence here points to the audio player or the model files, not the hook.
5. Model hash mismatch: delete the file in `models/` and run `python3 install.py` again.

## Uninstall

`python3 install.py uninstall` removes the hooks, commands and skills it added.
`--purge` also deletes `~/.readback` (settings, logs and the voice environment).
The `models/` folder stays in the repo until the user deletes the repo.

## Working on the code

- Tests: `python3 tests/run_all.py`. They never play audio or download anything.
- `core/readback.py` is the engine (pick out the lines, skip repeats, render, play).
  `adapters/` holds one small file per agent. `core/say.py` is the only file
  that knows about Kokoro.
- Hooks must never make the agent fail: catch the error, log it, exit 0.
- Never commit `models/`. The voice environment lives in `~/.readback/venv`, outside
  the repo: espeak-ng fails silently when the environment sits at a long path.
