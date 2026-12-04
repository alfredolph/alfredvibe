#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Breeze TTS 2 客户端：探服务 / 四声试听 / 全文配音 + 时间戳。

两种服务：
  hosted  官方托管  base=https://api.breeze.blue/v1  头 xi-api-key
  local   自托管    base=http://127.0.0.1:7860      POST /v1/audio/speech（流式 24k 单声道 s16le）

key 只从 ~/.alfredvibe/breeze.env 或环境变量读，永不打印明文。
请求体模板在 ~/.alfredvibe/breeze_payloads.json，官方字段若有出入改这个文件，不改脚本。
"""
import argparse
import base64
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import wave

HOME = os.path.expanduser("~")
CFG = os.path.join(HOME, ".alfredvibe", "breeze.env")
PAYLOADS = os.path.join(HOME, ".alfredvibe", "breeze_payloads.json")

DEFAULT_PAYLOADS = {
    "hosted": {
        "design": {
            "path": "/voice-previews/design",
            "body": {"voice_description": "{instruction}", "text": "{text}",
                     "preview_count": 1, "language_code": "zh"},
        },
        "save": {"path": "/voice-previews/{generated_voice_id}/save",
                 "body": {"voice_name": "{voice_name}", "language_code": "zh"}},
        "tts": {"path": "/text-to-speech/{voice_id}/with-timestamps",
                "body": {"text": "{text}", "language_code": "zh"}},
    },
    "local": {
        "tts": {"path": "/v1/audio/speech", "form": "multipart",
                "fields": {"text": "{text}", "instruction": "{instruction}",
                           "cfg_scale": "4", "seed": "{seed}"}},
    },
}


def load_cfg():
    cfg = {}
    if os.path.exists(CFG):
        with open(CFG, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("BREEZE_API_KEY", "BREEZE_BASE_URL", "BREEZE_SERVICE"):
        if os.environ.get(k):
            cfg[k] = os.environ[k]
    cfg.setdefault("BREEZE_SERVICE", "hosted")
    if not cfg.get("BREEZE_BASE_URL"):
        cfg["BREEZE_BASE_URL"] = ("https://api.breeze.blue/v1"
                                  if cfg["BREEZE_SERVICE"] == "hosted"
                                  else "http://127.0.0.1:7860")
    return cfg


def mask(s):
    if not s:
        return "(未设置)"
    return s[:4] + "*" * max(0, len(s) - 8) + s[-4:] if len(s) > 10 else "****"


def load_payloads(service):
    if os.path.exists(PAYLOADS):
        with open(PAYLOADS, "r", encoding="utf-8") as f:
            allp = json.load(f)
        return allp.get(service, DEFAULT_PAYLOADS[service])
    return DEFAULT_PAYLOADS[service]


def fill(tpl, **kw):
    if isinstance(tpl, dict):
        return {k: fill(v, **kw) for k, v in tpl.items()}
    if isinstance(tpl, str):
        out = tpl
        for k, v in kw.items():
            out = out.replace("{" + k + "}", str(v))
        return out
    return tpl


def request(cfg, method, path, body=None, ctype="application/json", raw=None, timeout=180):
    url = cfg["BREEZE_BASE_URL"].rstrip("/") + path
    headers = {"Accept": "application/json, audio/*"}
    if ctype:
        headers["Content-Type"] = ctype
    if cfg["BREEZE_SERVICE"] == "hosted":
        key = cfg.get("BREEZE_API_KEY")
        if not key:
            sys.exit("缺少 BREEZE_API_KEY。先让用户给 key，写进 ~/.alfredvibe/breeze.env。")
        headers["xi-api-key"] = key
    data = raw if raw is not None else (json.dumps(body, ensure_ascii=False).encode("utf-8") if body else None)
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()
    except urllib.error.URLError as e:
        return 0, "", str(e.reason).encode("utf-8")


def pcm_to_wav(pcm, path, rate=24000, ch=1, width=2):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pcm)
    return len(pcm) / float(rate * ch * width)


def save_audio(status, ctype, data, path, rate=24000):
    """把响应落盘，返回 (路径, 时长秒)。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if "json" in ctype:
        j = json.loads(data.decode("utf-8"))
        b64 = None
        for k in ("audio_base64", "audio", "audioContent", "data"):
            v = j.get(k)
            if isinstance(v, str) and len(v) > 200:
                b64 = v
                break
        if b64 is None:
            for v in j.values():
                if isinstance(v, dict):
                    for k in ("audio_base64", "audio"):
                        if isinstance(v.get(k), str) and len(v[k]) > 200:
                            b64 = v[k]
                            break
        if b64 is None:
            raise RuntimeError("响应里找不到音频字段：" + json.dumps(j, ensure_ascii=False)[:400])
        raw = base64.b64decode(b64)
        fmt = j.get("content_type", "audio/wav")
        if "wav" in fmt or raw[:4] == b"RIFF":
            with open(path, "wb") as f:
                f.write(raw)
            return path, wav_duration(path)
        return path, pcm_to_wav(raw, path, rate)
    if data[:4] == b"RIFF":
        with open(path, "wb") as f:
            f.write(data)
        return path, wav_duration(path)
    return path, pcm_to_wav(data, path, rate)


