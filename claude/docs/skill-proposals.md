# Đề xuất chỉnh bộ skill

Chưa sửa file nào trong `.agents/`. Mỗi mục dưới đây độc lập, có thể nhận hoặc bỏ riêng.

## SKILL.md

1. **Thay danh sách OCR bằng tham chiếu tới `ocr-errors.json`.** Danh sách hiện nằm trong một đoạn văn dài, script không đọc được.
2. **Thêm điều kiện cho các quy tắc quá rộng.** Skill ghi `联` → `朕`, `袍`/`施`/`袖` → `祂`, `许意`/`许着` → `许青` mà không nói khi nào. Trong corpus, `联` xuất hiện 142 lần nhưng chỉ tìm thấy 10 ca là `朕`; `袍` 319 lần, 7 ca là `祂`. Thay máy móc sẽ làm hỏng câu đúng.
3. **Sửa số liệu của `苌`.** Skill ghi 278 lần, thực tế là 139. Số cũ đếm cả `content` lẫn `paragraphs`, vốn chứa cùng một nội dung.
4. **Bổ sung ba loại lỗi raw chưa được nhắc:**
   - Chữ phồn thể lẫn trong văn bản giản thể: 61 chương, chủ yếu seq 002–070, thêm 392 và 393 (`後` 584 lần, `於` 515 lần). Tra glossary bằng chữ giản thể có thể trượt.
   - Dòng ghi công của người đăng lại ở seq 295, 296, 302.
   - Đoạn kết thúc không có dấu câu: 770 chỗ, dấu hiệu câu bị cắt đôi. Chưa kiểm từng chỗ.

## glossary.json

Đề xuất nằm ở `claude/data/glossary-additions.json`:

- `add`: 63 mục, không trùng khóa hiện có, mọi mục đều có trong raw.
- `reject`: 8 mục không nên đưa vào, kèm lý do. Đáng chú ý nhất là `明冬` = "Minh Đông", một lỗi OCR đã được ghi thành thuật ngữ ở file 068 và 069.
- `needs_decision`: 3 điểm chưa nhất quán, cần người chốt.

Các mục trong `add` lấy từ seq 101–130 do tôi đặt theo âm Hán-Việt, chưa đối chiếu với bản dịch có sẵn nào.

## lint_translation.py

1. **Chữ hoa/thường.** Linter so khớp không phân biệt hoa thường, nên `thần linh` vẫn qua dù glossary ghi `Thần Linh`. `lint_all.py` tìm được 61 chỗ.
2. **Nhóm `cultivation_and_concepts` không được kiểm.** `STRICT_GLOSSARY_SECTIONS` chỉ có ba nhóm.
3. **Thuật ngữ chỉ cần xuất hiện một lần trong chương là đạt.** Chương dùng đúng một lần rồi sai mười lần vẫn qua. `lint_all.py` chưa giải quyết điểm này.
4. **Xung đột trong `new_glossary_terms`** không được phát hiện. `lint_all.py` tìm được 19 mục trái với glossary.

## build_site.py

Script xóa `docs/data/chapters` trước khi đọc bản dịch. Một file JSON hỏng làm nó dừng giữa chừng và để lại `docs/` thiếu chương. `build_site_safe.py` kiểm và dựng ở thư mục tạm trước khi thay.
