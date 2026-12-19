# video-giai-toan-ai

Skill cho Claude Code làm **video dọc giải bài toán** (TikTok / Reels / Shorts, 1–3 phút) từ ảnh hoặc chữ của đề. Ra file MP4 hoàn chỉnh và **bản dựng CapCut từng lớp** để tự sửa chữ, giọng, nhạc.

- Claude đọc đề, giải, tự kiểm rồi viết kịch bản theo mạch: móc câu → đề bài → cách làm sai → bẫy ở đâu → lời giải đúng → kết luận → mẹo nhớ.
- Giọng đọc tiếng Việt: VieNeu-TTS chạy ngay trên máy (miễn phí, `caidat.sh --vieneu`), ElevenLabs (có key, model tiếng Việt `eleven_v4`), hoặc edge-tts.
- Công thức KaTeX, bảng giá trị, biểu đồ cột, thẻ dữ kiện có icon, đều hiện đúng lúc giọng đọc tới.
- Phụ đề tô từng chữ đang đọc, đề bài tô sáng câu đang nói, có hiệu ứng âm thanh.
- Mọi thứ nằm trong 1 file kịch bản JSON. Sửa 1 bước thì chỉ bước đó đọc lại giọng.

## Cài
```bash
git clone https://github.com/hungphamwp/video-giai-toan-ai ~/.claude/skills/video-giai-toan-ai
bash ~/.claude/skills/video-giai-toan-ai/scripts/caidat.sh
```
Cần `python3` (≥ 3.10) và `ffmpeg`. Muốn giọng ElevenLabs thì tạo file `~/.config/video-giai-toan-ai/.env`:
```
ELEVENLABS_API_KEY=...
```
Giọng mặc định trong mẫu là giọng thư viện ElevenLabs "Vũ – miền Bắc". Thêm giọng đó vào tài khoản của bạn, hoặc đổi `giong.giong_eleven` sang voice id khác.

## Dùng
Trong Claude Code, gửi ảnh đề và nói "làm video giải bài này". Hoặc tự chạy:
```bash
PY=~/.cache/video-giai-toan-ai/venv/bin/python
S=~/.claude/skills/video-giai-toan-ai
$PY $S/scripts/tao_video.py $S/vi-du/bai5-thay-pi.json --anh-kiem   # ảnh kiểm từng bước
$PY $S/scripts/tao_video.py $S/vi-du/bai5-thay-pi.json --capcut     # video.mp4 + bản dựng CapCut
```
Cách viết kịch bản: [references/kich-ban.md](references/kich-ban.md). Hướng dẫn cho Claude: [SKILL.md](SKILL.md).

## Bản quyền
Mã nguồn MIT. Đi kèm KaTeX (MIT), Lucide icons (ISC), font Be Vietnam Pro (SIL OFL 1.1).
