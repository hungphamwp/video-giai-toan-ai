#!/usr/bin/env python3
"""tao_video.py — từ 1 file kịch bản JSON ra video giải toán dọc 1080x1920 (+ bản dựng CapCut).

  python tao_video.py kich-ban.json                    # ra <thư mục kịch bản>/<tên>/video.mp4
  python tao_video.py kich-ban.json --anh-kiem         # chỉ chụp ảnh cuối mỗi bước để duyệt nhanh
  python tao_video.py kich-ban.json --capcut           # thêm bản dựng CapCut từng lớp
  python tao_video.py kich-ban.json --giong edge       # giọng miễn phí (không cần key)

Giọng: ElevenLabs nếu có ELEVENLABS_API_KEY (biến môi trường hoặc file .env cạnh kịch bản /
~/.config/video-giai-toan-ai/.env), không thì edge-tts (miễn phí). Mỗi bước đọc 1 file, có lưu
đệm: sửa 1 bước thì chỉ bước đó đọc lại.
"""
import argparse, asyncio, base64, hashlib, json, math, os, re, shutil, subprocess, sys, time, unicodedata
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
ASSETS = GOC / "assets"
SR = 44100
FPS = 30
for _b in ("/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / "homebrew/bin")):
    if os.path.isdir(_b):
        os.environ["PATH"] = _b + os.pathsep + os.environ.get("PATH", "")


def log(*a):
    print("•", *a, flush=True)


def khong_dau(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Za-z0-9 _.-]+", "", s).strip()


def doc_env(thu_muc):
    for f in (thu_muc / ".env", Path.home() / ".config/video-giai-toan-ai/.env"):
        if f.exists():
            for d in f.read_text().splitlines():
                if "=" in d and not d.strip().startswith("#"):
                    k, v = d.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"\''))


# ================= GIỌNG ĐỌC =================
def eleven(text, voice, model, toc_do, truoc, sau, ra_mp3):
    import requests
    key = os.environ["ELEVENLABS_API_KEY"]
    # BẮT BUỘC model có tiếng Việt (eleven_v4, eleven_v3, flash/turbo_v2_5). eleven_multilingual_v2 KHÔNG có
    # tiếng Việt → đọc ra giọng tây. Luôn gửi language_code "vi".
    body = {"text": text, "model_id": model, "language_code": "vi",
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "speed": toc_do}}
    if model.endswith("v2_5"):
        body["voice_settings"].update({"style": 0.25, "use_speaker_boost": True})
        if truoc:
            body["previous_text"] = truoc
        if sau:
            body["next_text"] = sau
    for lan in range(4):
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                          headers={"xi-api-key": key}, json=body, timeout=180)
        if r.status_code == 200:
            break
        if r.status_code == 400 and "voice_settings" in body:     # model không nhận tham số giọng → bỏ đi
            body.pop("voice_settings"); continue
        if lan == 3 or r.status_code in (401, 402, 403):
            sys.exit(f"ElevenLabs lỗi {r.status_code}: {r.text[:300]}")
        time.sleep(3)
    d = r.json()
    ra_mp3.write_bytes(base64.b64decode(d["audio_base64"]))
    al = d.get("alignment") or d.get("normalized_alignment") or {}
    chars, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
    # gom ký tự thành từ
    words, cur, a = [], "", None
    for c, s0, e0 in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"w": cur, "a": a, "b": last})
            cur, a = "", None
        else:
            if a is None:
                a = s0
            cur += c
            last = e0
    if cur:
        words.append({"w": cur, "a": a, "b": last})
    return words


def gan_chu_goc(words, text):
    """edge-tts trả từ không dấu câu / đôi khi sai chữ → lấy lại đúng đoạn chữ gốc kèm dấu câu"""
    def bo_dau(x):   # bỏ dấu từng ký tự, giữ nguyên độ dài để vị trí khớp chữ gốc
        out = []
        for c in unicodedata.normalize("NFC", x).lower():
            c = "d" if c == "đ" else c
            out.append(unicodedata.normalize("NFD", c)[0])
        return "".join(out)
    text = unicodedata.normalize("NFC", text)
    pos, low = 0, bo_dau(text)
    for w in words:
        k = low.find(bo_dau(w["w"]).rstrip(".,;:!?…"), pos)
        if k < 0 or k - pos > 40:
            continue
        e = k + len(w["w"].rstrip(".,;:!?…"))
        while e < len(text) and text[e] in ".,;:!?…)\"'":
            e += 1
        w["w"] = text[k:e]
        pos = e
    return words