def wav_duration(path):
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate())


# 情绪：全片只定一条，四个候选共用同一条。用户选的其实是"谁来念"，不是"怎么念"。
EMOTIONS = {
    "克制陈述": "语速中等偏慢，句尾自然下沉，不煽情，重音清楚。",
    "轻快科普": "语速稍快，语气明亮，句间带一点笑意，但不上扬过头。",
    "悬念叙述": "语速慢，音量不大，句子之间留明显停顿，尾音压住。",
    "权威断言": "语速稳，重音清晰，句末收得干脆，有分量。",
}

# 角色：只描述音色，不写情绪。规则是听三秒能分出谁是谁。
CHARACTERS = [
    {"n": 1, "role": "冷静男声 · 30 代 · 中低音",
     "desc": "一位三十岁上下的男性，声音偏低，中低音区，气声少，吐字干净。"},
    {"n": 2, "role": "亲和女声 · 20 代末 · 中高音",
     "desc": "一位二十多岁末的女性，声音明亮亲和，中高音区，尾音轻。"},
    {"n": 3, "role": "故事男声 · 40 代 · 气声偏多",
     "desc": "一位四十岁上下的男性，气声偏多，音量不大，带一点颗粒感。"},
    {"n": 4, "role": "纪录片女声 · 30 代 · 中低音",
     "desc": "一位三十多岁的女性，中低音，共鸣厚，吐字清楚。"},
]


def candidates(emotion="克制陈述"):
    """四个角色 + 同一条情绪。emotion 可以给预设名，也可以直接给一句话。"""
    emo = EMOTIONS.get(emotion, emotion)
    return [{**c, "emotion": emo, "instruction": f"{c['desc']}{emo}"} for c in CHARACTERS]


