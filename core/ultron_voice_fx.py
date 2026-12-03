"""
core/ultron_voice_fx.py — Studio-clean, heavy, dominating Ultron vocal DSP
(24 kHz mono 16-bit PCM, pure NumPy, exact 1.00x speaking tempo).

Why this sounds deeply heavy AND razor-sharp/dominating (zero roughness):
  1. Gap-free, phase-coherent time-domain WSOLA (-3.2 semitones, Catmull-Rom
     cubic resampling, 50% COLA Hann overlap, normalized cross-correlation
     pitch alignment) — zero mid-word zero-padding, zero STFT metallic fuzz.
  2. Linear-phase studio parametric EQ (129-tap FIR derived from exact RBJ
     biquad responses):
       • 55 Hz high-pass (clears muddy speaker rumble)
       • 115 Hz +7.5 dB chest bass boost (deep, booming weight)
       • 320 Hz -2.5 dB mud cut (removes boxy/muffled roughness)
       • 3200 Hz +5.5 dB presence boost (razor-sharp dominating pronunciation)
       • 6500 Hz +2.5 dB crisp air shelf (clean consonant diction)
  3. Smooth RMS broadcast compressor + soft-knee safety limiter (only above
     0.90) for upfront, commanding, cinema-grade clarity.
  4. Whisper-subtle (6%) vibranium micro-ambience (7.5 ms + 13 ms) — adds
     sleek presence without ever blurring consonants.
"""
from __future__ import annotations

import threading
import numpy as np


