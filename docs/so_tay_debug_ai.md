# Sổ tay debug và ra quyết định cho policy AI

Cập nhật: 2026-12-01 · **Vai trò: cách nghĩ.** Đọc điểm có nhiễu, thiết kế thí nghiệm có đối chứng, quy trình debug, nhật ký và kế hoạch đang chạy.
Viết cho người chuyển từ frontend sang: mỗi khái niệm có phép so sánh với việc làm web. Lệnh và công cụ ở [so_tay_ai.md](so_tay_ai.md); số liệu và kết luận ở
[bao_cao_ai_2026-12-01.md](bao_cao_ai_2026-12-01.md).

Mục lục: 1 Bức tranh lớn · 2 Nhật ký 2026-12-01 · 3 Đọc điểm cho đúng · 4 Bao nhiêu demo là đủ · 5 ACT bóng: giả thuyết · 6 SmolVLA: quy trình debug ·
7 Kế hoạch chạy trên L4 · 8 Checklist trước khi bấm train · 9 Việc còn mở

---

## 1. Bức tranh lớn: luồng AI giống gì bên frontend

| Bên AI | Giống bên FE | Ở đâu |
|---|---|---|
| Policy viết tay (`ScriptedPolicyFinal`) | Backend "chuẩn" để sinh dữ liệu mẫu: nó đọc toạ độ thật của vật nên chỉ dùng làm **thầy** | `policies/scripted_minjerk.py` |
| Ghi demo | Chụp snapshot / fixture: thầy chạy N ván, lưu ảnh camera + góc khớp + action | `learning/record_dataset.py` |
| Dataset LeRobot | Thư mục fixture có format chuẩn, đẩy lên Hugging Face | Drive `vla/datasets`, HF `tvhhai/...` |
| Train | `build` rất chậm và tốn tiền: mạng học bắt chước action của thầy | `learning/train.py` + `configs/*.yaml` |
| Checkpoint | Artifact của một lần build (mỗi 2,5k–10k bước lưu một bản) | Drive `vla/outputs/train/<run>/checkpoints/<bước>/pretrained_model` |
| Chấm (eval) | Test e2e: cho mạng **tự lái** trên bộ seed cố định, đếm số ván gắp được | `learning/eval_policy.py` |
| Bộ seed s200 / 774 | Test suite: s200 để chọn checkpoint (nhanh), 774 để chấm cuối | `sim_setup.py` |
| DAgger | Sửa lỗi bằng dữ liệu: mạng lái, thầy sửa chỗ mạng sai, thêm vào dataset | `learning/dagger.py` |
| Colab L4 | CI runner trả tiền theo giờ (~2,3 đơn vị / giờ) | `learning/colab/so101_act_colab.ipynb` |
| Máy nhà (CPU) | Máy dev: chạy 1–3 ván để xem kỹ, rất chậm (14–38 phút / ván SmolVLA) | `diag/run_eval.py` |

Điểm khác lớn nhất so với FE: **test của AI có nhiễu**. Cùng một bản build chấm hai lần có thể ra hai số khác nhau (mục 3). Vì vậy không kết luận từ một seed hay từ chênh vài điểm.

---

## 2. Nhật ký 2026-12-01

### 2.1 Tải checkpoint về máy và dọn Drive

- Tải hai checkpoint SmolVLA về `VLA\checkpoints\sv30k` (mốc 30k) và `VLA\checkpoints\sv_lr1e5` (LR 1e-5, +2,5k), mỗi cái 869 MB.
- Drive dùng 376 / 400 GB, trong đó **Google Photos 264 GB**, Drive chỉ 112 GB. File nặng nhất trong Drive là `optimizer_state.safetensors` (trạng thái bộ tối ưu, chỉ cần khi **train tiếp đúng run đó**):
  SmolVLA 1,48 GB / file, ACT 0,4 GB.
- Đã chuyển vào Thùng rác 14 file optimizer của checkpoint **trung gian** SmolVLA (~22 GB); giữ checkpoint cuối mỗi run và mọi trọng số. Danh sách và cách khôi phục:
  `VLA\diag\drive_cleanup_2026-12-01.md` (Thùng rác giữ 30 ngày).

### 2.2 Chẩn đoán CPU: cách làm

Mục tiêu: handoff nói nhánh LR 1e-5 hỏng các seed mà 30k đạt (`grasp_steps = 0`). Muốn xem tận mắt thì chạy lại đúng seed, ghi replay. Chạy trong thư mục `VLA`:

