# alfredvibe

面向 VIBE 知识大赏的竖屏知识短片技能。输入一段现成文案，输出一条 9:16、1080×1920、30fps、带配音与字幕的代码渲染短片。

## 能力

- **文案直接成片**　把文案切成段落，每段对应一个分镜，按段落顺序组织叙事节奏。字幕按语义停顿切分，与配音逐句对齐。
- **44 套视觉风格**　内置东方、暗场概念、明亮流行、印刷与纸、图解与设计、剪辑与纪实、电影感、游戏八个家族，每套包含完整的视觉规格与样片。系统按文案内容推荐三套，由用户选定。
- **两种制作档位**　基础档全部由代码绘制；增强档在关键镜头引入 AI 生成图像，适合需要写实画面的题材。
- **Breeze TTS 2 配音**　为同一段文案生成四个角色试听，覆盖不同性别、年龄与音区。情绪在全片统一，四个候选只换音色，用户选定的就是最终音色。
- **代码逐帧渲染**　cine 引擎以 three.js 与 DOM 逐帧计算画面，同一个时间点重复渲染结果完全一致，画面可随时重出。
- **字幕与安全区**　字幕固定在底部安全带内，按抖音界面遮挡设定边界，关键信息不进入遮挡区域。
- **成片自检**　对分辨率、帧率、帧数、时长、音轨、峰值、黑场与安全区逐项校验，并输出联络表供人工复核。

## 使用流程

| 步骤 | 系统完成 | 用户确认 |
| --- | --- | --- |
| 接稿分段 | 切分段落、校验文本、撰写分镜草案 | 段数与分镜 |
| 风格与档位 | 推荐三套风格并附样片 | 风格、档位 |
| 选声 | 定一条情绪，生成四个角色试听 | 音色编号 |
| 全文配音 | 复用选定音色生成全文，取时间轴 | 读音与停顿 |
| 竖屏静帧 | 输出一张 1080×1920 静帧 | 构图与字号 |
| 动态样片 | 制作 15–20 秒片段，含真实配音 | 节奏与动效 |
| 全片 | 逐帧录制、混音 | — |
| 交付 | 成片自检、联络表、安全区叠加图 | 收片 |

每一步完成后进入下一环节，确认节点由用户决定。

## 快速开始

```bash
# 安装技能
cp -r skills/alfredvibe ~/.workbuddy-ai/skills/

# 安装渲染环境
python -m venv ~/.venvs/cine
~/.venvs/cine/bin/pip install numpy scipy pillow playwright
~/.venvs/cine/bin/python -m playwright install chromium-headless-shell
```

一期内容的完整流程：

```bash
SK=~/.workbuddy-ai/skills/alfredvibe
L=<系列目录>/lessons/01/build

python "$SK/scripts/split_script.py" copy.txt --out "$L"
python "$SK/scripts/pick_style.py" --file "$L/copy.txt"
python "$SK/scripts/breeze_tts2.py" audition --segments "$L/segments.json" --out "$L" --emotion 克制陈述
python "$SK/scripts/breeze_tts2.py" say --segments "$L/segments.json" --out "$L" --voice <voice_id>
python "$SK/scripts/record_vertical.py" 01 --still 3.2
python "$SK/scripts/record_vertical.py" 01
python "$SK/scripts/qa.py" "$L/lesson01.mp4" --expect <秒> --layout "$L/layout.json" -o "$L/qa"
```

## 目录结构

```
skills/alfredvibe/
  SKILL.md            技能主入口
  README.md           安装与命令参考
  references/         八份规范：分段、分镜、安全区、配音、风格、渲染、闸门、踩坑
  assets/styles/      44 套风格，含 catalog.json、每套 STYLE.md 与样片
  assets/cine/        cine 渲染引擎
  scripts/            六个工具脚本
  templates/          分镜模板
```

## 工具脚本

| 脚本 | 作用 |
| --- | --- |
| `split_script.py` | 切分段落、校验文本、生成分镜草案 |
| `pick_style.py` | 按文案推荐三套风格，输出样片路径 |
| `safe_area.py` | 生成安全区参考图，校验元素是否越界 |
| `breeze_tts2.py` | 服务探测、角色试听、全文配音与时间轴 |
| `record_vertical.py` | 竖屏录制：输出静帧或整片 1080×1920@30 |
| `qa.py` | 成片自检，输出联络表与安全区叠加图 |

## 许可与致谢

`assets/styles/` 与 `assets/cine/` 来自 [vibe-knowledge](https://github.com/andyhuo520/vibe-knowledge)，MIT 许可，版权归原作者所有。

Breeze TTS 2 的开源权重与自托管输出适用研究与非商业许可，商用投放请参考所使用服务的条款。
