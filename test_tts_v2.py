"""
CosyVoice3-8bit 配音测试 V2
重点：正确处理参考音频 → 16kHz 重采样
尝试不同模式对比效果
"""

import sys, os, time, base64, io
import numpy as np
import soundfile as sf
import mlx.core as mx

project_dir = "/Users/coderxu/Downloads/opencode/cosyvoice3-dubbing-api"
os.chdir(project_dir)
sys.path.insert(0, project_dir)

from app.tts_engine import get_engine, TTSEngine

# ── 参考音频 ──
ref_files = [
    ("说话", "说话-可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？.wav",
     "可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？"),
    ("激动说话", "激动说话-小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～.wav",
     "小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～"),
]

# ── 工具函数：加载参考音频并重采样到 target_sr ──
def load_ref_audio(filepath, target_sr=16000):
    """加载参考音频，转为单声道，重采样到 target_sr"""
    from scipy import signal
    wav, orig_sr = sf.read(filepath)

    # 转单声道
    if wav.ndim > 1:
        wav = wav.mean(axis=1)

    orig_len = len(wav) / orig_sr

    # 重采样到 target_sr
    if orig_sr != target_sr:
        new_len = int(len(wav) * target_sr / orig_sr)
        wav = signal.resample(wav, new_len)
        wav = wav.astype(np.float32)

    print(f"   原始: {orig_sr}Hz, {orig_len:.1f}s, {wav.shape[0]} samples")
    print(f"   重采样: {target_sr}Hz, {len(wav)/target_sr:.1f}s")

    # 归一化
    max_val = np.max(np.abs(wav))
    if max_val > 0:
        wav = wav / max_val * 0.95

    return mx.array(wav.astype(np.float32))


# ══════════════════════════════════════════
print("=" * 65)
print("  CosyVoice3-8bit 配音测试 V2 — 精细处理")
print("=" * 65)

# 1. 加载模型
print(f"\n{'─' * 65}")
print("  加载模型...")
t0 = time.time()
engine = get_engine()
model = engine.model
print(f"  模型加载: {time.time()-t0:.1f}s")

# 2. 逐个参考音频测试多种模式
for label, filename, ref_text in ref_files:
    filepath = os.path.join(project_dir, filename)
    if not os.path.exists(filepath):
        print(f"\n  找不到 {filename}")
        continue

    print(f"\n{'═' * 65}")
    print(f"  参考音频: {label}")
    print(f"  {filename}")
    print(f"  转录文本: {ref_text}")

    # 加载并重采样
    print(f"\n  ── 加载音频...")
    ref_16k = load_ref_audio(filepath, 16000)

    # 测试文本
    test_same_zh = ref_text  # 同文本
    test_other_zh = "欢迎使用智能配音平台，这是一个基于人工智能的语音合成系统。"
    test_en = "Welcome to the AI dubbing platform, a state-of-the-art speech synthesis system."

    # ── Test A: 同文本零样本 (提供 ref_text，跳过 Whisper) ──
    print(f"\n  ┌─ A: 同文本零样本 (ref_text 已提供)")
    t0 = time.time()
    result = engine.synthesize(
        text=test_same_zh,
        ref_audio=ref_16k,
        ref_text=ref_text,
    )
    t = time.time() - t0
    print(f"  ├─ 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f}")
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(os.path.join(project_dir, "output", f"v2_{label}_A_同文本.wav"), "wb") as f:
        f.write(audio_bytes)
    print(f"  └─ ✅ saved")

    # ── Test B: 同文本零样本 (不提供 ref_text，让 Whisper 转录) ──
    print(f"\n  ┌─ B: 同文本零样本 (Whisper 自动转录)")
    t0 = time.time()
    result = engine.synthesize(
        text=test_same_zh,
        ref_audio=ref_16k,
        # 不传 ref_text → Whisper 自动识别
    )
    t = time.time() - t0
    print(f"  ├─ 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f}")
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(os.path.join(project_dir, "output", f"v2_{label}_B_同文本whisper.wav"), "wb") as f:
        f.write(audio_bytes)
    print(f"  └─ ✅ saved")

    # ── Test C: 其他中文 (跨语言) ──
    print(f"\n  ┌─ C: 其他中文 (cross-lingual)")
    t0 = time.time()
    result = engine.synthesize(
        text=test_other_zh,
        ref_audio=ref_16k,
        ref_text=ref_text,
    )
    t = time.time() - t0
    print(f"  ├─ 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f}")
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(os.path.join(project_dir, "output", f"v2_{label}_C_其他中文.wav"), "wb") as f:
        f.write(audio_bytes)
    print(f"  └─ ✅ saved")

    # ── Test D: 英文 ──
    print(f"\n  ┌─ D: 英文")
    t0 = time.time()
    result = engine.synthesize(
        text=test_en,
        ref_audio=ref_16k,
        ref_text=ref_text,
    )
    t = time.time() - t0
    print(f"  ├─ 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f}")
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(os.path.join(project_dir, "output", f"v2_{label}_D_英文.wav"), "wb") as f:
        f.write(audio_bytes)
    print(f"  └─ ✅ saved")

    # ── Test E: 带情感指令 ──
    if "激动" in label:
        print(f"\n  ┌─ E: 情感指令 (instruct)")
        t0 = time.time()
        result = engine.synthesize(
            text=test_same_zh,
            ref_audio=ref_16k,
            ref_text=ref_text,
            instruct_text="请非常开心地说一句话。",
        )
        t = time.time() - t0
        print(f"  ├─ 耗时 {t:.1f}s | 音频 {result['audio_duration']:.1f}s | RTF {result['real_time_factor']:.2f}")
        audio_bytes = base64.b64decode(result["audio_b64"])
        with open(os.path.join(project_dir, "output", f"v2_{label}_E_情感指令.wav"), "wb") as f:
            f.write(audio_bytes)
        print(f"  └─ ✅ saved")

print(f"\n{'═' * 65}")
print("  测试完成，所有结果保存到 output/ 目录")
print(f"{'═' * 65}")
print("  文件列表:")
for f in sorted(os.listdir(os.path.join(project_dir, "output"))):
    if f.startswith("v2_"):
        path = os.path.join(project_dir, "output", f)
        size = os.path.getsize(path)
        with wave.open(path, "rb") as w:
            dur = w.getnframes() / w.getframerate()
        print(f"    {f:45s} {dur:5.1f}s {size//1024:>5d}KB")
