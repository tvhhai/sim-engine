# Nhật ký thí nghiệm VLA SO-101 (tổng hợp theo ngày thực hiện)

Bản đọc cho người: [`html/nhat_ky_thi_nghiem.html`](html/nhat_ky_thi_nghiem.html). File này là bản gốc cho agent; sửa ở đây rồi cập nhật HTML.

Gộp các báo cáo riêng lẻ (policy viết tay, ACT, SmolVLA, camera, vùng giữa, sổ tay AI / debug) thành một bản. Bản đầy đủ từng báo cáo nằm trong lịch sử git
(commit `07421eb` trở về trước, ví dụ `git show 07421eb:docs/bao_cao_ai_2026-12-01.md`); ở đây chỉ giữ ngày, việc đã làm, số đo và kết luận quyết định hướng đi.
Hướng dẫn dùng mô phỏng: [guide_vi.md](guide_vi.md); tay thật: [chuan_bi_tay_that.md](chuan_bi_tay_that.md); repo gốc: [upstream_README.md](upstream_README.md).

## Quy ước đọc số

- Bộ chấm khác nhau thì không so số: **774 seed chuẩn** (0-199, `BOX_FIXED_SEEDS` >= 200, 2000-2499; chốt kết quả), **s200** (seed 2500-2699, `--quick` 300 bước; chọn checkpoint, nhiễu ±4 điểm),
  **vùng giữa 144 seed** (r 22-37 cm, |góc| <= 60° quanh trục vai (0; -0,15), seed 2500-2999; nhiễu ±3 ván).
- Nhiễu: chấm lại cùng checkpoint lệch ±14 ván / 774 seed; đổi seed train lệch ±18-20 ván / 774 seed (±9 / 144 seed). Chênh nhỏ hơn mức này chưa là kết luận.
- Điểm trên 100 seed lạc quan khoảng 7 điểm so với 774 seed. Luôn chấm đủ bộ trước khi kết luận; chọn checkpoint trên validation (2500-2999), 774 seed chỉ dùng chấm cuối.

## 2026-11-24 → 11-28 · Policy viết tay ("thầy")

Thầy sinh demo cho ACT / SmolVLA nên độ ổn định của nó quyết định chất lượng dữ liệu. Sáu đợt sửa đưa thầy từ 753 (hộp) / 763 (bóng) lên **774/774 cả hai**, số bước trung bình
184,8 → 145,7 (hộp), 186,4 → 144,7 (bóng); 160 seed ngoài bộ chấm cũng 160/160. Không đợt nào làm hỏng seed đã đạt.

| Đợt | Commit | Nội dung |
|---|---|---|
| 1 | `46745a3` | Sửa bóng: đổi điểm kẹp, đón bóng lăn (763 → 774) |
| 2 | `cf103c0` | Sửa hộp: rời tư thế nghỉ bằng chuyển động đồng thời, điểm kẹp ±4 mm (753 → 774) |
| 3 | `c31fa61`, `5a5513a` | Gắp một lần cho hộp xa (r >= 40 cm) 1/90 → 90/90 |
| 4-5 | `310710f`, `bcc0817` | Rút chu kỳ; chọn hướng kẹp theo tiếp xúc, bỏ lặp pha |
| 6 | `f10a585` | `ScriptedPolicyFinal`: nhịp 0,030 / 0,024, điểm thả thấp hơn, bộ lọc tiếp xúc |

PPO chọn phương án (thử nghiệm) luôn chọn `carry30`, không đưa vào mặc định.

## 2026-11-27 → 12-02 · ACT và SmolVLA trên hộp / bóng 4 cm (camera rear + cổ tay, "góc A")

| Mạng | Hộp /774 | Bóng /774 | Ghi chú |
|---|---:|---:|---|
| ACT v2 (demo `ScriptedPolicyFinal`) | 652 (84,2 %) | 434 (56,1 %) | Mốc gốc |
| ACT v2 + ván phục hồi 180 / 360 / 540 | 658 / 649 / 652 | 492 / 491 / 498 | Từ 180 ván đường cong phẳng |
| SmolVLA 30k (500 ván hộp, mở khoá phần nhìn) | 498 (64,3 %) | 30-38/100 | Kém ACT 154 ván ở hộp |
| Diffusion Policy | 66/100 | | Bỏ |

