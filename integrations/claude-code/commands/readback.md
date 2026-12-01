---
description: Speak the last response in two lines
allowed-tools: Bash(python3:*)
---
Read the immediately preceding response. Write two short spoken sentences: first what was done or established, then what the user needs to decide or do. If nothing is waiting, say "Nothing waiting." Do not invent a next step. Keep numbers and names, expand abbreviations, and avoid markup, URLs, paths, emoji and bracket directives. Print both lines first, then run:

```bash
{{PY}} {{READBACK}} speak --raw <<'END_READBACK'
<line 1>
<line 2>
END_READBACK
```

The CLI renders before the chime, detaches playback, and uses the macOS fallback if rendering fails.