def edge(text, voice, toc_do, ra_mp3):
    import edge_tts
    rate = f"{int(round((toc_do - 1) * 100)):+d}%"

    async def chay(rate=rate):
        com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        words, buf = [], bytearray()
        async for ch in com.stream():
            if ch["type"] == "audio":
                buf += ch["data"]
            elif ch["type"] == "WordBoundary":
                a = ch["offset"] / 1e7
                words.append({"w": ch["text"], "a": a, "b": a + ch["duration"] / 1e7})
        ra_mp3.write_bytes(bytes(buf))
        return words
    def thu(r, lan=4):
        for i in range(lan):
            try:
                return asyncio.run(chay(r))
            except Exception:
                time.sleep(1.5 * (i + 1))
        return None
    words = thu(rate, 2)
    if words is not None:
        return words
    # dịch vụ hay chập chờn / từ chối tham số tốc độ → đọc tốc độ thường rồi tăng tốc bằng ffmpeg
    words = thu("+0%", 5)
    if words is None:
        sys.exit("edge-tts không trả giọng (mạng hoặc bị giới hạn) — thử lại sau ít phút")
    if rate == "+0%":
        return words
    tmp = ra_mp3.with_suffix(".goc.mp3"); ra_mp3.rename(tmp)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-filter:a", f"atempo={toc_do}", str(ra_mp3)], check=True)
    tmp.unlink()
    for w in words:
        w["a"] /= toc_do; w["b"] /= toc_do
    return words


def vieneu_py():
    """python có cài vieneu: biến VGT_VIENEU_PY → venv của skill → ~/websites/vieneu-tts/.venv"""
    ung = [os.environ.get("VGT_VIENEU_PY"), sys.executable, str(Path.home() / ".cache/vieneu/venv/bin/python")]
    for py in ung:
        if py and Path(py).exists() and subprocess.run([py, "-c", "import vieneu"], capture_output=True).returncode == 0:
            return py
    sys.exit("Chưa cài VieNeu-TTS. Chạy: bash scripts/caidat.sh --vieneu  (hoặc đặt VGT_VIENEU_PY)")


def uoc_moc_tu(text, pcm):
    """VieNeu không trả mốc từng từ → ước lượng: khớp dấu câu với các khoảng lặng dài nhất, rồi chia từ theo độ dài chữ"""
    import numpy as np
    dai = len(pcm) / SR
    toks = text.split()
    if not toks:
        return []
    # khoảng lặng (cửa sổ 20ms)
    w = int(0.02 * SR); n = len(pcm) // w
    e = np.sqrt((pcm[:n * w].reshape(n, w) ** 2).mean(1)) if n else np.zeros(1)
    im = e < max(0.008, e.max() * 0.04)
    gaps, i = [], 0
    while i < n:
        if im[i]:
            j = i
            while j < n and im[j]:
                j += 1
            if i > 0 and j < n and (j - i) * 0.02 >= 0.09:
                gaps.append(((j - i) * 0.02, i * 0.02, j * 0.02))
            i = j
        else:
            i += 1
    # vị trí ranh giới dấu câu bên trong
    bien = [k for k, t in enumerate(toks[:-1]) if re.search(r"[,.;:!?…]$", t)]
    chon = sorted(sorted(gaps, reverse=True)[:len(bien)], key=lambda g: g[1])
    doan_t, a = [], 0.0
    if len(chon) == len(bien):
        for g in chon:
            doan_t.append((a, g[1])); a = g[2]
        doan_t.append((a, dai)); cat = [-1] + bien + [len(toks) - 1]
    else:
        doan_t = [(0.0, dai)]; cat = [-1, len(toks) - 1]
    words = []
    for (t0, t1), k0, k1 in zip(doan_t, cat[:-1], cat[1:]):
        ws = toks[k0 + 1:k1 + 1]
        tong = sum(len(x) + 1 for x in ws) or 1
        t = t0
        for x in ws:
            d = (t1 - t0) * (len(x) + 1) / tong
            words.append({"w": x, "a": t, "b": t + d * 0.92}); t += d
    return words


