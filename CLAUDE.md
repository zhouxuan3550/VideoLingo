# CLAUDE.md

本文件为 Claude Code (claude.ai/code) 在此仓库中工作时提供指导。

## 项目概述

VideoLingo 是一个视频翻译、本地化和配音工具，旨在生成 Netflix 级别的字幕。支持 YouTube 视频下载、WhisperX 语音识别、AI 驱动的翻译，以及多种 TTS 配音后端。

## 常用命令

```bash
# 环境搭建（推荐 - 使用 uv，自动安装 Python 3.10 及依赖）
python setup_env.py

# 启动 Streamlit 应用
.venv/bin/streamlit run st.py        # macOS/Linux
.venv\Scripts\streamlit run st.py    # Windows

# 备选：Conda 搭建（已弃用）
conda activate videolingo && python install.py

# Docker
docker build -t videolingo .
docker run -d -p 8501:8501 --gpus all videolingo
```

## 架构

### 核心流水线 (core/)

翻译流水线按编号步骤执行：

1. `_1_ytdlp.py` - 通过 yt-dlp 下载 YouTube 视频
2. `_2_asr.py` - 使用 WhisperX 进行语音识别
3. `_3_1_split_nlp.py` / `_3_2_split_meaning.py` - 基于 NLP 的字幕分段
4. `_4_1_summarize.py` / `_4_2_translate.py` - 结合术语表的上下文感知翻译
5. `_5_split_sub.py` / `_6_gen_sub.py` - 字幕格式化与生成
6. `_7_sub_into_vid.py` - 将字幕烧录到视频中
7. `_8_1_audio_task.py` / `_8_2_dub_chunks.py` - 配音音频准备
8. `_9_refer_audio.py` - 参考音频提取
9. `_10_gen_audio.py` / `_11_merge_audio.py` / `_12_dub_to_vid.py` - TTS 生成与最终配音

### 后端模块

- `core/asr_backend/` - WhisperX 实现（本地、云端、ElevenLabs）
- `core/tts_backend/` - TTS 供应商（Azure、OpenAI、GPT-SoVITS、FishTTS、Edge-TTS、自定义）
- `core/spacy_utils/` - 用于字幕分段的 NLP 处理
- `core/utils/` - 共享工具函数（音频、视频、文件处理）
- `core/st_utils/` - Streamlit UI 组件与任务运行器

### 关键文件

- `st.py` - Streamlit 应用主入口
- `config.yaml` - 所有配置（API、语言、TTS、字幕设置）
- `core/prompts.py` - 翻译任务的 LLM 提示词模板
- `core/translate_lines.py` - 核心翻译逻辑

## 配置

编辑 `config.yaml` 或通过 Streamlit 界面修改。关键配置项：

- `api.key` / `api.base_url` - LLM API 凭证（兼容 OpenAI 格式）
- `whisper.*` - 语音识别设置
- `tts_method` - 选择的 TTS 后端
- `target_language` - 翻译目标语言

## 代码风格（来自 .cursorrules）

- 使用 `# ------------` 块进行大段落注释
- 避免复杂的行内注释
- 注释和 print 语句使用英文
