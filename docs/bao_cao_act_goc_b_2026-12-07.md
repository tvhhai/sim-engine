# Báo cáo ACT góc B: train từ đầu đến 20k (07/12/2026)

ACT từ đầu trên camera góc B (`SIM_REAR_CAM=b`, rear + wrist), 500 hộp + 500 bóng một vật (`so101_bbv2_rearwrist`), `act_scratch.yaml` (lr 3e-5 không đổi, batch 32, chunk 50, n_action_steps 20, ~52M tham số). Train 5k, rồi nối bằng `lerobot-train --resume=true` lên 10k và 20k (L4, 4,5 bước/giây khi một mình).

## 1. Kết quả s200

Chấm `--quick` (300 bước/ván), 200 seed validation 2500-2699 (nhiễu cỡ ±4 điểm). Gần = r < 37 cm, xa = r ≥ 37 cm. Cờ `--noise` không ảnh hưởng ACT (chỉ SmolVLA có `sample_noise`), nên 5k (ghi `fixed`) và 10k-20k (ghi `random`) so sánh được.

| Mốc | Hộp | Hộp gần | Hộp xa | Bóng | Bóng gần | Bóng xa |
|---|---|---|---|---|---|---|
| 5k | 26 (13,0 %) | 21/148 (14,2 %) | 5/52 (9,6 %) | 20 (10,0 %) | 15/148 (10,1 %) | 5/52 (9,6 %) |
| 10k | 55 (27,5 %) | 47/148 (31,8 %) | 8/52 (15,4 %) | 56 (28,0 %) | 37/148 (25,0 %) | 19/52 (36,5 %) |
| 15k | 62 (31,0 %) | 56/148 (37,8 %) | 6/52 (11,5 %) | chưa chấm | | |
| 20k | 73 (36,5 %) | 69/148 (46,6 %) | 4/52 (7,7 %) | 36 (18,0 %) | 26/148 (17,6 %) | 10/52 (19,2 %) |

Kẹp nhưng hỏng (hộp): 38 (5k), 42 (10k), 44 (15k), 37 (20k). Chưa nâng và thả vào bát.

## 2. Nhận xét

- Hộp tăng đều nhưng chậm dần: +14,5 điểm (5k → 10k), +3,5 (10k → 15k), +5,5 (15k → 20k).
- **Bóng tụt 10 điểm từ 10k xuống 20k** (28,0 → 18,0 %), lớn hơn nhiễu. Nguyên nhân chưa rõ; một mốc 15k bóng sẽ cho biết tụt dần hay dao động.
- **Vùng xa không cải thiện:** hộp xa 15,4 → 11,5 → 7,7 %. Đây là nhóm cần dữ liệu sửa.
- So với góc A cùng mốc 20k (s200): hộp 180/200 và bóng 129/200, gấp ~2,5 và ~3,6 lần góc B. Chưa rõ góc B khó hơn thật hay cần thêm dữ liệu (A là bản train nối tiếp, không so sòng phẳng hoàn toàn).
- Mô hình chưa hội tụ ở 5k (gấp đôi lên 10k), nhưng từ 10k trở đi lợi ích mỗi 5k bước nhỏ dần và không đều giữa hộp, bóng.

## 3. Quyết định đề xuất

Dừng train nền thêm trên cùng dữ liệu. Chuyển sang thu ván phục hồi (mục 5b, `CHOSEN_B`) nhắm vào lỗi kẹp hỏng và vùng xa, rồi fine-tune và chấm lại s200. Chấm 774 seed chỉ làm khi chọn xong checkpoint.

## 4. Tái lập

- Checkpoint: `MyDrive/vla/cam_b/outputs/train/act_scratch_bb_colab/checkpoints/{005000,010000,015000,020000}`.
- Kết quả: `MyDrive/vla/cam_b/eval/`: `act_b_005000_s200_{box,sphere}_h300.json`, `s200_b_{10,15,20}k_{box,sphere}_h300.json` (15k chỉ có hộp).
- Notebook `learning/colab/so101_cam_b_colab.ipynb`, mục 5: **5P** (tiến độ, không cần `ctx`), **5D** (nối 10k → 20k và chấm s200), **5E** (đọc kết quả).
- Lưu ý: checkpoint nối tiếp (`--resume`) không có `config.json`, 5D chép từ 005000. Mỗi lượt chấm 200 seed khoảng 6 phút/vật; train 10k bước khoảng 37 phút.
- Chi phí quan sát được: L4 2,73 units/giờ (khoảng 3 units cho 5D đầy đủ).

## 5. Hạn chế

- 200 seed (±4 điểm), một lần train mỗi mốc, không có lần lặp.
- Bóng 15k chưa chấm; bỏ để tiết kiệm units.
- Chưa so với góc A trên cùng lượng demo.

## 6. Phần báo cáo tuần (tiếng Anh)

| Project | What I did | Plan next | Issue |
|---|---|---|---|
| VLA | Angle A, ACT (2 runs): v1 79.5% box. v2 84.2% box (652/774), 56.1% ball (434/774). Angle A, SmolVLA: 73% box on validation, 64.3% on 774 seeds (498/774), behind ACT v2 by 154 episodes. Angle B (closer to the real setup), ACT, 20k steps: box 36.5%, ball 18.0% (200 seeds); box 13% at 5k, 27.5% at 10k; ball peaked at 28% at 10k, far reach still weak. Angle B, SmolVLA: 15k pilot, still weak, no clear gain with recovery data. | Collect recovery demos for ACT B (grasp failures, far reach), fine-tune and re-evaluate. | Training takes a long time on Colab. Improving SmolVLA gives small gains and takes a long time. |