def thoi_luong(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def doc_pcm(p):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def cat_lang(x, nguong=0.012):
    """bỏ khoảng lặng đầu/cuối → trả (mảng, giây cắt đầu)"""
    import numpy as np
    idx = np.where(np.abs(x) > nguong)[0]
    if len(idx) == 0:
        return x, 0.0
    a = max(0, idx[0] - int(0.03 * SR))
    b = min(len(x), idx[-1] + int(0.08 * SR))
    return x[a:b], a / SR


def tao_giong(cac_buoc, cfg, out, nha_cung):
    """mỗi bước → {mp3, words (giây tính từ đầu đoạn đã cắt lặng), dai}"""
    import numpy as np
    gdir = out / "giong"
    gdir.mkdir(parents=True, exist_ok=True)
    toc = float(cfg.get("toc_do", 1.0))
    if nha_cung == "eleven":
        voice = cfg.get("giong_eleven", "kyWPawcLE727zSyf3yY6")
        model = cfg.get("model_eleven", "eleven_v4")
        if model in ("eleven_multilingual_v2", "eleven_turbo_v2", "eleven_flash_v2"):
            log(f"{model} không có tiếng Việt → đổi sang eleven_v4"); model = "eleven_v4"
    elif nha_cung == "vieneu":
        voice = cfg.get("giong_vieneu", "Hải Đăng"); model = ""
    else:
        voice = cfg.get("giong_edge", "vi-VN-NamMinhNeural"); model = ""
    if nha_cung == "vieneu":       # đọc gộp các bước chưa có trong 1 lần nạp model
        can = []
        for i, b in enumerate(cac_buoc):
            text = b["doc"].strip()
            h = hashlib.md5(json.dumps([nha_cung, voice, toc, text, ""], ensure_ascii=False).encode()).hexdigest()[:10]
            if not (gdir / f"b{i:02d}-{h}.json").exists():
                can.append({"text": text, "out": str(gdir / f"b{i:02d}-{h}.wav"), "voice": voice, "js": str(gdir / f"b{i:02d}-{h}.json"), "mp3": str(gdir / f"b{i:02d}-{h}.mp3")})
        if can:
            log(f"VieNeu đọc {len(can)} bước (giọng {voice})…")
            dsf = gdir / "_vieneu.json"; dsf.write_text(json.dumps(can, ensure_ascii=False))
            subprocess.run([vieneu_py(), str(Path(__file__).with_name("giong_vieneu.py")), str(dsf)], check=True)
            for c in can:
                af = f"atempo={toc}" if abs(toc - 1) > 0.01 else "anull"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", c["out"], "-af", af, "-b:a", "192k", c["mp3"]], check=True)
                Path(c["out"]).unlink()
                x, _ = cat_lang(doc_pcm(Path(c["mp3"])))
                Path(c["js"]).write_text(json.dumps(uoc_moc_tu(c["text"], x), ensure_ascii=False))
            dsf.unlink()
    kq = []
    for i, b in enumerate(cac_buoc):
        text = b["doc"].strip()
        h = hashlib.md5(json.dumps([nha_cung, voice, toc, text, model if nha_cung == "eleven" else ""], ensure_ascii=False).encode()).hexdigest()[:10]
        mp3, js = gdir / f"b{i:02d}-{h}.mp3", gdir / f"b{i:02d}-{h}.json"
        if not (mp3.exists() and js.exists()):
            log(f"đọc bước {i + 1}/{len(cac_buoc)}: {text[:50]}…")
            if nha_cung == "eleven":
                truoc = cac_buoc[i - 1]["doc"] if i else None
                sau = cac_buoc[i + 1]["doc"] if i + 1 < len(cac_buoc) else None
                words = eleven(text, voice, model, toc, truoc, sau, mp3)
            else:
                words = edge(text, voice, toc, mp3)
            js.write_text(json.dumps(words, ensure_ascii=False))
        words = gan_chu_goc(json.loads(js.read_text()), text)
        x = doc_pcm(mp3)
        x, cut = cat_lang(x)
        if nha_cung == "vieneu":
            cut = 0.0
        for w in words:
            w["a"] = max(0.0, w["a"] - cut)
            w["b"] = max(w["a"] + 0.05, w["b"] - cut)
        kq.append({"pcm": x, "words": words, "dai": len(x) / SR, "mp3": mp3, "cut": cut})
    return kq


# ================= DÒNG THỜI GIAN =================
def chuan(s):
    s = unicodedata.normalize("NFC", s.lower())
    return re.sub(r"[^\w]+", " ", s).strip()


def moc_tu(words, cum, a0):
    """thời điểm bắt đầu đọc cụm từ `cum` trong bước (tính từ đầu video)"""
    if not cum or not words:
        return None
    toks = [chuan(w["w"]) for w in words]
    want = chuan(cum).split()
    if not want:
        return None
    n = len(want)
    for i in range(len(toks) - n + 1):
        if toks[i:i + n] == want:
            return a0 + words[i]["a"]
    for i, t in enumerate(toks):          # khớp lỏng: từ đầu tiên
        if t == want[0]:
            return a0 + words[i]["a"]
    print(f"  ! không thấy cụm '{cum}' trong lời đọc — dùng thời điểm mặc định", file=sys.stderr)
    return None


def chia_phu_de(words, a0, toi_da=34):
    """tách theo câu trước, rồi cắt cụm ≤ toi_da ký tự trong từng câu"""
    cau, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?…]$", w["w"]):
            cau.append(cur); cur = []
    if cur:
        cau.append(cur)
    out = []
    for c in cau:
        out.extend(_chia_cau(c, a0, toi_da))
    return out


