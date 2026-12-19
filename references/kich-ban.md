# Kịch bản JSON: cấu trúc và cách viết

Mẫu đầy đủ đã chạy thật: `vi-du/bai5-thay-pi.json` (Bài V đề HK1 Toán 9 Sở Hà Nội 2026, 135 giây).

## Khung ngoài
```json
{
  "ten": "Tên dự án (không dấu cũng được, dùng làm tên thư mục và tên dự án CapCut)",
  "kenh": {"ten": "TOÁN 9 DỄ HIỂU", "phu": "GIẢI ĐỀ CÙNG AI", "nhan": "ĐỀ SỞ HÀ NỘI · HK1",
           "logo": "logo.png", "mau": {"chinh": "#38e0c8", "phu": "#5ec8ff", "vang": "#ffd23f"}},
  "giong": {"giong_eleven": "<voice id>", "giong_edge": "vi-VN-NamMinhNeural", "toc_do": 1.05},
  "de_bai": {"nhan": "BÀI V · 0,5 điểm", "noi_dung": "Nguyên văn đề…", "thu_gon_sau": "Đề bài"},
  "canh": [ {"ten": "Câu cuối", "buoc": [ … ]}, … ],
  "ket": {"tieu_de": "…", "chu": "…", "nut": "Theo dõi ngay", "doc": "Lời đọc màn kết", "anh": "avatar.png"}
}
```
- `kenh.mau` đổi màu chủ đạo: `chinh`, `phu`, `vang`, `cam`, `do`, `xanh`, `chu`, `mo`, `bg1`, `bg2`, `panel`.
- `de_bai.noi_dung` hiện cố định trên đầu. Có thể dùng `$...$` cho công thức trong đề. `thu_gon_sau` = tên chương mà sau đó khung đề thu nhỏ lại.
- `canh[].ten` hiện ở góc phải trên (CÂU CUỐI, ĐỀ BÀI, CÁCH LÀM SAI, BẪY Ở ĐÂU?, LỜI GIẢI ĐÚNG, KẾT LUẬN, NHỚ NHÉ). Mỗi cảnh là 1 clip riêng trong bản CapCut.

## Một bước (`buoc`)
```json
{
  "doc": "Lời đọc, viết như nói: 3 x cộng y bằng 15.",
  "phu_de": "Phụ đề hiển thị nếu khác lời đọc: $3x + y = 15$",
  "to_de": ["cụm nguyên văn trong đề cần tô sáng"], "mau_to": "rgba(56,224,200,.32)",
  "xoa": true,
  "giu_trang": true,
  "nghi": 0.5,
  "hien": [ khối, khối, … ]
}
```
- Mỗi bước = 1 file giọng. Viết 1–3 câu, khoảng 60–160 ký tự.
- Không có `phu_de` thì phụ đề lấy từ lời đọc và tô vàng từng chữ đang đọc (karaoke).
- `to_de`: tô sáng cụm trong đề (phải khớp nguyên văn). Giữ đến khi bước sau đặt `to_de` khác, `[]` để tắt. Sang cảnh mới thì tự tắt.
- Mặc định mỗi cảnh mở 1 "trang" mới (xoá khối cũ). `xoa: true` = mở trang mới giữa cảnh. `giu_trang: true` ở bước đầu cảnh = giữ trang của cảnh trước.
- Trang dài quá thì tự thu nhỏ cho vừa. Nên ≤ 5 khối mỗi trang.

## Thời điểm khối hiện ra
- `"khi": "cụm từ trong doc"` → khối hiện đúng lúc giọng đọc tới cụm đó (không phân biệt hoa thường, bỏ dấu câu).
- `"khi": "@1:cụm"` → cụm nằm trong bước **sau** 1 bước (`@2:` = sau 2 bước). Dùng khi hình phải chờ lời đọc ở bước kế.
- `"khi": 1.5` → 1,5 giây sau khi bước bắt đầu.
- Không ghi → các khối hiện lần lượt cách nhau 0,45 giây từ đầu bước.
- Khối nhiều phần (dòng chữ, dòng công thức, thẻ, hàng bảng, cột) dùng `"khi_dong": [mốc, mốc, …]` cho từng phần.

## Các loại khối (`loai`)
Chữ trong khối dùng được: `$...$` công thức KaTeX, `**vàng đậm**`, `*xanh*`, `==cam==` (bọc được cả công thức: `==$x \le 3$==`), `:ten-icon:` icon trong dòng.

