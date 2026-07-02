"""Configuration for CosyVoice3 Dubbing API v2."""

from dataclasses import dataclass


@dataclass
class Settings:
    # ── Model ──
    model_name: str = "mlx-community/Fun-CosyVoice3-0.5B-2512-8bit"
    sample_rate: int = 24000
    max_tokens: int = 500  # capped for stability

    # ── Server ──
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False

    # ── Audio ──
    max_ref_seconds: int = 30  # max reference audio length in seconds
    output_dir: str = "output"

    # ── Startup ──
    prewarm: bool = True  # pre-load model on startup


settings = Settings()
