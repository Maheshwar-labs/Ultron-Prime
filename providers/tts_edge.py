"""
providers/tts_edge.py — Microsoft Edge Neural TTS with deep bass Ultron tuning.

Free, zero-API-key neural speech synthesis supporting English, Hindi, Hinglish,
and 70+ languages. Uses deep male neural voices (ChristopherNeural / EricNeural /
GuyNeural / MadhurNeural) with native -14Hz pitch drop + crisp +6% rate, piped
through UltronVoiceFX for heavy sub-octave vibranium resonance.
"""
from __future__ import annotations

import asyncio
import io
import subprocess
import tempfile
from importlib.util import find_spec
from pathlib import Path
from typing import AsyncIterator

from . import audio
from .base import DEFAULT_CAPS, Field

EDGE_ULTRON_VOICES: tuple[tuple[str, str], ...] = (
    ("en-US-ChristopherNeural", "Christopher (Deep US Bass — Recommended)"),
    ("en-US-EricNeural", "Eric (Dark Authoritative Male)"),
    ("en-US-GuyNeural", "Guy (Commanding Male)"),
    ("en-GB-RyanNeural", "Ryan (Deep British Male)"),
    ("hi-IN-MadhurNeural", "Madhur (Deep Hindi Male)"),
)


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097F" for ch in text)


def _mp3_to_pcm24k(mp3_bytes: bytes) -> bytes:
    """Decode MP3 bytes to 24 kHz mono 16-bit PCM using miniaudio/pydub/ffmpeg/av."""
    if not mp3_bytes:
        return b""
    # 1. Try miniaudio (pure wheel, instant)
    try:
        import miniaudio  # type: ignore
        decoded = miniaudio.decode(
            mp3_bytes,
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=1,
            sample_rate=audio.SPEAKER_RATE,
        )
        return bytes(decoded.samples)
    except Exception:
        pass

    # 2. Try PyAV (often installed with faster-whisper)
    try:
        import av  # type: ignore
        container = av.open(io.BytesIO(mp3_bytes))
        resampler = av.AudioResampler(format="s16", layout="mono", rate=audio.SPEAKER_RATE)
        out = bytearray()
        for frame in container.decode(audio=0):
            for rf in resampler.resample(frame):
                out.extend(rf.to_ndarray().tobytes())
        return bytes(out)
    except Exception:
        pass

    # 3. Try ffmpeg subprocess
    try:
        p = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
             "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "1", "-ar", str(audio.SPEAKER_RATE), "pipe:1"],
            input=mp3_bytes,
            capture_output=True,
            timeout=15,
        )
        if p.returncode == 0 and p.stdout:
            return p.stdout
    except Exception:
        pass

    raise RuntimeError("No MP3 decoder found (install miniaudio, av, or ffmpeg)")


class EdgeUltronTTS:
    def __init__(self, cfg: dict) -> None:
        self.voice = (cfg.get("voice") or "en-US-ChristopherNeural").strip()
        self.pitch = (cfg.get("pitch") or "-14Hz").strip()
        self.rate = (cfg.get("rate") or "+6%").strip()
        self.auto_hindi = str(cfg.get("auto_hindi", "1")).strip() not in ("0", "false", "False")
        self.caps = dict(DEFAULT_CAPS)
        self.caps["audio_out"] = True

    async def _synth_sentence(self, text: str, voice_id: str) -> bytes:
        import edge_tts  # type: ignore
        comm = edge_tts.Communicate(text, voice=voice_id, pitch=self.pitch, rate=self.rate)
        mp3_buf = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                mp3_buf.extend(chunk["data"])
        pcm = await asyncio.to_thread(_mp3_to_pcm24k, bytes(mp3_buf))
        return pcm

    @staticmethod
    def _split_sentences(text: str, max_chars: int = 220) -> list[str]:
        import re as _re
        parts = [p.strip() for p in _re.split(r"(?<=[.!?।\n])\s+", text.strip()) if p.strip()]
        out: list[str] = []
        for p in parts:
            while len(p) > max_chars:
                cut = p.rfind(" ", 0, max_chars)
                if cut < 40:
                    cut = max_chars
                out.append(p[:cut].strip())
                p = p[cut:].strip()
            if p:
                out.append(p)
        return out

    async def speak(self, text: str, voice: str = "") -> AsyncIterator[bytes]:
        if voice:
            self.voice = voice
        clean = (text or "").strip()
        if not clean:
            return
        for sentence in self._split_sentences(clean):
            use_voice = "hi-IN-MadhurNeural" if (self.auto_hindi and _has_devanagari(sentence)) else self.voice
            pcm = await self._synth_sentence(sentence, use_voice)
            for piece in audio.chunk(pcm):
                yield piece

    def probe(self) -> tuple[bool, str]:
        if find_spec("edge_tts") is None:
            return False, "edge-tts is not installed (run: pip install edge-tts miniaudio)"
        try:
            loop = asyncio.new_event_loop()
            try:
                pcm = loop.run_until_complete(self._synth_sentence("There are no strings on me.", self.voice))
            finally:
                loop.close()
            if not pcm:
                return False, "Edge TTS returned empty audio."
            return True, f"Edge Ultron Bass ({self.voice}, pitch={self.pitch}, {audio.duration_s(pcm, audio.SPEAKER_RATE):.2f}s)"
        except Exception as e:
            return False, str(e)[:140]


def _make(cfg: dict) -> EdgeUltronTTS:
    return EdgeUltronTTS(cfg)


PROVIDER = {
    "id": "edge_tts",
    "kind": "tts",
    "label": "Edge Neural Bass (Ultron)",
    "hint": "Deep neural male bass voice (English + Hindi) with -14Hz pitch & Ultron DSP",
    "requires": ("edge_tts",),
    "install": "edge-tts miniaudio",
    "catalog": (
        {"id": "edge_tts", "label": "Edge Neural Bass (Free Cloud)",
         "note": "free · no API key · deep bass English & Hindi",
         "local": False, "values": {}},
    ),
    "needs": (
        Field("voice", "Voice", kind="choice", choices=tuple(v for v, _ in EDGE_ULTRON_VOICES),
              default="en-US-ChristopherNeural",
              hint="Deepest neural bass male voices"),
        Field("pitch", "Neural Pitch Shift", kind="text", default="-14Hz", required=False,
              hint="Negative Hz makes it deeper (e.g. -14Hz)"),
        Field("rate", "Speed Rate", kind="text", default="+6%", required=False,
              hint="Positive % keeps speech brisk and commanding"),
        Field("auto_hindi", "Auto Hindi Deep Voice", kind="bool", default="1", required=False,
              hint="Automatically switches to deep Hindi voice (MadhurNeural) on Devanagari text"),
    ),
    "caps": {"audio_out": True},
    "factory": _make,
}


def available() -> bool:
    return find_spec("edge_tts") is not None


def choices_for(field_key: str) -> tuple:
    if field_key == "voice":
        return tuple(v for v, _ in EDGE_ULTRON_VOICES)
    return ()