def _chia_cau(words, a0, toi_da):
    cums, cur = [], []
    for w in words:
        cur.append(w)
        dai = len(" ".join(x["w"] for x in cur))
        ket_cau = re.search(r"[.,;:!?…]$", w["w"])
        if dai >= toi_da or (ket_cau and dai >= 14):
            cums.append(cur)
            cur = []
    if cur:
        if cums and len(" ".join(x["w"] for x in cur)) < 10:
            cums[-1] += cur
        else:
            cums.append(cur)
    out = []
    for c in cums:
        out.append({"a": a0 + c[0]["a"], "b": a0 + c[-1]["b"] + 0.15, "text": " ".join(x["w"] for x in c),
                    "words": [{"w": x["w"], "a": a0 + x["a"], "b": a0 + x["b"]} for x in c]})
    return out


def dung_dong_thoi_gian(kb, giong, nghi_mac_dinh=0.32):
    buoc_phang = []
    for si, sc in enumerate(kb["canh"]):
        for bi, b in enumerate(sc["buoc"]):
            buoc_phang.append((si, bi, b))
    t = 0.25
    pages, chuong, to_de, subs, cum_all, events, moc_buoc = [], [], [], [], set(), [], []
    page = None
    to_hien = None
    for k, (si, bi, b) in enumerate(buoc_phang):
        sc = kb["canh"][si]
        g = giong[k]
        a0 = t
        if bi == 0:
            chuong.append({"a": a0, "ten": sc.get("ten", "")})
        if page is None or (bi == 0 and not sc.get("giu_trang")) or b.get("xoa"):
            if page:
                page["b"] = a0 - 0.05
            page = {"a": a0, "b": None, "blocks": []}
            pages.append(page)
            if k:
                events.append(("whoosh", a0 - 0.12))
        # mốc: "cụm từ" trong bước này | "@2:cụm" = cụm trong bước sau 2 bước | số = giây tính từ đầu bước
        def moc(c, k=k, a0=a0, g=g):
            if c is None:
                return None
            if isinstance(c, (int, float)):
                return a0 + c
            m_ = re.match(r"@(\d+):(.*)", c)
            if m_:
                kk = k + int(m_.group(1)); aa = a0
                for j_ in range(k, min(kk, len(giong))):
                    aa += giong[j_]["dai"] + float(buoc_phang[j_][2].get("nghi", nghi_mac_dinh))
                return moc_tu(giong[kk]["words"], m_.group(2), aa) if kk < len(giong) else None
            return moc_tu(g["words"], c, a0)
        # khối hiện ra
        for j, blk in enumerate(b.get("hien", [])):
            blk = dict(blk)
            at = moc(blk.get("khi"))
            blk["at"] = at if at is not None else a0 + 0.12 + j * 0.45
            if "khi_dong" in blk:
                blk["ats"] = [moc(c) for c in blk["khi_dong"]]
            for src, dst in (("to_khi", "to_at"), ("cat_khi", "cat_at"), ("nguong_khi", "nguong_at")):
                if src in blk:
                    blk[dst] = moc(blk[src])
            page["blocks"].append(blk)
            loai = blk.get("loai")
            ev = {"tieu_de": "dam", "khung": "ding", "sai": "sai", "nhan": "pop", "the": "pop", "so_do": "pop",
                  "icon": "pop", "hang_icon": "pop", "cot": "tang", "bang": "tick"}.get(loai)
            if ev:
                events.append((ev, blk["at"]))
            if loai == "sai":
                events.append(("gach", blk["at"] + 0.55))
        # tô sáng đề
        if "to_de" in b:
            if to_hien:
                to_hien["b"] = a0
            to_hien = {"a": a0, "b": 1e9, "cum": b["to_de"], "mau": b.get("mau_to")} if b["to_de"] else None
            if to_hien:
                to_de.append(to_hien)
                cum_all.update(b["to_de"])
        if bi == 0 and to_hien and not sc.get("giu_to") and "to_de" not in b:
            to_hien["b"] = a0
            to_hien = None
        # phụ đề
        if b.get("phu_de"):
            subs.append({"a": a0, "b": a0 + g["dai"], "text": b["phu_de"], "words": []})
        else:
            subs.extend(chia_phu_de(g["words"], a0))
        moc_buoc.append({"a": a0, "b": a0 + g["dai"], "canh": sc.get("ten", ""), "doc": b["doc"]})
        t = a0 + g["dai"] + float(b.get("nghi", nghi_mac_dinh))
    if page:
        page["b"] = t
    ket = None
    if kb.get("ket"):
        ket = dict(kb["ket"])
        ket["a"] = t if not ket.get("_a") else ket["_a"]
        events.append(("whoosh", t - 0.1))
    thu_gon = None
    if kb.get("de_bai", {}).get("thu_gon_sau"):
        ten_tg = kb["de_bai"]["thu_gon_sau"]
        for i_, c_ in enumerate(chuong):
            if c_["ten"] == ten_tg and i_ + 1 < len(chuong):
                thu_gon = chuong[i_ + 1]["a"]
    return {"thu_gon": thu_gon, "pages": pages, "chuong": chuong, "to_de": to_de, "subs": subs, "cum_to": sorted(cum_all),
            "events": events, "moc_buoc": moc_buoc, "ket": ket, "t_het": t}


