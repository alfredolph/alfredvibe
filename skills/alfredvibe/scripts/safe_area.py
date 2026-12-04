#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安全区：出参考图 + 校验元素有没有越界。

用法：
  python safe_area.py                        # 打印各预设的框
  python safe_area.py --preset douyin --overlay qa/safe.svg
  python safe_area.py --layout work/layout.json      # 越界返回 1
"""
import argparse
import json
import os
import sys

W, H = 1080, 1920

# (left, top, right, bottom) —— 安全框边界，像素
PRESETS = {
    "douyin-tight": dict(left=64, top=220, right=870, bottom=1400),
    "douyin":    dict(left=48,  top=200, right=910, bottom=1420),
    "channels":  dict(left=48,  top=160, right=960, bottom=1520),
    "universal": dict(left=64,  top=200, right=936, bottom=1460),
}

DESC = {
    "douyin-tight": "抖音更保守：右侧按钮更宽、底部文案更长时用",
    "douyin": "抖音：底部文案+音乐，右侧头像/赞/评/转（默认）",
    "channels": "视频号：底部文案较窄，右侧按钮偏小",
    "universal": "四平台通用保守值，比抖音松",
}


def boxes(preset):
    if preset not in PRESETS:
        sys.exit(f"未知预设 {preset}，可选：{', '.join(PRESETS)}")
    s = PRESETS[preset]
    safe = dict(s)
    key = dict(
        left=s["left"] + 32, top=s["top"] + 60,
        right=s["right"] - 36, bottom=s["bottom"] - 220,
    )
    sub = dict(
        left=s["left"], right=s["right"],
        top=s["bottom"] - 330, bottom=s["bottom"] - 30,
    )
    return safe, key, sub


def check_layout(path):
    with open(path, "r", encoding="utf-8") as f:
        lay = json.load(f)
    preset = lay.get("preset", "universal")
    safe, key, sub = boxes(preset)
    bad = []
    for el in lay.get("elements", []):
        kind = el.get("kind", "key")
        ref = sub if kind == "subtitle" else key
        x, y, w, h = el["x"], el["y"], el["w"], el["h"]
        over = []
        if x < ref["left"]:
            over.append(f"左越界 {ref['left'] - x}px")
        if y < ref["top"]:
            over.append(f"上越界 {ref['top'] - y}px")
        if x + w > ref["right"]:
            over.append(f"右越界 {x + w - ref['right']}px")
        if y + h > ref["bottom"]:
            over.append(f"下越界 {y + h - ref['bottom']}px")
        if kind == "subtitle" and (y < sub["top"] or y + h > sub["bottom"]):
            over.append("不在字幕带内")
        if over:
            bad.append((el.get("id", "?"), kind, "; ".join(over)))
    print(f"预设 {preset}  元素 {len(lay.get('elements', []))} 个")
    if not bad:
        print("PASS  全部元素在安全区内")
        return 0
    for i, k, msg in bad:
        print(f"FAIL  {i} ({k})  {msg}")
    return 1


def svg_overlay(preset, path, guides_only=False):
    safe, key, sub = boxes(preset)
    dim = "" if guides_only else (
        f'<path d="M0 0H{W}V{H}H0Z M{safe["left"]} {safe["top"]}H{safe["right"]}V{safe["bottom"]}'
        f'H{safe["left"]}Z" fill="#000" fill-opacity="0.55" fill-rule="evenodd"/>'
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        dim,
        f'<rect x="{safe["left"]}" y="{safe["top"]}" width="{safe["right"]-safe["left"]}" '
        f'height="{safe["bottom"]-safe["top"]}" fill="none" stroke="#ff2d55" stroke-width="4"/>',
        f'<rect x="{key["left"]}" y="{key["top"]}" width="{key["right"]-key["left"]}" '
        f'height="{key["bottom"]-key["top"]}" fill="none" stroke="#ffd60a" stroke-width="3" stroke-dasharray="14 10"/>',
        f'<rect x="{sub["left"]}" y="{sub["top"]}" width="{sub["right"]-sub["left"]}" '
        f'height="{sub["bottom"]-sub["top"]}" fill="#ff2d55" fill-opacity="0.10" stroke="#ff2d55" stroke-width="2"/>',
        f'<text x="{safe["left"]+14}" y="{safe["top"]-16}" fill="#ff2d55" font-size="30" '
        f'font-family="sans-serif">安全框 {preset}</text>',
        f'<text x="{key["left"]+14}" y="{key["top"]-14}" fill="#ffd60a" font-size="28" '
        f'font-family="sans-serif">主视觉框</text>',
        f'<text x="{sub["left"]+14}" y="{sub["top"]-14}" fill="#ff2d55" font-size="28" '
        f'font-family="sans-serif">字幕带（字幕只能在这里）</text>',
        f'<text x="{W//2}" y="{H-40}" fill="#ff2d55" font-size="26" text-anchor="middle" '
        f'font-family="sans-serif">底部危险区 / 右侧危险区不得放任何需要读的信息</text>',
        "</svg>",
    ]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    print(f"已写 {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="douyin")
    ap.add_argument("--overlay", help="输出安全区 SVG 参考图")
    ap.add_argument("--layout", help="校验 layout.json")
    ap.add_argument("--guides-only", action="store_true", help="只画线，不压暗")
    args = ap.parse_args()

    if args.layout:
        sys.exit(check_layout(args.layout))

    safe, key, sub = boxes(args.preset)
    print(f"预设 {args.preset}：{DESC.get(args.preset,'')}")
    print(f"  字幕安全框  x {safe['left']}–{safe['right']}   y {safe['top']}–{safe['bottom']}")
    print(f"  主视觉安全框 x {key['left']}–{key['right']}   y {key['top']}–{key['bottom']}")
    print(f"  字幕带      x {sub['left']}–{sub['right']}   y {sub['top']}–{sub['bottom']}")
    if args.overlay:
        svg_overlay(args.preset, args.overlay, args.guides_only)


if __name__ == "__main__":
    main()
