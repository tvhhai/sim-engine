# Sổ tay debug và cải thiện policy AI (bắt đầu 2026-12-01)

Sổ tay này ghi lại **cách nghĩ** khi debug mạng AI, không chỉ kết quả. Viết cho người chuyển từ frontend sang: mỗi khái niệm có phép so
sánh với việc làm web, mỗi kết luận có số liệu và chỗ lấy số liệu. Nhật ký thí nghiệm cũ vẫn ở [so_tay_ai.md](so_tay_ai.md).

Mục lục: 1 Bức tranh lớn · 2 Trạng thái hiện tại · 3 Nhật ký 2026-12-01 · 4 Đọc điểm cho đúng · 5 Bao nhiêu demo là đủ ·
6 ACT bóng · 7 SmolVLA · 8 Kế hoạch chạy trên L4 · 9 Checklist trước khi bấm train · 10 Từ điển · 11 Việc còn mở

---

## 1. Bức tranh lớn: luồng AI giống gì bên frontend

| Bên AI | Giống bên FE | Ở đâu |
|---|---|---|
| Policy viết tay (`ScriptedPolicyFinal`) | Backend "chuẩn" để sinh dữ liệu mẫu: nó gian lận (đọc toạ độ thật của vật) nên chỉ dùng làm **thầy** | `policies/scripted_minjerk.py` |
| Ghi demo | Chụp snapshot/fixture: thầy chạy N ván, lưu ảnh camera + góc khớp + action | `learning/record_dataset.py` |
| Dataset LeRobot | Thư mục fixture có format chuẩn, đẩy lên Hugging Face | Drive `vla/datasets`, HF `tvhhai/...` |
| Train | `build` rất chậm và tốn tiền: mạng học bắt chước action của thầy | `learning/train.py` + `configs/*.yaml` |
| Checkpoint | Artifact của một lần build (mỗi 2,5k-10k bước lưu một bản) | Drive `vla/outputs/train/<run>/checkpoints/<bước>/pretrained_model` |
| Chấm (eval) | Test e2e: cho mạng **tự lái** trên bộ seed cố định, đếm số ván gắp được | `learning/eval_policy.py` |
| Bộ seed s200 / 774 | Test suite: s200 để chọn checkpoint (nhanh), 774 để chấm cuối | `sim_setup.py` |
| DAgger | Sửa lỗi bằng dữ liệu: mạng lái, thầy sửa chỗ mạng sai, thêm vào dataset | `learning/dagger.py` |
| Colab L4 | CI runner trả tiền theo giờ (~2,3 đơn vị / giờ) | `learning/colab/so101_act_colab.ipynb` |
| Máy nhà (CPU) | Máy dev: chạy được 1-3 ván để xem kỹ, rất chậm (~14-38 phút / ván SmolVLA) | `diag/run_eval.py` |

Điểm khác lớn nhất so với FE: **test của AI có nhiễu**. Cùng một bản build chấm hai lần có thể ra hai số khác nhau (mục 4). Vì vậy
không bao giờ kết luận từ một seed hay chênh vài điểm.

Lộ trình đã đi (chi tiết ở so_tay_ai.md):

1. Viết và hoàn thiện thầy: hộp và bóng 4 cm đạt 774/774.
2. Ghi 500 demo hộp + 500 demo bóng (bộ v2, camera rear + cổ tay).
3. Train ACT, DAgger, chấm. Mốc tốt nhất: **ACT v2 ck 20k** (hộp 652/774, bóng 434/774).
4. Fine-tune SmolVLA từ `lerobot/smolvla_base`. Mốc tốt nhất: **SmolVLA 30k** (hộp 73/100 validation). Các nhánh train tiếp đều thấp hơn.

---

## 2. Trạng thái hiện tại (số đã kiểm)

| Mạng | Hộp | Bóng | Nguồn |
|---|---|---|---|
| ACT v2 ck 20k, 774 seed | 652/774 (84 %): gần 500/536, xa 152/238 | 434/774 (56 %): gần 311/536, xa 123/238 | Drive `eval/full_actbbv2_020000_{box,ball}.json` |
| ACT v2 ck 20k, s200 | 180/200 | 129/200 | `eval/s200_actbbv2_*_020000.json` |
| SmolVLA 30k, 100 seed val | 73/100 (xa 16/29) | chưa có số kiểm | `eval/v100_sv_rw_030000.json` |
| SmolVLA LR 1e-5 +2,5k, 100 seed val | 49/100 (xa 7/29) | 33/100 | `eval/smolvla_v2_lr1e5_2500/` |