# ================= ÂM THANH =================
def sfx(kieu):
    import numpy as np
    def env(n, a, d):
        t = np.arange(n) / SR
        return np.minimum(1, t / a) * np.exp(-t / d)
    if kieu == "pop":
        n = int(0.12 * SR); t = np.arange(n) / SR
        f = 900 * np.exp(-t * 18) + 380
        return 0.35 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.03)
    if kieu == "tick":
        n = int(0.05 * SR); t = np.arange(n) / SR
        return 0.18 * np.sin(2 * np.pi * 1800 * t) * env(n, 0.001, 0.008)
    if kieu == "whoosh":
        n = int(0.45 * SR); rng = np.random.default_rng(3); x = rng.standard_normal(n)
        t = np.arange(n) / SR; out = np.zeros(n); y = 0.0
        a = np.clip(0.02 + 0.5 * np.sin(np.pi * t / 0.45) ** 2, 0, 1)
        for i in range(n):                      # lọc thông thấp có hệ số chạy → tiếng gió vút
            y += a[i] * (x[i] - y); out[i] = y
        return 0.28 * out * np.sin(np.pi * t / 0.45) ** 1.5
    if kieu == "ding":
        n = int(1.1 * SR); t = np.arange(n) / SR
        x = sum(w * np.sin(2 * np.pi * f * t) * np.exp(-t * dd) for f, w, dd in
                ((1318.5, 1, 3.2), (1975.5, .5, 4.5), (2637, .25, 6), (659.25, .3, 2.5)))
        return 0.16 * x * np.minimum(1, t / 0.004)
    if kieu == "dam":
        n = int(0.7 * SR); t = np.arange(n) / SR
        f = 120 * np.exp(-t * 6) + 45
        boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5)
        rng = np.random.default_rng(5)
        return 0.55 * boom + 0.08 * rng.standard_normal(n) * np.exp(-t * 30)
    if kieu == "sai":
        n = int(0.32 * SR); t = np.arange(n) / SR
        x = np.sign(np.sin(2 * np.pi * 150 * t)) * 0.5 + np.sin(2 * np.pi * 155 * t) * 0.5
        return 0.10 * x * env(n, 0.005, 0.12)
    if kieu == "gach":
        n = int(0.35 * SR); rng = np.random.default_rng(9); x = rng.standard_normal(n)
        t = np.arange(n) / SR
        return 0.07 * np.diff(np.concatenate([[0], x])) * np.sin(np.pi * t / 0.35)
    if kieu == "tang":
        n = int(0.6 * SR); t = np.arange(n) / SR
        f = 300 + 500 * t / 0.6
        return 0.10 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.6)
    return np.zeros(1)


def tron_am(tl, giong, out, tong, nhac=None, am_nhac=0.10, am_sfx=0.6):
    import numpy as np
    N = int(tong * SR) + SR
    voice = np.zeros(N, np.float32)
    for m, g in zip(tl["moc_buoc"], giong):
        i = int(m["a"] * SR); voice[i:i + len(g["pcm"])] += g["pcm"][:max(0, N - i)]
    if tl.get("ket_pcm") is not None:
        i = int(tl["ket"]["a"] * SR + 0.5 * SR); p = tl["ket_pcm"]; voice[i:i + len(p)] += p[:max(0, N - i)]
    fx = np.zeros(N, np.float32)
    cache = {}
    last = {}
    for kieu, at in sorted(tl["events"], key=lambda e: e[1]):
        if at < 0 or (kieu in last and at - last[kieu] < 0.12):
            continue
        last[kieu] = at
        s = cache.setdefault(kieu, sfx(kieu).astype(np.float32))
        i = int(at * SR); fx[i:i + len(s)] += s[:max(0, N - i)]
    fx *= am_sfx
    mix = voice + fx
    music = None
    if nhac:
        m = doc_pcm(nhac)
        reps = int(math.ceil(N / len(m)))
        music = np.tile(m, reps)[:N] * am_nhac
        # giảm nhạc khi có giọng (ducking đơn giản theo đường bao giọng)
        env = np.abs(voice)
        k = int(0.25 * SR)
        env = np.convolve(env, np.ones(k) / k, mode="same")
        duck = 1 - 0.45 * np.clip(env / 0.05, 0, 1)
        fade = np.minimum(1, np.arange(N) / (1.5 * SR)) * np.minimum(1, (N - np.arange(N)) / (2.5 * SR))
        music = music * duck * fade
        mix = mix + music
    peak = np.max(np.abs(mix)) or 1
    mix = mix / max(1.0, peak / 0.95)
    def ghi(x, p):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", str(p)],
                       input=x.astype(np.float32).tobytes(), check=True)
    ghi(mix, out / "am-thanh.wav")
    ghi(fx, out / "hieu-ung.wav")
    if music is not None:
        ghi(music, out / "nhac.wav")
    return out / "am-thanh.wav"


