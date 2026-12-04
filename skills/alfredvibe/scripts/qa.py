#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""成片闸门：规格/帧数/时长/音轨/峰值/黑帧/安全区/占位音，并出联络表与叠加图。

  python qa.py work/out/final.mp4 --spec 1080x1920 --fps 30 --expect 47.3 \
      --layout work/layout.json --anchor 0 6.5 12.1 -o work/qa

有 FAIL 时退出码 1 —— 不许交付。
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from safe_area import boxes  # noqa: E402

ROWS = []


def rec(level, item, detail):
    ROWS.append((level, item, detail))
    print(f"{level:4s}  {item:8s}  {detail}")


def sh(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def probe(path):
    code, out = sh(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                    "-of", "json", path])
    if code != 0:
        sys.exit("[FAIL] ffprobe 读不出来：" + out[-500:])
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    if not v:
        sys.exit("[FAIL] 没有视频流")
    num, den = (v.get("r_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den or 1)
    return v, a, fps, float(j["format"].get("duration", 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--spec", default="1080x1920")
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--expect", type=float, default=None, help="期望时长（秒）")
    ap.add_argument("--tol", type=float, default=0.15)
    ap.add_argument("--layout", default=None)
    ap.add_argument("--anchor", nargs="*", type=float, default=[])
    ap.add_argument("--silent", action="store_true", help="声明这是无声片")
    ap.add_argument("--work", default="work", help="找 *.mock.wav 的目录")
    ap.add_argument("-o", "--outdir", default="qa")
    args = ap.parse_args()

    if not os.path.exists(args.video):
        sys.exit(f"[FAIL] 没有这个文件：{args.video}")
    os.makedirs(args.outdir, exist_ok=True)

    v, a, fps, dur = probe(args.video)
    W, H = (int(x) for x in args.spec.lower().split("x"))

    # 1 规格
    if (v["width"], v["height"]) == (W, H):
        rec("PASS", "分辨率", f"{v['width']}x{v['height']}")
    else:
        rec("FAIL", "分辨率", f"{v['width']}x{v['height']}，应为 {W}x{H}")

    # 2 帧率
    if abs(fps - args.fps) < 0.01:
        rec("PASS", "帧率", f"{fps:.2f}")
    else:
        rec("FAIL", "帧率", f"{fps:.2f}，应为 {args.fps}")

    # 3 帧数
    nb = v.get("nb_frames")
    expect_frames = round(dur * args.fps)
    if nb and nb.isdigit():
        d = abs(int(nb) - expect_frames)
        if d <= 1:
            rec("PASS", "帧数", f"{nb}（按 {dur:.2f}s 应为 {expect_frames}）")
        else:
            rec("FAIL", "帧数", f"{nb}，按 {dur:.2f}s 应为 {expect_frames}，差 {d}")
    else:
        rec("WARN", "帧数", "容器没写 nb_frames，靠时长判断")

    # 4 时长
    if args.expect:
        d = abs(dur - args.expect)
        (rec("PASS", "时长", f"{dur:.2f}s") if d <= args.tol
         else rec("FAIL", "时长", f"{dur:.2f}s，应为 {args.expect:.2f}s，差 {d:.2f}s"))
    else:
        rec("WARN", "时长", f"{dur:.2f}s（没给 --expect，未比对）")

    # 5 音轨
    if a:
        rec("PASS", "音轨", f"{a['codec_name']} {a.get('sample_rate')}Hz {a.get('channels')}ch")
    elif args.silent:
        rec("WARN", "音轨", "无声片（已显式声明 --silent）")
    else:
        rec("FAIL", "音轨", "没有音频流，且未声明 --silent")

    # 6 峰值
    if a:
        _, out = sh(["ffmpeg", "-hide_banner", "-i", args.video, "-af", "volumedetect",
                     "-f", "null", "-"])
        m = re.search(r"max_volume:\s*(-?[\d.]+) dB", out)
        if m:
            peak = float(m.group(1))
            (rec("FAIL", "峰值", f"{peak} dB，削波了，回去降增益") if peak >= -0.1
             else rec("PASS", "峰值", f"{peak} dB（未削波）"))
        else:
            rec("WARN", "峰值", "volumedetect 没输出")

    # 7 黑帧
    _, out = sh(["ffmpeg", "-hide_banner", "-i", args.video, "-vf",
                 "blackdetect=d=0.10:pix_th=0.10", "-an", "-f", "null", "-"])
    blacks = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", out)
    if blacks:
        rec("WARN", "黑帧", f"{len(blacks)} 处：" + ", ".join(f"{s}-{e}s" for s, e in blacks[:5])
            + "（转场黑场属正常，plan.md 里要声明）")
    else:
        rec("PASS", "黑帧", "0 处")

    # 8 占位音
    mocks = []
    for root, _, files in os.walk(args.work):
        mocks += [os.path.join(root, f) for f in files if f.endswith(".mock.wav")]
    if mocks:
        rec("FAIL", "占位音", f"发现 {len(mocks)} 个 mock 音频，绝对不许交付")
    else:
        rec("PASS", "占位音", "无 mock")

    # 9 安全区
    preset = "douyin"
    if args.layout and os.path.exists(args.layout):
        with open(args.layout, "r", encoding="utf-8") as f:
            preset = json.load(f).get("preset", preset)
        code, out = sh([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "safe_area.py"), "--layout", args.layout])
        bad = [l for l in out.splitlines() if l.startswith("FAIL")]
        if bad:
            rec("FAIL", "安全区", f"{len(bad)} 处越界：" + " | ".join(bad[:3]))
        else:
            rec("PASS", "安全区", f"layout 全部在框内（preset {preset}）")
    else:
        rec("WARN", "安全区", "没给 --layout，只出叠加图，靠人看")

    # 10 联络表
    interval = max(0.8, dur / 36.0)
    sheet = os.path.join(args.outdir, "sheet.jpg")
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", args.video, "-vf",
        f"fps=1/{interval:.3f},scale=270:-1,tile=6x6:padding=4:color=white",
        "-frames:v", "1", sheet])
    if os.path.exists(sheet):
        rec("PASS", "联络表", f"{sheet}（每 {interval:.1f}s 一帧，必须逐张看）")
    else:
        rec("WARN", "联络表", "生成失败")

    # 11 安全区叠加图
    safe, key, sub = boxes(preset)
    anchors = args.anchor or [round(dur * 0.15, 2), round(dur * 0.5, 2)]
    for t in anchors:
        out = os.path.join(args.outdir, f"safe-{t:05.2f}.jpg")
        vf = (f"drawbox=x={safe['left']}:y={safe['top']}:w={safe['right']-safe['left']}:"
              f"h={safe['bottom']-safe['top']}:color=red@0.9:t=4,"
              f"drawbox=x={sub['left']}:y={sub['top']}:w={sub['right']-sub['left']}:"
              f"h={sub['bottom']-sub['top']}:color=yellow@0.8:t=3")
        sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", args.video,
            "-frames:v", "1", "-vf", vf, out])
    rec("INFO", "叠加图", f"{len(anchors)} 张在 {args.outdir}/safe-*.jpg，红=安全框 黄=字幕带")

    # 结论
    fails = [r for r in ROWS if r[0] == "FAIL"]
    warns = [r for r in ROWS if r[0] == "WARN"]
    print()
    if fails:
        print(f"结论：FAIL {len(fails)} 项 / WARN {len(warns)} 项 —— 不许交付")
    else:
        print(f"结论：PASS（WARN {len(warns)} 项，需人工确认）")

    with open(os.path.join(args.outdir, "report.txt"), "w", encoding="utf-8") as f:
        f.write(f"{os.path.abspath(args.video)}\n")
        for r in ROWS:
            f.write(f"{r[0]}\t{r[1]}\t{r[2]}\n")
        f.write(f"\n结论：{'FAIL' if fails else 'PASS'}  fail={len(fails)} warn={len(warns)}\n")

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
