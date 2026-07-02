"""
CosyVoice3-8bit 参数微调测试
目标：解决"复读"问题，对比不同参数下的效果
"""

import sys, os, time, base64, io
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
    wav, sr = sf.read(filepath)
    if wav.ndim > 1: wav = wav.mean(axis=1)
    if sr != 24000:
        new_len = int(len(wav) * 24000 / sr)
        wav = signal.resample(wav, new_len).astype(np.float32)
    max_val = np.max(np.abs(wav))
    if max_val > 0: wav = wav / max_val * 0.95
    return mx.array(wav)

# ── 参考音频 ──
ref_speak = load_24k(os.path.join(project_dir, "说话-可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？.wav"))
ref_excited = load_24k(os.path.join(project_dir, "激动说话-小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～.wav"))

SPEAK_TEXT = "可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？"
EXCITED_TEXT = "小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～"
TEXT_OTHER = "欢迎使用智能配音平台，这是一个基于人工智能的语音合成系统。"
TEXT_SHORT = "今天天气真不错。"

print("=" * 65)
print("  CosyVoice3-8bit 参数微调测试")
print("=" * 65)

# 加载模型
print("\n加载模型...")
t0 = time.time()
engine = get_engine()
_ = engine.model
print(f"模型加载: {time.time()-t0:.1f}s")
print()

# ───────────────────────────────────────────────
# 测试组 A: 不同 max_tokens
# ───────────────────────────────────────────────
print("─" * 65)
print("  A组: max_tokens 对比 (说话参考 + 同文本)")
print("─" * 65)

for mt in [200, 500, 1000]:
    t0 = time.time()
    result = engine.synthesize(
        text=SPEAK_TEXT,
        ref_audio=ref_speak,
        ref_text=SPEAK_TEXT,
        max_tokens=mt,
    )
    t = time.time() - t0
    audio_bytes = base64.b64decode(result["audio_b64"])
    fname = f"tune_A_max{mt}.wav"
    with open(os.path.join(OUT, fname), "wb") as f:
        f.write(audio_bytes)
    tok = result.get("token_count", "?")
    print(f"  max_tokens={mt:4d} | 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f} | tok={tok}")

# ───────────────────────────────────────────────
# 测试组 B: 无 ref_text (cross-lingual 模式)
# ───────────────────────────────────────────────
print(f"\n{'─' * 65}")
print("  B组: 无 ref_text (cross-lingual + Whisper 自动转录)")
print("─" * 65)

# 需要传 ref_text=None 来触发 cross-lingual 模式
# 但 engine.synthesize 默认传了 ref_text...
# 直接调用 model.generate()
from app.tts_engine import get_engine
engine2 = get_engine()
model = engine2.model

for label, ref, ref_text, test_text in [
    ("说话-同文本", ref_speak, SPEAK_TEXT, SPEAK_TEXT),
    ("说话-其他中文", ref_speak, SPEAK_TEXT, TEXT_OTHER),
    ("激动-同文本", ref_excited, EXCITED_TEXT, EXCITED_TEXT),
    ("激动-其他中文", ref_excited, EXCITED_TEXT, TEXT_OTHER),
]:
    # ── 有 ref_text ──
    t0 = time.time()
    result = engine2.synthesize(text=test_text, ref_audio=ref, ref_text=ref_text)
    t = time.time() - t0
    audio_bytes = base64.b64decode(result["audio_b64"])
    fname = f"tune_B_{label}_有文本.wav".replace(" ", "_")
    with open(os.path.join(OUT, fname), "wb") as f:
        f.write(audio_bytes)
    print(f"\n  📝 {label}")
    print(f"     有文本: {result['audio_duration']:.1f}s ({t:.1f}s, RTF {result['real_time_factor']:.2f})")

    # ── 无 ref_text (触发 cross-lingual) ──
    # 直接调用 model.generate 不传 ref_text
    t0 = time.time()
    try:
        gen = model.generate(text=test_text, ref_audio=ref, ref_text=None)
        r = next(gen)
        t = time.time() - t0
        audio_np = np.array(r.audio)
        dur = r.audio_duration if hasattr(r, 'audio_duration') and not isinstance(r.audio_duration, str) else 0
        if not dur:
            # Parse duration
            if hasattr(r, 'audio_samples'):
                dur = r.audio_samples / r.sample_rate if r.sample_rate else len(audio_np) / 24000
            else:
                dur = len(audio_np) / 24000
        audio_bytes = base64.b64encode(np.array(r.audio).tobytes()).decode()
        # Actually, let's save the raw audio properly
        import struct
        # Just save via soundfile
        sf.write('/tmp/_temp_out.wav', np.array(r.audio), r.sample_rate or 24000)
        with open('/tmp/_temp_out.wav', 'rb') as f:
            wav_content = f.read()
        fname = f"tune_B_{label}_无文本.wav".replace(" ", "_")
        with open(os.path.join(OUT, fname), "wb") as f:
            f.write(wav_content)
        rtf = getattr(r, 'real_time_factor', t / max(dur, 0.01))
        print(f"     无文本: {dur:.1f}s ({t:.1f}s, RTF {rtf:.2f})")
    except Exception as e:
        print(f"     无文本: ❌ {e}")

# ───────────────────────────────────────────────
# 测试组 C: 短文本 + 不同 max_tokens
# ───────────────────────────────────────────────
print(f"\n{'─' * 65}")
print("  C组: 短文本 + 不同 max_tokens")
print("─" * 65)

for mt in [200, 500]:
    t0 = time.time()
    result = engine2.synthesize(text=TEXT_SHORT, ref_audio=ref_speak, ref_text=SPEAK_TEXT, max_tokens=mt)
    t = time.time() - t0
    audio_bytes = base64.b64decode(result["audio_b64"])
    fname = f"tune_C_短文本max{mt}.wav"
    with open(os.path.join(OUT, fname), "wb") as f:
        f.write(audio_bytes)
    print(f"  max_tokens={mt} | {result['audio_duration']:.1f}s ({t:.1f}s, RTF {result['real_time_factor']:.2f})")

# ───────────────────────────────────────────────
# 汇总
# ───────────────────────────────────────────────
print(f"\n{'═' * 65}")
print("  生成文件汇总")
print(f"{'═' * 65}")
for f in sorted(os.listdir(OUT)):
    if f.startswith("tune_") and f.endswith(".wav"):
        path = os.path.join(OUT, f)
        import wave
        with wave.open(path, 'rb') as w:
            dur = w.getnframes() / w.getframerate()
        print(f"  {f:45s} {dur:5.1f}s  {os.path.getsize(path)//1024:>5d}KB")
print(f"{'═' * 65}")
