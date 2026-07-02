# Electron 对接文档

CosyVoice3 Dubbing API — 适用于 Electron 桌面客户端集成。

---

## 目录

1. [架构说明](#1-架构说明)
2. [启动 API 服务](#2-启动-api-服务)
3. [主进程集成](#3-主进程集成)
4. [渲染进程集成](#4-渲染进程集成)
5. [完整示例](#5-完整示例)
6. [打包部署](#6-打包部署)

---

## 1. 架构说明

Electron 应用推荐采用 **child process 模式** 集成：

```
┌─────────────────────────────────────┐
│  Electron App                       │
│  ┌───────────┐  ┌────────────────┐  │
│  │  Renderer  │─▶│  Main Process  │  │
│  │  (Vue/React) │ │               │  │
│  └───────────┘  │  child_process │  │
│                 │  spawn('python3 │  │
│                 │    app.main')   │  │
│                 └───────┬────────┘  │
│                         │           │
│                  HTTP localhost:8000 │
└─────────────────────────────────────┘
```

**为什么不直接调 Python？**

- 隔离性：Python 进程崩溃不影响 Electron UI
- 可替换：API 接口可部署到远程服务器
- 简单：前后端通过 HTTP 通信，调试方便

---

## 2. 启动 API 服务

### 2.1 主进程启动 Python 服务

```typescript
// src/main.ts
import { app, BrowserWindow } from 'electron';
import { spawn, ChildProcess } from 'child_process';
import path from 'path';

let pythonProcess: ChildProcess | null = null;

function startPythonService(): Promise<void> {
  return new Promise((resolve, reject) => {
    const projectDir = path.join(app.getAppPath(), 'cosyvoice3-dubbing-api');
    const venvPath = path.join(projectDir, 'cosyvoice3-venv', 'bin', 'python3');

    pythonProcess = spawn(venvPath, ['-m', 'app.main'], {
      cwd: projectDir,
      env: {
        ...process.env,
        PYTHONPATH: '',
        no_proxy: '127.0.0.1,localhost',
      },
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    // 等待服务启动
    const startTimeout = setTimeout(() => {
      reject(new Error('Python 服务启动超时 (60s)'));
    }, 60000);

    pythonProcess.stdout?.on('data', (data) => {
      const log = data.toString();
      console.log('[Python]', log);
      if (log.includes('Uvicorn running on')) {
        clearTimeout(startTimeout);
        resolve();
      }
    });

    pythonProcess.stderr?.on('data', (data) => {
      console.error('[Python Error]', data.toString());
    });

    pythonProcess.on('error', (err) => {
      clearTimeout(startTimeout);
      reject(err);
    });

    pythonProcess.on('exit', (code) => {
      console.log(`Python 进程退出, code=${code}`);
      pythonProcess = null;
    });
  });
}
```

### 2.2 优雅退出

```typescript
app.on('before-quit', () => {
  if (pythonProcess) {
    pythonProcess.kill('SIGTERM');
    pythonProcess = null;
  }
});
```

---

## 3. 主进程集成

### 3.1 IPC 通道封装

```typescript
// src/ipc/dubbing.ts
import { ipcMain } from 'electron';
import fetch from 'node-fetch';

const API = 'http://localhost:8000';

export function registerDubbingIPC() {
  // 配音 (JSON)
  ipcMain.handle('dubbing:tts', async (_event, params: {
    text: string;
    refAudioBase64: string;
    refText?: string;
    instructText?: string;
  }) => {
    const res = await fetch(`${API}/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: params.text,
        ref_audio_b64: params.refAudioBase64,
        ref_text: params.refText,
        instruct_text: params.instructText,
      }),
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    return await res.json();
  });

  // 配音 (文件上传)
  ipcMain.handle('dubbing:upload', async (_event, params: {
    text: string;
    refAudioPath: string;
    refText?: string;
    instructText?: string;
  }) => {
    const FormData = (await import('form-data')).default;
    const fs = await import('fs');
    const form = new FormData();
    form.append('text', params.text);
    form.append('ref_audio', fs.createReadStream(params.refAudioPath));
    if (params.refText) form.append('ref_text', params.refText);
    if (params.instructText) form.append('instruct_text', params.instructText);

    const res = await fetch(`${API}/tts/upload`, {
      method: 'POST',
      body: form,
      headers: form.getHeaders(),
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const buffer = await res.buffer();
    return {
      audioBuffer: buffer,
      duration: parseFloat(res.headers.get('X-Audio-Duration') || '0'),
      processingTime: parseFloat(res.headers.get('X-Processing-Time') || '0'),
    };
  });

  // 健康检查
  ipcMain.handle('dubbing:health', async () => {
    const res = await fetch(`${API}/health`);
    return await res.json();
  });
}
```

### 3.2 preload 脚本

```typescript
// src/preload.ts
import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('dubbingAPI', {
  tts: (params: {
    text: string;
    refAudioBase64: string;
    refText?: string;
    instructText?: string;
  }) => ipcRenderer.invoke('dubbing:tts', params),

  upload: (params: {
    text: string;
    refAudioPath: string;
    refText?: string;
    instructText?: string;
  }) => ipcRenderer.invoke('dubbing:upload', params),

  health: () => ipcRenderer.invoke('dubbing:health'),
});
```

---

## 4. 渲染进程集成

### 4.1 调用方式

```typescript
// src/renderer/api.ts
const api = window.dubbingAPI;

// 使用文件路径 (推荐 — 避免大 base64 传输)
async function dubbingWithFile(text: string, wavPath: string) {
  const result = await api.upload({
    text,
    refAudioPath: wavPath,
  });

  // 保存返回的音频到本地
  const fs = await import('fs');
  const { dialog } = await import('@electron/remote');
  const { filePath } = await dialog.showSaveDialog({
    defaultPath: 'output.wav',
    filters: [{ name: 'WAV Audio', extensions: ['wav'] }],
  });
  if (filePath) {
    fs.writeFileSync(filePath, Buffer.from(result.audioBuffer));
  }
}

// 使用 base64 (适合录音等 Blob 场景)
async function dubbingWithBase64(text: string, audioBlob: Blob) {
  const b64 = await blobToBase64(audioBlob);
  const result = await api.tts({
    text,
    refAudioBase64: b64,
  });
  return result;
}
```

### 4.2 录音功能

```typescript
// src/renderer/recorder.ts
export class AudioRecorder {
  private mediaRecorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];

  async start(): Promise<void> {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    this.mediaRecorder = new MediaRecorder(stream, {
      mimeType: 'audio/webm;codecs=opus',
    });
    this.chunks = [];

    this.mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.chunks.push(e.data);
    };

    this.mediaRecorder.start();
  }

  stop(): Promise<{ blob: Blob; base64: string }> {
    return new Promise((resolve) => {
      if (!this.mediaRecorder) return;

      this.mediaRecorder.onstop = async () => {
        const blob = new Blob(this.chunks, { type: 'audio/webm' });
        const b64 = await blobToBase64(blob);
        resolve({ blob, base64: b64 });
      };

      this.mediaRecorder.stop();
      this.mediaRecorder.stream.getTracks().forEach(t => t.stop());
    });
  }
}

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}
```

---

## 5. 完整示例

### main.ts

```typescript
import { app, BrowserWindow } from 'electron';
import { spawn } from 'child_process';
import path from 'path';
import { registerDubbingIPC } from './ipc/dubbing';

