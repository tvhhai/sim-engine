# Báo cáo vùng giữa (zone_pilot): DAgger và nhánh đối chứng

2026-12-07 · Mô phỏng MuJoCo, tay SO-101, camera góc B (`SIM_REAR_CAM=b`, rear + wrist) · Notebook `learning/colab/so101_zone_pilot_colab.ipynb` ·
Kế hoạch gốc: [ke_hoach_vung_giua_2026-12-07.md](ke_hoach_vung_giua_2026-12-07.md) ·
Số liệu gốc: file chấm `zp_*_mid.json` và nhật ký `*_dagger_log.json` trên Drive `MyDrive/vla/zone_pilot/` (`eval/`, `report/`).

Vùng giữa: r 22–37 cm quanh gốc tay (0, -0,15), |góc| ≤ 60°. Chấm trên 144 seed validation (2500–2999), `--quick` (300 bước), `n_action_steps` 20, một lần chấm mỗi checkpoint.

## 1. Tóm tắt

| Nhánh (đều khởi đầu từ ACT 30k trên 100 ván thầy) | Bóng | Hộp |
|---|---|---|
| ACT 30k (mốc) | 63/144 (43,8 %) | 100/144 (69,4 %) |
| Đối chứng: train tiếp 5k / 10k bước, chỉ 100 ván gốc | 66 / 74 | 105 / 102 |
| **Có DAgger: train tiếp 5k / 10k bước, 100 ván gốc + 156 ván DAgger** | **88 / 88** | 106 / 103 |

- DAgger giúp **bóng** rõ (88 so với 74 của đối chứng cùng số bước). Với **hộp** thì không: 103 so với 102 là trong mức nhiễu.
- Đối chứng vẫn tăng khi train thêm (66 → 74), nên khoảng cách có thể thu hẹp khi train lâu hơn.
- Mỗi nhánh chỉ train một lần (seed 1000). Báo cáo cũ ghi nhiễu giữa các lần train ±18–20 ván trên 774 seed; chưa đo nhiễu riêng cho bộ 144 seed.

## 2. Dữ liệu DAgger đã thu

Seed thu 6000–7999, không trùng seed chấm. AI (ACT 30k) lái, thầy (`ScriptedPolicyFinal`) nhận lái, chỉ đoạn thầy lái được ghi. Chia 4 phần song song, tối đa 13 ván mỗi phần.

| Lượt | Vật | Lúc thầy nhận lái | Ván giữ | Ván bỏ |
|---|---|---|---|---|
| `dg_sphere_bc` | bóng | `before-close` (ngay trước khi khép kẹp, không phân biệt AI định làm sai hay không) | 52 | 2 (thầy hỏng) |
| `dg_sphere_md` | bóng | `miss-or-drop` (AI vừa hụt hoặc làm rơi) | 52 | 67: 57 vật đã nằm trong bát, 10 thầy hỏng |
| `dg_box_bc` | hộp | `before-close` | 52 | 0 |

Tổng 156 ván (104 bóng, 52 hộp). Số ghi lúc train là 154 theo dòng `TONG` của ô 5B.1; lệch 2 so với nhật ký chưa đối chiếu.

Chỉ lượt `miss-or-drop` nhắm vào chỗ AI hay sai; `before-close` thu ngẫu nhiên theo thời điểm. Lượt `dg_sphere_md` chạy trước khi sửa lỗi trigger (mục 5), nên 57 ván bị bỏ vì vật đã trong bát.

Ván thầy hỏng (`teacher_fail`): bóng `before-close` seed 6030, 6129; bóng `miss-or-drop` seed 6967, 7027, 7030, 7067, 7173, 7211, 7213, 7227, 7398, 7427. Chưa chẩn đoán nguyên nhân.

## 3. So từng seed (30k so với 30k + 10k bước)

| | Bóng | Hộp |
|---|---|---|
| Fail lúc 30k | 81 | 44 |
| Fail sau DAgger | 56 | 41 |
| Sửa được | 45 | 23 |
| Hỏng thêm | 20 | 20 |
| Fail cả hai lần | 36 | 21 |
| Fail của đối chứng 10k | 70 | 42 |
| Sửa được (đối chứng) | 27 | 11 |
| Hỏng thêm (đối chứng) | 16 | 9 |
| Fail cả 30k, DAgger, đối chứng | 31 | 16 |

Cách mất của các seed còn fail sau DAgger (theo `grasped` và `max_lift_mm` trong file chấm):

| | Không gắp được | Gắp nhưng không nâng | Nâng rồi fail |
|---|---|---|---|
| Bóng (56) | 27 | 26 | 3 |
| Hộp (41) | 22 | 8 | 11 |

Một mạng sửa seed này thì làm hỏng seed khác: ở hộp, 23 sửa và 20 hỏng thêm gần triệt tiêu nhau. Vì vậy mục tiêu "sửa hết fail" không đạt được chỉ bằng thêm ván; mục tiêu thực tế là giảm số fail ròng và đo bằng nhiều seed train.

## 4. Giới hạn của kết luận

