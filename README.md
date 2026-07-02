# 🎙️ CosyVoice3 配音 API

> 让代码开口说话 —— 一个基于 AI 的配音服务，跑在你的 M1 Mac 上。

---

## ⚠️ 叠甲（必读）

本服务基于开源 AI 模型 **Fun-CosyVoice3-0.5B**，旨在为 **合法合规** 的内容创作提供便利，例如：

- ✅ 视频配音、自媒体内容制作
- ✅ 有声书、播客辅助生产
- ✅ 游戏角色语音原型
- ✅ 个人学习、语言研究

**绝对禁止用于：**

- ❌ 伪造他人声音进行诈骗、冒充
- ❌ 制作虚假新闻、谣言、政治诽谤
- ❌ 未经授权的商业配音、侵犯肖像权/声音权
- ❌ 任何违反中华人民共和国法律法规的行为

**使用本服务即视为同意以上条款。** 开发者不对滥用行为承担任何责任。

> 技术本身是中立的，但使用技术的人有选择。请做个好人 🤝

---

## ✨ 这玩意儿能干啥？

往里头塞一段**参考音频**（某人说话录音），再给一句**文本**，它就能用那个人的声音把文本读出来。

- 🗣️ **跨语言配音** — 中文参考音频，念英文也像你
- 🎭 **情感控制** — 开心/伤心/快速/慢速/方言，随你调
- 🤖 **自动处理** — 不管你传啥采样率的音频，自动重采样到 24kHz
- ⚡ **3 种模式** — Cross-lingual（推荐） / Zero-shot / Instruct

---

## 🚀 快速启动

```bash
cd ~/Downloads/opencode/cosyvoice3-dubbing-api
source cosyvoice3-venv/bin/activate
env -u PYTHONPATH no_proxy=127.0.0.1,localhost python3 -m app.main

# 服务启动后：
#   → http://localhost:8000
#   → 📖 Swagger 文档: http://localhost:8000/docs
```

**首次启动会下载模型**（~1.3 GB），别急，喝杯咖啡 ☕。之后启动只需 **~4 秒**。

---

## 📡 API 端点

### 🩺 `GET /health` — 活着没？

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "mlx-community/Fun-CosyVoice3-0.5B-2512-8bit",
  "uptime_seconds": 42.5
}
```

---

### 🎤 `POST /tts` — 配音 (JSON)

三种模式自动切换，**推荐模式放最前面。**

#### ① Cross-lingual（✨ 推荐，不传 ref_text）

不传 `ref_text`，Whisper 小助手自动听写参考音频。**没有复读机问题，音色自然。**

```bash
# 先把参考音频变成 base64
REF_B64=$(base64 -i ref.wav | tr -d '\n')

curl -X POST http://localhost:8000/tts \
  -H "Content-Type: application/json" \
  -d "{
    \"text\": \"欢迎使用智能配音平台。\",
    \"ref_audio_b64\": \"\$REF_B64\"
  }"
```

```json
{
  "audio_b64": "UklGRiQ...",          // 🔊 base64 WAV (24000Hz, 16bit, 单声道)
  "audio_duration": 5.6,              // 音频时长 (秒)
  "processing_time": 15.0,            // 等了多久 (秒)
  "real_time_factor": 1.81,           // 实时率 —— 越大越慢
  "sample_rate": 24000,               // 采样率
  "token_count": 15                   // 用了多少 token
}
```

#### ② Zero-shot（传 ref_text，相似度更高）

提供参考文本可以提升音色相似度，但如果参考音频比较长，可能有点复读倾向。

```json
{
  "text": "欢迎使用智能配音平台。",
  "ref_audio_b64": "UklGRiQ...",
  "ref_text": "这是参考音频的原文内容"
}
```

#### ③ Instruct（情感/方言控制）

想让它开心、伤心、说粤语？交给 `instruct_text`：

```json
{
  "text": "今天天气真不错。",
  "ref_audio_b64": "UklGRiQ...",
  "instruct_text": "请非常开心地说一句话。"
}
```

支持的指令一览：

| 指令 | 效果 |
|------|------|
| `请用广东话表达。` | 🗣️ 粤语 |
| `请用东北话表达。` | 🗣️ 东北话 |
| `请非常开心地说一句话。` | 😄 开心 |
| `请非常伤心地说一句话。` | 😢 伤心 |
| `请尽可能慢地语速说一句话。` | 🐢 慢速 |
| `请尽可能快地语速说一句话。` | 🐇 快速 |
| `Please say a sentence as loudly as possible.` | 📢 大声 |
| `你可以尝试用机器人的方式解答吗？` | 🤖 机器人 |

---

### 📤 `POST /tts/upload` — 配音 (文件上传)

懒得搞 base64？直接传文件，返回 WAV 下载。

```bash
curl -X POST http://localhost:8000/tts/upload \
  -F "text=欢迎使用智能配音平台。" \
  -F "ref_audio=@ref.wav" \
  -o output.wav

# 响应头里有玄机：
# X-Audio-Duration: 5.6
# X-Processing-Time: 15.0
```

---

## 🌍 支持的语言

中文 🇨🇳 · 英文 🇬🇧 · 日文 🇯🇵 · 韩文 🇰🇷 · 西班牙文 🇪🇸 · 法文 🇫🇷 · 德文 🇩🇪 · 俄文 🇷🇺 · 意大利文 🇮🇹

---

## 📊 性能指标 (M1 16GB)

| 操作 | 耗时 | 备注 |
|------|:----:|------|
| 模型加载（缓存命中） | ~4-5s | ☕ 喝口茶的功夫 |
| 首次推理（含 Whisper） | ~12-15s | 🏃 第一次比较慢 |
| 后续推理（cross-lingual） | ~8-16s | 🚶 正常速度 |
| 后续推理（zero-shot） | ~5-12s | 🏎️ 比 cross-lingual 快一丢丢 |
| 模型占硬盘 | **1.3 GB** | 💾 有点胖，但值得 |

---

## 🛠️ v2 修了啥

| 问题 | 怎么修的 |
|------|---------|
| 😱 性别错乱、音色不像 | 参考音频自动重采样到 24kHz（之前采样率传错了！） |
| 🔄 复读机一样 | `max_token_text_ratio` 从 20 砍到 8，不让它再啰嗦了 |
| 🐌 输出拖太长 | `max_tokens` 默认降到 500 |
| 💥 Whisper 加载失败 | 启动时自动修复 symlink |
| 🎛️ 参考音频不好使 | 自动归一化 + 静音修剪，上传啥都能用 |
