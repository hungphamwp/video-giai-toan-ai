"""Đọc nhiều câu bằng VieNeu-TTS trong 1 lần nạp model. Dùng: python giong_vieneu.py ds.json
ds.json = [{"text": "...", "out": "x.wav", "voice": "Hải Đăng"}, ...]"""
import json, sys
from vieneu import Vieneu
ds = json.load(open(sys.argv[1], encoding="utf-8"))
v = Vieneu()
for i, d in enumerate(ds):
    v.save(v.infer(d["text"], voice=d.get("voice") or "Hải Đăng"), d["out"])
    print(f"vieneu {i + 1}/{len(ds)}", flush=True)