1. Mỗi nhánh một lần train; nhiễu giữa các lần train chưa đo cho bộ này.
2. Điểm 30k lấy từ lần chấm cũ hơn (code `18ef8d0`); các nhánh sau chấm bằng code mới hơn.
3. Chỉ vùng giữa; chưa chấm vùng gần, xa hay 774 seed. Theo quy ước, chưa dùng được làm số chốt.
4. 154 hay 156 ván: xem mục 2.

## 5. Sửa lỗi liên quan

- `learning/dagger.py`, trigger `miss-or-drop`: không còn kích hoạt khi vật đã nằm trong bát (commit `2a32823`); trước đó 57/67 ván bị bỏ là `teacher_in_bowl`. Đã kiểm chứng một seed (6904: `ai_ok`); chưa chạy lại cả lượt.
- `learning/colab/dagger_merge_upload.py`: xoá `.tmp` sót trước khi gộp, tránh `FileExistsError`.

## 6. Việc tiếp theo

1. **Không thu DAgger trên 144 seed chấm (2500–2999)**: sẽ mất tính độc lập của bộ validation. Thu trên seed 6000–7999 theo kiểu nhắm chỗ AI sai.
2. Chạy replay 30k trên các seed fail cả ba lần (31 bóng, 16 hộp) để xem AI sai ở đâu.
3. Chẩn đoán 12 ván thầy hỏng ở mục 2, dựng lại đúng trạng thái AI để lại.
4. Chạy lại lượt bóng `miss-or-drop` bằng code đã sửa; thêm một lượt `miss-or-drop` cho hộp.
5. Train lại với seed khác để đo nhiễu, rồi chấm lại 144 seed.

## 7. Cover100: thêm 100 ván cứu bóng (2026-12-08)

### 7.1 Cách làm

Cả hai nhánh đều nạp trọng số mốc **35k**. Mốc này là checkpoint 5k bước của lượt train DAgger 10k ở mục 1, có lr ở giữa lịch. Mỗi nhánh train tiếp 5k bước với optimizer mới (warmup 500, cosine 5k, lr 3e-5, batch 32) và giữ thống kê chuẩn hoá của 35k. Hai nhánh chỉ khác nhau ở dữ liệu:

- **Có cover100**: 256 ván (100 gốc + 156 DAgger) cộng 100 ván cover100, dataset `zp_red_mid100_dg_cover100`.
- **Đối chứng**: chỉ 256 ván, dataset `zp_red_mid100_dg`.

Thành phần cover100:

- 100 ván, **toàn bóng** (10 phần, một task "Pick up the red ball…"). Tổng 13.260 khung, trung bình 133 khung mỗi ván.
- Đã thử 278 seed; ở 176 seed AI tự làm được nên bỏ.
- Trong 100 ván giữ lại: 72 ván bóng bị đẩy lệch trước khi kẹp, 20 ván thầy nhận lái `before-close`, 8 ván ngẫu nhiên.
- Ở các ván bị đẩy, bóng lệch trung bình 12 mm (tối đa 18,7 mm). Thầy kéo sai số kẹp từ 111 mm xuống 19 mm.

Thống kê ảnh lệch 0,36 giữa hai nhánh là vô hại: LeRobot thay thống kê ảnh bằng thống kê ImageNet (`use_imagenet_stats`). Vì vậy đối chứng hợp lệ.

### 7.2 Kết quả (144 seed vùng giữa)

| Nhánh | Seed train | Bóng | Hộp |
|---|---|---|---|
| 30k | | 63 | 100 |
| 35k (điểm xuất phát) | | 88 | 106 |
| 40k cũ (DAgger 10k) | | 88 | 103 |
| Có cover100 | 1000 | 76 | **120** |
| Đối chứng | 1000 | 86 | 107 |
| Có cover100 | 2000 | 81 | **121** |
| Đối chứng | 2000 | 77 | 110 |

Chênh lệch giữa hai nhánh (có cover100 trừ đối chứng):

| Seed train | Bóng | Hộp |
|---|---|---|
| 1000 | −10 | +13 |
| 2000 | +4 | +11 |

- **Hộp tăng ổn định ở cả hai lần train (+13, +11)**, dù cover100 không có ván hộp nào. Số ván nâng lại được sau khi hụt (`recovered_lift`) ở hộp là 31 so với 19 (seed 1000) và 29 so với 17 (seed 2000). Có lẽ mạng học được cách "căn lại rồi kẹp" và dùng chung cho hộp.
- **Bóng: không kết luận được.** Chênh −10 rồi +4 đổi dấu. Chỉ riêng đối chứng, đổi seed train đã lệch 86 → 77, tức 9 ván. Hiệu ứng của cover100 lên bóng nhỏ hơn nhiễu train.

Cách mất ở seed 2000:

| Nhánh | Không gắp được | Gắp nhưng không nâng | Nâng rồi fail |
|---|---|---|---|
| Có cover100, bóng (63) | 33 | 22 | 8 |
| Đối chứng, bóng (67) | 37 | 22 | 8 |
| Có cover100, hộp (23) | 12 | 4 | 7 |
| Đối chứng, hộp (34) | 17 | 4 | 13 |

