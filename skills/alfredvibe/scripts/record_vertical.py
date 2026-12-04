#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cine 竖屏录制器：把 cine 引擎的 1920x1080@60 改成 1080x1920@30，不动原引擎文件。

cine 的 record.py 和 engine/core.js 里写死了横屏尺寸，这个脚本做两件事：
  1) 给「系列副本」的 cine/engine/core.js 和 cine/index.html 打一个可回退的补丁
     （先备份成 *.16x9.bak，重复跑不会重复打）
  2) 用 playwright 逐帧 seek + 截图，管道喂给 ffmpeg 出 1080x1920@30

用法（在系列目录 examples/<系列> 下跑）：
  python record_vertical.py 07 --check                 # 只体检：打印要改什么、页面报不报错
  python record_vertical.py 07 --still 3.2             # 出一张 3.2 秒的静帧，给用户看风格
  python record_vertical.py 07                         # 全片录制 → lessons/07/build/picture_v.mp4

依赖（做视频时才装，做技能时不装）：
  python -m venv ~/.venvs/cine && ~/.venvs/cine/bin/pip install numpy pillow playwright
  ~/.venvs/cine/bin/python -m playwright install chromium-headless-shell
"""
import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# 1080x1920 竖屏：字幕带取自 douyin 预设（安全底 1420，字幕带 1090-1390）
DEF = dict(W=1080, H=1920, FPS=30, SUB_TOP=1120, SUB_H=220, SUB_MAXW=900,
           SUB_FONT=52, SUB_LH=70)

PATCHES_CORE = [
    # (说明, 原串, 新串)
    ("舞台尺寸", "const W = 1920, H = 1080;", "const W = {W}, H = {H};"),
    ("字幕层位置", "left:0;top:940px;width:1920px;height:90px;",
     "left:0;top:{SUB_TOP}px;width:{W}px;height:{SUB_H}px;"),
    ("字幕最大宽", "max-width:1500px", "max-width:{SUB_MAXW}px"),
    ("字幕字号", "font-size:40px;line-height:54px", "font-size:{SUB_FONT}px;line-height:{SUB_LH}px"),
    ("上报帧率", "fps: 60", "fps: {FPS}"),
]

PATCHES_HTML = [
    ("舞台 CSS", "width: 1920px; height: 1080px;", "width: {W}px; height: {H}px;"),
    ("画布属性", 'width="1920" height="1080"', 'width="{W}" height="{H}"'),
]


def need(mod):
    try:
        __import__(mod)
    except ImportError:
        sys.exit(f"缺 {mod}。竖屏录制要 cine 环境（做视频时才装）：\n"
                 f"  python -m venv ~/.venvs/cine\n"
                 f"  ~/.venvs/cine/bin/pip install numpy pillow playwright\n"
                 f"  ~/.venvs/cine/bin/python -m playwright install chromium-headless-shell")


def find_cine(series_dir):
    cine = Path(series_dir) / "cine"
    if (cine / "index.html").exists():
        return cine
    src = Path(__file__).resolve().parent.parent / "assets" / "cine"
    if (src / "index.html").exists():
        print(f"系列里没有 cine，从技能自带引擎复制一份 → {cine}")
        shutil.copytree(src, cine)
        if not (cine / "fonts").exists():
            print("  注意：引擎不带字体文件（上游仓库就没有）。缺 fonts/NotoSansSC-VF.ttf 会退回系统字体，"
                  "排版和样片会有差别。要一致就把这两个字体放进 cine/fonts/。")
        return cine
    sys.exit(f"没找到 cine 引擎：{cine}/index.html 不存在，技能自带的那份也没了。\n"
             f"重新安装技能，或按 vibe-knowledge 建系列（new_series.py --style cine）。")


def apply_patches(text, rules, cfg, label, check_only=False, log=None):
    out, changed = text, []
    for name, old, new in rules:
        new = new.format(**cfg)
        if old in out:
            out = out.replace(old, new)
            changed.append((name, old, new))
        elif new in out:
            log.append(f"  [已打过] {label} · {name}")
        else:
            log.append(f"  [跳过]   {label} · {name} —— 原文里找不到 {old!r}，引擎版本可能变了")
    return out, changed


def patch_engine(cine, cfg, check_only=False, log=None):
    log = log if log is not None else []
    for fname, rules in (("engine/core.js", PATCHES_CORE), ("index.html", PATCHES_HTML)):
        p = cine / fname
        text = p.read_text(encoding="utf-8")
        out, changed = apply_patches(text, rules, cfg, fname, check_only, log)
        if not changed:
            continue
        if check_only:
            for name, old, new in changed:
                log.append(f"  [待改]   {fname} · {name}\n           - {old}\n           + {new}")
            continue
        bak = p.with_suffix(p.suffix + ".16x9.bak")
        if not bak.exists():
            shutil.copy2(p, bak)
            log.append(f"  [备份]   {bak.name}")
        p.write_text(out, encoding="utf-8")
        for name, old, new in changed:
            log.append(f"  [已改]   {fname} · {name}")
    # 体检：按规则回查，还有旧串就说明引擎版本变了、这条没打上
    if not check_only:
        for fname, rules in (("engine/core.js", PATCHES_CORE), ("index.html", PATCHES_HTML)):
            text = (cine / fname).read_text(encoding="utf-8")
            for name, old, new in rules:
                if old in text:
                    log.append(f"  [警告]   {fname} · {name} 仍是横屏原串，这条没打上（引擎版本可能变了）")
    return log


def find_chrome():
    if os.environ.get("CINE_CHROME"):
        return os.environ["CINE_CHROME"]
    pats = [
        Path.home().glob("Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-mac-*/chrome-headless-shell"),
        Path(os.environ.get("LOCALAPPDATA", "")) .glob("ms-playwright/chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"),
        Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/chrome-linux/chrome-headless-shell"),
    ]
    found = []
    for g in pats:
        found += list(g)
    if not found:
        return None
    def ver(p):
        m = re.search(r"-(\d+)$", p.parts[-3] if "win64" in str(p) or "mac-" in str(p) else p.parts[-2])
        return int(m.group(1)) if m else 0
    return str(sorted(found, key=ver)[-1])


def gpu_args():
    if sys.platform == "darwin":
        return ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"]
    if sys.platform == "win32":
        return ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist",
                "--disable-gpu-sandbox", "--enable-unsafe-swiftshader"]
    return ["--use-angle=gl", "--enable-gpu", "--ignore-gpu-blocklist"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lesson")
    ap.add_argument("--series", default=".", help="系列目录（含 cine/ 和 lessons/）")
    ap.add_argument("--port", default="8964")
    ap.add_argument("--from", dest="t0", default=None)
    ap.add_argument("--to", dest="t1", default=None)
    ap.add_argument("--crf", default="18")
    ap.add_argument("--out", default="picture_v.mp4")
    ap.add_argument("--fps", type=int, default=DEF["FPS"])
    ap.add_argument("--w", type=int, default=DEF["W"])
    ap.add_argument("--h", type=int, default=DEF["H"])
    ap.add_argument("--sub-top", type=int, default=DEF["SUB_TOP"])
    ap.add_argument("--sub-h", type=int, default=DEF["SUB_H"])
    ap.add_argument("--check", action="store_true", help="只体检：打补丁预览 + 打开页面看有没有报错")
    ap.add_argument("--still", default=None, help="只出这一秒的静帧 PNG")
    ap.add_argument("--no-patch", action="store_true", help="跳过打补丁（引擎已经改过）")
    args = ap.parse_args()

    need("numpy"); need("PIL"); need("playwright")
    import numpy as np
    from PIL import Image
    from playwright.sync_api import sync_playwright

    cfg = dict(DEF, W=args.w, H=args.h, FPS=args.fps, SUB_TOP=args.sub_top, SUB_H=args.sub_h)
    cine = find_cine(args.series)

    log = []
    if not args.no_patch:
        patch_engine(cine, cfg, check_only=args.check, log=log)
    print(f"cine 竖屏 {'体检' if args.check else '补丁'}：")
    print("\n".join(log) if log else "  （无改动）")

    lesson_dir = Path(args.series) / "lessons" / args.lesson
    out = lesson_dir / "build" / args.out
    out.parent.mkdir(parents=True, exist_ok=True)

    if args.check:
        print(f"\n下一步：确认端口 {args.port} 上有静态服务（ES module 不能 file:// 打开）：")
        print(f"  python -m http.server {args.port} --bind 127.0.0.1 --directory {Path(args.series).resolve()}")

    with sync_playwright() as p:
        exe = find_chrome()
        kw = dict(args=gpu_args())
        if exe:
            kw["executable_path"] = exe
        b = p.chromium.launch(**kw)
        pg = b.new_page(viewport={"width": cfg["W"], "height": cfg["H"]})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{args.port}/cine/index.html?lesson={args.lesson}&capture")
        pg.wait_for_function("window.__film && window.__film.ready", timeout=180000)
        info = pg.evaluate("({from: __film.from, duration: __film.duration, blur: __film.blur, fps: __film.fps})")
        t0 = float(args.t0 if args.t0 is not None else info["from"])
        t1 = float(args.t1 if args.t1 is not None else info["duration"])
        print(f"片长 {info['duration']:.2f}s  起点 {t0:.2f}s  终点 {t1:.2f}s  "
              f"帧率 {cfg['FPS']}  画面 {cfg['W']}x{cfg['H']}")

        def shot(t):
            pg.evaluate("(t) => window.__film.seek(t)", t)
            return np.asarray(Image.open(io.BytesIO(pg.screenshot(type="jpeg", quality=95))).convert("RGB"))

        if args.still:
            frame = shot(float(args.still))
            png = lesson_dir / "stills" / f"vertical-{float(args.still):05.2f}.png"
            png.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(frame).save(png)
            print(f"→ {png}  {frame.shape[1]}x{frame.shape[0]}")
            b.close()
            if errs:
                print("页面报错：", errs[:5])
                sys.exit(1)
            return

        if args.check:
            b.close()
            if errs:
                print("页面报错：", errs[:5])
                sys.exit(1)
            print("页面无报错，__film 已就绪。可以开始录制。")
            return

        n0, n1 = round(t0 * cfg["FPS"]), round(t1 * cfg["FPS"])
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{cfg['W']}x{cfg['H']}", "-r", str(cfg["FPS"]), "-i", "-",
             "-c:v", "libx264", "-preset", "slow", "-crf", args.crf,
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
            stdin=subprocess.PIPE)
        st = time.time()
        for i in range(n0, n1):
            t = i / cfg["FPS"]
            if any(a <= t < z for a, z in info["blur"]):
                k = 4
                acc = np.zeros((cfg["H"], cfg["W"], 3), np.float32)
                for j in range(k):
                    acc += shot(t + ((j + 0.5) / k - 0.5) * 0.5 / cfg["FPS"]).astype(np.float32)
                frame = (acc / k + 0.5).astype(np.uint8)
            else:
                frame = shot(t)
            enc.stdin.write(frame.tobytes())
            if (i - n0) % 300 == 0:
                el, done = time.time() - st, i - n0 + 1
                print(f"  {t:7.2f}s  {done}/{n1 - n0}  {el:5.0f}s  ≈剩 {el / done * (n1 - n0 - done):5.0f}s", flush=True)
        b.close()
        enc.stdin.close()
        enc.wait()
        if errs:
            print("页面报错：", errs[:5])
            sys.exit(1)
        print(f"→ {out}  ({time.time() - st:.0f}s)")


if __name__ == "__main__":
    main()
