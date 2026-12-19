---
name: video-giai-toan-ai
description: Làm video dọc 1080x1920 hướng dẫn giải bài toán (kiểu "Thầy giải đề" trên TikTok/Reels/Shorts, 1–3 phút) từ ảnh hoặc chữ của đề. Claude giải và viết kịch bản theo mạch móc câu → đề bài → cách làm sai → bẫy ở đâu → lời giải đúng → kết luận → mẹo nhớ. Giọng đọc AI tự nhiên (ElevenLabs, hoặc edge-tts miễn phí), công thức KaTeX, bảng, biểu đồ, thẻ icon hiện đúng lúc đọc tới, phụ đề karaoke, hiệu ứng âm thanh. Ra file MP4 và bản dựng CapCut từng lớp để tự sửa chữ, giọng, nhạc. Dùng khi người dùng gửi đề toán và muốn video giải bài, nói "làm video giải toán", "video chữa đề", "video hướng dẫn giải bài", "giống video Thầy … giải đề", hoặc muốn sửa một video giải toán đã làm (đổi lời, đổi số, đổi màu, xuất lại CapCut).
---

# Video giải toán bằng AI

Từ 1 đề toán ra 1 video dọc hoàn chỉnh. Mọi thứ nằm trong **1 file kịch bản JSON**, nên muốn sửa gì thì sửa đúng chỗ đó rồi chạy lại. Giọng đọc có lưu đệm: bước nào không đổi lời thì không phải đọc lại, không tốn thêm lượt ElevenLabs.

## 0. Cài một lần
```bash
bash <skill>/scripts/caidat.sh        # tạo venv ở ~/.cache/video-giai-toan-ai/venv (playwright, edge-tts, pycapcut)
```
Cần `python3` và `ffmpeg`. Chọn giọng bằng `giong.nha_cung` trong kịch bản hoặc cờ `--giong`:
- **`vieneu`**: giọng Việt chạy ngay trên máy, miễn phí, không cần key. Cài thêm `bash caidat.sh --vieneu`. Giọng gợi ý: "Hải Đăng" (nam Bắc), "Thiện Minh", "Quốc Tuấn", "Ngọc Huyền" (nữ Bắc), "Thùy Dung" (nữ Nam). Đọc 20 bước mất khoảng 30 giây. VieNeu không trả mốc từng từ, nên script tự ước lượng theo khoảng lặng và dấu câu: phụ đề karaoke khớp tương đối.
- **`eleven`**: ElevenLabs, rõ chữ nhất và có mốc từng từ chính xác. Cần `ELEVENLABS_API_KEY` trong `~/.config/video-giai-toan-ai/.env` hoặc file `.env` cạnh kịch bản. BẮT BUỘC dùng model có tiếng Việt (mặc định `eleven_v4`, gửi `language_code: vi`). `eleven_multilingual_v2` KHÔNG có tiếng Việt, đọc ra giọng tây (đã dính lỗi này 19/12).
- **`edge`**: edge-tts, miễn phí nhưng giọng máy hơn, mạng hay chập chờn.
Lệnh chạy: `PY=~/.cache/video-giai-toan-ai/venv/bin/python; $PY <skill>/scripts/tao_video.py <kich-ban.json> [tuỳ chọn]`

## 1. Quy trình (làm đủ, đúng thứ tự)
1. **Đọc đề.** Ảnh/PDF thì đọc kỹ, chép lại nguyên văn (giữ đúng số, đơn vị). Có đáp án chính thức (hướng dẫn chấm) thì bám theo đáp án đó.
2. **Giải và tự kiểm.** Giải ra giấy nháp trong đầu, thế số kiểm lại từng phép tính. Tìm "cái bẫy": chỗ học sinh hay hiểu sai. Video hay nhờ có phần "cách làm sai → bẫy ở đâu".
3. **Viết kịch bản JSON** theo `references/kich-ban.md` (cấu trúc, các loại khối, mẹo viết lời). Mẫu đầy đủ: `vi-du/bai5-thay-pi.json`.
4. **Chụp ảnh kiểm trước** (nhanh, chưa render): `--anh-kiem` → mở `<thư mục ra>/anh-kiem/_tong-hop.png`, rồi soi từng ảnh. Kiểm: chữ tràn, công thức lỗi (chữ đỏ của KaTeX), khối hiện sai lúc, phụ đề sai chữ. Script in `! không thấy cụm ...` nghĩa là `khi` không khớp lời đọc: sửa lại cho đúng chữ trong `doc`.
5. **Render**: chạy không có cờ → `video.mp4`. Thêm `--capcut` để có thêm bản dựng CapCut.
6. **Xem lại video thật** (trích vài khung bằng ffmpeg rồi xem), nghe thử đoạn đầu. Đạt thì giao.