# ================= HÌNH =================
def du_lieu_trang(kb, tl, phu_de, kb_dir):
    cfg = dict(kb.get("kenh", {}))
    def url(p):
        if not p:
            return None
        q = Path(p).expanduser()
        if not q.is_absolute():
            q = (kb_dir / q).resolve()
        return q.as_uri()
    cfg["logo"] = url(cfg.get("logo"))
    ket = tl["ket"]
    if ket:
        ket = dict(ket); ket["anh"] = url(ket.get("anh"))
    return {"cfg": cfg, "de_bai": kb.get("de_bai"), "pages": tl["pages"], "chuong": tl["chuong"],
            "to_de": tl["to_de"], "subs": tl["subs"], "cum_to": tl["cum_to"], "total": tl["tong"],
            "phu_de": phu_de, "ket": ket, "thu_gon": tl.get("thu_gon")}


def mo_trang(pw, data):
    br = pw.chromium.launch(args=["--disable-web-security", "--allow-file-access-from-files", "--font-render-hinting=none"])
    pg = br.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    pg.goto((ASSETS / "khung.html").as_uri())
    pg.wait_for_function("window.katex && window.ICONS")
    pg.evaluate("d => init(d)", data)
    pg.evaluate("document.fonts.ready.then(()=>1)")
    pg.wait_for_timeout(300)
    return br, pg


def chup(pg, cdp, t):
    pg.evaluate(f"seek({t:.4f})")
    r = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92, "optimizeForSpeed": True})
    return base64.b64decode(r["data"])


def render_doan(args):
    data, a, b, ra = args
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br, pg = mo_trang(pw, data)
        cdp = pg.context.new_cdp_session(pg)
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), str(ra)],
                              stdin=subprocess.PIPE)
        for f in range(a, b):
            ff.stdin.write(chup(pg, cdp, f / FPS))
        ff.stdin.close(); ff.wait(); br.close()
    return ra


def render(data, tong, ra, luong=2):
    from concurrent.futures import ProcessPoolExecutor
    n = int(math.ceil(tong * FPS))
    luong = max(1, min(luong, 4))
    bien = [round(n * i / luong) for i in range(luong + 1)]
    parts = [(data, bien[i], bien[i + 1], ra.with_name(f"_phan{i}.mp4")) for i in range(luong)]
    t0 = time.time()
    with ProcessPoolExecutor(luong) as ex:
        list(ex.map(render_doan, parts))
    lst = ra.with_name("_ds.txt")
    lst.write_text("".join(f"file '{p[3].name}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(ra)], check=True)
    for p in parts:
        p[3].unlink()
    lst.unlink()
    log(f"render {n} khung trong {time.time() - t0:.0f}s")


def anh_kiem(data, tl, out):
    from playwright.sync_api import sync_playwright
    d = out / "anh-kiem"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    with sync_playwright() as pw:
        br, pg = mo_trang(pw, data)
        cdp = pg.context.new_cdp_session(pg)
        moc = [(m["b"] - 0.05, f"{i + 1:02d}") for i, m in enumerate(tl["moc_buoc"])]
        moc.insert(0, (0.9, "00-mo-dau"))
        if tl["ket"]:
            moc.append((tl["tong"] - 0.3, "99-ket"))
        for t, ten in moc:
            (d / f"{ten}.jpg").write_bytes(chup(pg, cdp, t))
        br.close()
    # ghép bảng xem nhanh
    files = sorted(d.glob("*.jpg"))
    cot = 6
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", str(d / "*.jpg"),
                    "-vf", f"scale=360:-1,tile={cot}x{math.ceil(len(files) / cot)}:padding=6:color=white", "-frames:v", "1",
                    str(d / "_tong-hop.png")], check=False)
    log(f"ảnh kiểm: {d}")


