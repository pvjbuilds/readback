#!/usr/bin/env python3
"""Kokoro-82M text-to-speech. Reads text on stdin, writes a WAV.

    say.py <voice> <out.wav> [speed]      speed default 1.0
    say.py --list                         print every available voice

Fully offline: loads a local ONNX model, never touches the network.
"""
import os, sys, warnings
warnings.filterwarnings("ignore")
from pathlib import Path
import onnxruntime
from kokoro_onnx import Kokoro
from kokoro_onnx.config import EspeakConfig
import espeakng_loader
from readback import espeak_data_path   # core/ is on sys.path when run as a script
import soundfile as sf

# onnxruntime ships a telemetry uploader thread; if its HTTP reply lands during
# interpreter teardown it locks a destroyed mutex and SIGABRTs ("Python quit
# unexpectedly"), which also skips afplay in the hook's `&&` chain.
onnxruntime.disable_telemetry_events()

ROOT = Path(__file__).resolve().parent.parent   # core/ -> project root
MODELS = ROOT / "models"

k = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"),
           espeak_config=EspeakConfig(data_path=espeak_data_path(espeakng_loader.get_data_path())))

if sys.argv[1] == "--list":
    print(" ".join(sorted(k.get_voices())))
    sys.exit()

voice, out = sys.argv[1], sys.argv[2]
speed = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
text = sys.stdin.read().strip()
if not text:
    sys.exit("no input text")
samples, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
sf.write(out, samples, sr)
os._exit(0)   # WAV is flushed; skip teardown so no native thread can race it
