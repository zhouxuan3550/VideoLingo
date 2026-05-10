# VideoLingo 界面优化迁移指南

这份文档用于把当前这台机器上的 VideoLingo 界面优化，迁移到另一台机器上的 VideoLingo。优化目标是让 Streamlit 页面更清爽、更像一个制作工作台，同时尽量不碰字幕翻译、ASR、TTS、合成等核心处理流程。

## 优化原则

- 只优先改 UI 层：`st.py`、`core/st_utils/*`、`translations/*.json`。
- 不改字幕翻译主流程：不要随便改 `core/_2_asr.py`、`core/_4_2_translate.py`、`core/_7_sub_into_vid.py`、`core/_10_gen_audio.py` 等任务逻辑。
- 每改完一小步都验证：先编译，再启动 Streamlit 页面。
- 如果页面能变好但功能风险变高，果断放弃那项优化。
- 如果家里那台 VideoLingo 版本不同，不要整文件覆盖，建议逐段迁移。

## 已完成的界面优化

### 1. 全局视觉主题

涉及文件：

- `core/st_utils/imports_and_utils.py`

优化内容：

- 隐藏 Streamlit 顶部默认工具条和黑色 header。
- 将整体背景改成暖白色渐变。
- 控件、折叠栏、输入框统一成绿色系。
- 下载按钮改成浅绿色安全样式。
- 主按钮改成更醒目的绿色渐变。
- 步骤徽标、状态卡片、运行状态卡片增加统一样式。

迁移重点：

- 找到 `button_style = """ ... """`。
- 把里面的全局 CSS 按当前机器版本迁移过去。
- 重点检查这些变量：

```css
:root {
    --vl-ink: #15201d;
    --vl-muted: #61706b;
    --vl-control: #1f6f63;
    --vl-control-hover: #18584f;
    --vl-paper: #fbfaf5;
    --vl-surface: #ffffff;
    --vl-line: rgba(34, 61, 55, 0.14);
    --vl-green: #1f6f63;
    --vl-green-soft: #dff2ea;
    --vl-amber: #c17f24;
    --vl-red: #b5473f;
}
```

### 2. 主页面工作台结构

涉及文件：

- `st.py`

优化内容：

- 增加顶部 Hero 区。
- 增加源视频、字幕、配音的状态卡片。
- 增加主页面“常用配置 / 制作参数”区域。
- 把识别语言、目标语言、WhisperX 运行环境、TTS 方法、人声分离、烧录字幕放到主页面。
- Step 1/2/3 显示“已就绪 / 进行中 / 待处理”状态徽标。
- “开始处理字幕”和“开始音频处理”使用主按钮。

关键新增函数：

```python
def _render_header():
    ...

def _render_status_overview():
    ...

def _render_quick_setup_panel():
    ...

def _render_step_intro(kicker, title, steps, status_label, status_state):
    ...
```

主函数结构应类似：

```python
def main():
    st.markdown(button_style, unsafe_allow_html=True)
    with st.sidebar:
        st.image("docs/logo.png", width=300)
        page_setting()
        st.markdown(give_star_button, unsafe_allow_html=True)

    _render_header()
    _render_status_overview()
    _render_quick_setup_panel()
    st.markdown('<div class="vl-divider"></div>', unsafe_allow_html=True)
    download_video_section()
    text_processing_section()
    audio_processing_section()
```

### 3. 侧边栏瘦身

涉及文件：

- `core/st_utils/sidebar_setting.py`

优化内容：

- 侧边栏宽度从大约 `420px` 收到 `350px`。
- 保留显示语言。
- 保留健康检查。
- 保留 LLM 配置。
- 字幕设置只保留高级密钥提示，不再重复显示识别语言、目标语言、运行环境、人声分离、烧录字幕。
- 配音设置不再重复选择 TTS 方法，只显示当前 TTS 方法对应的高级参数。

迁移重点：

```python
with st.expander(t("Subtitles Settings"), expanded=False):
    st.caption(t("Change common subtitle settings in Production Setup."))
    runtime = load_key("whisper.runtime")
    if runtime == "cloud":
        config_input(t("WhisperX 302ai API"), "whisper.whisperX_302_api_key")
    elif runtime == "elevenlabs":
        config_input(t("ElevenLabs API"), "whisper.elevenlabs_api_key")
    else:
        st.caption(t("No extra subtitle provider keys are needed for local runtime."))
```

配音设置里保留：

```python
current_tts_method = load_key("tts_method")
if current_tts_method not in TTS_METHODS:
    current_tts_method = "doubao_tts"
select_tts = current_tts_method
st.caption(t("Current TTS method: {method}").replace("{method}", select_tts))
```