Theo dõi từng seed qua hai lần train:

- Có 29 seed bóng mà nhánh có cover100 làm hỏng (đối chứng đạt) ở seed 1000; 21 trong số đó bóng bị đẩy trước khi kẹp. Sang seed 2000, chỉ 15/29 seed còn hỏng.
- Có 19 seed nhánh có cover100 sửa được ở seed 1000. Sang seed 2000, nhánh có cover100 còn đạt 13, và đối chứng seed 2000 cũng đạt đúng 13.

Danh sách hỏng hay sửa đổi theo từng lần train, nên không thể chỉ ra một nhóm seed cố định mà cover100 làm hỏng.

### 7.3 Vì sao chưa giải thích được bóng không tăng

1. **Nhiễu train lớn hơn hiệu ứng.** Mỗi nhánh mới có 2 lần train. Muốn thấy chênh khoảng 5 ván trên 144 seed thì cần khoảng 4–5 lần train mỗi nhánh, hoặc chấm trên nhiều seed hơn (vùng giữa của bộ 774).
2. **Dữ liệu cứu không khớp kiểu hỏng thật.**
   - Cover100 dạy sửa những lần bóng bị đẩy nhẹ, khoảng 12 mm.
   - Khi chấm, 52/68 ván bóng hỏng của nhánh có cover100 (seed 1000) kết thúc với bóng cách bát hơn 0,5 m, và 45 ván cách hơn 1 m. Bóng đã lăn xa, ngoài vùng mà demo cứu bao phủ.
   - Thời điểm bị đẩy (bước 55 so với 58) và khoảng r giống nhau, nên thời điểm và vị trí đều khớp. Chỗ không khớp là mức độ hỏng.
3. **Có dấu hiệu nhỏ là cover100 làm bóng kém đi ở bước cứu.** Ở bóng, `recovered_lift` của nhánh có cover100 thấp hơn đối chứng trong cả hai lần: 11 so với 17, và 15 so với 21. Có thể đoạn thầy lái chen giữa ván (đoạn không có phần đầu do AI lái) làm lệch cách tiếp cận bóng lúc đầu. Đây mới là giả thuyết.
4. **Chưa xem replay.** Lượt 5D.8 ghi replay 29 seed (`zp_cover_{keep,ctl}_broken.json`). Xem bóng bị đẩy và lăn thế nào là bước tiếp theo để tách giả thuyết 2 và 3.

### 7.4 Có nên train lên 50k?

Không nên, nếu mục tiêu là bóng:

- Thêm bước không làm bóng tăng: 35k = 40k = 88. Báo cáo v2 cũng kết luận chất lượng demo quan trọng hơn số bước.
- Nhánh hộp đã tăng ổn định ở 5k. Train dài hơn có thể giữ hoặc tăng hộp, nhưng điều đó chỉ đáng thử sau khi đã có số đo nhiễu.
- Cùng chi phí GPU (khoảng 20 phút cho 5k bước), các việc dưới đây cho nhiều thông tin hơn:
  - Thêm 1–2 seed train cho mỗi nhánh để đo nhiễu.
  - Chấm vùng giữa của bộ 774.
  - Thu ván cứu ở đúng kiểu hỏng thật, tức bóng đã lăn xa (thầy nhận lái sau khi bóng lăn hơn 5 cm, `miss-or-drop`).

### 7.5 Vì sao ACT v2 tăng nhiều mà cover100 thì không

| | ACT v2 (`bao_cao_ai_2026-12-01.md`) | Cover100 |
|---|---|---|
| Thay đổi | Ghi lại **toàn bộ** demo bằng một thầy nhất quán (`ScriptedPolicyFinal`) | Thêm 100 đoạn cứu vào 256 ván có sẵn |
| Quy mô | 1.000 ván (500 hộp + 500 bóng), train 20k bước | 100 ván ≈ 28 % dữ liệu, fine-tune 5k |
| Bản chất | Sửa chất lượng dữ liệu gốc: mọi ván cùng một cách gắp | Vá thêm các tình huống lệch, ngoài phân bố AI tự gặp |
| Kết quả | Hộp 615 → 652/774; bóng lên 434 | Hộp +11–13/144; bóng nằm trong nhiễu |

Bản thân ACT v2 cũng gặp đúng hiện tượng này:

- DAgger vòng 1 trên v2 làm hộp giảm 14–19 ván.
- Thêm 180 ván cứu bóng cho bóng 478–515/774, với nhiễu ±18–20.

Nghĩa là vá thêm ván cứu chỉ cho lợi nhỏ, chìm trong nhiễu. Lợi lớn đến từ việc đổi chất lượng và độ nhất quán của toàn bộ dữ liệu gốc.

Bộ vùng giữa hiện tại đã dùng thầy `ScriptedPolicyFinal` (cùng loại với v2) cho 100 ván gốc. Vì vậy cách tăng tương tự v2 ở đây là thêm **demo gốc** vùng giữa (ví dụ 100 → 300 ván thầy), không phải thêm đoạn cứu.
