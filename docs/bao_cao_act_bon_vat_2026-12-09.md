# ACT điều kiện toạ độ mục tiêu, cảnh bốn vật (09/12/2026)

Hỏi: một ACT nhận thêm toạ độ xy của vật mục tiêu (`observation.environment_state` = [x, y, z vật, x, y bát]) có chọn đúng vật trong cảnh bốn vật (đỏ/xanh × hộp/bóng) không, và train được trên GTX 1650 4 GB không. Số liệu gốc: `D:/vla/cond_pilot/eval/*.json`.

## 1. Kết quả

| Mốc | n_action_steps | Đạt | Chọn đúng vật |
|---|---|---|---|
| ckpt 4k (pilot 316 ván) | 20 | thấp, chưa chốt số | có |
| ckpt 13k | 20 | 41/160 (25,6 %) | 160/160 |
| ckpt 13k | 35 | 66/160 (41,2 %) | 160/160 |
| ckpt 24k (train tiếp trên 940 ván) | 35 | 44/80 (55 %) | 80/80 |
| **ckpt 40k** | **35** | **119/160 (74,4 %)** | **160/160** |
| ckpt 40k | 20 | 51/80 (63,8 %) | 80/80 |

Bố cục chấm: seed 12000–12039 (train dùng 8000–8255), mỗi bố cục chạy 4 lệnh. Chia theo vật của ckpt 40k, n=35 (40 lượt mỗi loại): hộp đỏ 37, hộp xanh 34, bóng đỏ 28, bóng xanh 20.

## 2. Kết luận

1. **Chọn vật không còn là vấn đề**: toạ độ mục tiêu làm đầu vào là đủ, 160/160 lần tay đến đúng vật. Chọn vật chỉ do toạ độ, nên chưa chứng minh được việc tự phân biệt vật bằng ảnh.
2. **Lỗi còn lại là độ chính xác lúc gắp**, chủ yếu bóng xanh. Phân tích 8 ván (diag_ep): cả 8 có khép kẹp, 7 kẹp thật, 6 nâng >2 cm; khoảng cách tay–vật lúc khép trung vị 34 mm trong khi gần nhất 21 mm, tức là khép sớm hơn lúc sát nhất.
3. **Đoạn lệnh dài hơn tốt hơn**: n=35 hơn n=20 ở mọi checkpoint (13k: 41 → 66; 40k: 63,8 % → 74,4 %); n ngắn hơn thì tệ.
4. **Train lâu và nhiều dữ liệu có ích**: 13k → 40k trên 940 ván cho +33 điểm % (cùng n=35, nhưng bộ chấm 80 lượt đầu khác 160 lượt).
5. **Độ giật** (n=35, 12 ván): jerk RMS ≈ 51.000 rad/s³; nhảy lệnh tại chỗ nối đoạn 0,129 rad, gấp 2,8 lần bước thường (0,045 rad). Giật tập trung ở chỗ nối giữa các đoạn lệnh. Chưa đo n=20 của ckpt cuối để so.

## 3. Cách làm

- Dữ liệu: `record_four_objects.py --env-state` ghi toạ độ mục tiêu; thầy viết tay vùng rộng 100 % (722+722); lọc ván vật văng (`object_lost`, dagger.py). 316 ván pilot, sau đó 940 ván (158.797 khung).
- Train cục bộ: batch 12, lr 3e-5, ≈2,2 bước/s, 2,1–2,4 GB VRAM. Run dài 40.000 bước từ ckpt 13k mất ≈5,5 giờ.
- Chấm: `python -m sim_engine.learning.four_objects --policy <pretrained_model> --seeds ... --n-action-steps 35`.
- Studio khớp MuJoCo trong 2 mm (đo riêng). HSV từ ảnh rear định vị vật sai khoảng 2–3 mm (mặt phẳng nhấc +20 mm hộp, +10 mm bóng), phân biệt hộp/bóng bằng độ tròn của đốm; chưa nối vào ACT.

## 4. Giới hạn

- Toạ độ đầu vào là giá trị thật của mô phỏng. Ra robot thật phải thay bằng toạ độ đo từ camera (HSV); chưa thử.
- Chưa dùng camera cổ tay để tinh chỉnh lúc khép.
- Chưa thử temporal ensemble trên bản này (đã giúp bóng ở bản một vật).
- 11 seed thầy hỏng ở Colab (bàn giao) chưa rõ nguyên nhân.

## 5. Việc tiếp theo

1. Train tiếp trên Colab (notebook `learning/colab/so101_cond_act_colab.ipynb`, gói `cond_pack.zip` trên Drive).
2. Thu thêm demo bóng, nhất là bóng xanh.
3. Thay toạ độ thật bằng toạ độ HSV rồi chấm lại.
4. Thử temporal ensemble và đo giật ở chỗ nối.