class UltronVoiceFX:
    """Stateful, gap-free studio Ultron vocal processor."""

    def __init__(
        self,
        sample_rate: int = 24_000,
        pitch_semitones: float = -3.2,
        bass_db: float = 7.5,
        mud_cut_db: float = -2.5,
        presence_db: float = 5.5,
        air_db: float = 2.5,
        metallic_mix: float = 0.06,
    ) -> None:
        self.sr = int(sample_rate)
        self.pitch_ratio = float(2.0 ** (pitch_semitones / 12.0))  # ~0.831 (-3.2 st)
        self.metallic_mix = float(metallic_mix)

        # Phase-coherent WSOLA parameters (32 ms window, 16 ms hop -> exact 50% COLA)
        self.hop = max(128, int(round(self.sr * 0.016)))
        self.win_len = self.hop * 2
        self.read_len = max(128, int(round(self.win_len * self.pitch_ratio)))
        self.search_rad = max(32, int(round(self.sr * 0.0055)))

        n = np.arange(self.win_len, dtype=np.float32)
        self._win = 0.5 * (1.0 - np.cos(2.0 * np.pi * n / self.win_len))

        # Cubic Catmull-Rom interpolation table (read_len -> win_len)
        t = np.linspace(0.0, self.read_len - 1.0, self.win_len, dtype=np.float32)
        i1 = np.floor(t).astype(np.int32)
        f = t - i1
        self._ci0 = np.clip(i1 - 1, 0, self.read_len - 1)
        self._ci1 = np.clip(i1,     0, self.read_len - 1)
        self._ci2 = np.clip(i1 + 1, 0, self.read_len - 1)
        self._ci3 = np.clip(i1 + 2, 0, self.read_len - 1)
        f2 = f * f
        f3 = f2 * f
        self._cw0 = -0.5 * f3 + f2 - 0.5 * f
        self._cw1 =  1.5 * f3 - 2.5 * f2 + 1.0
        self._cw2 = -1.5 * f3 + 2.0 * f2 + 0.5 * f
        self._cw3 =  0.5 * f3 - 0.5 * f

        # Fast 2-stage search offsets (step=4 decimated-by-2 coarse, then ±2 fine)
        self._coarse_offs = np.arange(-self.search_rad, self.search_rad + 1, 4, dtype=np.int32)
        self._match_len = min(self.hop, 192)
        self._coarse_tpl_idx = np.arange(0, self._match_len, 2, dtype=np.int32)

        # Studio parametric EQ FIR (linear phase, zero ringing)
        self._fir_len = 129
        self._eq_fir = self._design_studio_eq_fir(
            self._fir_len, self.sr, bass_db, mud_cut_db, presence_db, air_db
        )
        self._eq_hist = np.zeros(self._fir_len - 1, dtype=np.float32)

        # Streaming state
        self._in_buf = np.zeros(self.search_rad, dtype=np.float32)
        self._ola_tail = np.zeros(self.hop, dtype=np.float32)
        self._ref_seg = np.zeros(self._match_len, dtype=np.float32)
        self._have_ref = False
        self._env_rms = 0.05

        # Subtle metallic micro-chamber (7.5 ms + 13.0 ms)
        self._d1 = max(16, int(round(self.sr * 0.0075)))
        self._d2 = max(32, int(round(self.sr * 0.0130)))
        self._delay_line = np.zeros(self._d2 + 8, dtype=np.float32)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Reset streaming state cleanly between turns or on interrupt (thread-safe)."""
        with self._lock:
            self._in_buf = np.zeros(self.search_rad, dtype=np.float32)
            self._ola_tail.fill(0.0)
            self._ref_seg.fill(0.0)
            self._have_ref = False
            self._eq_hist.fill(0.0)
            self._env_rms = 0.05
            self._delay_line.fill(0.0)

    @staticmethod
    def _biquad_mag(freqs: np.ndarray, sr: float, kind: str, f0: float, db: float, q: float) -> np.ndarray:
        w0 = 2.0 * np.pi * f0 / sr
        A = 10.0 ** (db / 40.0)
        cos_w0 = np.cos(w0)
        sin_w0 = np.sin(w0)
        alpha = sin_w0 / (2.0 * q)

        if kind == "peak":
            b0, b1, b2 = 1.0 + alpha * A, -2.0 * cos_w0, 1.0 - alpha * A
            a0, a1, a2 = 1.0 + alpha / A, -2.0 * cos_w0, 1.0 - alpha / A
        elif kind == "highpass":
            b0, b1, b2 = (1.0 + cos_w0) / 2.0, -(1.0 + cos_w0), (1.0 + cos_w0) / 2.0
            a0, a1, a2 = 1.0 + alpha, -2.0 * cos_w0, 1.0 - alpha
        elif kind == "highshelf":
            sq = 2.0 * np.sqrt(A) * alpha
            b0 = A * ((A + 1.0) + (A - 1.0) * cos_w0 + sq)
            b1 = -2.0 * A * ((A - 1.0) + (A + 1.0) * cos_w0)
            b2 = A * ((A + 1.0) + (A - 1.0) * cos_w0 - sq)
            a0 = (A + 1.0) - (A - 1.0) * cos_w0 + sq
            a1 = 2.0 * ((A - 1.0) - (A + 1.0) * cos_w0)
            a2 = (A + 1.0) - (A - 1.0) * cos_w0 - sq
        else:
            return np.ones_like(freqs, dtype=np.float32)

        z1 = np.exp(-1j * 2.0 * np.pi * freqs / sr)
        z2 = z1 * z1
        H = (b0 + b1 * z1 + b2 * z2) / (a0 + a1 * z1 + a2 * z2)
        return np.abs(H).astype(np.float32)

    @classmethod
    def _design_studio_eq_fir(
        cls, n_taps: int, sr: float, bass_db: float, mud_cut_db: float,
        presence_db: float, air_db: float
    ) -> np.ndarray:
        n_fft = 1024
        freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
        mag = (
            cls._biquad_mag(freqs, sr, "highpass", 55.0, 0.0, 0.707)
            * cls._biquad_mag(freqs, sr, "peak", 115.0, bass_db, 0.85)
            * cls._biquad_mag(freqs, sr, "peak", 320.0, mud_cut_db, 1.10)
            * cls._biquad_mag(freqs, sr, "peak", 3200.0, presence_db, 0.95)
            * cls._biquad_mag(freqs, sr, "highshelf", 6500.0, air_db, 0.707)
        )
        ir = np.fft.fftshift(np.fft.irfft(mag, n=n_fft))
        mid = n_fft // 2
        half = n_taps // 2
        kernel = ir[mid - half : mid + half + 1].astype(np.float32)
        return kernel * np.hanning(n_taps).astype(np.float32)

    def _cubic_resample(self, seg: np.ndarray) -> np.ndarray:
        return (
            seg[self._ci0] * self._cw0
            + seg[self._ci1] * self._cw1
            + seg[self._ci2] * self._cw2
            + seg[self._ci3] * self._cw3
        )

    def _wsola_stream(self, x: np.ndarray) -> np.ndarray:
        """Continuous gap-free WSOLA pitch shift (zero padding, zero clicks)."""
        if x.size == 0:
            return x
        buf = np.concatenate([self._in_buf, x])
        hop = self.hop
        rlen = self.read_len
        srad = self.search_rad
        mlen = self._match_len
        out_hops: list[np.ndarray] = []
        pos = srad

        while pos + srad + rlen <= buf.size:
            best_off = 0
            if self._have_ref:
                ref_c = self._ref_seg[::2]
                ref_norm_c = float(np.dot(ref_c, ref_c))
                if ref_norm_c > 1e-6:
                    starts = pos + self._coarse_offs
                    idx = starts[:, None] + self._coarse_tpl_idx[None, :]
                    cands = buf[idx]
                    dots = cands @ ref_c
                    norms = np.sqrt(np.sum(cands * cands, axis=1) * ref_norm_c) + 1e-8
                    best_off = int(self._coarse_offs[int(np.argmax(dots / norms))])

                    # Full-resolution fine refinement ±2 samples around coarse peak
                    ref_f = self._ref_seg
                    ref_norm_f = float(np.dot(ref_f, ref_f)) + 1e-8
                    best_sc = -2.0
                    best_fine = best_off
                    for delta in (-2, -1, 0, 1, 2):
                        co = best_off + delta
                        if -srad <= co <= srad:
                            st = pos + co
                            c = buf[st : st + mlen]
                            sc = float(np.dot(c, ref_f)) / (float(np.sqrt(np.dot(c, c) * ref_norm_f)) + 1e-8)
                            if sc > best_sc:
                                best_sc = sc
                                best_fine = co
                    best_off = best_fine

            start = pos + best_off
            seg = buf[start : start + rlen]
            win_grain = self._cubic_resample(seg) * self._win

            out_hops.append(self._ola_tail + win_grain[:hop])
            self._ola_tail = win_grain[hop:].copy()

            cont_start = start + int(round(hop * self.pitch_ratio))
            if cont_start + mlen <= buf.size:
                self._ref_seg[:] = buf[cont_start : cont_start + mlen]
                self._have_ref = True
            else:
                self._have_ref = False

            pos += hop

        self._in_buf = buf[pos - srad :].copy()
        return np.concatenate(out_hops) if out_hops else np.zeros(0, dtype=np.float32)

    def _apply_eq_and_comp(self, y: np.ndarray) -> np.ndarray:
        if y.size == 0:
            return y
        # 1. Studio linear-phase EQ (massive chest bass + mud cut + crisp dominating presence)
        ext = np.concatenate([self._eq_hist, y])
        eq_out = np.convolve(ext, self._eq_fir, mode="valid").astype(np.float32)
        self._eq_hist = ext[-(self._fir_len - 1) :].copy()

        # 2. Subtle sleek vibranium micro-ambience (6% — never blurs consonants)
        if self.metallic_mix > 0.0:
            dext = np.concatenate([self._delay_line, eq_out])
            d1 = dext[self._delay_line.size - self._d1 : dext.size - self._d1]
            d2 = dext[self._delay_line.size - self._d2 : dext.size - self._d2]
            self._delay_line = dext[-self._delay_line.size :].copy()
            eq_out = eq_out + self.metallic_mix * (0.65 * d1 + 0.35 * d2)

        # 3. Smooth broadcast vocal compressor (dominant upfront clarity, zero harshness)
        blk = 96
        n = eq_out.size
        out = np.empty_like(eq_out)
        env = self._env_rms
        thresh = 0.14
        ratio = 3.2
        makeup = 1.48
        for i in range(0, n, blk):
            seg = eq_out[i : i + blk]
            rms = float(np.sqrt(np.mean(seg * seg) + 1e-8))
            coeff = 0.45 if rms > env else 0.12
            env = env + coeff * (rms - env)
            gain = (thresh * ((env / thresh) ** (1.0 / ratio))) / max(env, 1e-6) if env > thresh else 1.0
            out[i : i + blk] = seg * (gain * makeup)
        self._env_rms = env

        # 4. Soft-knee safety limiter (engages only > 0.90)
        over = np.abs(out) > 0.90
        if np.any(over):
            s = np.sign(out[over])
            excess = np.abs(out[over]) - 0.90
            out[over] = s * (0.90 + 0.08 * np.tanh(excess / 0.08))
        return out

    def process_pcm16(self, pcm: bytes) -> bytes:
        """Process streaming 16-bit mono PCM chunk cleanly with zero mid-word gaps."""
        if not pcm:
            return b""
        if len(pcm) % 2:
            pcm = pcm[:-1]
        if not pcm:
            return b""
        x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        with self._lock:
            y = self._wsola_stream(x)
            if y.size == 0:
                return b""
            y = self._apply_eq_and_comp(y)
        return (np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()

    def flush_pcm16(self) -> bytes:
        """Flush the final ~25 ms tail cleanly at end of speech so no syllable clips."""
        pad = np.zeros(self.read_len + self.search_rad, dtype=np.float32)
        with self._lock:
            y = self._wsola_stream(pad)
            if y.size == 0:
                return b""
            y = self._apply_eq_and_comp(y)
        return (np.clip(y, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


_default_fx: UltronVoiceFX | None = None


def process_ultron_pcm(pcm: bytes, sample_rate: int = 24_000, reset: bool = False) -> bytes:
    """One-shot helper (used for welcome greeting): processes + flushes tail cleanly."""
    global _default_fx
    if _default_fx is None or _default_fx.sr != int(sample_rate):
        _default_fx = UltronVoiceFX(sample_rate=sample_rate)
    elif reset:
        _default_fx.reset()
    body = _default_fx.process_pcm16(pcm)
    tail = _default_fx.flush_pcm16()
    return body + tail
