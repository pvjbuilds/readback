# Model provenance

The weights are **deliberately not in this repo.** `kokoro-v1.0.onnx` is 321 MB,
past GitHub's 100 MB per-file limit, and model binaries do not belong in git
regardless. This file is the reference point that makes a restore reproducible:
`setup.sh` fetches these exact artefacts, and the checksums below prove you got
what this project was built and tested against.

## Kokoro-82M

| | |
|---|---|
| Model | [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) |
| Licence | Apache 2.0 |
| Parameters | 82 M |
| Runtime | ONNX via `kokoro-onnx==0.4.7`, CPU only — no GPU, no network |
| Voices | 54, English (US + UK), male and female |

## Exact artefacts

Both come from the `model-files-v1.0` release of
[`thewh1teagle/kokoro-onnx`](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0),
which is the ONNX packaging of the upstream weights. The release tag is pinned in
`setup.sh` — never point it at `latest`.

| File | Size | SHA-256 |
|---|---|---|
| `kokoro-v1.0.onnx` | 325,532,387 B (321 MB) | `7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5` |
| `voices-v1.0.bin` | 28,214,398 B (27 MB) | `bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d` |

Verify after any download:

```bash
cd models
shasum -a 256 kokoro-v1.0.onnx voices-v1.0.bin
```

A mismatch means the release was re-cut or the download truncated. Do not use a
model whose hash does not match — re-download and check again.

## Python dependency

`kokoro-onnx==0.4.7` — pinned. Audited 2026-09-09 before install: the wheel was
downloaded and unpacked *before* installing, five small Python files, **zero**
dangerous patterns (no `eval`, `exec`, `os.system`, `shell=True`, `sudo`),
**zero** credential handling, three outbound domains all in comments. Nothing
touches the network at inference time.

Re-audit if the pin is ever bumped — a one-time audit does not cover a new
version.