```powershell
python diag/run_eval.py sv30k sv30k_2545_replay 2545
```

Kết quả (bảng ba seed) ở báo cáo mục 5.3. Bài học cách đọc:

1. **Kết quả từng seed không lặp lại** giữa Colab và máy nhà, thậm chí giữa hai lần chạy cùng máy (xem mục 3.2).
2. **Chiều hướng thì nhất quán**: so hai mạng bằng *kiểu hỏng* (không với tới vật so với kẹp được rồi tuột), không bằng đạt / hỏng của một seed.
3. Replay xem được: `sim_engine/results/replays/sv30k_2545_replay.html`, `sv_lr1e5_2545.html`.

### 2.3 Cách chấm ít nhiễu cho SmolVLA (commit `f7b5d2d`)

| Cờ `eval_policy.py` | Tác dụng | Khi nào dùng |
|---|---|---|
| `--noise fixed` | Nhiễu khởi đầu lấy từ bộ sinh CPU gieo theo seed ván: cùng nhiễu cho mọi checkpoint và mọi máy | So hai checkpoint theo cặp seed |
| `--noise zero` | Không nhiễu, action tất định | Xem "action trung bình" của mạng (thường kém hơn lấy mẫu) |
| `--repeats N` | Chạy mỗi seed N lần với nhiễu khác nhau, in tỉ lệ đạt từng seed | Phân biệt seed "luôn đạt" với seed "hên xui" |

Đã kiểm tra hàm sinh nhiễu (cùng seed ra cùng nhiễu, `zero` toàn số 0), chưa chạy một ván đầy đủ với cờ mới. ACT không lấy mẫu nhiễu khi chạy nên cờ này không đổi gì với ACT.

### 2.4 Phân tích ACT bóng từ file chấm có sẵn (không tốn GPU)

Số ở báo cáo mục 7. Việc làm được trước khi tốn GPU: chia lỗi theo bán kính, tách "chưa kẹp / chạm thoáng / nhấc rồi rơi", so cùng vị trí giữa hộp và bóng, vẽ đường học theo checkpoint.
Từ đó mới đặt được giả thuyết ở mục 5.

---

## 3. Đọc điểm cho đúng (bài học quan trọng nhất)

### 3.1 Sai số chuẩn: chênh bao nhiêu mới là thật

Tỉ lệ đạt p đo trên n ván có sai số chuẩn `SE = sqrt(p(1−p)/n)`. Với p ≈ 60 %:

| Số ván | SE | Chênh tối thiểu để tin (≈ 2 SE của hiệu hai lần chấm độc lập) |
|---|---|---|
| 100 | ±4,9 điểm | ~14 điểm |
| 200 | ±3,5 điểm | ~10 điểm |
| 774 | ±1,8 điểm | ~5 điểm |

Ví dụ: SmolVLA ck 7,5k 67 % so với 30k 73 % trên 100 seed: **không phân biệt được**. So **theo cặp seed** (cùng seed, hai mạng) thì nhạy hơn: chỉ nhìn các seed đổi kết quả; mục 17e của notebook in "được X, mất Y".

### 3.2 Nhiễu đến từ đâu

- **SmolVLA lấy mẫu nhiễu** mỗi lần đoán action (flow matching). Cùng `torch.manual_seed` vẫn cho nhiễu khác nhau giữa CPU và GPU. Cách giảm: `--noise fixed` (mục 2.3).
- **GPU không tất định tuyệt đối**: phép cộng song song khác thứ tự, sai số nhỏ, nhưng ván gắp là hệ "hỗn loạn": lệch 1 mm lúc khép kẹp có thể thành đạt / hỏng.
- **Checkpoint cạnh nhau rất khác nhau**: ACT bóng s200, từ 5k lên 10k được 48 seed mới và mất 27 seed. Không chọn checkpoint dựa trên một lần chấm 100 seed.

### 3.3 Quy tắc

1. Chọn checkpoint trên **s200**, chấm cuối trên **774**.
2. Báo điểm theo **4 nhóm**: hộp gần / hộp xa / bóng gần / bóng xa (xa: r ≥ 37 cm).
3. Một seed lẻ chỉ dùng để **xem tận mắt** (replay), không dùng để kết luận.
4. Thí nghiệm nào cũng cần **đối chứng**: cùng điểm xuất phát, cùng lịch lr, cùng số bước, chỉ đổi một thứ.
5. Loss thấp không đảm bảo gắp giỏi (vòng kín, lỗi cộng dồn): luôn chấm bằng tỉ lệ thành công; chấm nhanh checkpoint đầu tiên để dừng sớm nếu sai.