let pythonProcess: ReturnType<typeof spawn> | null = null;

async function startPythonService(): Promise<void> {
  return new Promise((resolve, reject) => {
    // 查找项目目录（开发 vs 打包后）
    const isDev = !app.isPackaged;
    const basePath = isDev
      ? path.join(__dirname, '..')
      : path.join(process.resourcesPath);

    const projectDir = path.join(basePath, 'cosyvoice3-dubbing-api');
    const pythonBin = path.join(projectDir, 'cosyvoice3-venv', 'bin', 'python3');

    pythonProcess = spawn(pythonBin, ['-m', 'app.main'], {
      cwd: projectDir,
      env: { ...process.env, PYTHONPATH: '', no_proxy: '127.0.0.1,localhost' },
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    const timeout = setTimeout(() => reject(new Error('启动超时')), 60000);

    pythonProcess.stdout?.on('data', (d) => {
      if (d.toString().includes('Uvicorn running on')) {
        clearTimeout(timeout);
        resolve();
      }
    });
    pythonProcess.on('error', reject);
  });
}

app.whenReady().then(async () => {
  await startPythonService();
  registerDubbingIPC();

  const win = new BrowserWindow({
    width: 1200, height: 800,
    webPreferences: { preload: path.join(__dirname, 'preload.js') },
  });
  win.loadFile('dist/index.html');
});

app.on('before-quit', () => {
  pythonProcess?.kill('SIGTERM');
});
```

---

## 6. 打包部署

### 6.1 目录结构 (打包后)

```
resources/
└── cosyvoice3-dubbing-api/
    ├── app/
    ├── cosyvoice3-venv/        # 完整的 Python 虚拟环境
    ├── requirements.txt
    └── run.sh
```

### 6.2 electron-builder 配置

```yaml
# electron-builder.yml
extraResources:
  - from: cosyvoice3-dubbing-api
    to: cosyvoice3-dubbing-api
    filter:
      - "**/*"
      - "!__pycache__"
      - "!*.pyc"
```

### 6.3 macOS 注意事项

- Python venv 路径：确保 `cosyvoice3-venv/bin/python3` 在打包后仍可执行
- `DYLD_LIBRARY_PATH` 无需额外设置（MLX 是静态链接）
- 首次启动服务需要 **30-60s**（Whisper + CosyVoice3 模型下载）
- 建议在安装流程中提前下载模型缓存

### 6.4 首次启动优化

在 Electron 安装流程中加入模型预下载：

```typescript
// installer.ts — 在 NSIS / DMG 安装后执行
async function preDownloadModels() {
  const projectDir = path.join(app.getAppPath(), 'cosyvoice3-dubbing-api');
  const pythonBin = path.join(projectDir, 'cosyvoice3-venv', 'bin', 'python3');

  await exec(`${pythonBin} -c "
from mlx_audio.tts.utils import load_model
load_model('mlx-community/Fun-CosyVoice3-0.5B-2512-8bit')
  "`, { cwd: projectDir });
}
```
