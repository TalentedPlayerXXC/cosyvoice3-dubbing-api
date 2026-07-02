"""Pydantic models for the Dubbing API v2."""

from pydantic import BaseModel, Field
from typing import Optional


class TTSRequest(BaseModel):
    """Text-to-Speech / Dubbing request.

    Mode is auto-selected based on provided fields:
    - **cross-lingual** (推荐): omit ref_text — Whisper auto-transcribes reference
    - **zero-shot**: provide ref_text — higher similarity, may repeat with long audio
    - **instruct**: provide instruct_text — emotion/style/dialect control
    """
    text: str = Field(..., min_length=1, max_length=500, description="Text to synthesize")
    ref_audio_b64: Optional[str] = Field(None, description="Base64-encoded reference audio (WAV, will be auto-resampled to 24kHz)")
    ref_text: Optional[str] = Field(None, description="Transcript of reference audio (None = Whisper auto-transcribe)")
    instruct_text: Optional[str] = Field(None, description="Instruction for emotion/style/dialect (e.g., '请用广东话表达。')")


class TTSResponse(BaseModel):
    """TTS synthesis result."""
    audio_b64: str = Field(..., description="Base64-encoded WAV audio (24000Hz, 16bit, mono)")
    audio_duration: float = Field(..., description="Duration of generated audio in seconds")
    processing_time: float = Field(..., description="Processing time in seconds")
    real_time_factor: float = Field(..., description="Real-time factor (lower is faster)")
    sample_rate: int = Field(24000, description="Audio sample rate")
    token_count: int = Field(0, description="Number of tokens generated")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = "ok"
    model_loaded: bool = False
    model_name: str = ""
    uptime_seconds: float = 0.0