---

## 4. Bao nhiêu demo là đủ? Nạp "vừa đủ" hay "càng nhiều càng tốt"?

**Kỹ sư không đoán mà đo.** Hai đường cần nhìn:

1. **Đường học theo số bước train** (cùng dữ liệu): còn đi lên thì train thêm rẻ hơn ghi thêm dữ liệu.
2. **Đường học theo lượng dữ liệu** (cùng số bước): train trên 25 % / 50 % / 100 % dữ liệu. Nếu 50 % → 100 % còn tăng rõ thì thêm dữ liệu sẽ còn giúp; nếu phẳng thì nút thắt không phải số lượng mà là chất lượng, độ phủ hoặc kỹ năng khó.

Kinh nghiệm chung:

- Thêm dữ liệu có **lợi ích giảm dần**.
- **Dữ liệu đúng chỗ yếu** (vùng, tình huống mạng đang hỏng) giá trị hơn dữ liệu đều khắp; DAgger là dạng này nhưng chỉ hợp với mạng đã lái (báo cáo mục 4.1, 4.3).
- **Chất lượng hơn số lượng**: demo phải nhất quán. Thầy đổi chiến lược giữa các ván thì mạng học "trung bình" của nhiều cách và làm không giống cách nào.

Số tham khảo (không so trực tiếp được): bài báo ACT ~50 demo mỗi nhiệm vụ cảnh cố định; hướng dẫn LeRobot SO-100 ~50 ván; Soarm101_Mujoco 1 500 demo cho SmolVLA. Của mình: 500 mỗi vật, vật đặt ngẫu nhiên khắp vùng 12–42 cm.

Bằng chứng đã có (số ở báo cáo): hộp 200 → 500 demo (cùng tăng bước) 40 → 59 %; DAgger vòng 1 59 → 74 %; ghi lại demo bằng thầy mới hộp +18 ván; thêm 200 demo bóng + 5k bước thì bóng không đổi (chưa công bằng vì lr khởi động lại, ít bước).
→ **500 chưa chắc đủ cho bóng, nhưng chưa đo được.** Mục 7 đo bằng thí nghiệm có đối chứng.

---

## 5. ACT bóng: giả thuyết

Dữ kiện (báo cáo mục 7): bóng hỏng đều mọi khoảng cách, chủ yếu không kẹp được; 265 seed hộp đạt mà bóng hỏng ở cùng vị trí; đường học 97 → 118 → 111 → 129 còn đi lên ở 20k.

| Giả thuyết | Kiểm bằng | Chi phí |
|---|---|---|
| H1 Train chưa đủ | 17a: train thêm 20k bước, cùng dữ liệu | ~2 giờ L4 |
| H2 Thiếu demo bóng | 17c: thêm 500 demo bóng, cùng lịch, so với 17a | ~2 giờ L4 (chạy song song 17a) |
| H3 Kẹp bóng khó bắt chước (bóng lăn khi chạm, thầy có cách kẹp riêng cho bóng) | So điểm khép kẹp của ACT với thầy trên cùng seed (`diag/h3_radial.py`, hệ bán kính / tiếp tuyến) | Không tốn GPU. **Đã làm: ủng hộ một phần** (xem dưới, có đính chính) |
| H4 Nhịp đoán lại (20 action) chưa hợp với bóng | Chấm cùng checkpoint với `--n-action-steps 10` trên s200 bóng | ~30 phút L4 |

Thứ tự: kiểm rẻ trước (H3, H4), thí nghiệm có đối chứng (H1 so với H2) sau.

**Kết quả H3 (2026-12-01), đã sửa một lỗi phân tích của chính mình.** Cách làm: chạy thầy trên 44 seed bóng, đo lệch đầu kẹp − bóng lúc lệnh kẹp đầu tiên bằng đúng công thức của `eval_policy`, rồi so với ACT.

- **Lỗi đã mắc:** lần đầu mình tính độ lệch theo hệ thế giới (x, y) và kết luận "ACT khép lệch ~2 cm theo −y, bằng một bán kính bóng". Kết luận đó **sai**: độ lệch xoay theo hướng nhìn từ trục khớp 1 nên trung vị theo trục thế giới là hệ quả của hệ toạ độ. Phải tính trong hệ **bán kính / tiếp tuyến** quanh trục khớp 1. Bài học: khi thấy "lệch cùng một chiều", kiểm lại hệ toạ độ trước khi tin; thử đổi hệ rồi xem hiện tượng còn không.
- **Kết quả đã sửa** (số đầy đủ ở báo cáo mục 7.1): khép chính xác trong 10 mm so với mốc thầy thì đạt 78 %; lệch hơn 10 mm thì chỉ ~50 % và gần như phẳng tới 50 mm. Ván "kẹp được mà hỏng" sai **độ cao** (|dz| > 8 mm ở 51 % so với 23 % ở ván đạt). Không có lệch hệ thống một hướng.

