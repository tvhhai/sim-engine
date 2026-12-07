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