# ================= CAPCUT =================
def xuat_capcut(kb, tl, giong, out, video_trong, ten):
    import pycapcut as cc
    from pycapcut import ClipSettings, TextBorder, TextStyle, Timerange, TrackType
    SEC = 1_000_000
    home = Path.home()
    win = sys.platform.startswith("win")
    mac_d = home / "Movies/CapCut/User Data/Projects/com.lveditor.draft"
    win_d = Path(os.environ.get("LOCALAPPDATA", "")) / "CapCut/User Data/Projects/com.lveditor.draft"
    DRAFT = Path(os.environ.get("CAPCUT_DRAFT_FOLDER") or (win_d if win else mac_d))
    if not DRAFT.is_dir():
        log(f"không thấy thư mục CapCut ({DRAFT}) → bỏ qua bản dựng CapCut. Mở CapCut 1 lần hoặc đặt CAPCUT_DRAFT_FOLDER.")
        return None
    # media để ở chỗ cố định theo thư mục nhà → chép cả dự án sang máy khác (cùng tên người dùng) vẫn mở được
    media = Path(os.environ.get("CAPCUT_MEDIA_FOLDER") or (DRAFT.parent / "claude-media" if win else home / "Movies/CapCut/claude-media")) / ten
    if media.exists():
        shutil.rmtree(media)
    media.mkdir(parents=True)
    # cắt video không phụ đề thành từng cảnh
    moc_canh = [c["a"] for c in tl["chuong"]] + ([tl["ket"]["a"]] if tl["ket"] else []) + [tl["tong"]]
    moc_canh[0] = 0.0
    clips = []
    for i in range(len(moc_canh) - 1):
        a, b = moc_canh[i], moc_canh[i + 1]
        p = media / f"canh{i + 1:02d}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-i", str(video_trong), "-t", f"{b - a:.3f}",
                        "-c:v", "libx264", "-crf", "17", "-preset", "fast", "-an", str(p)], check=True)
        clips.append((a, b, p))
    folder = cc.DraftFolder(str(DRAFT))
    s = folder.create_draft(ten, 1080, 1920, allow_replace=True)
    s.add_track(TrackType.video, "hinh")
    s.add_track(TrackType.audio, "giong")
    s.add_track(TrackType.audio, "hieu-ung")
    s.add_track(TrackType.text, "phu-de")
    for a, b, p in clips:
        d = thoi_luong(p)
        s.add_segment(cc.VideoSegment(str(p), Timerange(int(a * SEC), int(min(d, b - a) * SEC) - 2000)), "hinh")
    for k, (m, g) in enumerate(zip(tl["moc_buoc"], giong)):
        p = media / f"giong{k + 1:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", str(p)],
                       input=g["pcm"].tobytes(), check=True)
        s.add_segment(cc.AudioSegment(str(p), Timerange(int(m["a"] * SEC), int(thoi_luong(p) * SEC) - 2000)), "giong")
    if tl.get("ket_pcm") is not None:
        p = media / "giong-ket.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", str(p)],
                       input=tl["ket_pcm"].tobytes(), check=True)
        s.add_segment(cc.AudioSegment(str(p), Timerange(int((tl["ket"]["a"] + 0.5) * SEC), int(thoi_luong(p) * SEC) - 2000)), "giong")
    fx = media / "hieu-ung.wav"
    shutil.copy2(out / "hieu-ung.wav", fx)
    s.add_segment(cc.AudioSegment(str(fx), Timerange(0, int(min(thoi_luong(fx), tl["tong"]) * SEC) - 2000)), "hieu-ung")
    if (out / "nhac.wav").exists():
        s.add_track(TrackType.audio, "nhac")
        nh = media / "nhac.wav"; shutil.copy2(out / "nhac.wav", nh)
        s.add_segment(cc.AudioSegment(str(nh), Timerange(0, int(min(thoi_luong(nh), tl["tong"]) * SEC) - 2000)), "nhac")
    prev_end = 0
    for sb in tl["subs"]:
        st = max(int(sb["a"] * SEC), prev_end)
        en = int(sb["b"] * SEC)
        if en - st < 150_000:
            continue
        ts = cc.TextSegment(sb["text"], Timerange(st, en - st),
                            style=TextStyle(size=8, bold=True, color=(1, 1, 1), align=1, auto_wrapping=True, max_line_width=0.86),
                            border=TextBorder(color=(0, 0, 0), width=50),
                            clip_settings=ClipSettings(transform_y=-0.6))
        s.add_segment(ts, "phu-de")
        prev_end = en
    s.save()
    goc = DRAFT / ten
    shutil.copy2(goc / "draft_content.json", goc / "draft_info.json")   # CapCut Mac đọc draft_info.json
    import platform as pf
    now = int(time.time() * SEC)
    info = json.loads((goc / "draft_info.json").read_text())
    plat = {"os": "windows" if win else "mac", "os_version": pf.mac_ver()[0] or pf.release(), "app_id": 359289,
            "app_source": "cc", "app_version": os.environ.get("CAPCUT_APP_VERSION", "9.9.0"), "device_id": "",
            "hard_disk_id": "", "mac_address": ""}
    info["platform"] = info["last_modified_platform"] = plat
    (goc / "draft_info.json").write_text(json.dumps(info, ensure_ascii=False))
    meta = goc / "draft_meta_info.json"
    m = json.loads(meta.read_text())
    m.update({"tm_duration": int(tl["tong"] * SEC), "draft_name": ten, "draft_fold_path": str(goc),
              "draft_root_path": str(DRAFT), "draft_new_version": "164.0.0", "tm_draft_create": now, "tm_draft_modified": now})
    meta.write_text(json.dumps(m, ensure_ascii=False))
    # CapCut giữ bộ nhớ đệm danh sách dự án: cập nhật luôn cho khỏi hiện 00:00
    root = DRAFT / "root_meta_info.json"
    if root.exists():
        try:
            r = json.loads(root.read_text())
            for e in r.get("all_draft_store", []):
                if e.get("draft_name") == ten:
                    e["tm_duration"] = int(tl["tong"] * SEC); e["tm_draft_modified"] = now
            root.write_text(json.dumps(r, ensure_ascii=False))
        except Exception:
            pass
    log(f"bản dựng CapCut: '{ten}' ({goc})")
    return goc


