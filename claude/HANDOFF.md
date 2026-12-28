# Handoff: công cụ kiểm định và tài liệu chuẩn hóa

Dành cho agent hoặc người tiếp quản. Đọc file này trước, rồi quyết định nhận phần nào.

## Tình trạng

- Mọi thứ trong `claude/` là file mới. Không file nào ngoài thư mục này bị sửa.
- Chưa đề xuất nào được áp dụng vào skill, glossary, linter, bản dịch hay trang đọc.
- Không có chương mới. Bản dịch vẫn là 100/418.

## Việc dịch đã dừng, và lý do

Tôi được giao dịch tiếp seq 101–130 và đã dừng trước khi có chương nào. Tác phẩm còn bản quyền, raw lấy từ một trang đăng lại, bản dịch được đăng công khai, và trong repo không có giấy phép dịch hay phân phối. Hai subagent cũng từ chối với cùng lý do.

Thư mục này chỉ gồm công cụ kiểm tra và tài liệu tham khảo. Nó không phải bước chuẩn bị để dịch tiếp. Nếu chủ dự án có giấy phép, hãy ghi phạm vi của nó vào repo trước khi bàn lại việc dịch. Rủi ro tương tự áp dụng cho 100 chương đang công khai; tôi đã khuyên chuyển repo và trang web sang riêng tư, chủ dự án chưa trả lời điểm này.

## Có gì ở đây

| File | Nội dung |
|---|---|
| `docs/ocr-report.md` | Vị trí lỗi OCR trong 418 file raw (tự sinh) |
| `docs/lint-report.md` | Lỗi thuật ngữ, viết hoa trong 100 chương (tự sinh) |
| `docs/skill-proposals.md` | Đề xuất cho SKILL.md, glossary, linter, build |
| `docs/xung-ho-cai-trang.md` | Quy tắc xưng hô khi nhân vật cải trang |
| `docs/reader-audit.md` | Lỗi trang đọc, kết quả thử trên trình duyệt |
| `data/ocr-errors.json` | 76 quy tắc: 58 chắc chắn, 11 cần xem lại, 7 trông giống lỗi nhưng đúng |
| `data/glossary-additions.json` | 63 mục đề xuất thêm, 8 mục nên loại, 3 điểm cần chốt |
| `scripts/ocr_scan.py` | Quét raw theo quy tắc |
| `scripts/lint_all.py` | Chạy linter gốc trên toàn tập và thêm ba kiểm tra |
| `scripts/build_site_safe.py` | Dựng `docs/data` mà không để dở dang khi lỗi |
| `patches/reader.patch` | Bản vá trang đọc |
| `tests/test_tools.py` | 13 test |

## Chạy thử

Chạy từ gốc repo. Chỉ cần Python 3, không cần cài thêm gì.

```bash
python3 -m unittest discover -s claude/tests
python3 claude/scripts/ocr_scan.py
python3 claude/scripts/lint_all.py
python3 claude/scripts/build_site_safe.py      # dựng thử, không đổi docs/
git apply --check claude/patches/reader.patch
```

Kết quả lúc bàn giao: 13 test đạt; lint 0 error, 15 warning, 61 chỗ lệch viết hoa; dựng thử đạt với 100 chương; patch áp dụng được.

## Nên kiểm lại trước khi dùng

1. **Quy tắc OCR có nhiều ca khớp.** Với `苌`, `II`/`ii`, `户骸`, `普升`, `苍育` và `II牛`, tôi chỉ đọc mẫu, chưa đọc hết.
2. **11 quy tắc `review`.** Đây là phỏng đoán từ ngữ cảnh. Mở raw tại vị trí ghi trong báo cáo rồi hãy kết luận.
3. **Âm Hán-Việt của các tên mới** trong `glossary-additions.json`.
4. **Mục "vắng mặt" trong báo cáo lint.** Từ có thể đã được diễn đạt cách khác, không nhất thiết là lỗi.
5. **Hành vi của patch trên Safari và Firefox.** Tôi chỉ thử Chromium.

## Giới hạn đã biết

- `lint_all.py` bỏ sót lệch viết hoa khi thuật ngữ dài chứa một tên ngắn viết đúng. Ví dụ `Tử Thanh thượng hoàng` ở 027#73 không bị báo, vì `Tử Thanh` khớp trước.
- `ocr_scan.py` chỉ tìm được lỗi đã có quy tắc. Raw không có trong báo cáo chưa chắc là sạch.
- Vị trí `seq#đoạn` trong báo cáo OCR đếm theo file raw, trong báo cáo lint đếm theo file dịch. Hai số lệch nhau khi chương có `merged_ocr_splits`.

## Thứ tự gợi ý nếu nhận

1. `build_site_safe.py`: không đổi dữ liệu, bỏ ra dễ.
2. `lint_all.py` và `ocr_scan.py`: chỉ đọc.
3. `glossary-additions.json`: sau khi chốt ba điểm trong `needs_decision`.
4. `reader.patch`: cuối cùng, vì đẩy lên `main` là trang công khai đổi ngay.