## 2. Tuỳ chọn lệnh
| Cờ | Tác dụng |
|---|---|
| `--anh-kiem` | chỉ chụp ảnh cuối mỗi bước + ảnh tổng hợp, không render |
| `--capcut` | thêm bản dựng CapCut (render thêm 1 lượt không phụ đề) |
| `--chi-capcut` | chỉ làm bản CapCut |
| `--giong vieneu\|eleven\|edge` | ép nhà cung cấp giọng (mặc định: `giong.nha_cung` trong kịch bản, không có thì có key ElevenLabs → eleven, không thì edge) |
| `--nhac file.mp3 --am-nhac 0.1` | nhạc nền, tự giảm khi có giọng, mờ đầu/cuối |
| `--den 20` | chỉ render 20 giây đầu để thử |
| `--luong 2` | số luồng render (1–4; máy yếu để 1–2) |
| `--ra <thư mục>` | nơi ghi kết quả (mặc định: cạnh kịch bản, theo `ten`) |

Kết quả trong thư mục ra: `video.mp4`, `am-thanh.wav` (giọng + hiệu ứng + nhạc), `hieu-ung.wav`, `giong/` (từng bước, có lưu đệm), `dong-thoi-gian.json`, `anh-kiem/`, (media CapCut ở `~/Movies/CapCut/claude-media/<ten>`).

## 3. Bản CapCut (cho người muốn tự sửa)
`--capcut` ghi 1 dự án vào thư mục nháp CapCut (Mac: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft`, Windows: `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft`, hoặc biến `CAPCUT_DRAFT_FOLDER`). Mở CapCut là thấy dự án theo tên `ten`:
- **Dòng hình:** mỗi chương 1 clip (đề, cách làm sai, bẫy, lời giải…), đã có công thức, bảng, hiệu ứng.
- **Dòng giọng:** mỗi bước 1 đoạn riêng, cắt, xoá hoặc thay bằng giọng tự thu đều được.
- **Dòng hiệu ứng âm thanh** và **dòng nhạc** (nếu có).
- **Dòng phụ đề:** chữ của CapCut, gõ sửa trực tiếp.

Giới hạn: CapCut không gõ được công thức toán, nên công thức và bảng là hình. Muốn đổi số trong công thức thì sửa JSON rồi chạy lại `--capcut` (vài phút). Đóng CapCut trước khi ghi đè dự án đang mở. CapCut chỉ hiện dự án mới sau khi mở lại app.

## 4. Sửa video sau khi đã làm
- Đổi lời đọc 1 bước: sửa `doc` của bước đó → chạy lại. Chỉ bước đó đọc lại giọng.
- Đổi chữ/số/công thức trên hình: sửa khối trong `hien` → chạy lại (giọng không đổi, không tốn lượt).
- Đổi kênh, màu: `kenh.ten/phu/nhan/logo`, `kenh.mau` (vd `{"chinh":"#ff5fa2","phu":"#9b7bff"}`). Mọi màu trong khung ăn theo `kenh.mau` (cả `bg1/bg2/panel/panel2/line/line2/chu/mo/chu_nut`); nhớ đổi luôn `mau_to` trong các bước. Cỡ dòng phụ góc trái: `mau.phu_co`/`phu_gian`/`phu_mau`.
- Số điện thoại màn kết: `ket.sdt` (+ `ket.nhan_sdt`, mặc định "LIÊN HỆ").
- Đổi giọng: `giong.nha_cung` + `giong.giong_vieneu` (tên giọng) / `giong.giong_eleven` (voice id) / `giong.giong_edge`; `giong.toc_do` (0.9–1.15).
- Đổi tên người hướng dẫn: `kenh.ten` (vd "THẦY CAI VIỆT LONG"), `ket.tieu_de`, `ket.chu_tat` (chữ trong vòng tròn màn kết, vd "VL"), `ket.anh` (ảnh chân dung nếu có).

## 5. Bẫy đã gặp
- VieNeu 3.8 lỗi `'Tokenizer' object has no attribute 'encode'` với tokenizers 1.0 → cài `tokenizers<0.22` (caidat.sh đã ghim).
- Kiểm giọng không cần nghe: cho whisper-cli chép lại 2–3 bước, chữ ra lộn xộn là giọng sai ngôn ngữ hoặc đọc kém.
- edge-tts hay chập chờn, thỉnh thoảng từ chối tham số tốc độ: script tự thử lại, rồi đọc tốc độ thường và tăng tốc bằng ffmpeg.
- ElevenLabs trả mốc thời gian dạng bỏ dấu: script tự ghép lại đúng chữ gốc để phụ đề có dấu và `khi` khớp được.
- Công thức trong lời đọc: TTS đọc ký hiệu rất tệ. Lời đọc (`doc`) viết theo cách nói ("3 x cộng y bằng 15"), còn phụ đề hiển thị thì ghi ở `phu_de` bằng `$...$`.
- Số lượng trong chữ hiển thị viết bằng chữ số (vd "4 phương án", không viết thành chữ).
- Đề dài: khung đề tự nhỏ chữ cho vừa. Đặt `de_bai.thu_gon_sau` để khung đề thu nhỏ sau chương đọc đề, nhường chỗ cho lời giải.

