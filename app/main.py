"""CosyVoice3 Dubbing API — FastAPI application.

Optimized with all testing discoveries:
- Auto-resamples reference audio to 24kHz
- Cross-lingual mode default (avoids repeating)
- max_token_text_ratio reduced from 20→8 (patched in library)
- Whisper symlink auto-fix on startup
"""

import io
import base64
import logging
import time
from contextlib import asynccontextmanager
from typing import Optional

import soundfile as sf
import mlx.core as mx
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import Response

from app.config import settings
from app.models import TTSRequest, TTSResponse, HealthResponse
from app.tts_engine import get_engine, TTSEngine, _ensure_whisper_symlink

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Pre-warm model and fix Whisper symlink on startup."""
    logger.info("Starting CosyVoice3 Dubbing API...")

    # Fix Whisper model symlink (weights.safetensors → model.safetensors)
    _ensure_whisper_symlink()

    if settings.prewarm:
        logger.info("Pre-warming model...")
        engine = get_engine()
        load_time = engine.prewarm()
        logger.info(f"Model pre-warmed in {load_time:.1f}s")

    yield
    logger.info("Shutting down CosyVoice3 Dubbing API...")


app = FastAPI(
    title="CosyVoice3 Dubbing API",
    description="AI dubbing platform powered by Fun-CosyVoice3-0.5B-2512 (MLX 8bit)\n\n"
                "## 模式说明\n"
                "- **cross-lingual** (默认): 不传 ref_text，Whisper 自动转录参考音频\n"
                "- **zero-shot**: 传 ref_text，音色更准但长参考音频可能复读\n"
                "- **instruct**: 传 instruct_text，控制情感/风格/方言",
    version="2.0.0",
    lifespan=lifespan,
)


def _process_uploaded_audio(wav_bytes: bytes) -> mx.array:
    """Process uploaded audio: decode, normalize, resample to 24kHz."""
    from app.tts_engine import TTSEngine
    return TTSEngine._wav_bytes_to_mx(TTSEngine, wav_bytes)


# ── Endpoints ──────────────────────────────────────────────


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check."""
    engine = get_engine()
    return HealthResponse(
        status="ok",
        model_loaded=engine.is_loaded,
        model_name=settings.model_name,
        uptime_seconds=round(time.time() - _start_time, 1),
    )


@app.post("/tts", response_model=TTSResponse)
async def tts(request: TTSRequest):
    """
    Text-to-Speech / Dubbing (JSON).

    ## 请求示例 — Cross-lingual (推荐, 不传 ref_text)
    ```json
    {
      "text": "欢迎使用智能配音平台。",
      "ref_audio_b64": "UklGRiQ...base64编码的WAV音频"
    }
    ```

    ## 请求示例 — Zero-shot (传 ref_text 提升相似度)
    ```json
    {
      "text": "欢迎使用智能配音平台。",
      "ref_audio_b64": "UklGRiQ...",
      "ref_text": "参考音频的原文内容"
    }
    ```

    ## 请求示例 — Instruct (情感/方言控制)
    ```json
    {
      "text": "今天天气真不错。",
      "ref_audio_b64": "UklGRiQ...",
      "instruct_text": "请非常开心地说一句话。"
    }
    ```
    """
    engine = get_engine()

    try:
        ref_audio = None
        if request.ref_audio_b64:
            ref_audio = engine._wav_bytes_to_mx(base64.b64decode(request.ref_audio_b64))

        result = engine.synthesize(
            text=request.text,
            ref_audio=ref_audio,
            ref_text=request.ref_text,
            instruct_text=request.instruct_text,
        )
        return TTSResponse(**result)
    except Exception as e:
        logger.exception("TTS failed")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tts/upload")
async def tts_upload(
    text: str = Form(...),
    ref_audio: UploadFile = File(...),
    ref_text: Optional[str] = Form(None),
    instruct_text: Optional[str] = Form(None),
):
    """
    TTS with audio file upload (multipart/form-data).

    Upload a WAV file as reference audio. Returns WAV file download.
    """
    engine = get_engine()

    try:
        wav_bytes = await ref_audio.read()
        ref = engine._wav_bytes_to_mx(wav_bytes)

        result = engine.synthesize(
            text=text,
            ref_audio=ref,
            ref_text=ref_text,
            instruct_text=instruct_text,
        )

        audio_bytes = base64.b64decode(result["audio_b64"])
        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={
                "Content-Disposition": "attachment; filename=output.wav",
                "X-Audio-Duration": str(result["audio_duration"]),
                "X-Processing-Time": str(result["processing_time"]),
            },
        )
    except Exception as e:
        logger.exception("TTS upload failed")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.reload,
    )