def pick_excerpt(segments_path, seg_id=None, chars=60):
    with open(segments_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    segs = data["segments"]
    if seg_id:
        seg = next((s for s in segs if s["id"] == seg_id), None)
        if not seg:
            sys.exit(f"没有 {seg_id}")
    else:
        seg = max(segs, key=lambda s: min(abs(s["chars"] - chars), 99))
    text = seg["text"]
    if len(text) > chars:
        cut = text[:chars]
        m = list(re.finditer(r"[，。、；：？！]", cut))
        text = cut[:m[-1].end()] if m else cut
    return seg["id"], text


def synth_one(cfg, text, instruction, out_path, voice_id=None, seed=42, mock=False):
    if mock:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        p = re.sub(r"\.wav$", "", out_path) + ".mock.wav"
        sec = max(1.0, len(text) / 5.2)
        pcm_to_wav(b"\x00\x00" * int(24000 * sec), p)
        print(f"  [MOCK] {os.path.basename(p)}  {sec:.1f}s  —— 占位静音，qa.py 会 FAIL，不许交付")
        return p, sec, []

    service = cfg["BREEZE_SERVICE"]
    pl = load_payloads(service)

    if service == "local":
        spec = pl["tts"]
        fields = fill(spec.get("fields", {}), text=text, instruction=instruction, seed=seed)
        body, ct = multipart(fields)
        st, ctype, data = request(cfg, "POST", spec["path"], raw=body, ctype=ct)
        if st not in (200, 201) or not data:
            die(st, ctype, data)
        return (*save_audio(st, ctype, data, out_path), [])

    if voice_id:
        spec = pl["tts"]
        body = fill(spec["body"], text=text, instruction=instruction, voice_id=voice_id)
        path = spec["path"].replace("{voice_id}", voice_id)
        st, ctype, data = request(cfg, "POST", path, body=body)
        if st == 202:
            j = json.loads(data.decode("utf-8"))
            print(f"  202 异步任务 {j.get('id') or j.get('task_id')}，请轮询后再取音频")
            return None, 0, []
        if st not in (200, 201):
            die(st, ctype, data)
        p, dur = save_audio(st, ctype, data, out_path)
        words = []
        if "json" in ctype:
            j = json.loads(data.decode("utf-8"))
            words = j.get("word_timestamps") or j.get("words") or []
        return p, dur, words

    spec = pl["design"]
    body = fill(spec["body"], text=text, instruction=instruction)
    st, ctype, data = request(cfg, "POST", spec["path"], body=body)
    if st not in (200, 201):
        die(st, ctype, data)
    j = json.loads(data.decode("utf-8"))
    previews = j.get("previews") or j.get("voice_previews") or [j]
    item = previews[0]
    gid = item.get("generated_voice_id") or item.get("id")
    if item.get("audio_base64"):
        save_audio(200, "application/json", json.dumps(item).encode(), out_path)
    else:
        for k in ("audio_url", "url"):
            if item.get(k):
                st2, ct2, d2 = request(cfg, "GET", item[k].replace(cfg["BREEZE_BASE_URL"], ""), ctype=None)
                save_audio(st2, ct2, d2, out_path)
                break
    print(f"  generated_voice_id = {gid}")
    return out_path, (wav_duration(out_path) if os.path.exists(out_path) else 0), []


def die(status, ctype, data):
    print(f"[FAIL] HTTP {status}  {ctype}", file=sys.stderr)
    try:
        print(data.decode("utf-8")[:1200], file=sys.stderr)
    except Exception:
        print(repr(data[:400]), file=sys.stderr)
    sys.exit(3)


def multipart(fields):
    b = "----alfredvibe" + uuid.uuid4().hex
    out = b""
    for k, v in fields.items():
        out += (f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode("utf-8")
    out += f"--{b}--\r\n".encode("utf-8")
    return out, f"multipart/form-data; boundary={b}"


def cmd_check(cfg):
    print(f"服务  {cfg['BREEZE_SERVICE']}")
    print(f"基址  {cfg['BREEZE_BASE_URL']}")
    print(f"key   {mask(cfg.get('BREEZE_API_KEY'))}")
    for p in ("/models", "/voices"):
        st, ctype, data = request(cfg, "GET", p, ctype=None, timeout=30)
        head = data.decode("utf-8", "replace")[:300] if data else ""
        print(f"GET {p:10s} → {st}  {head}".rstrip())
    if cfg["BREEZE_SERVICE"] == "local":
        st, _, _ = request(cfg, "GET", "/health", ctype=None, timeout=10)
        print(f"GET /health    → {st}")
    print("\n有 200 就说明服务通。字段对不上就去改 ~/.alfredvibe/breeze_payloads.json。")


def cmd_audition(cfg, args):
    seg_id, text = pick_excerpt(args.segments, args.seg, args.chars)
    print(f"试听段 {seg_id}（{len(text)} 字）：{text}\n")
    cands = candidates(args.emotion)
    print(f"情绪（四个候选共用这一条）：{cands[0]['emotion']}")
    print("只换角色，不换情绪——用户听的是「谁来念」，不是「怎么念」。\n")
    outdir = os.path.join(args.out, "voices", "audition")
    os.makedirs(outdir, exist_ok=True)
    result = []
    for c in cands:
        path = os.path.join(outdir, f"{c['n']}.wav")
        print(f"[{c['n']}] {c['role']}")
        p, dur, _ = synth_one(cfg, text, c["instruction"], path, mock=args.mock)
        c.update(audio=p, dur=round(dur, 2), text=text)
        result.append(c)
        print(f"    → {p}  {dur:.1f}s")
    with open(os.path.join(outdir, "candidates.json"), "w", encoding="utf-8") as f:
        json.dump({"segment": seg_id, "text": text,
                   "emotion": cands[0]["emotion"], "candidates": result},
                  f, ensure_ascii=False, indent=2)
    print(f"\n候选表：{os.path.join(outdir, 'candidates.json')}")
    if not args.mock:
        concat(os.path.join(outdir, "audition-all.mp3"), [c["audio"] for c in result])
    print("让用户选 1/2/3/4，选完再生成全文。不许代选。")


def cmd_say(cfg, args):
    with open(args.segments, "r", encoding="utf-8") as f:
        data = json.load(f)
    voice = args.voice
    if not voice:
        sys.exit("需要 --voice <voice_id>：先用 audition 让用户选，保存后拿到 voice_id。")
    outdir = os.path.join(args.out, "voices")
    os.makedirs(outdir, exist_ok=True)
    t = args.lead
    files, segs_out = [], []
    for seg in data["segments"]:
        path = os.path.join(outdir, f"{seg['id']}.wav")
        print(f"{seg['id']}  {seg['chars']} 字 …", end="", flush=True)
        p, dur, words = synth_one(cfg, seg["text"], "", path, voice_id=voice, mock=args.mock)
        if p is None:
            continue
        segs_out.append({"id": seg["id"], "text": seg["text"], "file": p,
                         "start": round(t, 3), "dur": round(dur, 3),
                         "end": round(t + dur, 3)})
        files.append(p)
        t += dur + args.gap
        print(f" {dur:.2f}s → {t - args.gap:.2f}s")
    full = os.path.join(outdir, "full.wav")
    concat(full, files, gap=args.gap)
    timings = {"voice_id": voice, "gap": args.gap, "total": round(t - args.gap, 3),
               "fps": 30, "segments": segs_out}
    with open(os.path.join(args.out, "timings.json"), "w", encoding="utf-8") as f:
        json.dump(timings, f, ensure_ascii=False, indent=2)
    print(f"\n全文 {full}  总时长 {timings['total']:.2f}s  段数 {len(segs_out)}")
    print(f"时间表 {args.out}/timings.json")


def concat(out, files, gap=0.0):
    files = [f for f in files if f and os.path.exists(f)]
    if not files:
        return
    if out.endswith(".mp3"):
        lst = out + ".txt"
        with open(lst, "w", encoding="utf-8") as f:
            for p in files:
                f.write(f"file '{os.path.abspath(p)}'\n")
        os.system(f'ffmpeg -y -loglevel error -f concat -safe 0 -i "{lst}" -c:a libmp3lame -b:a 192k "{out}"')
        return
    with wave.open(files[0], "rb") as w0:
        params = w0.getparams()
    with wave.open(out, "wb") as wo:
        wo.setparams(params)
        for i, p in enumerate(files):
            with wave.open(p, "rb") as w:
                wo.writeframes(w.readframes(w.getnframes()))
            if gap and i < len(files) - 1:
                wo.writeframes(b"\x00\x00" * int(params.framerate * gap))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "audition", "say"])
    ap.add_argument("--out", default="work")
    ap.add_argument("--segments", default="work/segments.json")
    ap.add_argument("--seg", default=None)
    ap.add_argument("--chars", type=int, default=60)
    ap.add_argument("--voice", default=None)
    ap.add_argument("--emotion", default="克制陈述",
                    help="情绪，四个候选共用：" + " / ".join(EMOTIONS) + "，也可以直接给一句话")
    ap.add_argument("--gap", type=float, default=0.18)
    ap.add_argument("--lead", type=float, default=0.25)
    ap.add_argument("--mock", action="store_true", help="占位静音，只用于排版演练，qa.py 会 FAIL")
    args = ap.parse_args()

    cfg = load_cfg()
    if args.cmd == "check":
        cmd_check(cfg)
    elif args.cmd == "audition":
        cmd_audition(cfg, args)
    else:
        cmd_say(cfg, args)


if __name__ == "__main__":
    main()