**Chẩn đoán từng ván (2026-12-01, báo cáo mục 7.2–7.3).** Chạy lại ACT trên mọi seed hỏng (340 bóng, 122 hộp) với vết từng bước. Kết quả chính: tay **tới đúng vật** (chỉ 1 % không tới gần), nhưng **lần khép đầu hụt** (hai hàm không chạm vật); ACT rồi mở–khép lặp ~10 lần ở những nơi ngày càng xa vật. Vì demo chỉ có ván thầy thành công, ACT chưa học hành vi phục hồi sau khi hụt.

Hai điều học được về **cách debug**:

- **Giả thuyết hay có thể sai khi nhìn dữ liệu thô.** Mình đã đề xuất "lọc lệnh kẹp vì nó dao động quanh ngưỡng 0"; vết từng bước cho thấy lệnh bão hoà ±1, các lần mở–khép là quyết định thật. Ghi vết 8 ván chỉ tốn vài phút trên CPU và bác được một thí nghiệm mà mình định chạy trên GPU. **Nhìn vết trước, thí nghiệm sau.**
- **Nhóm lỗi do luật đặt là gợi ý, không phải nguyên nhân.** Nhóm "khép lệch ngang" chiếm 31 % lỗi bóng nhưng 71 % ván đạt cũng vượt ngưỡng của nhóm đó. Kiểm một nhóm lỗi bằng cách hỏi: ván đạt có đặc điểm đó không?
- **Ván hỏng không tái hiện 100 %:** 16,5 % ván bóng và 46 % ván hộp từng hỏng lại đạt khi chạy lại (GPU không tất định; CPU cho kết quả khác GPU). Dùng vết để thấy hành vi, không để kết luận về seed cụ thể.

**Hướng tiếp (đã bỏ giả thuyết lọc lệnh kẹp):**

1. **DAgger nhắm đúng thời điểm sau lần khép hụt đầu** (đã có `dagger.py --takeover after-miss --miss-wait 25`). **Đã thăm dò khả thi trên CPU (báo cáo mục 7.4):** 48 seed, 15 ván ACT khép hụt, thầy cứu được 14 (93 %), thầy làm nốt trung vị 118 bước; ước tính ~0,3 ván phục hồi mỗi ván chạy. **Kết quả (2026-12-02, báo cáo mục 7.5 và 7.8): trên s200 không thấy cải thiện bóng (134 so với 136) và hộp xấu đi (159 so với 177), nhưng chấm 774 bóng cho thấy CÓ cải thiện: 492 so với 434 (gốc) và 448 (17a).** Bài học lớn: **bộ s200 (200 seed) quá nhiễu để loại một hướng**: cùng checkpoint chấm lại lệch ±6 ván, còn kết luận "không giúp" trên s200 bị 774 lật ngược. Đừng bỏ một hướng chỉ vì s200; chấm 774 trước khi dừng. Bài học khác: một giả thuyết có thăm dò khả thi (thầy cứu 14/15) vẫn có thể không chuyển thành điểm sau khi train; luôn có nhánh đối chứng cùng lịch để thấy cả tác dụng phụ trên loại vật khác. Phép đo tiếp (mục 7.6 báo cáo): vật dời trước/sau lệnh khép đầu **không** phân biệt ván đạt với hỏng; chỉ bóng rơi khỏi bàn phân biệt (93 % so với 0 %), tức hậu quả của chuỗi hụt. Bài học: chỉ số mình đặt (trước lệnh khép) bỏ sót thứ người xem replay thấy (chạm trong lúc khép); nhận xét bằng mắt cần được chuyển thành phép đo trước khi coi là kết luận. Kế hoạch ban đầu: **việc cần GPU:** ghi khoảng 300 ván phục hồi có ảnh (~1 000 ván chạy), gộp vào demo v2, train tiếp 20k bước lr cosine với đối chứng (cùng điểm xuất phát, cùng lịch, không có ván phục hồi), chấm s200 bóng và hộp so với 136 (đối chứng 17a).
2. **Nhìn kỹ vài ván hỏng bằng replay:** đã dựng replay `act_v2_ball_miss` (ACT v2 ck 20k, bóng, seed 19 và 23, 300 bước, chạy trên CPU) trong Studio: Replay > Nguồn replay > "ACT v2 ck20k (bóng hỏng)". Cần xem seed 19 (khép ở 19,9 mm mà hai hàm không chạm vật: bóng lăn hay khép sai lúc?) khoảng bước 41–88, và seed 23 (khép cao 15 mm) khoảng bước 51–125.
3. Sửa mốc "khép đúng" cho hộp trước khi đọc nhóm lỗi hộp (mốc hiện là của bóng).