| loai | Trường | Hiện ra |
|---|---|---|
| `tieu_de` | `chu` (xuống dòng bằng `\n`, dòng 2 màu vàng cam), `phu` | Tiêu đề to móc câu, nảy lên từng dòng + tiếng "bùm" |
| `nhan` | `chu`, `mau`: `vang`/`xanh`/`do`/(cam mặc định) | Nhãn bo tròn kiểu "CÁCH LÀM CỦA NHIỀU BẠN" |
| `chu` | `chu`: chuỗi hoặc mảng dòng, `giua: true` | Đoạn chữ, mỗi dòng trượt lên |
| `cong_thuc` | `chu`: chuỗi/mảng LaTeX (không cần `$`) | Công thức giữa màn, từng dòng |
| `the` | `the`: `[{icon, chu, mau}]`, `cot: 1` (mặc định 2 cột) | Thẻ dữ kiện có icon |
| `khung` | `chu`, `mau`: `vang`/`xanh`/`do`/`cam` | Khung kết quả viền sáng nhấp nháy + tiếng "ding" |
| `sai` | `chu` (LaTeX), `ghi_chu` | Biểu thức bị gạch đỏ + dòng "✗ …" + tiếng sai |
| `bang` | `hang`: mảng hàng; `to`: `[[hàng,cột],…]`; `to_khi`; `cot_dau: false` | Bảng giá trị, hiện từng hàng, ô `to` sáng vàng |
| `cot` | `gia_tri`, `nhan`, `nguong`, `nhan_nguong`, `nguong_khi` | Biểu đồ cột mọc lên, phần vượt ngưỡng sọc cam, vạch ngưỡng |
| `hang_icon` | `icon`, `so`, `cat` (từ vị trí này bị gạch), `cat_khi`, `mau` | Hàng icon đếm số lượng (≤ 15 mỗi hàng) |
| `so_do` | `trai`/`phai`: `{tieu_de, icon, chu}` | 2 hộp + mũi tên vẽ ra |
| `icon` | `icon`: mảng tên icon hoặc ký tự (`"+"`, `"→"`, `"?"`) | Hàng icon to |
| `cach` | `cao` | Khoảng trống |

Icon: tên bất kỳ của bộ Lucide (lucide.dev/icons), ví dụ `calculator`, `backpack`, `notebook-pen`, `gift`, `lightbulb`, `triangle-alert`, `circle-check`, `ruler`, `coins`, `shopping-cart`, `clock`, `car`, `house`, `percent`, `scale`, `target`, `trophy`, `users`.

## Mạch nội dung nên theo (video giữ chân người xem)
1. **Móc câu (3–6 giây):** "Câu cuối đề Sở…, rất nhiều bạn mất điểm chỉ vì…". Khối `tieu_de` + `icon`. Không bịa số liệu kiểu "90% học sinh sai".
2. **Đề bài:** tóm dữ kiện thành 3–5 `the`, tô sáng đúng câu trong đề khi đọc tới. Kết bằng `khung` câu hỏi.
3. **Cách làm sai** (nếu bài có bẫy): trình bày lời giải sai nghe rất hợp lý, kết bằng `khung` màu `cam` có dấu hỏi.
4. **Bẫy ở đâu:** `sai` gạch đỏ chỗ hiểu nhầm, giải thích bằng `so_do` hoặc ví dụ cụ thể (`hang_icon`).
5. **Lời giải đúng:** theo các bước của đáp án chính thức. Mỗi bước 1 nhãn "Bước 1/2/3", công thức hiện theo lời đọc, `bang` và `cot` khi có liệt kê trường hợp.
6. **Kết luận:** `khung` vàng + danh sách đáp án.
7. **Nhớ nhé:** 1 mẹo ngắn để nhớ, kèm `icon` lightbulb.
8. `ket`: màn kêu gọi theo dõi.

Bài không có bẫy thì bỏ cảnh 3–4, thay bằng "Hướng làm" (nêu ý tưởng chính trước khi giải).

## Viết lời đọc cho giọng AI
- Câu ngắn, giọng nói chuyện với học sinh ("Nhiều bạn làm thế này.", "Nghe rất hợp lý. Nhưng…").
- Ký hiệu toán viết theo cách đọc: "x lớn hơn hoặc bằng 3", "12 phẩy 5", "M thuộc N" → TTS đọc đúng. Phần hiển thị thì để ở `phu_de` và trong khối.
- Số viết bằng chữ số ("600 nghìn", "3 triệu"); ElevenLabs đọc tốt. `%` đọc được.
- Cụm trong `khi` phải là chữ có trong `doc` của đúng bước đó (hoặc `@n:`).
- Tổng 1.500–2.500 ký tự lời đọc ≈ 2–3 phút. Mỗi lần ElevenLabs đọc tốn đúng số ký tự đó; sửa hình không tốn.
