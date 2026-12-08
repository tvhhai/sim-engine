# Tổng hợp kết quả VLA SO-101 theo hai góc camera (08/12/2026)

Bản gọn để báo cáo quá trình. Mô phỏng MuJoCo, tay SO-101 gắp hộp hoặc bóng 4 cm bỏ vào bát. Chi tiết và số gốc nằm ở các báo cáo được dẫn ở từng mục; ở đây chỉ giữ kết quả quyết định hướng đi.

## 1. Tóm tắt

1. **Góc A** (camera rear cũ): ACT đạt hộp 652/774 (84,2 %), bóng 434/774 (56,1 %). Thêm ván phục hồi nâng bóng lên khoảng 490 mà hộp không tụt. SmolVLA thua ACT ở hộp (498/774).
2. **Góc B** (camera gần với bố trí thật): làm lại ACT từ đầu, nên chưa so thẳng được với A. Chuỗi "vùng giữa" cho thấy dữ liệu **đúng vùng** hiệu quả hơn dữ liệu nhiều nhưng rải khắp bàn: 100 ván vùng giữa đạt hơn 1.000 ván cả bàn khi chấm ở vùng giữa.
3. **Cả hai góc, bóng 4 cm đứng quanh 55–60 %** dù thêm bước train, thêm demo hay thêm ván cứu. Hộp thì còn tăng được (vùng giữa góc B: 100 → 120/144).
4. **Nguyên nhân bóng hỏng nằm ở lúc khép kẹp**, không phải đoạn tiếp cận: bóng chỉ chịu sai số cỡ 1 cm; lệch hơn thì ngàm cố định chạm lệch tâm và bóng lăn. Cả hai góc cùng kết luận này.
5. **Phép chấm có nhiễu**: chấm lại cùng một checkpoint lệch khoảng ±3 ván trên 144 seed (±14 trên 774); đổi seed train lệch ±9 (144 seed) và ±18–20 (774 seed). Chênh lệch nhỏ hơn mức này chưa dùng để kết luận.
6. **SmolVLA** (nhận lệnh chữ) chưa phân biệt được vật theo lệnh: chọn đúng 11/40, ngang mức ngẫu nhiên 10/40.
7. **Temporal ensemble giúp bóng** (đoán lại mỗi bước thay vì làm liền 20 action): +10 ván ở cả hai checkpoint train khác nhau, lặp lại được (mục 4.6). Hộp bị kém đi, nên chỉ dùng cho bóng.

## 2. Cách đọc số

| Bộ chấm | Số seed | Dùng ở | Nhiễu khi chấm lại |
|---|---|---|---|
| 774 seed chuẩn (536 gần, 238 xa) | 774 | Góc A, kết quả chốt | ±14 ván |
| s200 (seed 2500–2699, `--quick` 300 bước) | 200 | Góc B, chọn checkpoint | ±4 điểm |
| Vùng giữa (r 22–37 cm, \|góc\| ≤ 60°), seed 2500–2999 | 144 | Chuỗi zone pilot (góc B) | ±3 ván |

Các bộ chấm khác nhau, nên **không so số của bộ này với bộ kia**. Thầy `ScriptedPolicyFinal` (đọc toạ độ thật, không dùng ảnh) đạt 774/774 ở cả hai góc và 144/144 ở vùng giữa.

### 2.1 Model học từ demo như thế nào (ACT)

- Mỗi mẫu train: ảnh camera rear + ảnh cổ tay + 6 góc khớp hiện tại; nhãn là **50 action kế tiếp** của thầy (`chunk_size 50`, khoảng 1,7 giây).
- Mạng: ResNet18 đọc ảnh, transformer đoán chuỗi 50 action. Loss = **L1(action đoán, action thầy) + hệ số × KL** (phần KL của bộ mã hoá VAE, chỉ dùng lúc train; hệ số là mặc định của LeRobot, chưa ghi lại số cụ thể).
- Lúc chạy: đoán 50 action, làm **20 action** (`n_action_steps 20`) rồi mới nhìn ảnh lại. Loss chỉ so với action thầy, không có thông tin "kẹp lệch 5 mm thì hỏng".
- Số lần model nhìn dữ liệu = bước × batch. ACT 30k bước, batch 32 = 960.000 mẫu. Bộ 100 ván vùng giữa có 12.726 khung, nên khoảng **75 lượt qua dữ liệu** (đã cố ý để dễ học thuộc). Bộ 1.000 ván cả bàn, 20k bước, chỉ vài lượt.
- Lineage dữ liệu: 100 ván thầy (50 hộp + 50 bóng) → 30k bước; + 156 ván DAgger = 256 ván → 35k và 40k; + 100 ván cứu bóng (cover100) → 40k bản cover100. Mọi bước fine-tune chạy từ trọng số 35k, optimizer mới, lr 3e-5 giảm cosine, batch 32.

