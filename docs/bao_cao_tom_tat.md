# Tóm tắt thí nghiệm ACT và SmolVLA (mô phỏng SO-101, gắp hộp và bóng 4 cm)

Bản gọn của [bao_cao_ai_2026-12-01.md](bao_cao_ai_2026-12-01.md) (bản đầy đủ, giữ làm tra cứu: mọi số bên dưới có mục tương ứng ở đó). Giai đoạn kế tiếp, robot làm theo lệnh chữ: [giai_doan_lenh_chu.md](giai_doan_lenh_chu.md).

## Kết quả (chấm 774 seed, 536 gần r < 37 cm và 238 xa)

| Mạng | Hộp | Bóng | Ghi chú |
|---|---:|---:|---|
| ACT v2 (demo thầy `ScriptedPolicyFinal`, camera rear + cổ tay) | 652 (84,2 %) | 434 (56,1 %) | Mốc gốc |
| ACT v2 + ván phục hồi (180 / 360 / 540 ván) | 658 / 649 / 652 | 492 / 491 / 498 | 360 ván: trung bình bốn lần train |
| SmolVLA 30k (500 ván hộp, mở khoá phần nhìn) | 498 (64,3 %) | chỉ 30-38/100 | Kém ACT 154 ván ở hộp |
| Diffusion Policy | 66/100 | | Không phát triển tiếp |

Nhiễu: cùng checkpoint chấm lại lệch khoảng ±14 ván; nhiễu giữa các lần train cùng dữ liệu là bóng ±18, hộp ±20. Chênh dưới khoảng 40 ván giữa hai nhánh train khác nhau chỉ là nhiễu.

## Kết luận chính

1. Chất lượng và tính nhất quán của demo quan trọng hơn số bước train hay thêm dữ liệu thông thường (thêm 500 ván bóng chỉ được 450).
2. Ván phục hồi (thầy tiếp quản sau lần khép hụt) nâng bóng 434 → khoảng 491 và không làm hộp kém đi; thêm 360 hoặc 540 ván không tăng thêm (đường cong phẳng từ 180 ván).
3. SmolVLA rất nhạy với thống kê chuẩn hoá khi train tiếp (73 % tụt còn 46 %); với dữ liệu hiện có nó thua ACT ở hộp.
4. Điểm trên 100 seed lạc quan khoảng 7 điểm so với 774 seed.
5. Gộp bốn checkpoint (trung bình action) không giảm nhiễu (bóng 481, hộp 652).

## Vì sao bóng còn hỏng (mục 7.11 bản đầy đủ)

- Chỉ 78/774 seed bóng hỏng cả bốn lần train; 418 lúc đạt lúc hỏng. Chạy lại 78 seed này trên CPU: 17 đạt (ván ở ranh giới).
- Trong 61 ván còn hỏng, chỉ 3 là chưa tới gần vật; 82 % là tay đã tới nhưng khép sai vị trí (lệch ngang, chạm thoáng, hụt lặp lại).
- Bóng xa (r ≥ 37 cm): lần khép đầu của ván đạt và ván hỏng giống nhau (cao hơn thầy khoảng 30 mm, xa hơn khoảng 29 mm). Khác biệt nằm ở sau đó: ván đạt hạ đầu kẹp xuống rồi giữ bóng 64-93 bước, ván hỏng chỉ giữ vài bước rồi bóng tuột; 54/61 ván hỏng kết thúc với bóng rơi khỏi bàn. Giả thuyết: dạy hạ thấp trước khi khép lại (chưa thử).

## Chưa làm

Tay thật ([chuan_bi_tay_that.md](chuan_bi_tay_that.md)), nhiễu cùng checkpoint của hộp, cơ chế của ván phục hồi, seed 45, nhịp đoán lại chiều tăng. Quyết định hiện tại: không tiếp tục tối ưu ACT; chuyển sang SmolVLA làm theo lệnh chữ.
