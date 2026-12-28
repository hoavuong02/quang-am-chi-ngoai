# Báo cáo lint toàn tập

File này do `claude/scripts/lint_all.py` sinh ra. Script chỉ đọc, chưa sửa chỗ nào trong bản dịch.

- Số chương: 100
- Error từ linter gốc: 0
- Warning từ linter gốc: 15
- Lệch viết hoa so với glossary: 61
- Thuật ngữ tu luyện vắng mặt (gợi ý, nhiều báo nhầm): 14
- `new_glossary_terms` trái với glossary: 19

Vị trí ghi dạng `seq#đoạn`, đoạn đếm từ 0 theo `paragraphs` của file dịch.

## Lệch viết hoa

- Có `thần linh`, glossary ghi `Thần Linh`: 23 ca. 022#106, 022#108, 024#27, 024#90, 029#41, 029#42, 029#105, 029#137, 032#37, 061#63, 062#46, 062#47, 062#47, 062#47, 062#83, 062#91, 062#92, 062#95, 062#127, 063#29, 064#3, 064#80, 068#34
- Có `toàn tri`, glossary ghi `Toàn Tri`: 9 ca. 009#163, 015#9, 018#78, 020#2, 027#95, 049#23, 049#24, 049#25, 050#79
- Có `hoàng đô`, glossary ghi `Hoàng Đô`: 5 ca. 024#160, 024#164, 024#171, 024#216, 024#216
- Có `Thần Vực`, glossary ghi `Thần vực`: 5 ca. 017#92, 017#93, 017#93, 017#93, 023#91
- Có `đại tiên sư`, glossary ghi `Đại Tiên sư`: 4 ca. 095#44, 095#44, 095#46, 095#50
- Có `thi thần`, glossary ghi `Thi Thần`: 3 ca. 024#100, 025#158, 025#164
- Có `Nhật Du tuần giới`, glossary ghi `Nhật Du Tuần Giới`: 2 ca. 059#46, 059#73
- Có `Long Liễn`, glossary ghi `long liễn`: 2 ca. 039#21, 039#39
- Có `bách quỷ dạ hành`, glossary ghi `Bách Quỷ Dạ Hành`: 1 ca. 044#45
- Có `chủ tể`, glossary ghi `Chủ Tể`: 1 ca. 018#29
- Có `cổ thần`, glossary ghi `Cổ Thần`: 1 ca. 030#201
- Có `Lục Tặc vọng sinh`, glossary ghi `Lục Tặc Vọng Sinh`: 1 ca. 084#117
- Có `Thiên đạo`, glossary ghi `Thiên Đạo`: 1 ca. 009#130
- Có `Thần linh`, glossary ghi `Thần Linh`: 1 ca. 067#84
- Có `tử nguyệt`, glossary ghi `Tử Nguyệt`: 1 ca. 036#107
- Có `đại dực`, glossary ghi `Đại Dực`: 1 ca. 066#62

## Error và warning từ linter gốc

- `001` High exclamation density (69/123 = 0.56/para; raw=106) — trim routine narrative '!' to '.'
- `003` High exclamation density (73/115 = 0.63/para; raw=74) — trim routine narrative '!' to '.'
- `007` High exclamation density (86/106 = 0.81/para; raw=87) — trim routine narrative '!' to '.'
- `012` Glossary term '上玄五部' -> 'Thượng Huyền ngũ bộ' not found in translation
- `021` p[5]: repeated temporal opener 'khoảnh khắc ấy' in consecutive paragraphs
- `045` Glossary term '知更' -> 'Tri Canh' not found in translation
- `048` Glossary term '邪生族' -> 'Tà Sinh tộc' not found in translation
- `050` Glossary term '十沙' -> 'Thập Sa' not found in translation
- `050` Glossary term '百泽' -> 'Bách Trạch' not found in translation
- `050` Glossary term '千坟' -> 'Thiên Phần' not found in translation
- `054` Glossary term '邪生圣山' -> 'Tà Sinh thánh sơn' not found in translation
- `057` Glossary term '望古东界' -> 'Đông giới Vọng Cổ' not found in translation
- `087` Glossary term '兰家老祖' -> 'Lan gia lão tổ' not found in translation
- `088` Glossary term '兰家老祖' -> 'Lan gia lão tổ' not found in translation
- `096` Glossary term '兰家老祖' -> 'Lan gia lão tổ' not found in translation

## Thuật ngữ tu luyện vắng mặt

Từ có trong raw mà không thấy bản Việt chuẩn trong chương. Từ phổ thông có thể đã được diễn đạt cách khác, nên chỉ xem như chỗ cần đọc lại.

- `人神` = Nhân Thần: 003, 022
- `全知` = Toàn Tri: 017, 044
- `大翼` = Đại Dực: 030, 070
- `七爪金龙` = Thất Trảo Kim Long: 018
- `人族天道` = Nhân tộc Thiên Đạo: 018
- `千音球` = Thiên Âm cầu: 039
- `帝尸` = Đế thi: 097
- `帝魂` = Đế Hồn: 023
- `时光长河` = Thời Quang trường hà: 020
- `神龛` = thần khám: 004
- `金乌龙辇` = Kim Ô long liễn: 038

## `new_glossary_terms` trái với glossary

- `007` `上灵府`: file ghi Thượng Linh Phủ, glossary ghi Thượng Linh phủ
- `013` `传国玉玺`: file ghi Truyền Quốc ngọc tỷ, glossary ghi truyền quốc ngọc tỷ
- `017` `月炎上神`: file ghi Nguyệt Viêm thượng thần, glossary ghi Nguyệt Viêm Thượng Thần
- `017` `星炎上神`: file ghi Tinh Viêm thượng thần, glossary ghi Tinh Viêm Thượng Thần
- `017` `焚火之神`: file ghi Phần Hỏa chi thần, glossary ghi Phần Hỏa Chi Thần
- `017` `司命之神`: file ghi Tư Mệnh chi thần, glossary ghi Tư Mệnh Chi Thần
- `018` `焚火之神`: file ghi Phần Hỏa chi Thần, glossary ghi Phần Hỏa Chi Thần
- `018` `黑夜之神`: file ghi Hắc Dạ chi Thần, glossary ghi Hắc Dạ Chi Thần
- `021` `幽冥源骸族`: file ghi U Minh Nguyên Hài tộc, glossary ghi U Minh Uyên Hài tộc
- `022` `幽冥源骸族`: file ghi U Minh Nguyên Hài tộc, glossary ghi U Minh Uyên Hài tộc
- `023` `尸神`: file ghi thi thần, glossary ghi Thi Thần
- `024` `幽冥源骸族`: file ghi U Minh Nguyên Hài tộc, glossary ghi U Minh Uyên Hài tộc
- `024` `北命王族`: file ghi Bắc Mệnh vương tộc, glossary ghi Bắc Mệnh Vương tộc
- `026` `紫青上皇`: file ghi Tử Thanh thượng hoàng, glossary ghi Tử Thanh Thượng Hoàng
- `030` `神河龙`: file ghi Thần Hà long, glossary ghi Thần Hà Long
- `035` `金乌龙辇`: file ghi Kim Ô Long Liễn, glossary ghi Kim Ô long liễn
- `056` `望古东界`: file ghi Vọng Cổ đông giới, glossary ghi Đông giới Vọng Cổ
- `069` `魔羽老祖`: file ghi Ma Vũ Lão Tổ, glossary ghi Ma Vũ lão tổ
- `072` `灵音禁地`: file ghi cấm địa Linh Âm, glossary ghi Linh Âm cấm địa
