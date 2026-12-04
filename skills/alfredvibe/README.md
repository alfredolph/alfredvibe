# alfredvibe

面向 VIBE 知识大赏的竖屏知识短片技能。输入一段现成文案，输出一条 9:16、1080×1920、30fps、带配音与字幕的代码渲染短片。

一期内容的组织方式：文案切成几段，就对应几个分镜，按段落顺序推进。

## 能力

| 能力 | 说明 |
| --- | --- |
| 文案成片 | 段落切分与文本校验，字幕按语义停顿切卡，与配音逐句对齐 |
| 视觉风格 | 44 套风格库，八个家族；按文案推荐三套，附样片供选 |
| 制作档位 | 基础档纯代码绘制；增强档在关键镜头引入 AI 生成图像 |
| 配音 | Breeze TTS 2，四个角色试听，情绪全片统一，选定后生成全文 |
| 渲染 | cine 引擎（three.js + DOM）逐帧计算，1080×1920@30，可定点重出 |
| 安全区 | 按抖音界面遮挡设定边界，字幕固定在底部安全带 |
| 自检 | 分辨率、帧率、帧数、时长、音轨、峰值、黑场、安全区逐项校验 |

## 环境

| 依赖 | 用途 | 安装 |
| --- | --- | --- |
| Python 3.10+ | 分段、选风格、安全区、配音、质检（仅标准库） | 系统自带 |
| ffmpeg / ffprobe | 编码、混音、联络表、峰值检测 | 加入 PATH |
| cine 环境 | 录制与混音 | `python -m venv ~/.venvs/cine` → `pip install numpy scipy pillow playwright` → `playwright install chromium-headless-shell` |

渲染引擎随技能提供，位于 `assets/cine/`，首次录制时复制到系列目录。

## 一期怎么跑

```bash
SK=~/.workbuddy-ai/skills/alfredvibe
S=<系列目录>; L=$S/lessons/01/build

python "$SK/scripts/split_script.py" copy.txt --out "$L"
python "$SK/scripts/pick_style.py" --file "$L/copy.txt"
python "$SK/scripts/breeze_tts2.py" audition --segments "$L/segments.json" --out "$L" --emotion 克制陈述
python "$SK/scripts/breeze_tts2.py" say --segments "$L/segments.json" --out "$L" --voice <voice_id>
python "$SK/scripts/record_vertical.py" 01 --still 3.2
python "$SK/scripts/record_vertical.py" 01
$CINE_PY cine/tools/finish.py 01
python "$SK/scripts/qa.py" "$L/lesson01.mp4" --expect <秒> --layout "$L/layout.json" -o "$L/qa"
```

## 配音服务接入

| 类型 | 基址 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| 官方托管 | `https://api.breeze.blue/v1` | 请求头 `xi-api-key` | 语音设计单次返回 1–3 个试听，四个候选分四次请求 |
| 自托管 | `http://127.0.0.1:7860` | 无需鉴权 | `POST /v1/audio/speech` 返回 24k 单声道 s16le 流，脚本封装为 WAV |

请求体模板位于 `~/.alfredvibe/breeze_payloads.json`，可随服务版本调整。密钥存放于 `~/.alfredvibe/breeze.env`，不写入日志与交付文件。

## 验证状态

已在本机验证：

- 段落切分与文本校验：4 段 82 字，拼接结果与原文一致
- 风格推荐：按关键词命中返回三套，同一家族不超过两套
- 竖屏补丁：七处改动全部命中，生成备份，重复执行幂等
- 成片自检：规格、帧数、峰值、黑场、安全区逐项判定，异常可拦截

待验证（需安装渲染环境后确认）：

- 整片录制：`record_vertical.py` 的完整录制流程
- 混音输出：`finish.py` 处理后是否保持 1080×1920
- 官方托管接口的字段名，首次接入建议先跑 `check` 与一段 10 秒试听

引擎的字体文件需自行放入 `cine/fonts/`，缺失时回退系统字体，排版与样片会有差异。

## 目录

```
SKILL.md              技能主入口
references/
  01-intake.md        段落切分与文本校验
  02-storyboard.md    分镜结构与竖屏构图
  03-safe-area.md     安全区边界与平台预设
  04-breeze-tts2.md   配音接入、角色试听、时间轴
  05-visual-language.md  风格库、档位、竖屏重排
  06-render.md        渲染契约与竖屏录制
  07-qa.md            成片自检
  08-pitfalls.md      常见问题对照
assets/
  styles/             44 套风格（catalog.json、STYLE.md、样片）
  cine/               渲染引擎
templates/
  storyboard.json     分镜模板
scripts/
  split_script.py     段落切分与校验
  pick_style.py       风格推荐
  safe_area.py        安全区参考图与越界校验
  breeze_tts2.py      配音服务接入
  record_vertical.py  竖屏录制
  qa.py               成片自检
```

## 许可与致谢

`assets/styles/` 与 `assets/cine/` 来自 [vibe-knowledge](https://github.com/andyhuo520/vibe-knowledge)，MIT 许可，版权归原作者所有。

Breeze TTS 2 的开源权重与自托管输出适用研究与非商业许可，商用投放请参考所使用服务的条款。