Mạng dùng được nhất hiện tại là **ACT v2 ck 20k**. Chỗ yếu: **bóng** (mục 6) và hộp vùng xa r ≥ 37 cm.

---

## 3. Nhật ký 2026-12-01

### 3.1 Tải checkpoint về máy và dọn Drive

- Tải hai checkpoint SmolVLA về `VLA\checkpoints\sv30k` (mốc 30k) và `VLA\checkpoints\sv_lr1e5` (LR 1e-5 +2,5k), mỗi cái 869 MB.
- Drive dùng 376 / 400 GB; phần lớn là **Google Photos (264 GB)**, Drive chỉ 112 GB. Trong Drive, file nặng nhất là
  `optimizer_state.safetensors` (trạng thái bộ tối ưu, chỉ cần khi **train tiếp đúng run đó**): SmolVLA 1,48 GB / file, ACT 0,4 GB.
- Đã chuyển vào Thùng rác 14 file optimizer của checkpoint **trung gian** SmolVLA (~22 GB), giữ checkpoint cuối mỗi run và mọi
  trọng số. Danh sách + cách khôi phục: `VLA\diag\drive_cleanup_2026-12-01.md` (Thùng rác giữ 30 ngày).

### 3.2 Chẩn đoán CPU: tái hiện lỗi của handoff

Mục tiêu: handoff nói nhánh LR 1e-5 hỏng các seed mà 30k đạt (`grasp_steps=0`, không kẹp được). Muốn xem tận mắt thì phải chạy lại
đúng seed, có ghi replay.

Lệnh (máy nhà, CPU, ~14-38 phút / ván):

```powershell
python diag/run_eval.py sv30k sv30k_2545_replay 2545       # chạy trong thư mục VLA
```

| Seed (r) | 30k trên Colab (handoff) | 30k trên CPU | LR 1e-5 trên Colab | LR 1e-5 trên CPU |
|---|---|---|---|---|
| 2545 (35,6 cm) | đạt | **đạt** (223 và 239 bước ở hai lần chạy) | hỏng | **đạt** (161 bước) |
| 2626 (40,3 cm) | đạt | hỏng: kẹp 44 bước, nâng 8 mm rồi tuột | hỏng | hỏng: **không kẹp**, lệch x −79 mm lúc khép |
| 2697 (40,2 cm) | đạt | hỏng: kẹp 10 bước, nâng 1 mm | hỏng | hỏng: **không kẹp**, lệch [−30, 28, −8] mm |

Đọc bảng này thế nào:

1. **Kết quả từng seed không lặp lại giữa Colab và máy nhà**, và cả giữa hai lần chạy trên cùng máy (2545: 223 rồi 239 bước).
2. **Chiều hướng thì giống**: ở vùng xa, LR 1e-5 thường **không với tới vật** (lệch lớn lúc khép kẹp), còn 30k tới được và kẹp được.
   Đây là dấu hiệu nhánh LR 1e-5 kém ở bước *tiếp cận*, khớp với handoff (22/34 seed hỏng có `grasp_steps=0`).
3. Vì sao không lặp lại: xem mục 4.2.

Replay xem được: `sim_engine/results/replays/sv30k_2545_replay.html`, `sv_lr1e5_2545.html` (mở bằng trình duyệt).

### 3.3 Thêm cách chấm ít nhiễu cho SmolVLA (commit `f7b5d2d`)

`eval_policy.py` có thêm:

| Cờ | Tác dụng | Khi nào dùng |
|---|---|---|
| `--noise fixed` | Nhiễu khởi đầu của SmolVLA lấy từ bộ sinh CPU gieo theo seed ván: **cùng nhiễu cho mọi checkpoint, mọi máy** | So hai checkpoint theo cặp seed |
| `--noise zero` | Không nhiễu, action tất định | Xem "action trung bình" của mạng (thường kém hơn lấy mẫu) |
| `--repeats N` | Chạy mỗi seed N lần với nhiễu khác nhau, in tỉ lệ đạt từng seed | Biết seed nào "luôn đạt", seed nào "hên xui" |