---

## 6. SmolVLA: quy trình debug

| Bước | Làm gì | Ở đâu | Đã làm? |
|---|---|---|---|
| 1 | Tái hiện ván hỏng, ghi replay | Máy nhà CPU (`diag/run_eval.py`) | Có (mục 2.2) |
| 2 | Đọc số từng ván: `close_err_mm` (lệch lúc khép), `grasp_steps`, `max_lift_mm` | File JSON và replay | Có |
| 3 | Thăm dò offline: thầy lái, hỏi mạng 10 action từ cùng ảnh, so với thầy theo từng phase | Viết script (kết quả đo trước đó ở báo cáo mục 5.1) | Chưa lặp lại |
| 4 | Chấm s200 với `--noise fixed` để có mốc so cặp | Colab, mục 17d | Chưa |
| 5 | Chỉ khi 1–4 rõ mới đổi dữ liệu / cách train | Colab | Chưa |

Đề nghị **tạm dừng train SmolVLA** (≈5 giờ L4 cho 30k bước, đắt nhất) cho tới khi có mốc s200 nhiễu cố định (bước 4) và câu trả lời về dữ liệu từ thí nghiệm ACT bóng (mục 7).
Tham chiếu hướng đi: Soarm101_Mujoco (thầy IK → demo → SmolVLA) imitation thuần chỉ 58,7 %, tăng nhờ nhiễu DART, ván phục hồi trong demo, tác vụ phụ khi train, IRL; LoRA không hiệu quả (giống mình).

---

## 7. Kế hoạch chạy trên L4 (thí nghiệm mục 17, 2026-12-01)

Notebook `learning/colab/so101_act_colab.ipynb`, mục 17. Trước khi chạy: mở notebook, chạy ô 1–3 và ô hàm dùng chung. Ô 3 tự `git pull` nhánh `my-work`, nên code mới có sẵn.

Bản tiết kiệm (còn 23,55 đơn vị): mỗi nhánh **20k bước**, chấm bóng s200 ở 10k và 20k, hộp s200 chỉ ở 20k (xem có quên hộp không), hai nhánh train **song song** trên cùng L4, bỏ 17d, **17f tự tắt máy** (`runtime.unassign()`) khi cả hai xong.

| Thứ tự | Ô | Việc | Ghi chú |
|---|---|---|---|
| 1 | 17a | ACT v2 ck 20k train thêm 20k bước, dữ liệu cũ (**đối chứng**) | |
| 1 | 17b | Ghi 500 demo bóng mới (seed 4000+), gộp thành 500 hộp + 1 000 bóng | Chạy cùng lúc 17a |
| 2 | 17c | Như 17a nhưng dữ liệu 1 000 bóng (**thử nghiệm**) | Tự chờ 17b |
| 3 | 17f | Tự tắt máy khi 17a và 17c xong hoặc lỗi | |
| bất kỳ | 17e | In điểm và so cặp seed với ACT v2 ck 20k | |
| sau | 17d | SmolVLA 30k s200 `--noise fixed` | Để lần sau |

Ước tính từ log cũ (ACT finetune ~23 phút / 5k bước khi chạy một mình; chấm s200 bóng ~18 phút, hộp ~10 phút): ~3,5–4,5 giờ, khoảng 8–10 đơn vị. Chưa đo cho lượt này.

Bảng ra quyết định:

| Kết quả | Kết luận | Bước tiếp |
|---|---|---|
| 17a hơn mốc (129) ≥ 10 ván bóng, 17c ≈ 17a | Thiếu **train**, không thiếu dữ liệu | Chọn checkpoint tốt nhất của 17a, chấm 774 |
| 17c hơn 17a ≥ 10 ván bóng | Thiếu **demo bóng** | Ghi thêm demo bóng, cân nhắc 1 500 |
| Cả hai ≈ mốc | Không phải số lượng | Kiểm H3 / H4 (mục 5), xem replay |
| Hộp tụt > 10 ván | Train thêm làm quên hộp | Giảm lr hoặc trộn lại tỉ lệ hộp |

