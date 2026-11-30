# Báo cáo tổng kết AI 2026-11-27 → 11-30 (cho review)

Chi tiết từng bước, số liệu thô và nhật ký: `docs/bao_cao_ai_2026-11-28.md` (mục 1-25). Notebook Colab: `learning/colab/so101_act_colab.ipynb`
(mục 12-16). Thầy chuẩn: `ScriptedPolicyFinal` (`f10a585`, 774/774 hộp và bóng; 160/160 seed ngoài bộ 774).

## 1. Kết quả chính (camera rear + cổ tay, hộp + bóng 4 cm)

| Mạng | Hộp 774 seed | Bóng 774 seed | Ghi chú |
|---|---|---|---|
| ACT camera rear cũ (dữ liệu thầy cũ, DAgger 3 ck 5k) | 615 (79,5 %) | — | mốc trước |
| **ACT v2 ck 20k** (demo thầy Final, 500 hộp + 500 bóng) | **652 (84,2 %)**, gần 93,3 %, xa 63,9 % | 434 (56,1 %), gần 58,0 %, xa 51,7 % | **mạng tốt nhất** |
| ACT camera trên cao (chuỗi cũ) | 84,1 % | — | tham chiếu |
| SmolVLA v2 (tốt nhất ck 7,5k, 100 seed val) | 67 % (xa 16/29) | 30-38 % (ck 2,5k, 5k) | không vượt SmolVLA 30k (73 %) |

Trên bộ phân tầng s200 (seed 2500-2699): ACT cũ hộp 162 / bóng 113-122; ACT v2 ck 20k hộp 180 / bóng 129; DAgger vòng 1 tốt nhất 166 / 121.
Checkpoint: `MyDrive/vla/outputs/train/act_rearwrist_bbv2_colab/checkpoints/020000/pretrained_model`.

## 2. Kết luận

1. **Ghi lại demo bằng thầy mới là đòn bẩy lớn nhất**: hộp +18 ván (xa +9), không còn tụt ở ck đầu sau khi train tiếp.
2. **DAgger vòng 1 (150 hộp + 150 bóng) không giúp** (điểm cân bằng 68,8 < 73,4); thầy hỏng 59 / 209 lần tiếp quản bóng giữa ván.
3. **SmolVLA rất nhạy thống kê chuẩn hoá khi train tiếp** (LeRobot 0.7.0 thay stats bằng của dataset mới): 73 → 46 % ở 0 bước với stats của bộ có ván DAgger;
   stats của demo v2 thì không tụt. ACT gần như không nhạy. Dù vậy SmolVLA v2 train 10k vẫn không vượt bản 30k.
4. **Chọn checkpoint**: 100 seed lạc quan ≈7 điểm; dùng s200 phân tầng + điểm cân bằng 4 nhóm (hộp/bóng × gần/xa).
5. **Chỗ yếu còn lại: bóng** (≈56 %, gần chỉ 58 % trong khi hộp gần 93 %) và hộp xa (64 %).

## 3. Thay đổi code (đã commit, push my-work)

- `learning/eval_policy.py`: `--seeds a-b` / phân tầng s200; mỗi seed ghi thêm `grasp_steps`, `max_lift_mm`, `last_grasp_step` (phân biệt chạm thoáng với nhấc rồi rơi).
- `learning/dagger.py`: thầy tiếp quản = `config.DEFAULT_POLICY` (cùng lớp với `record_dataset`); bỏ lượt thử trước khi vật đã trong bát (481 s → 0 s ở seed 6022).
- `learning/stats_tools.py` (mới): `swap` / `keep` / `check` thống kê chuẩn hoá.
- `learning/colab/so101_act_colab.ipynb`: mục 12 (rear), 13 (hộp + bóng), 14 (ghi lại bằng thầy v2, DAgger trộn), 15 (tiến độ), 16 (phép thử thống kê).
- Báo cáo: `docs/bao_cao_ai_2026-11-28.md`, `docs/so_tay_ai.md` (mục 19).
- Notebook được sinh từ script ngoài repo (`C:/Users/Admin/.venvs/scratch/make_colab_nb.py`, theo quy tắc scratch); ipynb trong repo là bản đã sinh, đủ để chạy.
  Phần người dùng chưa commit: `learning/mini_local.ipynb`, `learning/mini_smolvla.ipynb` (chỉnh kernel / định dạng, không liên quan).

## 4. Việc dở / chưa kiểm

- Bóng ck 7,5k và 10k của SmolVLA v2 chưa chấm (runtime ngắt do không hoạt động; checkpoint còn trên Drive).
- DAgger vòng 1 chỉ chấm trên s200, chưa 774 seed (đã loại vì không hơn ACT v2).
- Chưa đẩy dataset v2 lên Hugging Face (`so101_bbv2_rearwrist` còn trên Drive).
- ACT v2 chưa thử gộp checkpoint; gộp không giúp ở chuỗi rear cũ (78,0 < 79,5).

## 5. Đề xuất bước tiếp (để review)

1. **Bóng**: ghi thêm 500 ván demo bóng bằng thầy Final rồi train tiếp ACT v2 (thay vì DAgger); xem replay bóng hỏng vùng gần.
2. Hộp xa: ghi demo chỉ vùng r ≥ 37 cm (thầy Final đạt cả vùng này) hoặc đặt trọng số vùng xa khi train.
3. Nếu làm lại DAgger: lr nhỏ hơn / ít bước hơn, tỉ lệ ván DAgger thấp, chọn seed vùng xa.
4. Chấm 774 seed cho ACT v2 ck 15k và gộp ck 15k + 20k; đẩy dataset v2 lên HF.

## 6. Câu hỏi cho người review

- Cú tụt của SmolVLA v2 (67 → 53 giữa ck 7,5k và 10k, hộp xa 16 → 7) là nhiễu 100 seed hay lr / batch 16? Có nên chấm 200 seed s200 trước khi kết luận?
- DAgger vòng 1 kém hơn mạng lái: do phân bố ván tiếp quản, lr khởi động lại, hay do 150 ván bóng có đoạn thầy hỏng?
- Bóng gần kém hơn bóng xa: có liên quan bóng lăn khi kẹp sát đế không (cần trace)?
