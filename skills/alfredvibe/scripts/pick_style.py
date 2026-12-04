#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按文案从 44 套风格库里推荐 3 套（同一家族最多 2 套），并给出样图路径。

  python pick_style.py --file work/copy.txt
  python pick_style.py --text "为什么复利看起来没用"
  python pick_style.py --all
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CATALOG = os.path.join(ROOT, "assets", "styles", "catalog.json")

# 文案里没有任何线索时的兜底：讲法最通用、竖屏最稳的三套
FALLBACK = ["caption-news", "darkmath", "keynote"]


def load():
    with open(CATALOG, "r", encoding="utf-8") as f:
        return json.load(f)


def still_path(key):
    p = os.path.join(ROOT, "assets", "styles", key, "still.jpg")
    return p if os.path.exists(p) else None


def score(style, text):
    hits, s = [], 0
    for kw in style.get("keywords", []):
        if kw and kw in text:
            hits.append(kw)
            s += len(kw)  # 长词更具体，权重更高
    for t in style.get("tone", []):
        if t and t in text:
            hits.append(t)
            s += 1
    return s, hits[:6]


def pick(text, allow_enhanced=False, n=3):
    cat = load()
    styles = [s for s in cat["styles"] if allow_enhanced or s.get("tier") == "基础"]
    scored = []
    for s in styles:
        sc, hits = score(s, text)
        scored.append((sc, s, hits))
    scored.sort(key=lambda x: (-x[0], x[1]["no"]))

    chosen, fam_count = [], {}
    for sc, s, hits in scored:
        if sc <= 0:
            continue
        fam = s.get("fam", "?")
        if fam_count.get(fam, 0) >= 2:
            continue
        fam_count[fam] = fam_count.get(fam, 0) + 1
        chosen.append((sc, s, hits))
        if len(chosen) >= n:
            break

    if not chosen:
        for k in FALLBACK[:n]:
            s = next(x for x in cat["styles"] if x["key"] == k)
            chosen.append((0, s, []))
    else:
        # 不足 n 套时用兜底补齐，避免只给用户两个选择
        have = {s["key"] for _, s, _ in chosen}
        for k in FALLBACK:
            if len(chosen) >= n:
                break
            if k in have:
                continue
            s = next(x for x in cat["styles"] if x["key"] == k)
            chosen.append((0, s, []))
            have.add(k)
    return chosen


def show(chosen, text, allow_enhanced):
    print(f"文案 {len(text)} 字 · 候选池 {'含增强档' if allow_enhanced else '仅基础档（0 积分）'}\n")
    for i, (sc, s, hits) in enumerate(chosen, 1):
        tier = s.get("tier", "基础")
        flag = "  ⚠ 增强档：要生图，先报价" if tier == "增强" else ""
        print(f"[{i}] {s['name']}（{s['key']}） · {s.get('fam','')} · {tier}档{flag}")
        print(f"    {s['one']}")
        print(f"    适合：{s.get('fit','')}")
        if hits:
            print(f"    命中：{'、'.join(hits)}（得分 {sc}）")
        else:
            print("    命中：无（文案里没有明显线索，按通用性兜底）")
        p = still_path(s["key"])
        print(f"    样图：{p if p else '（缺 still.jpg）'}")
        print()
    print("把样图发给用户对照，让他选 1/2/3 或指定组合；选定后再问档位（基础 / 增强）。")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--text")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--allow-enhanced", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-n", type=int, default=3)
    args = ap.parse_args()

    if not os.path.exists(CATALOG):
        sys.exit(f"缺风格库：{CATALOG}")

    if args.all:
        cat = load()
        for s in cat["styles"]:
            print(f"{s['no']:>2} {s['key']:<16}{s['name']:<8}{s.get('fam',''):<6}"
                  f"{s.get('tier',''):<3}{s['one'][:36]}")
        return

    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            text = f.read()
    elif args.text:
        text = args.text
    else:
        sys.exit("给 --file 或 --text")

    chosen = pick(text, args.allow_enhanced, args.n)
    if args.json:
        print(json.dumps([{"key": s["key"], "name": s["name"], "fam": s.get("fam"),
                           "tier": s.get("tier"), "one": s["one"],
                           "still": still_path(s["key"]), "score": sc, "hits": hits}
                          for sc, s, hits in chosen], ensure_ascii=False, indent=2))
    else:
        show(chosen, text, args.allow_enhanced)


if __name__ == "__main__":
    main()