Đã kiểm tra hàm sinh nhiễu (cùng seed ra cùng nhiễu, khác lần thì khác, `zero` toàn số 0). Chưa chạy một ván đầy đủ với cờ mới.
ACT không lấy mẫu nhiễu khi chạy nên cờ này không đổi gì với ACT.

### 3.4 Phân tích ACT bóng từ file chấm có sẵn (không tốn GPU)

Xem mục 6. Kết luận ngắn: bóng hỏng **đều ở mọi khoảng cách**, chủ yếu là **không kẹp được**, và đường học theo số bước còn đi lên.

### 3.5 Thêm mục 17 vào notebook Colab

Thí nghiệm có đối chứng "train thêm" và "thêm demo bóng" (mục 8). Chưa chạy.

---

## 4. Đọc điểm cho đúng (bài học quan trọng nhất)

### 4.1 Sai số chuẩn: chênh bao nhiêu mới là thật

Tỉ lệ đạt p đo trên n ván có sai số chuẩn `SE = sqrt(p(1-p)/n)`. Với p ≈ 60 %:

| Số ván | SE | Chênh tối thiểu để tin (≈ 2 SE của hiệu hai lần chấm độc lập) |
|---|---|---|
| 100 | ±4,9 điểm | ~14 điểm |
| 200 | ±3,5 điểm | ~10 điểm |
| 774 | ±1,8 điểm | ~5 điểm |

Ví dụ: SmolVLA ck 7,5k 67 % so với 30k 73 % trên 100 seed: **không phân biệt được**.

So **theo cặp seed** (cùng seed, hai mạng) thì nhạy hơn: chỉ nhìn những seed đổi kết quả. Mục 17e của notebook in "được X, mất Y".

### 4.2 Nhiễu đến từ đâu

- **SmolVLA lấy mẫu nhiễu** mỗi lần đoán action (flow matching). `torch.manual_seed` giống nhau vẫn cho nhiễu khác nhau giữa CPU
  và GPU, nên cùng checkpoint + cùng seed vẫn ra ván khác. Cách giảm: `--noise fixed` (mục 3.3).
- **GPU không tất định tuyệt đối**: phép cộng song song khác thứ tự, sai số nhỏ, nhưng ván gắp là hệ "hỗn loạn": lệch 1 mm lúc khép
  kẹp có thể thành đạt / hỏng.
- **Checkpoint cạnh nhau rất khác nhau**: ACT bóng s200, từ 5k lên 10k được 48 seed mới và mất 27 seed. Đừng chọn checkpoint dựa
  trên một lần chấm 100 seed.

### 4.3 Quy tắc

1. Chọn checkpoint trên **s200**, chấm cuối trên **774**.
2. Báo điểm theo **4 nhóm**: hộp gần / hộp xa / bóng gần / bóng xa (xa: r ≥ 37 cm).
3. Một seed lẻ chỉ dùng để **xem tận mắt** (replay), không dùng để kết luận.
4. Thí nghiệm nào cũng cần **đối chứng**: cùng điểm xuất phát, cùng lịch lr, cùng số bước, chỉ đổi một thứ.

---

## 5. Bao nhiêu demo là đủ? Nạp "vừa đủ" hay "càng nhiều càng tốt"?

**Cách kỹ sư làm: không đoán, mà đo.** Hai đường cần nhìn:

1. **Đường học theo số bước train** (cùng dữ liệu): còn đi lên thì train thêm rẻ hơn ghi thêm dữ liệu.
2. **Đường học theo lượng dữ liệu** (cùng số bước): train trên 25 % / 50 % / 100 % dữ liệu. Nếu 50 % → 100 % còn tăng rõ thì thêm
   dữ liệu sẽ còn giúp; nếu phẳng thì nút thắt **không phải số lượng** mà là chất lượng / độ phủ / kỹ năng khó.

Kinh nghiệm chung:

- Thêm dữ liệu có **lợi ích giảm dần** (mỗi lần gấp đôi dữ liệu thường chỉ thêm một lượng cố định).
- **Dữ liệu đúng chỗ yếu** (vùng / tình huống mạng đang hỏng) giá trị hơn dữ liệu đều khắp. DAgger là dạng này.
- **Chất lượng hơn số lượng**: demo phải nhất quán (cùng một cách làm cho cùng một tình huống). Thầy đổi chiến lược giữa các ván thì
  mạng học "trung bình" của nhiều cách và làm không giống cách nào.

Số tham khảo (không so trực tiếp được vì nhiệm vụ khác nhau): bài báo ACT dùng ~50 demo / nhiệm vụ cho cảnh cố định; hướng dẫn
LeRobot SO-100 ~50 ván; repo Soarm101_Mujoco dùng 1 500 demo cho SmolVLA (bóng nhiều màu). Của mình: 500 / vật, vật đặt ngẫu
nhiên khắp vùng 12-42 cm, là mức trung bình.

Bằng chứng đã có:

| Thay đổi | Kết quả | Nguồn |
|---|---|---|
| Hộp, 200 → 500 demo (và 30k → 60k bước) | 40 % → 59 % | so_tay_ai.md mục 5 |
| DAgger vòng 1 (+300 ván thầy sửa) | 59 % → 74 % | so_tay_ai.md mục 6 |
| Ghi lại demo bằng thầy mới (v2) | hộp +18 ván 774 | bao_cao_final mục 2 |
| Thêm 200 demo bóng, train tiếp 5k bước | bóng s200 không đổi | HANDOFF (chưa công bằng: lr khởi động lại, ít bước) |

→ Trả lời: **500 chưa chắc đủ cho bóng, nhưng chưa đo được**. Mục 8 đo bằng thí nghiệm có đối chứng.

---

## 6. ACT bóng: chẩn đoán

Số từ `full_actbbv2_020000_{box,ball}.json` (774 seed). "Chạm thoáng" = kẹp được nhưng nâng < 5 mm.

| r (cm) | Hộp đạt | Bóng đạt | Bóng: chưa kẹp | Bóng: chạm thoáng | Bóng: nhấc rồi rơi |
|---|---|---|---|---|---|
| 0-16 | 85 % | 66 % | 19 | 2 | 2 |
| 16-22 | 100 % | 69 % | 19 | 4 | 4 |
| 22-28 | 98 % | 59 % | 25 | 12 | 10 |
| 28-34 | 96 % | 50 % | 52 | 19 | 13 |
| 34-37 | 83 % | 56 % | 17 | 25 | 2 |
| 37-40 | 73 % | 54 % | 33 | 27 | 1 |
| 40-45 | 52 % | 49 % | 31 | 22 | 1 |

Đường học bóng trên s200 theo checkpoint: **5k 97 · 10k 118 · 15k 111 · 20k 129** / 200 (chưa kẹp 66 → 41).

Nhận xét:

1. **Hộp chỉ hỏng ở hai mép** (sát chân và xa), **bóng hỏng đều mọi khoảng cách**. 265 seed hộp đạt mà bóng hỏng ở **cùng vị trí**,
   tức đường tay giống nhau mà vật đổi thì hỏng. Nút thắt không phải độ phủ vùng mà là **kỹ năng kẹp bóng**.
2. Lỗi chính là **không kẹp được** (196/340 ván hỏng). Vùng xa thêm nhiều "chạm thoáng": tay chạm bóng, khép kẹp, bóng trượt ra.
3. Đường học còn đi lên ở 20k: **train thêm** là thí nghiệm rẻ nhất nên làm trước.

Giả thuyết (xếp theo chi phí kiểm tra):

| Giả thuyết | Kiểm bằng | Chi phí |
|---|---|---|
| H1 Train chưa đủ | 17a: train thêm 30k bước, cùng dữ liệu | ~4 giờ L4 |
| H2 Thiếu demo bóng | 17c: thêm 500 demo bóng, cùng lịch, so với 17a | ~4 giờ L4 (chạy song song 17a) |
| H3 Kẹp bóng khó bắt chước (bóng lăn khi chạm, thầy có cách kẹp riêng cho bóng) | Xem replay ACT ván bóng "chưa kẹp" và cách thầy kẹp bóng (`ScriptedSphere*` trong `scripted_minjerk.py`) | không tốn GPU |
| H4 Nhịp đoán lại (20 action) chưa hợp với bóng | Chấm cùng checkpoint với `--n-action-steps 10` trên s200 bóng | ~30 phút L4 |