## 3. Góc A (camera rear cũ)

Nguồn: `bao_cao_tom_tat.md`, `bao_cao_ai_2026-12-01.md`.

| Mạng | Hộp | Bóng | Ghi chú |
|---|---:|---:|---|
| ACT trước v2 (DAgger vòng 3) | 615 (79,5 %) | | Mốc trước v2 |
| **ACT v2** (1.000 demo thầy nhất quán, rear + cổ tay, 20k bước) | **652 (84,2 %)** | **434 (56,1 %)** | Mốc gốc |
| ACT v2 + 180 ván phục hồi | 658 | 492 | Thầy tiếp quản sau lần khép hụt |
| ACT v2 + 360 / 540 ván phục hồi | 649 / 652 | 491 / 498 | Không tăng thêm |
| ACT v2 + 20k bước thêm | | 448 | Không giúp |
| ACT v2 + 500 demo bóng thường | | 450 | Không giúp |
| SmolVLA 30k (500 ván hộp) | 498 (64,3 %) | 30–38/100 | Kém ACT 154 ván ở hộp |
| Diffusion Policy | 66/100 | | Bỏ |

Kết luận của góc A:
- **Chất lượng và tính nhất quán của demo** quan trọng hơn số bước hay số lượng demo. Việc đổi sang một thầy nhất quán là bước nhảy lớn nhất (hộp 615 → 652).
- **Ván phục hồi** là việc duy nhất làm bóng tăng đáng kể (434 → khoảng 490), đường cong phẳng từ 180 ván.
- DAgger chỉ hiệu quả khi fine-tune đúng mạng đã lái; trên bộ v2 vòng 1 làm hộp giảm 14–19 ván.
- Bóng hỏng: trong 61 ván còn hỏng, 82 % là tay đã tới nhưng khép sai vị trí (lệch ngang, chạm thoáng, hụt lặp lại), chỉ 3 ván chưa tới gần vật.
- Điểm trên 100 seed lạc quan khoảng 7 điểm so với 774 seed.

## 4. Góc B (camera gần bố trí thật)

Nguồn: `bao_cao_act_goc_b_2026-12-07.md`, `bao_cao_smolvla_10k_2026-12-06.md`, [bao_cao_zone_dagger_2026-12-07.md](bao_cao_zone_dagger_2026-12-07.md).

### 4.1 ACT từ đầu trên cả bàn (1.000 demo, s200)

| Mốc | Hộp | Bóng |
|---|---|---|
| 5k | 26 (13,0 %) | 20 (10,0 %) |
| 10k | 55 (27,5 %) | 56 (28,0 %) |
| 20k | 73 (36,5 %) | 36 (18,0 %) |

Thấp hơn nhiều so với góc A, nhưng **chưa so sòng phẳng**: góc A đã train 50–60k bước rồi DAgger, góc B mới 20k bước (khoảng một phần ba ngân sách). Bóng tụt 10 điểm từ 10k xuống 20k chưa rõ nguyên nhân. Sau đó làm chuỗi vùng giữa (mục 4.2); chưa nối lên 60k.

### 4.2 Chuỗi vùng giữa (zone pilot, 144 seed, hộp và bóng riêng)

Dữ liệu: 100 ván thầy (50 hộp + 50 bóng) ở 50 vị trí vùng giữa; train 30k bước từ đầu.

| Bước | Dữ liệu thêm | Bóng | Hộp |
|---|---|---:|---:|
| ACT B 20k trên cả bàn (60 seed vùng giữa, để tham chiếu) | | 12/60 | 26/60 |
| **ACT 30k, 100 ván vùng giữa** | | **63/144** | **100/144** |
| Đối chứng: train tiếp 10k | chỉ 100 ván gốc | 74 | 102 |
| **DAgger: train tiếp 10k** | + 156 ván AI lái, thầy sửa | **88** | 103 |
| Cover100 (35k → 40k) | + 100 ván cứu bóng bị đẩy lệch | 76 / 81 | **120 / 121** |
| Đối chứng cover100 (cùng 5k bước, không cover100) | | 86 / 77 | 107 / 110 |