- Chất lượng và tính nhất quán của demo quan trọng hơn số bước hoặc thêm dữ liệu thông thường (thêm 500 ván bóng chỉ được 450).
- Ván phục hồi (thầy tiếp quản sau lần khép hụt) nâng bóng 434 → khoảng 491, hộp không kém đi.
- SmolVLA rất nhạy với thống kê chuẩn hoá khi train tiếp (73 % tụt còn 46 %).
- Bóng hỏng ở **lúc khép kẹp**: 82 % ván hỏng là tay đã tới nhưng khép sai vị trí; bóng chịu sai số cỡ 1 cm, lệch hơn thì ngàm chạm lệch tâm và bóng lăn. Gộp 4 checkpoint không giảm nhiễu.
- Cách chấm ít nhiễu cho SmolVLA (commit `f7b5d2d`): dùng cùng chuỗi nhiễu cho mọi lệnh của một bố cục (`--paired-noise`).

## 2026-12-04 → 12-06 · Làm theo lệnh chữ (SmolVLA) và camera góc B

- Thăm dò trên checkpoint chỉ học hộp: lệnh "bóng" vẫn chọn hộp (chọn đúng 2/4): robot không đổi vật theo lệnh.
- SmolVLA 20k trên demo hai vật (batch 16, 5 giờ 22 phút trên L4): cảnh bốn lệnh chọn đúng 11/40, ngang ngẫu nhiên (10/40). Hộp tự lái tăng ở 10k (1/20 → 7/20), bóng không (0/20).
- Camera **góc B** (rear sát sau đế, gần bố trí thật) làm lại dữ liệu và ACT từ đầu nên không so thẳng với góc A. ACT B từ đầu 1.000 ván (s200): hộp 26 → 55 → 62 → 73 (5k → 20k),
  bóng 20 → 56 → 36 (bóng tụt từ 10k), vùng xa không cải thiện; 20k bước chỉ khoảng 4,5 lượt qua dữ liệu (công thức đã kiểm là 60k).
- Hai bộ `ScriptedPolicyFinal` hộp và bóng dùng cùng 500 vị trí: mỗi loại chỉ 500 điểm khác nhau.

## 2026-12-07 → 12-08 · Chuỗi "vùng giữa" (zone pilot)

- Dữ liệu **đúng vùng** hiệu quả hơn dữ liệu nhiều nhưng rải khắp bàn: 100 ván vùng giữa đạt hơn 1.000 ván cả bàn khi chấm ở vùng giữa. ACT 30k (100 ván): bóng 63/144, hộp 100/144.
- DAgger (156 ván) giúp bóng: 88/144 so với 74 của đối chứng cùng số bước; hộp không đổi (103 so với 102).
- Thêm 100 ván cứu bóng (cover100) không tăng bóng; bóng đứng 55-60 % ở cả hai góc dù thêm bước, demo hay ván cứu.
- Temporal ensemble (đoán lại mỗi bước) +10 bóng ở hai checkpoint khác nhau, nhưng làm hộp kém đi.
- Chuẩn bị SmolVLA vùng rộng (r 20-37 cm, |góc| <= 90°): cấu hình chuẩn mở khoá phần nhìn, lr 5e-5, cosine giảm hết ở 30k, batch 32, warmup 1000; 656 ván / 95 081 khung (khoảng 10 lượt qua dữ liệu).
  Mỗi mốc checkpoint khoảng 5 GB (có optimizer): Drive cần trống ~30 GB.

## 2026-12-09 · ACT điều kiện toạ độ mục tiêu, cảnh bốn vật

ACT nhận thêm `observation.environment_state` (toạ độ vật mục tiêu và bát): ckpt 40k, n_action_steps 35 đạt **119/160 (74,4 %)**, chọn đúng vật 160/160 (chỉ nhờ toạ độ,
chưa chứng minh phân biệt bằng ảnh). Lỗi còn lại là độ chính xác lúc gắp (bóng xanh yếu nhất). n_action_steps 35 hơn 20 ở mọi checkpoint (13k: 41 → 66 ván). Giật tập trung ở chỗ nối đoạn lệnh.

## 2026-12-10 · Làm lại từ đầu: camera front, khay xám, 640x480

Quyết định làm lại dữ liệu và train, bỏ camera rear.

- Camera mới `frontcam` (`pos="0 0.25 0.8" xyaxes="-1 0 0 0 -0.8877 0.4605" fovy="62"`); ảnh 640x480 cho mọi camera; rearcam/rearcam_b giữ trong XML làm di sản.
- Đích là **hộp xám chữ nhật** 12 (dài) x 10 (rộng) x 6 (cao) cm, tường ~3 mm, tâm thế giới (-0,21; -0,15) = Lab X -21, Y 0 (Lab tính toạ độ từ trục khớp 1 tại (0; -0,15)), thay bát xanh. Tray 774 seed: hộp 774/774; bóng 768/774 (hỏng 148, 152, 1019, 2100, 2300, 2478).
  Seed bóng / hộp trượt vào tray không kẹp (loại khỏi demo): hộp 114, 2268; bóng 114, 2114, 2124, 2155, 2182, 2268, 2355, 2382.
