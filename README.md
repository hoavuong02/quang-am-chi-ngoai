# Quang Âm Chi Ngoại (`光阴之外`) — Raw JSON Dataset

Bộ dữ liệu JSON từng chương của truyện **Quang Âm Chi Ngoại** (`光阴之外`, tác giả **Nhĩ Căn / 耳根**), crawl tiếp từ điểm dừng trên `truyenhoan.com` cho đến hết chính văn và cả 2 chương ngoại truyện.

## Nguồn crawl

| Vai trò | Trang web | URL | Ngôn ngữ | Số chương |
|---|---|---|---|---|
| Nguồn chính | **Piaotia (飘天文学)** | https://www.piaotia.com/html/15/15140/ | Trung Giản thể (`zh-Hans`) | 413 chương |
| Nguồn bổ sung (bản đủ Giản thể) | **51shucheng (无忧书城)** | https://www.51shucheng.net/wangluo/guangyinzhiwai | Trung Giản thể (`zh-Hans`) | 2 chương |
| Nguồn bổ sung (vá thiếu/lỗi) | **Czbooks (小說狂人)** | https://czbooks.net/n/s6pcc1 | Trung Phồn thể (`zh-Hant`) | 3 chương |

### Chi tiết các chương đã vá / sửa lỗi từ nguồn gốc
- `chapters/063_ch1004_z5b3gil.json` (Qidian **1004** — `第一千零一章 岁墟体内的神秘人`, từ `czbooks.net`): nguồn `piaotia.com` bị lặp nội bộ 13 đoạn và mất 23 đoạn truyện ở giữa; đã thay bằng bản đầy đủ 95 đoạn từ `czbooks.net`.
- `chapters/066_ch1007_322753.json` (Qidian **1007** — `第一千零四章 可能不存在之地`, từ `51shucheng.net`): cả `piaotia.com` lẫn `czbooks.net` đều bị thiếu ~1,580 chữ giữa chương (~1,985 chữ); đã thay bằng bản đầy đủ **3,566 chữ** (134 đoạn, khớp chính xác số chữ Qidian) từ `51shucheng.net`.
- `chapters/098_ch1039_322785.json` (Qidian **1039** — `第一千零三十六章 陛下，我需要一个秘境资格`, từ `51shucheng.net`): nguồn `piaotia.com` bị up đè trùng chương 1038; đã bổ sung bản Giản thể đầy đủ 130 đoạn từ `51shucheng.net`.
- `chapters/244_ch1185_11421319.json` (Qidian **1185**, từ `piaotia.com`): đã gỡ khối 4 đoạn bị lặp nội bộ (`p[27..30] == p[23..26]`) trên nguồn gốc.
- `chapters/392_ch1333_s6oba9i1_part2.json` (Qidian **1333** — `第1333章 煌天`, từ `czbooks.net`): nguồn `piaotia.com` bị up đè trùng chương 1329.
- `chapters/393_ch1334_s6obaf12_part1.json` (Qidian **1334** — `第1334章 煌天神族`, từ `czbooks.net`): nguồn `piaotia.com` bị up đè trùng chương 1330.
- **Sửa 3 tiêu đề bị nguồn `piaotia.com` cắt mất chữ:**
  - Qidian 980 (`039_ch0980_11269006.json`): `第九百七十七章 千冥域` → `第九百七十七章 千里冥域`
  - Qidian 1178 (`237_ch1178_11419818.json`): `第一千一百七十五章 的婚礼` → `第一千一百七十五章 光阴之外的婚礼`
  - Qidian 1357 (`416_ch1357_11540767.json`): `第一千三百五十四章 （终）` → `第一千三百五十四章 光阴之外（终）`

## Điểm bắt đầu & phạm vi dữ liệu

- **Chương tham chiếu trên web đang đọc:** https://truyenhoan.com/quang-am-chi-ngoai/chuong-2141.html (`Chương 2141: Thánh uy điển nghi (2)`).
- **Chương bắt đầu crawl:** `第九百三十九章 圣威典仪` (số thứ tự Qidian: **chương 942**, file `chapters/001_ch0942_11265256.json`).
  - Truyện Hoàn dừng giữa chừng ở **đoạn 123/130** (`但就在这些门轰隆震颤中，一道道更为恐怖的气息，从这天坛下的古皇星深处，暮然散出!`), bị thiếu **7 đoạn cuối** (đoạn 124–130). File `001_ch0942_11265256.json` lưu trọn vẹn cả 130 đoạn để nối mạch không mất chữ.
- **Chương kết thúc:**
  - Chính văn cuối: `第一千三百五十四章 光阴之外（终）` / Qidian **chương 1357** (`chapters/416_ch1357_11540767.json`).
  - Ngoại truyện 1: `番外一 赵中恒的童话` (`chapters/417_extra01_11591550.json`).
  - Ngoại truyện 2: `番外二 花开故人来` (`chapters/418_extra02_11591551.json`).
- **Tổng cộng:** **418 chương** (416 chương chính liên tục Qidian `942 → 1357` + 2 ngoại truyện; 415 chương `zh-Hans` + 3 chương `zh-Hant`).

## Cấu trúc thư mục

```text
/home/pc/quang-am-chi-ngoai/
├── README.md
├── index.json            # Manifest toàn bộ 418 chương, thông tin alignment & checksum
├── crawl.py              # Script crawl HTML từ piaotia.com (HTMLParser giữ trọn nội dung)
├── clean_and_patch.py    # Script loại chương trùng, vá chương thiếu, gỡ watermark
├── verify.py             # Bộ kiểm định tự động toàn bộ 418 file JSON
└── chapters/
    ├── 001_ch0942_11265256.json
    ├── ...
    ├── 416_ch1357_11540767.json
    ├── 417_extra01_11591550.json
    └── 418_extra02_11591551.json
```

## Đảm bảo toàn vẹn & làm sạch

- **Không ngắt sớm theo khoảng trắng:** `crawl.py` dùng `HTMLParser` đọc toàn bộ DOM giữa `<div class="toplink">` và `<div class="bottomlink">`, bỏ qua `<script>`/`<style>`/`<table>`/`<center>`, gom đủ tất cả đoạn văn bất kể nhiều `<br>`, `&nbsp;`, dòng trống hay ký tự ngăn cách (`……`, `——`).
- **Loại trùng (liên chương & nội bộ) & vá thiếu:** Loại bỏ 4 bản trùng thừa trên `piaotia.com`, vá 5 chương thiếu/lỗi từ `51shucheng.net` và `czbooks.net`, xóa khối lặp 4 đoạn nội bộ ở Q1185.
- **Gỡ watermark rác:** Đã gỡ toàn bộ dòng quảng cáo/link rác (`网址：`, `83中文网最新地址`, `yetianlian.net`, `69书吧`, `最⊥新⊥小⊥说⊥...`, `??????55.??????`, `()`, `正文完`, `(本章完)`), giữ nguyên 100% nội dung truyện và lời tác giả.

## Kiểm định

```bash
python3 /home/pc/quang-am-chi-ngoai/verify.py
```

Kết quả chuẩn: `ZERO ISSUES FOUND! ALL CHECKS PASSED.` (exit code `0`).
