# Rà soát trang đọc (`docs/`)

Kiểm bằng Chromium headless ở 375×740 và 1366×800, chạy cùng kịch bản trên bản hiện tại và bản đã vá. Bản vá nằm ở `claude/patches/reader.patch`, **chưa áp dụng**.

## Lỗi có trong bản hiện tại, đã sửa trong patch

| Lỗi | Bản hiện tại | Sau khi vá |
|---|---|---|
| Tải lại trang làm mất vị trí đọc | cuộn tới 3000px, tải lại về 0 | về đúng 3000px |
| Chương tải lỗi muộn đè lên chương mới mở | còn 1 đoạn (thông báo lỗi) | đủ 170 đoạn |
| Phím ← → đổi chương khi bảng cài đặt đang mở | nhảy sang `#ch-947` | giữ nguyên `#ch-946` |
| Tìm không dấu trong mục lục (`thanh uy`) | 0 kết quả | 1 kết quả |
| Đóng bảng xong mất focus bàn phím | focus không về nút nào | về nút đã mở bảng |

Patch còn thêm các thay đổi sau:

- `noindex, nofollow` để công cụ tìm kiếm không lập chỉ mục. Thẻ này không ngăn ai mở trang bằng link, và không có tác dụng với file JSON hay repo trên GitHub.
- Giữ phím Tab trong hộp thoại đang mở.
- Chuyển `aria-live` từ cả bài sang tiêu đề, để trình đọc màn hình không đọc lại toàn chương mỗi lần đổi.
- Xóa dòng số phút/số từ của chương cũ trong lúc chờ chương mới.

## Thấy nhưng chưa sửa

- Ba nút trên thanh đầu trang cao 36px. Trên điện thoại nên từ 44px.
- Nút chọn trong `role="radiogroup"` dùng `aria-pressed`. Đúng chuẩn thì cần `role="radio"` và `aria-checked`.
- Chương được đánh dấu đã đọc ngay khi mở, chưa cần cuộn.

## Không có vấn đề

Không tràn ngang ở cả hai kích thước. Không có lỗi JavaScript trong lúc chạy kịch bản.

## Áp dụng

```bash
git apply --check claude/patches/reader.patch
git apply claude/patches/reader.patch
```

`docs/` được phục vụ trực tiếp từ nhánh `main`, nên đẩy thay đổi này lên là trang công khai đổi theo.
