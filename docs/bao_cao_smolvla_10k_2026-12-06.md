# Báo cáo SmolVLA góc B: nối 5k -> 10k trên dataset v2 (05-06/12/2026)

Để agent review. Mọi số lấy từ file kết quả chấm trên Drive (`cam_b/.../eval`), chấm bằng `eval_policy` / `four_objects` / `check_turn.py` (Colab, L4 rồi T4). Mẫu nhỏ (20 seed một vật, 40 ván bốn vật): chênh vài ván nằm trong sai số thường (±4 điểm trên 100 seed, lớn hơn nhiều trên 20).

## 1. Đã làm

- Dataset v2: bỏ ván 8047 red_box (hộp tự trượt vào bát, 0 bước kẹp; `NB+576` trong bản gộp), thêm 192 demo phục hồi ("gắp hụt thì tìm lại": `before-close` và `miss-or-drop`, thầy chỉ được giữ khi thật sự kẹp và nâng >= 2 cm). Ghim thống kê chuẩn hoá của checkpoint 5k vào dataset (`dataset_edit pin-stats`). Trainer đọc đúng 302 364 khung (bằng `total_frames` của dataset v2).
- Train nối từ checkpoint 005000 tới 010000 (lịch LR 20k giữ nguyên, batch 16, `n_action_steps=10`), lưu 007500 và 010000. Dừng bằng chốt `ckpt_tools ready` hai lần.
- Chấm: hướng rẽ 5k/7,5k/10k, tự lái hộp + bóng (seed 2500-2519) 5k/7,5k/10k, bàn giao cố định (thầy tới trước cú kẹp, AI làm tiếp) 5k/10k, bốn lệnh trên 10 bố cục (seed 9000-9009) 5k/10k.

## 2. Kết quả

Hướng rẽ: QUA ở 7,5k và 10k (3/3 mức nhiễu 202, 911, 1531, MAE nhóm dương giảm, nhóm âm không xấu đi). Ví dụ nhiễu 1531: 0,264 -> 0,123 (7,5k) -> 0,129 (10k).

Tự lái một vật, 20 seed, 5k -> mốc mới:

| | Hộp 7,5k | Hộp 10k | Bóng 7,5k | Bóng 10k |
|---|---|---|---|---|
| Kẹp | 2->3 | 2->12 | 1->0 | 1->2 |
| Nâng >= 2 cm | 1->2 | 1->10 | 0->0 | 0->0 |
| Đạt | 1->2 | 1->7 | 0->0 | 0->0 |
| XY trung vị (cm) | 13,3->4,3 | 13,3->4,3 | 13,2->3,5 | 13,2->3,9 |

Hộp 10k: seed mới đạt 2505, 2506, 2508, 2510, 2515, 2518; không seed nào mới hỏng. Bóng: không seed nào mới đạt hay mới hỏng.

Bàn giao cố định (đo riêng khâu gắp), 20 seed, 5k -> 10k:

| | Hộp | Bóng |
|---|---|---|
| Kẹp | 17->17 | 14->12 |
| Nâng >= 2 cm | 17->17 | 12->10 |
| Đạt | 14->16 | 12->9 |
| XY trung vị (cm) | 2,9->2,8 | 3,0->2,6 |

Hộp: mới đạt 2502, 2505, 2506, 2512; mới hỏng 2515, 2518. Bóng: mới hỏng 2511, 2513, 2519, không seed mới đạt.

Bốn lệnh, 10 bố cục x 4 lệnh = 40 ván:

| | 5k | 10k |
|---|---|---|
| Đạt | 0/40 | 2/40 |
| Chọn đúng vật | 10/40 | 11/40 |
| Bố cục cả 4 lệnh chọn đúng | 0/10 | 0/10 |
| Bố cục 4 lệnh ra 4 vật khác nhau | 0/10 | 0/10 |

10k theo lệnh (đạt / chọn đúng): green_box 2/5 trên 10, green_ball 0/4, red_ball 0/1, red_box 0/1. Vật khác lọt vào bát ở 10k: green_ball 3, red_ball 2, red_box 2.

## 3. Đọc kết quả (phân biệt số đo và suy đoán)

Số đo:
- Hộp tự lái tốt lên rõ ở 10k (1/20 -> 7/20, kẹp 2 -> 12), nhưng gần như toàn bộ phần tăng đến sau 7,5k (7,5k mới 2/20).
- Bóng tự lái không cải thiện (đạt 0/20); đầu kẹp tới gần hơn (13 -> ~4 cm).
- Bàn giao bóng kém đi (đạt 12 -> 9), hộp không đổi đáng kể (14 -> 16).
- Cảnh bốn lệnh vẫn chưa phân biệt được vật theo lệnh: chọn đúng 11/40 (mức ngẫu nhiên giữa 4 vật là 10/40).

Suy đoán, chưa kiểm:
- Phần tăng của hộp có thể do demo phục hồi (hộp 96, bóng 96) hay chỉ do train thêm: chưa có lượt đối chứng (train 5k -> 10k trên dataset cũ), nên không tách được hai nguyên nhân.
- Bàn giao bóng giảm 12 -> 9 (3 seed) có thể là nhiễu của 20 seed; chưa lặp lại.
- Lệnh chữ chưa được học là vấn đề dữ liệu / tín hiệu lệnh hay chưa đủ bước: chưa điều tra.

## 4. Việc không làm hoặc chưa làm

- Chưa chấm đủ 774 seed; chưa chấm 10k trên bộ validation 2500-2999 như quy ước (`AGENTS.md`).
- Chưa chấm four30 (seed 9100-9129) để xác nhận mốc.
- Chưa tách ảnh hưởng của demo phục hồi bằng đối chứng.
- Chưa nối 10k -> 20k (hết unit Colab).

## 5. Sự cố khi chạy (ảnh hưởng tới chi phí, không ảnh hưởng kết quả)

- Lượt train 5k -> 10k đầu tiên bị chính đoạn kiểm tra đọc dataset trong `Ctx.train_until` kill sau khoảng 30 phút: log chạy `set -x` in lại lệnh grep, mẫu `dataset.num_frames=[0-9]*` khớp dòng đó với 0 chữ số nên `N` rỗng. Chẩn đoán lần đầu (mã màu ANSI) sai. Lượt train thứ hai chạy lại từ 005000 (kết quả ở trên là của lượt này), được giữ bằng cách dừng script bọc rồi dùng watcher dừng ở 010000. Sửa regex ở commit `0ab447b`.
- Khoảng 30 phút L4 của lượt đầu mất trắng.

## 6. Tái lập

Checkpoint: `cam_b/outputs/train/smolvla_four_colab/checkpoints/{005000,007500,010000}`. Notebook: `learning/colab/so101_cam_b_colab.ipynb` mục 6b. Công cụ: `learning/colab/ckpt_tools.py`, `milestone_compare.py`, `learning/dataset_edit.py`, `learning/dagger.py` (`miss-or-drop`), `learning/eval_policy.py --teacher-until-close`.
