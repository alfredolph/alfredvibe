# 渲染：cine 引擎竖屏录制

## 一句话

用 **cine**（vibe-knowledge / ai-teardown 的代码成片引擎，three.js + DOM 逐帧 `seek(t)`）。本技能不改它的思路，只把它从 1920×1080@60 改成 **1080×1920@30**。

## 契约（cine 原本就是这样，不用改）

```js
// lessons/<期号>/film.js
export const COLD = 0;                       // 冷开场长度；没有就 0
export const meta = { title: "复利为什么没用", n: 1 };
export let hits = [], blur = [], clips = [], music = [], sfx = [], sections = [];

export async function build(ctx) {
  const T = (s) => ctx.narr.t(s);            // 旁白时间点，如 T("B03")
  return [
    { from: 0, to: 6.5,
      build(root) { /* 只建一次 DOM / 场景 */ },
      render(t, u) { /* 每帧按绝对时间 t 摆状态，不许依赖上一帧 */ } },
  ];
}
```

`ctx.W` / `ctx.H` 就是舞台尺寸——竖屏补丁打完后是 1080 / 1920，构图请用这两个变量，别写死。

## 目录

```
<系列>/
  cine/                    引擎副本（本技能自带 assets/cine，首次跑会自动复制过来）
  lessons/<期号>/
    film.js                这一期
    build/timings.json     配音时间表（breeze_tts2.py say 产出）
    build/picture_v.mp4    竖屏画面
    stills/                静帧
```

`cine/index.html` 用 ES module，**必须走 HTTP**，不能 `file://`：

```bash
python -m http.server 8964 --bind 127.0.0.1 --directory <系列目录>
```

## 竖屏补丁：改了哪 7 处

`record_vertical.py` 会自动打，先备份成 `*.16x9.bak`，重复跑不会重复打：

| 文件 | 改什么 | 原值 → 新值 |
|---|---|---|
| `engine/core.js` | 舞台尺寸 | `const W = 1920, H = 1080;` → `1080, 1920` |
| `engine/core.js` | 字幕层位置 | `top:940px;width:1920px;height:90px` → `top:1120px;width:1080px;height:220px` |
| `engine/core.js` | 字幕最大宽 | `1500px` → `900px` |
| `engine/core.js` | 字幕字号 | `40px / 54px` → `52px / 70px` |
| `engine/core.js` | 上报帧率 | `fps: 60` → `fps: 30` |
| `index.html` | 舞台 CSS | `1920×1080` → `1080×1920` |
| `index.html` | canvas 属性 | `width="1920" height="1080"` → `1080 / 1920` |

字幕层的新位置是按抖音安全区算的（字幕带 1130–1430，取中段）。换平台就改 `--sub-top / --sub-h`。

**引擎版本变了怎么办**：脚本打不上补丁时会逐条打 `[警告]`，不会静默跳过。看到警告就自己看 `core.js` 里对应的那行改成什么了，然后更新 `PATCHES_CORE`。

**回退**：把 `*.16x9.bak` 改回原名即可。

## 录制

```bash
# 0) 先体检：只打补丁预览 + 开页面看有没有报错，不录
python scripts/record_vertical.py 07 --check

# 1) 出一张静帧给用户看风格（第 4 步用这个）
python scripts/record_vertical.py 07 --still 3.2

# 2) 全片
python scripts/record_vertical.py 07
#   → lessons/07/build/picture_v.mp4  1080x1920 30fps H.264
```

参数：`--fps 30 --w 1080 --h 1920 --crf 18 --from/--to 秒 --out 文件名`。

`--check` 会打印 `__film.duration`，这是**配音实测出来的总长**，不是你估的。

## 混音

画面录完，配音和音乐由 cine 的 `finish.py` 合成（它在 cine 环境里跑，需要 scipy）：

```bash
$CINE_PY cine/tools/finish.py 07
# → lessons/07/build/lesson07.mp4
```

没有 BGM 时它会只混人声。有 BGM 时比人声低 10 dB，停顿处抬 2–4 dB。

**注意**：`finish.py` 是按横屏写的，如果它读 `__film` 里的尺寸或对 clips 做坐标换算，竖屏可能要跟着调。第一次跑完必须 `ffprobe` 确认输出仍是 1080×1920——不是就说明它在某处按 1920×1080 重采样了。

## 帧数与时长必须对上

`帧数 = round(dur × 30)`，`qa.py` 会核。少一两帧通常是浮点误差，脚本里用的是 `i / fps`，不是累加。

## 坑

- **GPU 必须开。** 默认 SwiftShader 慢 30 倍。Windows 用 `--use-angle=d3d11`，macOS `--use-angle=metal`（`record_vertical.py` 已按平台选好）。
- **字体缺失。** 上游仓库不带 `cine/fonts/*.ttf`（NotoSansSC-VF、Geist、GeistMono），缺了会退回系统字体，排版和样片有差别。要一致就把这三个字体放进 `cine/fonts/`。
- **浏览器面板折叠时 rAF 不跑**，验证一律用无头录制，不要用应用内预览截图。
- **同一队列别并发录**，两路写同一个 `picture.mp4` 会写坏。
- `hits` 全片 ≤3 个，闪白压在暗画面上会发灰。
