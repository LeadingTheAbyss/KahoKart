"""Local Indian-Hindi text-to-speech with Piper (open source, MIT, CPU only, no key, no network at run time).

The voice model (hi_IN-rohan-medium, ~60 MB) is downloaded once into data/voices. Piper runs in a small worker
process so the model stays loaded. If Piper or the model is missing, `synthesize` returns None and the browser's
own speech synthesis is used instead. English replies also use the browser voice (Piper has no Indian-English voice).
"""

import contextlib
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Optional

import httpx

ROOT = Path(__file__).resolve().parent.parent
VOICE = Path(os.environ.get("PIPER_VOICE", ROOT / "data" / "voices" / "hi_IN-rohan-medium.onnx"))
CACHE = ROOT / "data" / "voices" / "cache"
_lock = threading.Lock()
_proc: Optional[subprocess.Popen] = None


def _python() -> Optional[str]:
    """A Python that can import piper: this one (Docker) or the local 3.12 venv (backend/.tts-venv)."""
    env = os.environ.get("PIPER_PYTHON")
    if env and Path(env).exists():
        return env
    try:
        import piper  # noqa: F401

        return sys.executable
    except Exception:
        pass
    venv = ROOT / ".tts-venv" / "bin" / "python"
    return str(venv) if venv.exists() else None


def available() -> bool:
    return VOICE.exists() and _python() is not None


def _start() -> Optional[subprocess.Popen]:
    global _proc
    if _proc and _proc.poll() is None:
        return _proc
    py = _python()
    if not py or not VOICE.exists():
        return None
    _proc = subprocess.Popen(
        [py, str(ROOT / "app" / "tts_worker.py"), str(VOICE)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    ready = _proc.stdout.readline().strip()
    if ready != "ready":
        _proc = None
    return _proc


# ---- English / brand words -> Devanagari, so the Hindi voice pronounces them the way people in India say them ----
_LATIN = re.compile(r"[A-Za-z][A-Za-z0-9'&.\-/ ]*[A-Za-z0-9]|[A-Za-z]")
_DEVA = re.compile(r"[\u0900-\u097F]")
TRANSLIT_FILE = ROOT / "data" / "voices" / "translit.json"
_BUILTIN = {
    "zepto": "ज़ेप्टो",
    "blinkit": "ब्लिंकिट",
    "ondc": "ओएनडीसी",
    "add": "ऐड",
    "near": "नियर",
    "tata": "टाटा",
    "aashirvaad": "आशीर्वाद",
    "fortune": "फॉर्च्यून",
    "daawat": "दावत",
    "atta": "आटा",
    "salt": "सॉल्ट",
}
_tl: dict = {}
_tl_lock = threading.Lock()


def _load_tl() -> None:
    global _tl
    if not _tl:
        try:
            _tl = json.loads(TRANSLIT_FILE.read_text(encoding="utf-8"))
        except Exception:
            _tl = {}


def _groq_translit(phrases: list[str]) -> dict:
    key = os.environ.get("GROQ_API_KEY")
    if not key or not phrases:
        return {}
    prompt = (
        "Write each phrase in Devanagari exactly as an Indian speaker would pronounce it in everyday Hinglish "
        "(brand names as spoken in India, e.g. Aashirvaad -> आशीर्वाद, Tata -> टाटा, BestValue -> बेस्ट वैल्यू, "
        "Pillsbury -> पिल्सबरी). Return ONLY a JSON object mapping each input phrase to its Devanagari. "
        "Inputs: " + json.dumps(phrases, ensure_ascii=False)
    )
    body = {
        "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
        "temperature": 0,
        "reasoning_effort": "low",
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    try:
        r = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            json=body,
            headers={"Authorization": f"Bearer {key}"},
            timeout=20,
        )
        r.raise_for_status()
        data = json.loads(r.json()["choices"][0]["message"]["content"])
    except Exception:
        return {}
    return {k: v for k, v in data.items() if isinstance(v, str) and _DEVA.search(v) and k in phrases}


def prewarm(phrases: list[str]) -> None:
    """Transliterate many product names ahead of time (batches), cached in data/voices/translit.json."""
    _load_tl()
    todo = sorted(
        {
            p.strip()
            for p in phrases
            if p and p.strip() and p.strip().lower() not in _tl and p.strip().lower() not in _BUILTIN
        }
    )
    for i in range(0, len(todo), 40):
        got = _groq_translit(todo[i : i + 40])
        with _tl_lock:
            _tl.update({k.lower(): v for k, v in got.items()})
            try:
                TRANSLIT_FILE.parent.mkdir(parents=True, exist_ok=True)
                TRANSLIT_FILE.write_text(json.dumps(_tl, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass


def devanagarize(text: str) -> str:
    runs = {m.group(0).strip() for m in _LATIN.finditer(text)}
    prewarm(list(runs))

    def rep(m: re.Match) -> str:
        k = m.group(0).strip()
        return _tl.get(k.lower()) or _BUILTIN.get(k.lower()) or m.group(0)

    return _LATIN.sub(rep, text)


def _clean(text: str) -> str:
    text = re.sub(r"[“”\"*_#`]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def synthesize(text: str) -> Optional[Path]:
    """-> path of a WAV for this text (cached), or None when local TTS is unavailable."""
    text = _clean(devanagarize(_clean(text)))
    if not text or len(text) > 1500:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / (hashlib.sha1(f"{VOICE.name}|{text}".encode()).hexdigest() + ".wav")
    if out.exists():
        return out
    with _lock:
        p = _start()
        if not p:
            return None
        try:
            p.stdin.write(json.dumps({"text": text, "out": str(out)}) + "\n")
            p.stdin.flush()
            ok = p.stdout.readline().strip() == "ok"
        except Exception:
            ok = False
            with contextlib.suppress(Exception):
                p.kill()
    return out if ok and out.exists() else None
