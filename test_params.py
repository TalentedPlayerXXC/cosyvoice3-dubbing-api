"""
CosyVoice3 可调参数对比测试
手动调用底层 synthesize 方法，覆盖硬编码参数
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

def load_24k(fp):
    w, s = sf.read(fp)
    if w.ndim > 1: w = w.mean(axis=1)
    if s != 24000:
        w = signal.resample(w, int(len(w)*24000/s)).astype(np.float32)
    return mx.array(w / max(abs(w))*0.95 if max(abs(w))>0 else w)

# 参考音频
ref_speak = load_24k(os.path.join(project_dir, "说话-可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？.wav"))

engine = get_engine()
model = engine.model
# 获取内部的 CosyVoice3 模型
inner = model._model
print(f"内部模型: {type(inner).__name__}")

# 准备输入数据（复用 generate 里的预处理逻辑）
text = "欢迎使用智能配音平台。"
ref_text = "可聪明的人从一开始就不会入局。你瞧，我是不是更聪明一点？"

# 直接用 generate 测试不同参数组合
tests = [
    # (name, extra_kwargs_for_generate)
    ("默认", {}),
    ("max_tokens_100", {"max_tokens": 100}),
    ("max_tokens_300", {"max_tokens": 300}),
    ("温度0.3", {"temperature": 0.3}),  # 可能被忽略
    ("温度1.0", {"temperature": 1.0}),
]

for name, kwargs in tests:
    print(f"\n{'─'*50}")
    print(f"  [{name}]")
    t0 = time.time()
    gen = model.generate(text=text, ref_audio=ref_speak, ref_text=None, **kwargs)
    r = next(gen)
    t = time.time() - t0
    audio = np.array(r.audio)
    dur = len(audio) / r.sample_rate
    fname = f"param_{name}.wav"
    sf.write(os.path.join(OUT, fname), audio, r.sample_rate)
    print(f"    音频: {dur:.1f}s | 耗时: {t:.1f}s | tokens: {getattr(r,'token_count','?')}")
