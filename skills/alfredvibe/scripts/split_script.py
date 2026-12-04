#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""接稿分段：切段 + 逐字校验 + 出分镜草案。

铁律：只切不改。脚本会逐字比对分段结果与原文，不一致直接退出。
"""
import argparse
import json
import os
import re
import sys

SENT_END = "。！？…!?"
CLOSERS = "」』”’）)】》"
CPS = 5.2  # 中文口播估算字/秒，仅用于排期参考


def read_text(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()


def split_paragraphs(raw):
    """返回 (段列表, 切分模式)。段内容只做 strip，不删字。"""
    body = raw.replace("\r\n", "\n").replace("\r", "\n")
    if re.search(r"\n[ \t\u3000]*\n", body):
        chunks = re.split(r"\n[ \t\u3000]*\n", body)
        mode = "空行分段"
    elif "\n" in body:
        chunks = body.split("\n")
        mode = "换行分段"
    else:
        chunks = []
        buf = ""
        for i, ch in enumerate(body):
            buf += ch
            nxt = body[i + 1] if i + 1 < len(body) else ""
            if ch in SENT_END and nxt not in SENT_END and nxt not in CLOSERS:
                chunks.append(buf)
                buf = ""
        if buf:
            chunks.append(buf)
        mode = "句末标点自动分段"
    segs = [c.strip() for c in chunks if c.strip()]
    return segs, mode


def squash(s):
    return re.sub(r"\s+", "", s)


def verify(segs, raw):
    a, b = squash("".join(segs)), squash(raw)
    if a == b:
        return True, None
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return False, (i, a[max(0, i - 12):i + 12], b[max(0, i - 12):i + 12])
    return False, (min(len(a), len(b)), a[len(b):][:20], b[len(a):][:20])


def sub_cards(text, limit=15):
    """把一段切成字幕卡：优先在标点处断，标点跟前面走，不改字。"""
    cards, buf, i, n = [], "", 0, len(text)
    while i < n:
        ch = text[i]
        buf += ch
        i += 1
        if ch in "，。、；：？！,;:?!" and len(buf) >= 6:
            while i < n and text[i] in CLOSERS:
                buf += text[i]
                i += 1
            cards.append(buf)
            buf = ""
        elif len(buf) >= limit:
            while i < n and (text[i] in "，。、；：？！,;:?!" or text[i] in CLOSERS):
                buf += text[i]
                i += 1
            cards.append(buf)
            buf = ""
    if buf:
        if cards and len(buf) < 4:
            cards[-1] += buf
        else:
            cards.append(buf)
    return cards


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("copy", nargs="?", help="文案文件（UTF-8）")
    ap.add_argument("--text", help="直接给文案字符串")
    ap.add_argument("--out", default="work", help="工作区目录，默认 work/")
    ap.add_argument("--preset", default="douyin", help="安全区预设 douyin|douyin-tight|channels|universal（默认抖音）")
    args = ap.parse_args()

    if args.text:
        raw = args.text
    elif args.copy:
        raw = read_text(args.copy)
    else:
        sys.exit("需要文案：给文件路径，或用 --text")

    segs, mode = split_paragraphs(raw)
    if not segs:
        sys.exit("文案是空的")

    ok, diff = verify(segs, raw)
    if not ok:
        print("[FAIL] 逐字校验不通过——分段动了原文，停止。", file=sys.stderr)
        print(f"  位置 {diff[0]}\n  分段: …{diff[1]}…\n  原文: …{diff[2]}…", file=sys.stderr)
        sys.exit(2)

    total = sum(len(s) for s in segs)
    os.makedirs(args.out, exist_ok=True)
    for sub in ("voices", "qa", "stills"):
        os.makedirs(os.path.join(args.out, sub), exist_ok=True)

    with open(os.path.join(args.out, "copy.txt"), "w", encoding="utf-8") as f:
        f.write(raw if raw.endswith("\n") else raw + "\n")

    data = {
        "mode": mode,
        "total_chars": total,
        "verified": True,
        "segments": [],
    }
    for i, s in enumerate(segs, 1):
        cards = sub_cards(s)
        data["segments"].append({
            "id": f"S{i:02d}",
            "text": s,
            "chars": len(s),
            "est_sec": round(len(s) / CPS, 1),
            "cards": [{"text": c, "chars": len(c)} for c in cards],
        })

    with open(os.path.join(args.out, "segments.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # 分镜草案
    rows = []
    for seg in data["segments"]:
        rows.append(
            f"| {seg['id']} | {seg['chars']} | {seg['est_sec']} | {len(seg['cards'])} | （待填：这一镜让观众明白什么） | （待填） |"
        )
    sb = f"""# 分镜草案

- 切分模式：{mode}
- 段数：{len(segs)}（**段数 = 镜数**）
- 总字数：{total}
- 预估总时长：{round(total / CPS, 1)} 秒（配音实测后替换）

| 镜 | 字数 | 预估秒 | 字幕卡 | 画面意图（一句话） | 主体 / 动作 |
|---|---|---|---|---|---|
{chr(10).join(rows)}

## 每镜要填满的六件事

`intent` 意图 / `hook` 第一眼 / `subject` 主体与区域 / `motion` 怎么动 / `subtitle` 字幕卡 / `beat` 镜内节拍（>90 字的段必填）。

见 references/02-storyboard.md。
"""
    with open(os.path.join(args.out, "storyboard.md"), "w", encoding="utf-8") as f:
        f.write(sb)

    layout = {"preset": args.preset, "size": [1080, 1920], "elements": []}
    with open(os.path.join(args.out, "layout.json"), "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=2)

    plan = f"""# plan.md

## 约束
- 规格：9:16 / 1080x1920 / 30fps / H.264+AAC / MP4
- 安全区预设：{args.preset}
- 文案：一字不改（已逐字校验通过）
- 段数 = 镜数：{len(segs)} 段

## 确认记录
| 门 | 内容 | 状态 | 用户原话 |
|---|---|---|---|
| ① 分段与分镜 | {len(segs)} 段 / {total} 字 | 待确认 | |
| ② 风格与档位 | 风格 key + 基础/增强 | 待确认 | |
| ③ 选声 | 四候选编号 | 待确认 | |
| ④ 样片 | 15-20 秒 | 待确认 | |

## 待解决
- 无
"""
    with open(os.path.join(args.out, "plan.md"), "w", encoding="utf-8") as f:
        f.write(plan)

    print(f"逐字校验通过：{len(segs)} 段，共 {total} 字，与原文完全一致")
    print(f"切分模式：{mode}")
    print(f"预估总时长：{round(total / CPS, 1)} 秒")
    print()
    print("| 段 | 字数 | 预估秒 | 字幕卡 |")
    print("|---|---|---|---|")
    for seg in data["segments"]:
        flag = "  ← 偏短" if seg["chars"] < 6 else ("  ← 长段，考虑镜内分节" if seg["chars"] > 90 else "")
        print(f"| {seg['id']} | {seg['chars']} | {seg['est_sec']} | {len(seg['cards'])}{flag} |")
    print()
    print(f"已写：{args.out}/segments.json  {args.out}/storyboard.md  {args.out}/plan.md  {args.out}/layout.json")


if __name__ == "__main__":
    main()