# ================= CHÍNH =================
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kich_ban")
    ap.add_argument("--ra", help="thư mục kết quả (mặc định: cạnh kịch bản, theo tên)")
    ap.add_argument("--giong", choices=["vieneu", "eleven", "edge", "tu-dong"], default="tu-dong")
    ap.add_argument("--anh-kiem", action="store_true", help="chỉ chụp ảnh cuối mỗi bước để duyệt")
    ap.add_argument("--capcut", action="store_true", help="xuất thêm bản dựng CapCut từng lớp")
    ap.add_argument("--chi-capcut", action="store_true", help="chỉ làm bản CapCut, không render bản MP4 có phụ đề")
    ap.add_argument("--nhac", help="file nhạc nền (mp3/wav)")
    ap.add_argument("--am-nhac", type=float, default=0.10)
    ap.add_argument("--luong", type=int, default=2, help="số luồng render song song (1–4)")
    ap.add_argument("--den", type=float, help="chỉ render tới giây này (thử nhanh)")
    a = ap.parse_args()

    kbp = Path(a.kich_ban).expanduser().resolve()
    kb = json.loads(kbp.read_text(encoding="utf-8"))
    doc_env(kbp.parent)
    ten = khong_dau(kb.get("ten") or kbp.stem) or "video-giai-toan"
    out = Path(a.ra).expanduser() if a.ra else kbp.parent / ten
    out.mkdir(parents=True, exist_ok=True)
    nha = a.giong
    if nha == "tu-dong":
        nha = kb.get("giong", {}).get("nha_cung") or ("eleven" if os.environ.get("ELEVENLABS_API_KEY") else "edge")
    log(f"giọng: {nha}")
    cfg = kb.get("giong", {})
    buoc = [b for sc in kb["canh"] for b in sc["buoc"]]
    ds = list(buoc)
    if kb.get("ket", {}).get("doc"):
        ds.append({"doc": kb["ket"]["doc"]})
    gi = tao_giong(ds, cfg, out, nha)
    ket_g = gi.pop() if kb.get("ket", {}).get("doc") else None
    tl = dung_dong_thoi_gian(kb, gi)
    tl["ket_pcm"] = ket_g["pcm"] if ket_g else None
    tong = tl["t_het"] + ((0.5 + ket_g["dai"] + 1.2) if ket_g else (2.5 if tl["ket"] else 0.6))
    tl["tong"] = tong
    if tl["ket"] and ket_g:
        tl["subs"].extend(chia_phu_de(ket_g["words"], tl["ket"]["a"] + 0.5))
    log(f"thời lượng: {tong:.1f}s, {len(buoc)} bước, {len(tl['pages'])} trang")
    (out / "dong-thoi-gian.json").write_text(json.dumps({k: v for k, v in tl.items() if k != "ket_pcm"},
                                                         ensure_ascii=False, indent=1, default=str))
    if a.anh_kiem:
        anh_kiem(du_lieu_trang(kb, tl, True, kbp.parent), tl, out)
        return
    am = tron_am(tl, gi, out, tong, a.nhac, a.am_nhac)
    T = min(tong, a.den) if a.den else tong
    kq = {}
    if not a.chi_capcut:
        hinh = out / "_hinh.mp4"
        render(du_lieu_trang(kb, tl, True, kbp.parent), T, hinh, a.luong)
        vid = out / "video.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(hinh), "-i", str(am), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{T:.3f}", "-movflags", "+faststart", str(vid)], check=True)
        hinh.unlink()
        kq["video"] = str(vid)
    if a.capcut or a.chi_capcut:
        trong = out / "_hinh-khong-phu-de.mp4"
        render(du_lieu_trang(kb, tl, False, kbp.parent), T, trong, a.luong)
        g = xuat_capcut(kb, tl, gi, out, trong, ten)
        trong.unlink()
        if g:
            kq["capcut"] = str(g)
    kq["giay"] = round(T, 1)
    print(json.dumps(kq, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