---

## 7. SmolVLA: quy trình debug và kết quả

### 7.1 Năm bước debug (làm theo thứ tự)

| Bước | Làm gì | Ở đâu | Đã làm? |
|---|---|---|---|
| 1 | Tái hiện ván hỏng, ghi replay | Máy nhà CPU (`diag/run_eval.py`) | Có, mục 3.2 |
| 2 | Đọc số của từng ván: `close_err_mm` (lệch lúc khép), `grasp_steps`, `max_lift_mm` | File JSON + replay | Có |
| 3 | Thăm dò offline: thầy lái, hỏi mạng 10 action từ cùng ảnh, so với thầy theo từng phase | Viết script (so_tay_ai.md mục 17 có mô tả) | Chưa |
| 4 | Chấm s200 với `--noise fixed` để có mốc so cặp | Colab, mục 17d | Chưa |
| 5 | Chỉ khi 1-4 rõ mới đổi dữ liệu / cách train | Colab | Chưa |

### 7.2 Kết luận tạm

- SmolVLA tốt nhất (73/100) vẫn dưới ACT (84 % trên 774). Các nhánh train tiếp (stats v2, giữ stats, LR thấp) đều không vượt.
- Nhánh LR 1e-5 hỏng chủ yếu ở **tiếp cận vật** (không với tới), không phải ở kẹp.
- **Đề nghị tạm dừng train SmolVLA** cho tới khi: (a) có mốc s200 nhiễu cố định (17d), (b) thí nghiệm ACT bóng trả lời được câu hỏi dữ
  liệu (mục 8). Train SmolVLA tốn ~5 giờ L4 cho 30k bước, đắt nhất trong các việc.
- Repo Soarm101_Mujoco cùng hướng (thầy IK → demo → SmolVLA): imitation thuần chỉ được 58,7 %, họ tăng nhờ nhiễu DART + ván phục hồi
  trong demo, tác vụ phụ khi train, IRL. LoRA họ thử không hiệu quả (giống mình).

---

## 8. Kế hoạch chạy trên L4

Notebook: `learning/colab/so101_act_colab.ipynb`, mục 17 (mới). Trước khi chạy: mở notebook, chạy ô 1-3 và ô hàm dùng chung (mục 3).
Ô 3 tự `git pull` nhánh `my-work`, nên code mới (`--noise fixed`, mục 17) có sẵn.

Bản tiết kiệm (còn 23,55 đơn vị ngày 2026-12-01): mỗi nhánh **20k bước**, chấm bóng s200 ở 10k và 20k, hộp s200 chỉ ở 20k (xem có
quên hộp không), hai nhánh train **song song** trên cùng L4, bỏ 17d, và **17f tự tắt máy** (`runtime.unassign()`) khi cả hai nhánh xong.

| Thứ tự | Ô | Việc | Ghi chú |
|---|---|---|---|
| 1 | 17a | ACT v2 ck 20k train thêm 20k bước, dữ liệu cũ (**đối chứng**) | |
| 1 | 17b | Ghi 500 demo bóng mới (seed 4000+), gộp thành 500 hộp + 1 000 bóng | chạy cùng lúc 17a |
| 2 | 17c | Như 17a nhưng dữ liệu 1 000 bóng (**thử nghiệm**) | tự chờ 17b |
| 3 | 17f | Tự tắt máy khi 17a và 17c xong / lỗi | chạy ngay sau 17a-17c |
| bất kỳ | 17e | In điểm và so cặp seed với ACT v2 ck 20k | |
| sau | 17d | SmolVLA 30k s200 `--noise fixed` | để lần sau |

Ước tính từ log cũ (ACT finetune ~23 phút / 5k bước khi chạy một mình, chấm s200 bóng ~18 phút, hộp ~10 phút): ~3,5-4,5 giờ đồng hồ,
khoảng 8-10 đơn vị. Đây là ước tính, chưa đo cho lượt này.

Đọc kết quả (17e):

