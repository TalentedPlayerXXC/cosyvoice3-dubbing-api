"""
CosyVoice3-8bit 配音测试脚本
直接调用 TTS Engine（不走 API），测试两个参考音频的配音效果并输出耗时。
"""

import sys, os, time, json

project_dir = "/Users/coderxu/Downloads/opencode/cosyvoice3-dubbing-api"
os.chdir(project_dir)
sys.path.insert(0, project_dir)

from app.tts_engine import get_engine

# ── 参考音频 ──
ref_files = [
    ("说话", "说话-可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？.wav"),
    ("激动说话", "激动说话-小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～.wav"),
]

ref_texts = {
    "说话": "可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？",
    "激动说话": "小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～",
}

# ── 测试文本 ──
test_text_zh = "欢迎使用智能配音平台，这是一个基于人工智能的语音合成系统。"
test_text_en = "Welcome to the AI dubbing platform, a state-of-the-art speech synthesis system."

results = []

# ══════════════════════════════════════════
# 1. 模型加载
# ══════════════════════════════════════════
print("=" * 65)
print("  CosyVoice3-8bit 配音测试")
print("=" * 65)

print(f"\n{'─' * 65}")
print("  [1/4] 加载模型...")
t0 = time.time()
engine = get_engine()
model = engine.model  # 触发加载
load_time = time.time() - t0
print(f"  ✅ 模型加载完成: {load_time:.1f}s")
print(f"  📦 模型: mlx-community/Fun-CosyVoice3-0.5B-2512-8bit")
print(f"  🎯 采样率: {engine.sample_rate} Hz")

# ══════════════════════════════════════════
# 2. 逐个参考音频测试
# ══════════════════════════════════════════
for label, filename in ref_files:
    filepath = os.path.join(project_dir, filename)
    if not os.path.exists(filepath):
        print(f"\n  ⚠️  找不到 {filename}，跳过")
        continue

    print(f"\n{'─' * 65}")
    print(f"  [参考音频] {label}")
    print(f"  📂 {filename}")

    # 读取参考音频
    import soundfile as sf
    import mlx.core as mx
    import numpy as np

    wav, sr = sf.read(filepath)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    ref_audio = mx.array(wav.astype(np.float32))
    ref_text = ref_texts.get(label, "")

    print(f"  📊 参考音频: {len(wav)/sr:.1f}s, {sr}Hz, {wav.shape[0]} samples")

    # ── 测试 1: 中文配音 ──
    print(f"\n  ┌─ Test A: 中文配音 (cross-lingual)")
    t0 = time.time()
    result = engine.synthesize(
        text=test_text_zh,
        ref_audio=ref_audio,
        ref_text=ref_text,
    )
    elapsed = time.time() - t0
    print(f"  ├─ 生成音频: {result['audio_duration']:.2f}s")
    print(f"  ├─ 处理耗时: {result['processing_time']:.2f}s")
    print(f"  ├─ 实时率:   {result['real_time_factor']:.2f}x")
    print(f"  └─ Token数:  {result.get('token_count', 'N/A')}")
    results.append({
        "ref": label, "mode": "中文配音", "duration": result['audio_duration'],
        "time": result['processing_time'], "rtf": result['real_time_factor']
    })

    # 保存结果
    out_name = f"output_{label}_zh.wav"
    out_path = os.path.join(project_dir, "output", out_name)
    os.makedirs(os.path.join(project_dir, "output"), exist_ok=True)
    wav_out = sf.read(os.path.join(project_dir, "output", out_name)) if False else None
    import io, base64
    # Decode b64 to file
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(out_path, "wb") as f:
        f.write(audio_bytes)
    print(f"  💾 保存: output/{out_name}")

    # ── 测试 2: 英文配音 ──
    print(f"\n  ┌─ Test B: 英文配音 (cross-lingual)")
    t0 = time.time()
    result = engine.synthesize(
        text=test_text_en,
        ref_audio=ref_audio,
        ref_text=ref_text,
    )
    elapsed = time.time() - t0
    print(f"  ├─ 生成音频: {result['audio_duration']:.2f}s")
    print(f"  ├─ 处理耗时: {result['processing_time']:.2f}s")
    print(f"  ├─ 实时率:   {result['real_time_factor']:.2f}x")
    print(f"  └─ Token数:  {result.get('token_count', 'N/A')}")
    results.append({
        "ref": label, "mode": "英文配音", "duration": result['audio_duration'],
        "time": result['processing_time'], "rtf": result['real_time_factor']
    })

    out_name = f"output_{label}_en.wav"
    audio_bytes = base64.b64decode(result["audio_b64"])
    with open(os.path.join(project_dir, "output", out_name), "wb") as f:
        f.write(audio_bytes)
    print(f"  💾 保存: output/{out_name}")

    # ── 测试 3: 带情感指令 ──
    if label == "激动说话":
        print(f"\n  ┌─ Test C: 情感保留测试 (相同文本)")
        t0 = time.time()
        result = engine.synthesize(
            text="小姐姐真是火眼金睛！小妹我呀，的确不是仙舟本地人～",
            ref_audio=ref_audio,
            ref_text=ref_text,
        )
        elapsed = time.time() - t0
        print(f"  ├─ 生成音频: {result['audio_duration']:.2f}s")
        print(f"  ├─ 处理耗时: {result['processing_time']:.2f}s")
        print(f"  ├─ 实时率:   {result['real_time_factor']:.2f}x")
        print(f"  └─ Token数:  {result.get('token_count', 'N/A')}")
        results.append({
            "ref": label, "mode": "情感保留", "duration": result['audio_duration'],
            "time": result['processing_time'], "rtf": result['real_time_factor']
        })

        out_name = f"output_{label}_same_text.wav"
        audio_bytes = base64.b64decode(result["audio_b64"])
        with open(os.path.join(project_dir, "output", out_name), "wb") as f:
            f.write(audio_bytes)
        print(f"  💾 保存: output/{out_name}")

# ══════════════════════════════════════════
# 3. 汇总
# ══════════════════════════════════════════
print(f"\n{'═' * 65}")
print("  测试汇总")
print(f"{'═' * 65}")
print(f"{'参考音频':<12} {'模式':<12} {'生成时长':<10} {'处理耗时':<10} {'实时率':<8}")
print(f"{'─' * 12} {'─' * 12} {'─' * 10} {'─' * 10} {'─' * 8}")
for r in results:
    print(f"{r['ref']:<12} {r['mode']:<12} {r['duration']:<8.2f}s {r['time']:<8.2f}s {r['rtf']:<6.2f}x")
print(f"{'─' * 54}")
print(f"  输出目录: {project_dir}/output/")
print(f"{'═' * 65}")
