"""
CosyVoice3 无参考文本测试脚本 (cross-lingual 模式)
使用 Whisper 自动转录参考音频，不提供 ref_text
"""

import sys, os, time
import numpy as np
import soundfile as sf
from scipy import signal
import mlx.core as mx

project_dir = "/Users/coderxu/Downloads/opencode/cosyvoice3-dubbing-api"
os.chdir(project_dir)
sys.path.insert(0, project_dir)
from app.tts_engine import get_engine

OUT = os.path.join(project_dir, "output")
os.makedirs(OUT, exist_ok=True)


def load_24k(filepath):
    """加载音频并重采样到 24000Hz（模型要求）"""
    wav, sr = sf.read(filepath)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    if sr != 24000:
        wav = signal.resample(wav, int(len(wav) * 24000 / sr)).astype(np.float32)
    peak = np.max(np.abs(wav))
    if peak > 0:
        wav = wav / peak * 0.95
    return mx.array(wav)


# ── 参考音频 ──────────────────────────────
ref_files = [
    ("说话", "说话-可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？.wav"),
    ("激动说话", "激动说话-小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～.wav"),
]

# ── 测试文本 ──────────────────────────────
test_texts = [
    "欢迎使用智能配音平台。",
    "今天天气真不错。",
    "大家好，今天给大家带来一个好消息。",
    "可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？",
    "小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～",
]

# ── 加载模型 ──────────────────────────────
print("加载模型中...")
t0 = time.time()
engine = get_engine()
_ = engine.model
print(f"模型加载完成 ({time.time()-t0:.1f}s)\n")

# ── 测试 ──────────────────────────────────
results = []
for label, filename in ref_files:
    filepath = os.path.join(project_dir, filename)
    if not os.path.exists(filepath):
        print(f"⚠️  找不到: {filename}")
        continue

    ref = load_24k(filepath)
    print(f"参考音频: {label} ({len(np.array(ref)) / 24000:.1f}s)")

    for text in test_texts:
        print(f"  合成: 「{text}」", end=" ")
        t0 = time.time()
        try:
            result = engine.synthesize(text=text, ref_audio=ref)
            elapsed = time.time() - t0
            fname = f"无文本_{label}_{text[:8]}.wav"
            sf.write(os.path.join(OUT, fname),
                     np.frombuffer(__import__('base64').b64decode(result['audio_b64']), dtype=np.int16), 24000)
            print(f"→ {result['audio_duration']:.1f}s ({elapsed:.1f}s)")
            results.append((fname, result['audio_duration'], elapsed))
        except Exception as e:
            print(f"→ ❌ {e}")

# ── 汇总 ──────────────────────────────────
print(f"\n{'='*55}")
print("  生成文件:")
for fname, dur, t in results:
    print(f"    {fname:40s}  {dur:.1f}s  ({t:.1f}s)")
print(f"{'='*55}")