- Replay chỉ giữ 4 bộ 774 seed (`box4-final`, `sphere4-final`, `box4-tray-final`, `sphere4-tray-final`) + replay Lab mới nhất.
- Công cụ: `tools/search_grasps.py` (tìm cách gắp theo seed cho bảng `--grasp-table`; thử 30 seed hộp / bóng không hồi quy), `learning/check_dataset.py` (kiểm bộ dữ liệu sạch).
- Sửa thầy ở chế độ nhiều vật: kẹp pan IK về ±110° ở pha 1 (`Recorder`, `inner.IK_LIMIT_PHASES`); Lab dừng thử lại vật hỏng hai lần (`MAX_MISSES`).
  Test `test_run_all_places_four_objects_without_stacking` (4 vật không xếp chồng) hỏng cả trước và sau (3/4): chưa phải hồi quy, còn mở.
- **ACT demo** `act_tray_front_v1`: 120 ván (60 hộp + 60 bóng), 16 108 khung, 6 cụm x 10 ván lệch vài cm, r 22-37 cm, |góc| <= 60°; `check_dataset` sạch.
- **SmolVLA demo** `smolvla_tray_v1`: ba hộp vuông đỏ / xanh lá / cam + vật xám nhiễu ~30% bố cục, 120 bố cục x 3 màu, r 20-37 cm, |góc| <= 90°; huấn luyện 30k bước, batch 32,
  lưu mỗi 8k (`configs/smolvla_tray_front.yaml`, notebook `learning/colab/so101_smolvla_tray_colab.ipynb`), chấm từng mốc trên máy nhà.

## Cách chạy (tóm tắt)

Môi trường AI: `D:/vla/venv-lerobot` (Python 3.12, torch cu126, LeRobot 0.7.0); dữ liệu và checkpoint ở `D:/vla/{datasets,outputs}` và Drive `MyDrive/vla`; không commit.

```bash
python -m sim_engine.learning.record_dataset --layout-file results/demo_layouts/act_tray_box.json --tray ...   # ACT: demo từ bảng bố cục
python -m sim_engine.learning.record_smolvla --start 0 --count 120 --root D:/vla/datasets/smolvla_tray_v1     # SmolVLA: 3 màu + nhiễu (chạy song song: --start k --step n)
python -m sim_engine.learning.check_dataset <root> --expect-episodes N                                        # kiểm sạch
python -m sim_engine.learning.train learning/configs/smolvla_tray_front.yaml
python -m sim_engine.learning.eval_policy --policy <checkpoint>                                               # 774 seed
python -m sim_engine.learning.push_dataset ...                                                                 # đẩy Hugging Face
```

Colab: lấy code từ GitHub (push trước, ô cài đặt `git pull`); dựng ảnh cần `MUJOCO_GL=egl` **và** file driver EGL của NVIDIA (thiếu thì MuJoCo vẽ bằng CPU, chậm gấp ~30 lần).
T4: train batch 32 khoảng 1,7 bước/giây. Windows chưa đọc video bằng `torchcodec`, LeRobot dùng `pyav`.

## Bài học debug

- Điều tra theo `systematic-debugging`: dựng lại ván, in timeline pha / tiếp xúc (`tools/trace_episode.py`, `Recorder` trong `tools/make_replay.py`), xem replay trước khi sửa; không chạy quét dài khi chưa biết nguyên nhân.
- Thuộc tính lớp của thầy (`IK_LIMIT_PHASES`, `STALL_PHASES`, `PAN_BEARING_PHASES`) phải đặt trên `policy.v1`, không phải bản bọc `ScriptedPolicyHybridMinJerk`.
- `env.step` cắt ở 500 bước bất kể vòng lặp ngoài: đổi giới hạn phải đặt `env.step_limit`.
- Windows cp1258: đặt `PYTHONIOENCODING=utf-8` khi in tiếng Việt; sửa file CRLF bằng công cụ biên tập, không thay chuỗi nhiều dòng bằng script.
- Chỉ so điểm cùng bộ chấm, cùng giới hạn bước, cùng chế độ lái; ghi giới hạn vào tên file kết quả.