(Hai số ở hàng cover100 và đối chứng là hai lần train, seed 1000 và 2000.)

Đọc kết quả:
- **Dữ liệu đúng vùng là đòn bẩy lớn nhất ở B.** 100 ván vùng giữa đạt bóng 63/144 (43,8 %) và hộp 100/144 (69,4 %), trong khi 1.000 ván cả bàn chỉ 12/60 và 26/60 ở cùng vùng (20 % và 43 %). Hai thí nghiệm khác số bước và bộ seed, nên đây là dấu hiệu, chưa phải phép đo sạch.
- **DAgger giúp bóng** (88 so với 74 của đối chứng cùng số bước), không giúp hộp.
- **Cover100 giúp hộp thật** (+13 và +11 ở hai lần train, lớn hơn nhiễu) dù không có ván hộp nào. Số ván hộp nâng lại được sau khi hụt tăng từ 19 lên 31 và từ 17 lên 29.
- **Cover100 không giúp bóng**: chênh −10 rồi +4 nằm trong nhiễu (riêng đối chứng đã lệch 86 → 77 giữa hai seed train).
- Thêm bước (35k = 40k = 88 bóng) và thêm demo không đẩy bóng lên; đúng với kết quả của góc A.

### 4.3 Nhiễu của phép chấm (đo ngày 08/12)

Chấm cùng checkpoint cover100 (bóng) ba lần trên cùng 144 seed: **76, 79, 78**. Tổng điểm ổn định, nhưng 13–21 seed đổi kết quả giữa hai lần chấm và chỉ 17–25 ván có quỹ đạo giống hệt. Vì vậy:
- So tổng điểm giữa hai nhánh thì dùng được khi chênh từ khoảng 10 ván.
- **Không dùng so từng seed** ("seed nào mới sửa, mới hỏng"): phần lớn là nhiễu. Trong 144 seed: 66 đạt cả ba lần, 54 hỏng cả ba lần, 24 lúc đạt lúc hỏng.

### 4.4 Vì sao bóng hỏng (thầy và AI so cạnh nhau)

- Thầy ở vùng giữa: khép kẹp ở bước 42 (trung vị), hạ 5,7 mm/bước, **không đẩy bóng ở seed nào** (dịch 0 mm trước lúc khép). Cách làm gần giống nhau ở mọi seed, kể cả những seed AI hay làm hỏng.
- AI làm bóng lệch ở bước 57 (trung vị), trễ thầy khoảng 15 bước. Replay (xem tay): AI tới đúng bóng, ngàm cố định chạm bóng rồi bóng lăn hoặc kẹp trượt; ván đạt đa phần là lần đầu trượt rồi thử lại mới gắp được.
- Tỉ lệ đạt theo độ lệch ngang giữa đầu kẹp và điểm khép chuẩn của thầy (432 ván bóng, chỉ đáng tin ở dưới 20 mm): 0–5 mm: 84 %; 5–10 mm: 67 %; 10–15 mm: 38 %; 15–20 mm: 24 %. **Bóng 4 cm chịu sai số cỡ 1 cm.**
- Cách mất ở 199 ván hỏng: 97 ván không kẹp được, 87 ván kẹp mà không nhấc lên, 15 ván nhấc rồi làm rơi.
- Chạy `--temporal-ensemble 0.01` (đoán lại mỗi bước, trộn các lần đoán chồng nhau): xem 4.6.

### 4.6 Temporal ensemble cho bóng (đo ngày 08/12)

Cùng 144 seed vùng giữa, checkpoint cover100, chỉ đổi cách chạy: đoán lại mỗi bước thay vì làm liền 20 action.

| Checkpoint (seed train) | Làm liền 20 action | Temporal ensemble 0.01 | Tăng |
|---|---|---|---|
| 1000 | 76 / 79 / 78 | 88 / 88 / 87 | +10 |
| 2000 | 81 | 93 / 89 | +10 |

- Lặp lại ở cả hai checkpoint train khác nhau, và các lần chấm lại của cùng checkpoint khít nhau (87–88; 89–93), nên đây là hiệu ứng thật, không phải nhiễu.
- Phù hợp nguyên nhân đã tìm: làm liền 20 action không nhìn lại ảnh nên đẩy bóng; đoán lại mỗi bước giảm ván bóng bị đẩy trước khi kẹp từ 65 xuống 36 (checkpoint 1000).
- **Hộp kém đi** (checkpoint 1000: 92 so với 120; checkpoint 2000 chưa chấm hộp), nên chỉ dùng cho bóng.
- Giới hạn: chỉ 144 seed vùng giữa; chưa chấm 774 seed; chỉ có một số làm-liền cho checkpoint 2000. Mức 61–65 % ở vùng giữa không so thẳng với 55–60 % ở các bộ chấm khác.

