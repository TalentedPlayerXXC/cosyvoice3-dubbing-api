# 前端 API 对接文档 (Web)

CosyVoice3 Dubbing API — 适用于 React / Vue / 小程序等 Web 前端对接。

---

## 目录

1. [API 地址](#1-api-地址)
2. [音频处理](#2-音频处理)
3. [接口调用](#3-接口调用)
4. [React 示例](#4-react-示例)
5. [Vue 示例](#5-vue-示例)
6. [错误处理](#6-错误处理)
7. [性能注意事项](#7-性能注意事项)

---

## 1. API 地址

| 环境 | 地址 |
|------|------|
| 开发 (本地) | `http://localhost:8000` |
| 生产 | 按部署情况配置 |

**所有请求都需要 `Content-Type: application/json`**（`/tts/upload` 除外）。

---

## 2. 音频处理

### 2.1 录音/文件选择

前端需要通过 `MediaRecorder` 录音或 `<input type="file">` 选择音频文件上传。参考音频要求：

- 格式: WAV (推荐) / MP3 / 任意格式（自动重采样到 24kHz）
- 时长: 3-15 秒最佳，最长 30 秒
- 内容: 清晰人声，无背景噪音

### 2.2 前端音频转 Base64

```javascript
// 从 File 对象转 base64
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

// 从 Blob (MediaRecorder 输出) 转 base64
async function blobToBase64(blob) {
  const buffer = await blob.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = '';
  bytes.forEach(b => binary += String.fromCharCode(b));
  return btoa(binary);
}
```

### 2.3 播放返回的音频

```javascript
// 方式 1: 直接播放 base64 音频
function playBase64Audio(b64) {
  const audio = new Audio(`data:audio/wav;base64,${b64}`);
  audio.play();
}

// 方式 2: 下载 base64 为文件
function downloadBase64Audio(b64, filename = 'output.wav') {
  const link = document.createElement('a');
  link.href = `data:audio/wav;base64,${b64}`;
  link.download = filename;
  link.click();
}
```

---

## 3. 接口调用

### 3.1 配音接口 (推荐方式)

```javascript
const API_BASE = 'http://localhost:8000';

async function dubbing(text, refAudioFile) {
  const refB64 = await fileToBase64(refAudioFile);

  const res = await fetch(`${API_BASE}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      text,
      ref_audio_b64: refB64,
      // ref_text: '参考音频原文',    // 可选，提供可提升相似度
      // instruct_text: '请用广东话表达。', // 可选，情感/方言
    }),
  });

  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || '合成失败');
  }

  return await res.json();
  // {
  //   audio_b64: "UklGRiQ...",        // base64 WAV
  //   audio_duration: 5.6,             // 秒
  //   processing_time: 15.0,           // 秒
  //   real_time_factor: 1.81,
  //   sample_rate: 24000,
  //   token_count: 15
  // }
}
```

### 3.2 文件上传方式

适合大文件，后端直接返回 WAV 二进制：

```javascript
async function dubbingUpload(text, refAudioFile) {
  const formData = new FormData();
  formData.append('text', text);
  formData.append('ref_audio', refAudioFile);
  // formData.append('ref_text', '原文');      // 可选
  // formData.append('instruct_text', '开心'); // 可选

  const res = await fetch(`${API_BASE}/tts/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) throw new Error('合成失败');

  const blob = await res.blob();
  const duration = res.headers.get('X-Audio-Duration');
  return { blob, duration };
}
```

### 3.3 健康检查

```javascript
async function checkHealth() {
  const res = await fetch(`${API_BASE}/health`);
  return await res.json();
  // { status: "ok", model_loaded: true, uptime_seconds: 42.5 }
}
```

---

## 4. React 示例

```tsx
import { useState } from 'react';

function DubbingDemo() {
  const [text, setText] = useState('');
  const [audioFile, setAudioFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!text || !audioFile) return;
    setLoading(true);
    try {
      const refB64 = await fileToBase64(audioFile);
      const res = await fetch('http://localhost:8000/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, ref_audio_b64: refB64 }),
      });
      const data = await res.json();
      setAudioUrl(`data:audio/wav;base64,${data.audio_b64}`);
    } catch (err) {
      alert('合成失败: ' + err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <textarea value={text} onChange={e => setText(e.target.value)} />
      <input type="file" accept="audio/*" onChange={e => setAudioFile(e.target.files?.[0] || null)} />
      <button onClick={handleSubmit} disabled={loading}>
        {loading ? '合成中...' : '开始配音'}
      </button>
      {audioUrl && <audio src={audioUrl} controls />}
    </div>
  );
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}
```

---

## 5. Vue 示例

```vue
<template>
  <div>
    <textarea v-model="text" placeholder="输入要合成的文本" />
    <input type="file" accept="audio/*" @change="onFileChange" />
    <button @click="submit" :disabled="loading">
      {{ loading ? '合成中...' : '开始配音' }}
    </button>
    <audio v-if="audioUrl" :src="audioUrl" controls />
  </div>
</template>

<script setup>
import { ref } from 'vue'

const text = ref('')
const audioFile = ref(null)
const loading = ref(false)
const audioUrl = ref(null)

function onFileChange(e) {
  audioFile.value = e.target.files[0]
}

async function submit() {
  if (!text.value || !audioFile.value) return
  loading.value = true
  try {
    const b64 = await fileToBase64(audioFile.value)
    const res = await fetch('http://localhost:8000/tts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: text.value, ref_audio_b64: b64 }),
    })
    const data = await res.json()
    audioUrl.value = `data:audio/wav;base64,${data.audio_b64}`
  } catch (err) {
    alert('合成失败: ' + err)
  } finally {
    loading.value = false
  }
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(',')[1])
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}
</script>
```

---

## 6. 错误处理

```json
// HTTP 422 — 请求参数校验失败
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "text"],
      "msg": "Field required"
    }
  ]
}

// HTTP 500 — 服务端错误
{
  "detail": "TTS generation failed: ..."
}
```

常见错误：

| 状态码 | 原因 | 处理方式 |
|--------|------|---------|
| 422 | 缺少必填字段 `text` | 检查请求体 |
| 500 | 模型加载中 / GPU 内存不足 | 稍后重试 |
| 500 | `ref_audio_b64` 格式错误 | 确保 base64 编码正确 |
| 500 | 音频为空或无法解码 | 检查参考音频文件 |
| 500 | Whisper 转录失败 | 手动提供 `ref_text` |

---

## 7. 性能注意事项

- **首次请求较慢**（~15s）：模型需要加载 Whisper 做音频转录
- **后续请求**（~5-10s）：Whisper 已缓存，速度提升
- **音频时长规律**：100 字中文约生成 5-8s 音频
- **建议的前端处理**：
  - 请求时显示 loading 状态
  - 避免频繁请求（每次请求耗时较长）
  - 可预加载参考音频到组件内缓存