不要在侧边栏里再放一个 `st.selectbox(t("TTS Method"), ...)`，否则会和主页面重复。

### 4. Step 1 上传下载区优化

涉及文件：

- `core/st_utils/download_video_section.py`

优化内容：

- Step 1 使用和 Step 2/3 一致的流程卡片头。
- 有视频时显示“已就绪”。
- 没有视频时显示“待处理”。
- “下载视频”改成主按钮。
- “删除并重新选择”铺满宽度。
- 修复 `st.button(width="stretch")` 的兼容问题，改用 `use_container_width=True`。

注意：

- 这里不要改变 `download_video_ytdlp()`、`find_video_files()`、上传保存逻辑。
- 只改展示和按钮参数。

### 5. 翻译文案补充

涉及文件：

- `translations/zh-CN.json`
- `translations/en.json`

新增或确认存在这些 key：

```json
"Common Settings": "常用配置",
"Production Setup": "制作参数",
"Only the settings you change often live here. Provider keys and voice details stay in Advanced Settings.": "这里只放经常调整的参数。服务商密钥和音色细节仍保留在侧边栏高级设置里。",
"Change common subtitle settings in Production Setup.": "常用字幕参数请在主页面的制作参数中调整。",
"No extra subtitle provider keys are needed for local runtime.": "本地运行环境无需额外字幕服务商密钥。",
"Current TTS method: {method}": "当前 TTS 方法：{method}",
"In progress": "进行中"
```

英文文件也要加同名 key，值可以直接用英文原文。

## 推荐迁移顺序

1. 先备份家里那台的项目。

```bash
cp -R VideoLingo VideoLingo.backup
```

2. 先迁移全局样式。

```text
core/st_utils/imports_and_utils.py
```

3. 再迁移主页面结构。

```text
st.py
```

4. 再迁移侧边栏瘦身。

```text
core/st_utils/sidebar_setting.py
```

5. 再迁移 Step 1 上传下载区。

```text
core/st_utils/download_video_section.py
```

6. 最后补翻译 key。

```text
translations/zh-CN.json
translations/en.json
```

## 验证命令

每迁移完一批文件，建议运行：

```bash
python -m compileall st.py core/st_utils/sidebar_setting.py core/st_utils/download_video_section.py core/st_utils/imports_and_utils.py
python -m json.tool translations/zh-CN.json >/dev/null
python -m json.tool translations/en.json >/dev/null
```

启动页面：

```bash
.venv/bin/streamlit run st.py --server.port 8502 --server.headless true
```

检查页面是否可访问：

```bash
curl -s -o /tmp/videolingo_streamlit_check.html -w '%{http_code}\n' http://localhost:8502/
```

返回 `200` 表示页面至少正常启动。

## 功能风险检查

迁移后重点看这些功能：

- 能否打开页面。
- 主页面“制作参数”能否显示。
- 侧边栏能否展开 LLM、字幕设置、配音设置。
- Step 1 有视频时是否显示“已就绪”。
- Step 2 有字幕输出时是否显示“已就绪”。
- Step 3 未配音时是否显示“待处理”。
- “开始处理字幕”按钮是否还在。
- “开始音频处理”按钮是否还在。
- 下载字幕视频、下载 SRT、归档按钮是否还在。

如果出现 `NameError`，优先检查：

- `st.py` 是否导入了 `load_key` 和 `update_key`。
- `st.py` 是否导入了 `LANGS`、`TTS_METHODS`、`WHISPER_RUNTIMES`。
- 翻译 JSON 是否少逗号或少 key。

## 不建议迁移的方式

- 不建议直接把整台机器的 `config.yaml` 覆盖到家里那台，因为里面可能有 API Key 和本地路径。
- 不建议直接覆盖整个 `core/` 目录，因为可能带入不必要的功能性改动。
- 不建议在没有备份的情况下修改 `st.py`。
- 不建议为了好看改任务函数，例如 `_get_text_steps()`、`_get_audio_steps()` 里的执行顺序。

## 如果家里版本差异较大

如果家里那台 VideoLingo 的代码结构和当前机器差异较大，优先只迁移三块：

- `button_style` 里的 CSS。
- `st.py` 里的 `_render_header()`、`_render_status_overview()`、`_render_quick_setup_panel()`。
- 侧边栏删除重复项的思路。

不要强行整文件覆盖。版本差异大时，最稳的方式是对照当前机器的改动，一段一段贴过去，然后每一步都跑验证命令。