| Kết quả | Kết luận | Bước tiếp |
|---|---|---|
| 17a hơn mốc (129) ≥ 10 ván bóng, 17c ≈ 17a | Thiếu **train**, không thiếu dữ liệu | Chọn checkpoint tốt nhất của 17a, chấm 774 |
| 17c hơn 17a ≥ 10 ván bóng | Thiếu **demo bóng** | Ghi thêm demo bóng (đường học dữ liệu), cân nhắc 1 500 |
| Cả hai ≈ mốc | Không phải số lượng | Kiểm H3 / H4 (mục 6), xem replay |
| Hộp tụt > 10 ván | Train thêm làm quên hộp | Giảm lr hoặc trộn lại tỉ lệ hộp |

Tiêu chí dừng để không đốt tiền: ở mốc 10k mà bóng s200 của cả hai nhánh **thấp hơn 115** thì dừng cả hai (đang tụt rõ so với mốc 129).

---

## 9. Checklist trước khi bấm train

1. **Câu hỏi là gì?** Ghi một câu: "X có làm bóng tăng không".
2. **Đối chứng là gì?** Cùng điểm xuất phát, cùng lịch lr, cùng số bước, chỉ khác một thứ.
3. **Đo bằng gì, ngưỡng bao nhiêu?** s200, 4 nhóm, chênh ≥ 10 ván mới tin.
4. **Rẻ hơn được không?** Phân tích file chấm có sẵn, xem replay, chạy CPU 1-3 ván trước.
5. **Dừng sớm khi nào?** Đặt ngưỡng cho checkpoint đầu tiên.
6. **Code đã push chưa?** Colab lấy code từ GitHub, sửa ở máy nhà phải push trước.
7. **Thống kê chuẩn hoá (stats)**: SmolVLA rất nhạy khi train tiếp trên dataset có stats khác (73 → 46 % ở 0 bước). Kiểm bằng
   `learning/stats_tools.py check` trước khi chấm.
8. **Ghi lại** vào sổ tay: lệnh, commit, đường dẫn kết quả.

---

## 10. Từ điển nhanh

| Từ | Nghĩa |
|---|---|
| Policy | "Bộ não" quyết định action từ quan sát (ảnh + góc khớp) |
| Demo / episode / ván | Một lần làm từ đầu tới cuối (gắp vật bỏ vào bát) |
| Action chunk | Mạng đoán một chuỗi action (ACT / SmolVLA đoán 50), làm vài cái rồi đoán lại (`n_action_steps`) |
| Checkpoint | Trọng số mạng lưu ở một mốc số bước train |
| Bước train (step) | Một lần cập nhật trọng số trên một batch dữ liệu |
| lr (learning rate) | Bước nhảy khi cập nhật; lớn quá thì phá cái đã học, nhỏ quá thì học chậm |
| Cosine schedule | lr giảm dần mượt về 0 ở cuối lần train |
| Fine-tune | Train tiếp từ một mạng đã học, thay vì từ đầu |
| Stats / chuẩn hoá | Trung bình và độ lệch dùng để đưa đầu vào về cùng thang; đổi stats là đổi "đơn vị đo" của mạng |
| s200 | 200 seed phân tầng (2500-2699), mỗi ô vị trí một seed: dùng để chọn checkpoint |
| 774 | Bộ chấm cuối: seed 0-199, seed cố định ≥ 200, 2000-2499 |
| DAgger | Mạng lái, thầy sửa chỗ sai, thêm ván sửa vào dữ liệu |
| Flow matching | Cách SmolVLA sinh action: bắt đầu từ nhiễu ngẫu nhiên rồi "khử nhiễu" thành action |
| Closed loop | Mạng tự lái: sai bước trước làm cảnh bước sau lạ hơn dữ liệu train (lỗi tích luỹ) |

---

## 11. Việc còn mở

- Chạy mục 17 trên L4 và ghi kết quả vào mục 3 của sổ tay này.
- Kiểm giả thuyết H3 cho bóng: xem replay ACT bóng "chưa kẹp" (Drive `vla/replays_gz`) và cách thầy kẹp bóng.
- Viết script thăm dò offline (bước 3 mục 7.1), có sẵn mô tả ở so_tay_ai.md mục 17.
- Khoảng 24 file optimizer của ACT cũ (~17 GB) chưa dọn, chờ xác nhận không cần train tiếp các run đó.