Tiêu chí dừng để không đốt tiền: ở mốc 10k mà bóng s200 của **cả hai** nhánh thấp hơn 115 thì dừng (đang tụt rõ so với mốc 129).

**Kết quả (chạy 12:45 → 15:50 giờ Việt Nam, 2026-12-01, s200, mốc ACT v2 ck 20k: bóng 129, hộp 180):**

| Nhánh | Bóng ck 10k | Bóng ck 20k | Hộp ck 20k | Bóng so mốc (được / mất) |
|---|---:|---:|---:|---|
| 17a đối chứng (dữ liệu cũ) | 107 | **136** | 177 | 28 / 21 |
| 17c thử nghiệm (+500 demo bóng) | 115 | **132** | 173 | 29 / 26 |

Đọc kết quả:

1. **Cả hai nhánh chỉ nhích khỏi mốc +7 và +3 ván bóng**, đều dưới ngưỡng tin (≥ 8–10 ván). Số seed đổi kết quả mỗi lần rất lớn (21–29 được, 21–26 mất): đó chính là mức nhiễu.
2. **Thêm 500 demo bóng không giúp** (132 so với 136, chênh −4 là nhiễu). Hộp tụt nhẹ ở cả hai (177 và 173 so với 180); chưa đủ để kết luận quên hộp.
3. Rơi vào dòng "Cả hai ≈ mốc" của bảng quyết định: **nút thắt không phải số lượng** demo hay số bước train. Hướng tiếp: kiểm H3 (cách kẹp bóng, xem replay) và H4 (`--n-action-steps 10`), không ghi thêm demo bóng.
4. Ck 10k thấp ở cả hai nhánh (107, 115) do lr khởi động lại; ck cuối của lịch cosine mới đáng so.
6. **H4 (nhịp đoán lại) bị bác theo chiều giảm:** chấm ACT v2 ck 20k bóng s200 với `--n-action-steps` 20 (mặc định) / 10 / 5 = **129 / 92 / 62**. Nhìn ảnh thường hơn làm tệ đi rõ (−37 và −67 ván, xa ngoài nhiễu). Chưa thử chiều ngược (30–50), vì ACT chuỗi cũ từng tốt nhất ở 50 (xem báo cáo mục 4.1).
5. Chi phí thực tế: khoảng 3 giờ máy chạy (~7 đơn vị), thấp hơn ước tính 8–10.

---

## 8. Checklist trước khi bấm train

1. **Câu hỏi là gì?** Một câu: "X có làm bóng tăng không".
2. **Đối chứng là gì?** Cùng điểm xuất phát, cùng lịch lr, cùng số bước, chỉ khác một thứ.
3. **Đo bằng gì, ngưỡng bao nhiêu?** s200, 4 nhóm, chênh ≥ 10 ván mới tin.
4. **Rẻ hơn được không?** Phân tích file chấm có sẵn, xem replay, chạy CPU 1–3 ván trước.
5. **Dừng sớm khi nào?** Đặt ngưỡng cho checkpoint đầu tiên (xem "Đọc log khi train" trong [so_tay_ai.md](so_tay_ai.md)).
6. **Code đã push chưa?** Colab lấy code từ GitHub; sửa ở máy nhà phải push trước.
7. **Thống kê chuẩn hoá**: SmolVLA rất nhạy khi train tiếp trên dataset có thống kê khác. Kiểm bằng `learning/stats_tools.py check` trước khi chấm.
8. **Tắt máy**: đặt `runtime.unassign()` hoặc thủ công khi xong; Colab ngắt sau 24 giờ hoặc khi không hoạt động.
9. **Ghi lại**: lệnh, commit, đường dẫn kết quả; kết quả đưa vào báo cáo, cách làm đưa vào sổ tay.

---

## 9. Việc còn mở

- Kiểm H4 chiều ngược (`--n-action-steps` 30 và 50, ~12 phút mỗi lượt trên T4), so với 129.
- Dựng DAgger "sau lần khép hụt đầu" (xem mục 5) và chạy thử quy mô nhỏ; nhìn replay vài ván hỏng (seed 19, 23).
- Viết lại script thăm dò offline (bước 3 mục 6).
- Khoảng 24 file optimizer của ACT cũ (~17 GB) chưa dọn, chờ xác nhận không cần train tiếp các run đó.
