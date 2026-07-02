"""TTS Engine wrapper with lazy loading for CosyVoice3.

Incorporates all optimizations discovered during testing:
- Auto-resamples reference audio to 24kHz (model requirement)
- Cross-lingual mode as default (avoids repeating issue)
- max_tokens capped at 500
- Whisper model symlink fix
- Better error handling
"""

import io
import time
import base64
import logging
import os
from pathlib import Path
from typing import Optional, Generator

import numpy as np
import soundfile as sf
from scipy import signal as scipy_signal
import mlx.core as mx
from mlx_audio.tts.utils import load_model
from mlx_audio.tts.models.base import GenerationResult

from app.config import settings

logger = logging.getLogger(__name__)

# Target sample rate for the model
MODEL_SR = 24000


def _ensure_whisper_symlink():
    """Ensure Whisper model has 'weights.safetensors' symlink for compatibility."""
    cache_dir = Path.home() / ".cache" / "huggingface" / "hub"
    for d in cache_dir.glob("models--mlx-community--whisper*"):
        for snap in d.glob("snapshots/*/"):
            model_file = snap / "model.safetensors"
            weights_file = snap / "weights.safetensors"
            if model_file.exists() and not weights_file.exists():
                weights_file.symlink_to("model.safetensors")
                logger.info(f"Created symlink: {weights_file} -> model.safetensors")


class TTSEngine:
    """Lazy-loaded CosyVoice3 TTS engine with auto-resampling."""

    def __init__(self):
        self._model = None
        self._load_time = 0.0

    @property
    def model(self):
        if self._model is None:
            self._load()
        return self._model

    def _load(self):
        """Load the model (lazy)."""
        _ensure_whisper_symlink()
        t0 = time.time()
        logger.info(f"Loading model {settings.model_name}...")
        self._model = load_model(settings.model_name)
        self._load_time = time.time() - t0
        logger.info(f"Model loaded in {self._load_time:.1f}s")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def sample_rate(self) -> int:
        if self._model is None:
            return settings.sample_rate
        return getattr(self._model, "sample_rate", settings.sample_rate)

    def prewarm(self):
        """Pre-warm model on startup."""
        _ = self.model
        return self._load_time

    @staticmethod
    def _resample_to_24k(wav: np.ndarray, orig_sr: int) -> np.ndarray:
        """Resample audio to 24kHz (model requirement)."""
        if orig_sr == MODEL_SR:
            return wav.astype(np.float32)
        new_len = int(len(wav) * MODEL_SR / orig_sr)
        resampled = scipy_signal.resample(wav, new_len)
        return resampled.astype(np.float32)

    @staticmethod
    def _normalize(wav: np.ndarray) -> np.ndarray:
        """Normalize audio to [-0.95, 0.95] range."""
        peak = np.max(np.abs(wav))
        if peak > 0:
            wav = wav / peak * 0.95
        return wav

    def _wav_bytes_to_mx(self, wav_bytes: bytes) -> mx.array:
        """Convert WAV bytes to properly resampled mx.array (24kHz)."""
        wav, sr = sf.read(io.BytesIO(wav_bytes))
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        wav = self._resample_to_24k(wav, sr)
        wav = self._normalize(wav)
        return mx.array(wav)

    @staticmethod
    def _parse_duration(dur) -> float:
        """Parse duration from various formats to float seconds."""
        if isinstance(dur, (int, float)):
            return float(dur)
        if isinstance(dur, str):
            parts = dur.split(":")
            if len(parts) == 2:
                try:
                    return float(parts[0]) * 60 + float(parts[1])
                except ValueError:
                    pass
            elif len(parts) == 1:
                try:
                    return float(parts[0])
                except ValueError:
                    pass
        return 0.0

    def _result_to_wav_b64(self, result: GenerationResult) -> tuple[str, float, float]:
        """Convert GenerationResult to base64 WAV."""
        audio_np = np.array(result.audio)
        audio_np = self._normalize(audio_np)

        sr = result.sample_rate or self.sample_rate
        buf = io.BytesIO()
        sf.write(buf, audio_np, sr, format="WAV")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        duration = self._parse_duration(getattr(result, "audio_duration", 0))
        if duration <= 0:
            duration = len(audio_np) / sr
        return b64, duration, getattr(result, "processing_time_seconds", 0.0)

    def synthesize(
        self,
        text: str,
        ref_audio: Optional[mx.array] = None,
        ref_audio_bytes: Optional[bytes] = None,
        ref_text: Optional[str] = None,
        instruct_text: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> dict:
        """
        Synthesize speech using optimal mode.

        Mode selection:
        - instruct_text set   → Instruct mode (voice + emotion/style)
        - ref_text provided   → Zero-shot mode (higher similarity, may repeat with long ref)
        - ref_text=None       → Cross-lingual mode (default, Whisper auto-transcribes ref)

        Args:
            text: Text to synthesize
            ref_audio: Reference audio as mx.array (24kHz, mono)
            ref_audio_bytes: Reference audio as WAV bytes (alternative)
            ref_text: Transcript of reference audio (None = Whisper auto-transcribe)
            instruct_text: Instruction for emotion/style
            max_tokens: Max tokens (capped at 500 internally)

        Returns:
            dict: audio_b64, audio_duration, processing_time, real_time_factor, sample_rate
        """
        model = self.model
        max_tokens = min(max_tokens or settings.max_tokens, 500)

        # Convert audio bytes to mx.array if needed
        if ref_audio is None and ref_audio_bytes is not None:
            ref_audio = self._wav_bytes_to_mx(ref_audio_bytes)

        t0 = time.time()

        try:
            if instruct_text:
                gen = model.generate(
                    text=text,
                    ref_audio=ref_audio,
                    ref_text=ref_text,
                    instruct_text=instruct_text,
                    max_tokens=max_tokens,
                )
            elif ref_text:
                gen = model.generate(
                    text=text,
                    ref_audio=ref_audio,
                    ref_text=ref_text,
                    max_tokens=max_tokens,
                )
            else:
                gen = model.generate(
                    text=text,
                    ref_audio=ref_audio,
                    ref_text=None,
                    max_tokens=max_tokens,
                )

            result: GenerationResult = next(gen)
        except Exception as e:
            logger.exception("Generation failed")
            raise RuntimeError(f"TTS generation failed: {e}") from e

        elapsed = time.time() - t0
        audio_b64, audio_duration, _ = self._result_to_wav_b64(result)

        rtf = getattr(result, "real_time_factor", None) or (elapsed / max(audio_duration, 0.01))
        token_count = getattr(result, "token_count", 0)

        return {
            "audio_b64": audio_b64,
            "audio_duration": audio_duration,
            "processing_time": round(elapsed, 2),
            "real_time_factor": round(rtf, 2),
            "sample_rate": result.sample_rate or self.sample_rate,
            "token_count": token_count,
        }


# Singleton
_engine: Optional[TTSEngine] = None


def get_engine() -> TTSEngine:
    global _engine
    if _engine is None:
        _engine = TTSEngine()
    return _engine
