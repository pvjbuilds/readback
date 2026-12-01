---
description: Control automatic speech
allowed-tools: Bash(python3:*)
---
Run `{{PY}} {{READBACK}} on` or `{{PY}} {{READBACK}} off` according to the argument; with no argument run `{{PY}} {{READBACK}} status`. The setting takes effect on the next response. The hook extracts the first and last meaningful lines without a model call, skips short replies, strips visual markup, and renders asynchronously. New speech stops previous playback after rendering.