### 4.5 SmolVLA góc B (nhận lệnh chữ)

| | Kết quả |
|---|---|
| Tự lái một vật, 20 seed, 5k → 10k (có thêm ván phục hồi) | Hộp đạt 1 → 7; bóng 0 → 0 |
| Bốn lệnh (đỏ/xanh × hộp/bóng), 10 bố cục × 4 lệnh | Đạt 2/40; **chọn đúng vật 11/40** (ngẫu nhiên 10/40); không bố cục nào đúng cả 4 lệnh |
| Pilot 15k, thêm ván phục hồi | Vẫn yếu, không thấy tăng rõ |

Chưa có đối chứng tách riêng ảnh hưởng của ván phục hồi; chưa chấm 774 seed.

## 5. So sánh hai góc

| | Góc A | Góc B |
|---|---|---|
| Camera rear | Cũ (xoay Z 0°) | Mới (xoay Z −27°), gần bố trí thật |
| Dữ liệu tốt nhất | 1.000 demo thầy cả bàn | 100 ván vùng giữa (chuỗi zone pilot) |
| Hộp | 84,2 % (774 seed) | 69,4 % → 83 % (vùng giữa, 144 seed) |
| Bóng | 56,1 % → khoảng 64 % với phục hồi (774 seed) | 43,8 % → 53–61 % (vùng giữa, 144 seed) |
| So thẳng được không | Không | Khác bộ chấm, khác vùng, khác số bước train |

Điểm chung: bóng quanh 55–60 %, hộp cao hơn, nguyên nhân bóng hỏng đều ở lúc khép kẹp, cả ván phục hồi lẫn DAgger chỉ giúp vừa phải.

## 6. Đã loại khỏi bản này

Danh sách seed hỏng theo từng lần chấm; bảng "sửa được / hỏng thêm" theo seed (không đáng tin vì nhiễu, mục 4.3); chuỗi thí nghiệm camera trên cao cũ (topwrist, toạ độ thật, đẩy lệch khi ghi); chi tiết ghi dữ liệu và kiểm demo; sự cố Colab; lịch sử commit.

## 7. Hướng tiếp theo

1. Temporal ensemble cho bóng đã lặp lại ở hai checkpoint (mục 4.6). Việc còn lại là chấm trên bộ 774 seed nếu cần số chính thức, và dùng riêng cho bóng (hộp giữ làm liền 20 action).
2. Xem hai replay AI (`zp_cover_{keep,ctl}_broken`) cạnh replay thầy (`zp_teacher_mid_push`) trên các seed 2551, 2605, 2735, 2798, 2845, 2880: AI làm gì trong khoảng bước 42–57.
3. Không train thêm lên 50k hay 100k cho bóng (không thấy tác dụng); nếu tiếp tục, ưu tiên thay đổi cách làm lúc khép (ví dụ ván dạy thử lại, cách chấm đoán lại thường xuyên hơn).
4. Chưa làm: nối ACT B lên 60k, tay thật (`chuan_bi_tay_that.md`), chấm vùng giữa trên bộ 774.

## 8. Dòng báo cáo tuần (tiếng Anh)

| Project | What I did | Plan next | Issue |
|---|---|---|---|
| VLA | Angle A, ACT v2: box 652/774 (84.2%), ball 434/774 (56.1%), about 490 with recovery demos; SmolVLA behind ACT on box (498/774). Angle B (closer to the real setup), mid-zone pilot (144 seeds): 100 zone-specific demos reach box 100 and ball 63; DAgger lifts ball to 88; a 100-episode ball rescue set lifts box to about 120 but leaves ball within noise. Re-evaluating one checkpoint three times gives 76/79/78, so differences under about 10 episodes are noise. Ball is stuck near 55-60% on both angles; failures happen at gripper closing (the ball tolerates about 1 cm). | Evaluate the ball-only temporal-ensemble setting on the full 774 seeds; compare AI and teacher replays on the failing seeds. Result so far: running the policy with temporal ensemble (re-predict every step) lifts the ball from about 78 to about 88 on one checkpoint and from 81 to about 91 on another (+10 on both, repeated), while the box drops (120 to 92 on one checkpoint). | Training and evaluation noise is as large as most improvements; more steps and more data no longer move the ball score. |
