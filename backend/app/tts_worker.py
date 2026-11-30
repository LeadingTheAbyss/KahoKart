"""Piper worker: runs under a Python that has `piper-tts` installed. Reads one JSON per line on stdin
({"text": ..., "out": path}), writes a WAV, prints "ok" (or "err <msg>"). The model stays loaded between lines."""

import json
import sys
import wave

from piper import PiperVoice

voice = PiperVoice.load(sys.argv[1])
print("ready", flush=True)
for line in sys.stdin:
    try:
        req = json.loads(line)
        with wave.open(req["out"], "wb") as w:
            voice.synthesize_wav(req["text"], w)
        print("ok", flush=True)
    except Exception as e:  # keep the worker alive
        print(f"err {e}", flush=True)
