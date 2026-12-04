# alfredvibe

VIBE 知识大赏的竖屏代码片技能。用户给一段现成文案，从 44 套风格库里选风格和档位，用 Breeze TTS 2 配音，cine 引擎逐帧渲染成 9:16 的知识短片。

**文案有几段，就是几个分镜；一个字都不改。**

## 制作约定

- **文案一字不改**：只允许折行、按语义停顿切字幕卡。分段后逐字校验回原文，不一致直接停。
- **段数 = 镜数**：不合并、不拆分；长段落靠镜内节拍解决。
- **规格写死**：9:16、1080×1920、30fps、H.264 + AAC、MP4。
- **安全区以抖音为准**：字幕带 1090–1390，字幕与关键信息不得越界，交付前出叠加图肉眼过。
- **配音只换角色**：情绪全片定一条，四个候选共用同一条；四个候选之间只换音色（性别、年龄、音区、气声），一次只动一个变量。
- **引擎用 cine**：three.js + DOM 逐帧 `seek(t)`，从 1920×1080@60 竖屏化为 1080×1920@30，改动做成可回退的自动补丁。
- **分步做**：四个确认门——分段与分镜 / 风格与档位 / 选声 / 样片。沉默不等于同意。
- **量过才交**：分辨率、帧率、帧数、时长、音轨、峰值、黑帧、安全区，逐项从产物里量。

## 使用流程

| 步 | 技能完成的工作 | 用户要做的选择 |
| --- | --- | --- |
| 1 接稿分段 | 切段、逐字校验、写分镜草案 | 确认段数与分镜 |
| 2 风格与档位 | 从 44 套里推荐 3 套，附原作者样图 | 选风格、选档位（基础 0 积分 / 增强需生图） |
| 3 选声 | 要 Breeze key，定一条情绪，出四个角色试听 | 选 1/2/3/4 |
| 4 全文配音 | 复用选定 voice_id 生成全文，取时间戳 | 听一遍，确认读音与停顿 |
| 5 竖屏静帧 | 出一张 1080×1920 静帧 | 确认构图与字号 |
| 6 动态样片 | 15–20 秒，含真实配音 | 确认节奏与动效 |
| 7 全片 | 逐帧录制 + 混音 | — |
| 8 闸门与交付 | 成片闸门 + 联络表 + 安全区叠加图 | 收片 |

## 目录

```
skills/alfredvibe/
  SKILL.md            主入口：铁律 + 八步 + 四个门
  README.md           来源取舍、环境、实测与未实测清单
  references/         8 份规范（分段、分镜、安全区、配音、风格、渲染、闸门、踩坑）
  assets/styles/      44 套风格（catalog.json + STYLE.md + still.jpg）
  assets/cine/        cine 引擎副本
  scripts/            split_script / pick_style / safe_area / breeze_tts2 / record_vertical / qa
  templates/          storyboard.json
```

## 安装

```bash
cp -r skills/alfredvibe ~/.workbuddy-ai/skills/
```

做视频时再装 cine 环境（只改技能不用装）：

```bash
python -m venv ~/.venvs/cine
~/.venvs/cine/bin/pip install numpy scipy pillow playwright
~/.venvs/cine/bin/python -m playwright install chromium-headless-shell
```

## 许可

- `assets/styles/`、`assets/cine/` 来自 [vibe-knowledge](https://github.com/andyhuo520/vibe-knowledge)，MIT，版权归原作者。
- Breeze TTS 2 开源权重与自托管输出受研究/非商业许可约束；商用投放前请自行确认托管服务条款。
