<p align="center">
  <img src="assets/banner.svg" alt="readback: an AI coding agent's reply, with its first and last lines spoken aloud by an offline voice" width="100%">
</p>

# readback: offline voice summaries for AI coding agents

**readback reads your coding agent's reply out loud, so you can look away while it works.**
After each reply from Claude Code, Codex CLI or any agent that can run a
command, it speaks two lines: what was done, and what's next. The voice is
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), a natural-sounding
text-to-speech (TTS) model running locally on your CPU.

- **Offline and private.** No API key, no cloud TTS, and your agent's output never leaves the machine.
- **Costs no tokens.** readback picks out the first and last lines of the reply instead of asking a model to summarise.
- **Works with several agents.** It includes a Claude Code Stop hook, a Codex CLI `notify` hook and a plain command for every other tool.
- **Runs on macOS, Linux and Windows.** It needs Python 3.9+ and [uv](https://docs.astral.sh/uv/).
- **Stays quiet when it should.** It skips short acknowledgements, never plays the same update twice, and a new reply cuts off the old one so parallel sessions don't talk over each other.

## Install

The easy way: open your coding agent in this folder and say:

> Install readback for me.

The agent follows [AGENTS.md](AGENTS.md). To do it by hand:

```bash
git clone https://github.com/pvjbuilds/readback
cd readback
python3 install.py
```

The installer sets up a Python environment in `~/.readback`, downloads the voice model
(349 MB, pinned and checksum-verified, see [MODELS.md](MODELS.md)), connects
every agent it finds, and plays a short test. Running it again is safe.
`python3 install.py verify` checks your install without changing anything, and
`python3 install.py uninstall` removes it again.

Auto-speak starts **off**. Turn it on:

```bash
python3 core/readback.py on
```

## Use

| In Claude Code | Anywhere (terminal or any agent) | What it does |
|---|---|---|
| `/readback` | `echo "text" \| python3 core/readback.py speak` | Speak a two-line summary now |
| `/readback-again` | `python3 core/readback.py again` | Replay the last summary instantly |
| `/readback-stop` | `python3 core/readback.py stop` | Stop speaking mid-sentence |
| `/readback-auto on` | `python3 core/readback.py on` / `off` | Speak every reply automatically |

In Codex, ask the agent: it reads the bundled `readback` skill and runs the same commands.

## Settings

Change any setting by asking your agent ("make the voice slower", "use a
female British voice"), or set it yourself:

```bash
python3 core/readback.py voices            # list all 54 voices
python3 core/readback.py voice bf_emma     # pick one
python3 core/readback.py speed 1.1         # 0.5 to 2.0, default 1.3
python3 core/readback.py status
```

Settings are stored in `~/.readback/config.json`:

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `false` | Speak every reply automatically |
| `voice` | `bm_george` | Kokoro voice (American and British English, male and female) |
| `speed` | `1.3` | Speaking rate multiplier |
| `min_chars` | `120` | Replies shorter than this stay silent |
| `wake_quiet_seconds` | `300` | A reply the agent wasn't prompted for (a background task finishing, a reminder) stays silent if it spoke this recently |
| `chime` | `true` | Play a short "listen now" chime first (macOS) |

## Other agents and tools

Any tool that can run a command after a reply can use readback. Pipe the reply in:

```bash
python3 /path/to/readback/core/readback.py speak < reply.txt
```

That covers editor agents, CI notifications and your own scripts. Adapters for
more agents are welcome: see `adapters/` for the two included ones.

## How it works

1. The agent finishes a reply and calls readback through its hook.
2. readback strips the parts that read badly aloud (code blocks, tables, links, URLs and emoji) and keeps the first and last lines.
3. Kokoro turns those lines into audio in a background process, so the agent never waits.
4. The system audio player plays it: `afplay` on macOS, `paplay`, `aplay` or `ffplay` on Linux, and `winsound` on Windows.

readback works best when replies **start with the result and end with the
next step**. Many agents can be asked to answer that way in their instructions
file (`CLAUDE.md`, `AGENTS.md`).

## Requirements

- Python 3.9+ to run the hooks, plus [uv](https://docs.astral.sh/uv/), which installs Python 3.12 for the voice engine
- About 400 MB of disk for the model and environment
- macOS, Linux (with PulseAudio or ALSA) or Windows

## FAQ

**Does it send my code anywhere?** No. The voice model runs on your machine, and nothing touches the network after install.

**Does it use my AI subscription or tokens?** No. It reads text the agent already wrote.

**Can I use another voice model?** `core/say.py` is the only file that knows about Kokoro. Swap it for any command that reads text on stdin and writes a WAV.

## Credits

Voice model: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad
(Apache 2.0), packaged for ONNX by
[kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx).

## License

MIT, see [LICENSE](LICENSE). The Kokoro voice model keeps its own Apache 2.0 license.
