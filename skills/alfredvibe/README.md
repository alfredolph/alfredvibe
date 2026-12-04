# alfredvibe

VIBE 知识大赏竖屏代码片流水线。**用户给文案，你出片；文案几段就是几个分镜；一个字都不改。**

## 从哪来

把 [vibe-knowledge](https://github.com/andyhuo520/vibe-knowledge)（Vibe 知识大赏，MIT）的东西搬过来，按用户要求裁剪。**冲突一律以用户要求为准**：

| vibe-knowledge 的做法 | 用户的要求 | 本技能的定法 |
|---|---|---|
| 自己选题 → 查证 → 写稿（流水线前三段） | 用户给现成文案 | **删掉**选题/查证/写稿。第 1 步只做分段 + 逐字校验，改一个字就 FAIL |
| 6 种脚本母版决定拍数与结构 | 文案几段就几个分镜 | 拍数由**段数**决定；母版降级成"镜内怎么讲"的参考 |
| 44 套风格库，推荐 3 套 + 让用户选风格和档位 | 照他的来 | **整库搬进来**（`assets/styles/`，44 套 STYLE.md + still.jpg），推荐 3 套、让用户选风格、再选档位 |
| 默认 16:9 / 1080p60 | 9:16 / 1080P / 30 帧 | 写死 1080×1920@30，不做 60 |
| 小米 MiMo 克隆音色 | Breeze TTS 2，要 key，四个角色试听 | 换引擎；情绪统一、只换角色，同段试听，用户选完才出全文 |
| 强制固定 BGM（vibe-bgm.m4a） | 没提 | 不强制。有 BGM 时比人声低 10 dB，没有就不加 |
| cine 引擎（three.js 逐帧 `seek(t)`） | 用这个引擎，和代码视频不冲突 | **照用 cine**。只把它从 1920×1080@60 竖屏化成 1080×1920@30（7 处补丁，见 `references/06-render.md`） |
| 三次确认 | 分步骤做、多问 | **四个**门：分段与分镜 / 风格与档位 / 选声 / 样片 |
| 发布包（标题、话题、封面） | 没提 | 砍掉，不在本技能范围 |

保留下来的核心：**代码逐帧渲染、旁白驱动时间、画面给关键词而不是整句、44 套风格库**。

## 环境

**做视频才装，只改技能不用装。**

| 依赖 | 用途 | 装法 |
|---|---|---|
| Python 3.10+ | 分段/选风格/安全区/配音/质检（只用标准库） | 系统自带 |
| ffmpeg / ffprobe | 编码、混音、联络表、峰值 | 在 PATH 即可 |
| cine 环境 | 录制与混音 | `python -m venv ~/.venvs/cine` → `pip install numpy scipy pillow playwright` → `playwright install chromium-headless-shell` |

cine 引擎已随技能带一份：`assets/cine/`（1.2MB）。首次录制会自动复制到系列目录，不会动技能里那份原件。

## 一期怎么跑

```bash
SK=~/.workbuddy-ai/skills/alfredvibe
S=<系列目录>; L=$S/lessons/07/build

python "$SK/scripts/split_script.py" copy.txt --out "$L"          # 1 分段 + 逐字校验
python "$SK/scripts/pick_style.py" --file "$L/copy.txt"           # 2 推荐 3 套风格（带样图）
python "$SK/scripts/breeze_tts2.py" audition --segments "$L/segments.json" --out "$L"   # 3 四角色试听（情绪统一）
python "$SK/scripts/breeze_tts2.py" say --segments "$L/segments.json" --out "$L" --voice <id>  # 4 全文配音
python "$SK/scripts/record_vertical.py" 07 --still 3.2            # 5 竖屏静帧确认
python "$SK/scripts/record_vertical.py" 07                        # 7 录画面
$CINE_PY cine/tools/finish.py 07                                  #   混音
python "$SK/scripts/qa.py" "$L/lesson07.mp4" --expect <秒> --layout "$L/layout.json" -o "$L/qa"
```

## Breeze TTS 2 的两种接法

| 类型 | 基址 | 鉴权 | 备注 |
|---|---|---|---|
| `hosted` 官方托管 | `https://api.breeze.blue/v1` | 头 `xi-api-key` | `preview_count` 单次 1–3，所以四个候选发四次 |
| `local` 自托管 | `http://127.0.0.1:7860` | 一般不需要 | `POST /v1/audio/speech` 返回 24k 单声道 s16le 流，脚本自动包成 WAV |

**官方字段名以当期文档为准。** 请求体模板在 `~/.alfredvibe/breeze_payloads.json`，对不上改那个文件，不改脚本。key 存 `~/.alfredvibe/breeze.env`，不打印、不进交付包。

## 已实测 / 未实测

**实测过**（在本机真跑）：

- 分段与逐字校验：4 段 82 字，切完拼回去与原文完全一致
- 风格推荐：`商鞅变法` → 古风（命中 3 个词）；`复利` → 象形统计 / 星空光点 / 深色数学
- 竖屏补丁：7 处全部命中，备份生成，二次运行报"已打过"（幂等），`--check` 不落盘
- 成片闸门：故意放 `.mock.wav` 能正确 FAIL；规格/帧数/峰值/黑帧/安全区叠加图全通

**没实测**（环境没装，做视频时验）：

- `record_vertical.py` 真正跑一遍录制（要 playwright + numpy + GPU）
- `finish.py` 混音后是否仍是 1080×1920 —— 它按横屏写的，可能要跟着调
- Breeze 官方托管的字段名（`voice_description` / `preview_count` / `voice_name`），首次接通用 `check` + 10 秒短试听验

**已知缺件**：上游仓库不带 `cine/fonts/`（NotoSansSC-VF / Geist / GeistMono），缺了会退回系统字体，排版和样片有差别。

**平台安全区**是保守值，不是真机实测。默认按抖音（`douyin`），被挡就把对应边再内缩 40px，改 `scripts/safe_area.py` 的 `PRESETS`。

## 目录

```
SKILL.md              主入口：铁律 + 八步 + 四个门
references/
  01-intake.md        接稿分段：一字不改，怎么切
  02-storyboard.md    一段一镜，竖屏三段式构图
  03-safe-area.md     1080×1920 的三个框与各平台预设
  04-breeze-tts2.md   key、四角色、情绪、时间戳
  05-visual-language.md  44 套风格怎么推荐、档位、16:9→9:16
  06-render.md        cine 契约、竖屏补丁、录制
  07-qa.md            闸门：量什么、不过怎么办
  08-pitfalls.md      踩坑对照表
assets/
  styles/             44 套风格（catalog.json + STYLE.md + still.jpg）
  cine/               cine 引擎副本（1.2MB）
templates/
  storyboard.json     分镜六字段
scripts/
  split_script.py     分段 + 逐字校验
  pick_style.py       按文案推荐 3 套风格
  safe_area.py        安全区参考图 + 越界校验
  breeze_tts2.py      check / audition / say
  record_vertical.py  竖屏补丁 + 静帧 + 录制
  qa.py               成片闸门
```

## 许可

- 风格库、cine 引擎、STYLE.md 来自 vibe-knowledge（MIT），版权归原作者。
- Breeze TTS 2 开源权重与自托管输出受**研究/非商业**许可约束；商用投放前自行确认托管服务条款，不要替用户判断"应该没事"。
