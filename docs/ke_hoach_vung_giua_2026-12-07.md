# Kế hoạch chuỗi thí nghiệm mới "vùng giữa" (ACT rồi SmolVLA), 07/12/2026

Đây là chuỗi thí nghiệm mới: train ACT và SmolVLA lại từ đầu trên dữ liệu thiết kế theo vùng. Tách khỏi `cam_b` cũ để thống kê riêng:

- Local: `D:/vla/zone_pilot/`. Drive: `MyDrive/vla/zone_pilot/{datasets,outputs,eval,report}`.
- Báo cáo riêng: `docs/bao_cao_zone_*.md` (không ghi đè `bao_cao_act_goc_b_2026-12-07.md`).
- Bám simulator hiện tại: hộp và bóng 4 cm, màu đỏ (ACT) và đỏ + xanh (SmolVLA), camera góc B (rear + wrist). Quy tắc "blue cube / cylinder" đã dán chỉ là ví dụ, không dùng.

## 1. Định nghĩa vùng (tính từ đế, PICK_PAN_XY = (0, -0.15))

| Vùng | Điều kiện | Vị trí train (seed 3000-3499) |
|---|---|---|
| Giữa | r 22-37 cm, \|góc\| <= 60° | 141 |
| Gần | r < 22 cm | 97 |
| Xa | r >= 37 cm | 133 |
| Rìa trái | góc < -60° | 66 |
| Rìa phải | góc > 60° | 63 |

Bỏ dải "15 cm" của bản trước: chỉ ưu tiên vùng giữa. Vùng gần, xa, rìa chỉ thêm khi vùng giữa chạy mượt.

## 2. Mốc đã có: ACT B 20k (1.000 demo đỏ, cả bàn), s200 theo vùng

| Vùng | Hộp | Bóng |
|---|---|---|
| Giữa | 26/60 | 12/60 |
| Gần | 21/37 | 11/37 |
| Xa | 4/52 | 10/52 |
| Rìa trái | 15/25 | 2/25 |
| Rìa phải | 7/26 | 1/26 |

So run 100 demo với run 1.000 demo bằng cách chấm riêng trên cùng vùng giữa (cùng seed val trong vùng này), không dùng điểm toàn bàn.

## 3. Giai đoạn 1: ACT pilot vùng giữa

- Dữ liệu: 50 vị trí vùng giữa rải đều trong 141 vị trí (`zone_mid_seeds.json`, chọn theo `np.linspace`), chỉ màu đỏ: 50 ván hộp + 50 ván bóng = 100 ván. ACT bỏ qua chuỗi task và mỗi ván chỉ có một vật, nên màu xanh không cần ở giai đoạn này (để dành cho SmolVLA, vì SmolVLA đọc chữ).
- Demo ghi lại bằng `record_dataset.py --seed-file` (trùng seed với bộ cũ, teacher deterministic nên ra cùng quỹ đạo) thay vì cắt từ dataset cũ.
- Câu hỏi trả lời được: "ACT có học chắc vùng dễ không?" Nếu mỗi loại 50 vị trí trong vùng giữa mà vẫn không chấm tốt trên vị trí chưa thấy ở vùng giữa, vấn đề không nằm ở độ phủ.
- Train: batch 32, 30k bước (~75 lượt qua 12 726 khung, cố ý để dễ học thuộc: câu hỏi là vùng dễ có học chắc không), `act_scratch.yaml`; ước ~1 giờ 50 phút trên L4, ~5 units.
- Chấm: seed val trong vùng giữa chưa dùng khi train (2500-2999, 144 vị trí vùng giữa), mỗi loại. Ghi riêng điểm vùng giữa và so với mốc mục 2.

## 4. Giai đoạn 2 (chỉ khi giai đoạn 1 ổn): mở vùng

Điểm xấu (rìa, sát cánh tay, xa) cần 15-20 demo mỗi điểm, thêm lần lượt từng vùng, mỗi lần chấm lại vùng giữa để chắc không tụt.

## 5. Giai đoạn 3: SmolVLA

- 600 demo: 400 một vật (100 mỗi loại hộp/bóng × đỏ/xanh), 150 bối cảnh trộn, 50 phục hồi (ghi sau checkpoint đầu).
- Bối cảnh trộn 150: 30% cùng hình khác màu, 30% khác hình cùng màu, 40% bốn vật + vật nhiễu; bố cục ghép đôi, vật cách nhau >= 12 cm, không cản kẹp.
- Batch 32, **30k bước** (≈ 10,1 lượt trên 95 081 khung; chốt 08/12, kế hoạch đầu ghi 20k). Vùng demo r 20-37 cm, |góc| <= 90° (rộng hơn vùng giữa của ACT). Chạy thử 200 bước để đo s/bước trước khi chốt giờ train; chi tiết cấu hình, hồ sơ cần ghi và rủi ro bộ nhớ L4: [huan_luyen_smolvla_zone_2026-12-08.md](huan_luyen_smolvla_zone_2026-12-08.md).

## 6. Dữ liệu đã ghi và notebook (giai đoạn 1)

- `D:/vla/zone_pilot/zp_red_box`, `zp_red_sphere` (50 ván mỗi bộ, camera `rear,wrist`, `SIM_REAR_CAM=b`). Bạn kéo thả 2 zip lên `MyDrive/vla/zone_pilot/datasets/` (không có công cụ đẩy file lớn lên Drive từ đây). Manifest: `zone_mid_seeds.json` + `record_log.json` trong mỗi bộ.
- Notebook mới: `learning/colab/so101_zone_pilot_colab.ipynb`, tách khỏi `so101_cam_b_colab.ipynb`. Năm bước đánh số 1.1 → 5.1, ô BẤM / ĐỌC ghi rõ ở đầu mỗi ô, bảng thứ tự ở ô đầu tiên. Chấm trên 144 seed vùng giữa (2500-2999), so với ACT B 20k cũ trên 60 seed trùng (hộp 26/60, bóng 12/60).
