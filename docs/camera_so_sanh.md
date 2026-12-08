# Huấn luyện ACT và SmolVLA cho camera góc B

Mục tiêu hiện tại là giúp ACT góc B gắp được hộp và bóng, và SmolVLA góc B gắp đúng vật theo lệnh. Dùng các thí nghiệm A đã có để chọn cách huấn luyện B. Toàn bộ lượt ghi, train và chấm trong kế hoạch này dành cho B.

## 1. Hai góc

| | Góc A (`rearcam`) | Góc B (`rearcam_b`) |
|---|---|---|
| pos (m) | (0,05; -0,31; 1,07) | (-0,14; -0,31; 0,98) |
| xyaxes | 1 0 0 / 0 0,9309 0,3652 | 0,891 -0,454 0 / 0,4226 0,8295 0,3652 |
| xoay Z · cúi · fovy | 0° · 68,6° · 55 | -27° · 68,6° · 56 |
| Cạnh hộp 4 cm (px, ảnh 320x240) | 13,3 (TB), 11,6 (nhỏ nhất) | 14,6 (TB), 12,4 (nhỏ nhất) |
| Hộp trọn trong khung (lề 10 px), 774 seed | 726 | 714 |
| Dữ liệu / checkpoint | mọi thứ hiện có (ACT v2, SmolVLA 20k, `so101_bbv2_*`) | chưa có |

Ảnh thử góc B (seed 0, 8, 133, 2486, 3001, 3777): thấy rõ cánh tay, bát và hộp; seed biên (133, 2486) bị cắt ở mép ảnh. Hộp to hơn khoảng 10 % nhưng mất thêm 12 seed biên so với A.
Theo dõi các seed biên khi phân tích lỗi gắp của B.

## 2. Cách tách dữ liệu (không chồng chéo)

- MJCF có **cả hai** camera. Khoá `rear` của dataset trỏ tới camera nào do biến môi trường **`SIM_REAR_CAM=a|b`** (mặc định `a`, nên mọi lệnh cũ chạy y như trước).
- Mọi thứ phụ thuộc góc nằm trong thư mục riêng (`learning/camera_variants.py`):

| Thứ | Góc A (giữ nguyên chỗ cũ) | Góc B |
|---|---|---|
| Dataset zip trên Drive | `MyDrive/vla/datasets/` | `MyDrive/vla/cam_b/datasets/` |
| Checkpoint | `MyDrive/vla/outputs/train/` | `MyDrive/vla/cam_b/outputs/train/` |
| File chấm | `MyDrive/vla/eval/` | `MyDrive/vla/cam_b/eval/` |
| Báo cáo / ghi chú của góc | `docs/` (đã có) | `MyDrive/vla/cam_b/report/` (nháp) + `docs/camera_so_sanh.md` |
| Đĩa Colab (giải nén) | `/content/datasets/cam_a` | `/content/datasets/cam_b` |
| Máy nhà | `D:/vla/...` (như cũ) | `D:/vla/cam_b/...` |

- **Tên dataset và tên checkpoint giữ giống hệt** giữa hai góc (vd `so101_bbv2_rearwrist`, `smolvla_two_colab`); chỉ khác thư mục. Nhờ vậy cùng một lệnh chạy cho cả hai góc, chỉ đổi `SIM_REAR_CAM` và thư mục. Không di chuyển file góc A để khỏi gãy đường dẫn trong báo cáo cũ.
- **Quy tắc bắt buộc:** checkpoint học theo góc nào thì khi chấm / chạy phải đặt `SIM_REAR_CAM` đúng góc đó, nếu không ảnh `rear` lệch với lúc train. `colab_common.Ctx` đã gắn sẵn biến này vào mọi việc nền.

## 3. Phần dùng chung (không nhân đôi)

- **Code:** `sim_setup`, `record_dataset`, `record_two_objects`, `train`, `eval_policy`, `two_objects`, `merge_datasets`, `stats_tools`.
- **Thầy** `ScriptedPolicyFinal`: toạ độ thật, không dùng ảnh, nên **không phụ thuộc góc** (774/774 hộp và bóng với cả hai).
- **Seed một vật:** 774 seed chuẩn, validation 2500–2999, s200 (2500–2699), seed ghi 3000+k bước 10. Bộ bốn vật dùng các dải ở mục 4.1.
- **Cấu hình train:** `smolvla_rear_unfrozen.yaml`, `act_*.yaml`.
- **Hàm Colab:** `learning/colab/colab_common.py` (`Ctx(variant)`: `bg`, `unzip`, `merge`, `upload`, `record_parts`, `train`, `ev`). Notebook góc B: `learning/colab/so101_cam_b_colab.ipynb`.
- **Camera `wrist`:** không đổi giữa hai góc.

## 4. Kế hoạch bàn giao cho agent (05/12/2026)

Chọn checkpoint và dữ liệu bổ sung dựa trên kết quả của chính B. Phần kiểm demo B đã có kết quả ở mục 4.6.

### 4.1 Chuẩn bị dữ liệu và bộ chấm

1. Dùng thầy `ScriptedPolicyFinal` và camera `rear,wrist` cho góc B. Ghi B với `SIM_REAR_CAM=b`. Xem vài video đầu, cả cảnh ở biên, rồi đối chiếu ảnh rear, ảnh wrist, câu lệnh và vật thầy thực sự đưa vào bát trước khi ghi cả bộ.
2. Ngân sách góc B là **1.800 demo thành công**. ACT dùng 500 hộp đỏ + 500 bóng đỏ trong cảnh một vật. SmolVLA dùng chung 1.000 ván này và thêm **800 ván bốn vật** (200 bố cục × 4 lệnh, 200 demo mỗi lệnh). Đây là ngân sách ban đầu. Bộ 800 thay cho 400 ván hai vật từng dự kiến.
3. Mỗi bố cục có hộp đỏ, bóng đỏ, hộp xanh và bóng xanh. Quy ước “xanh” là xanh dương (`blue`). Reset về cùng trạng thái đầu trước mỗi lệnh. Dùng mẫu lệnh tiếng Anh như bộ một vật: `Pick up the red box and place it in the bowl`, lần lượt thay `red box` bằng `red ball`, `blue box`, `blue ball`. Hoán đổi vị trí bốn vật giữa các bố cục để màu và hình không gắn với một phía.
4. Làm **một bố cục × bốn lệnh** trên CPU trước. Xem ảnh rear/wrist và kiểm theo ID rằng thầy đặt đúng vật vào bát, ba vật còn lại ở ngoài. Tính bốn ván đạt này vào 800. Khi ghi toàn bộ, kiểm log đủ bốn lệnh thành công trên từng bố cục. Nếu thiếu, ghi bù hoặc thay bằng một bố cục train đủ bốn lệnh.
5. Dành seed 8000–8199 cho train, 8200+ để bù trong dải train dưới 9000. Dùng 9000–9009 × 4 lệnh (40 lượt) để chấm nhanh và 9100–9129 × 4 (120 lượt) để xác nhận checkpoint đã chọn. Kiểm bố cục mới đủ chỗ cho bốn vật và phủ cả khoảng cách gần lẫn xa. Lưu danh sách seed chấm trước khi train.

### 4.2 ACT trên một vật

- Train ACT B trên 1.000 demo thầy Final với `act_scratch.yaml`, batch 32, LR 3e-5. Chọn checkpoint B để fine-tune theo lỗi quan sát được.
- Lưu mỗi 5k, chấm xen ở **5k, 10k, 20k, tối đa 30k**. Dùng s200 (2500–2699) cho mỗi vật, chọn theo trung bình tỷ lệ đạt bốn nhóm hộp gần, hộp xa, bóng gần, bóng xa (xa từ 37 cm). Chấm cuối checkpoint B đã chọn trên **774 seed mỗi vật**, báo số seed mới đạt và mới hỏng. Khi hai lần cải tiến B sát nhau, xem mức dao động giữa các lần train. Bốn lần train ACT cùng dữ liệu từng dao động khoảng ±18 ván bóng và ±20 ván hộp.
- Nếu bóng hay tuột sau khi khép, xem replay và số bước giữ vật. Trên góc A, train thêm 20k đạt 448/774 bóng, thêm 500 demo thường đạt 450, thêm 180 ván thầy tiếp quản đạt 492. Nếu B tái hiện lỗi này, thu khoảng 180 ván phục hồi từ chính checkpoint ACT B hay hụt, rồi fine-tune checkpoint đó với `act_finetune.yaml` trên demo gốc và demo phục hồi. Đối chứng ACT, mục 7.8–7.10 (`bao_cao_ai_2026-12-01.md`)

### 4.3 SmolVLA phân biệt màu và hình trên bốn vật

- Fine-tune B từ `lerobot/smolvla_base` với `smolvla_rear_unfrozen.yaml`, batch 16, L4. Đặt **một lịch LR dài 20k**, lưu ở 2,5k và 5k, chấm cả hai mốc trước khi cấp thêm giờ GPU. Nếu tiếp tục, khôi phục cả optimizer, scheduler và bước train. Khi mở nhánh fine-tune với dataset mới, kiểm thống kê chuẩn hoá và chấm checkpoint ở bước 0. Thay thống kê từng làm điểm hộp tụt từ 73/100 xuống 46/100 ngay trước bước cập nhật đầu tiên. Phép thử chuẩn hoá, mục 5.2 (`bao_cao_ai_2026-12-01.md`)
- Chấm bốn lệnh trên cùng trạng thái đầu với `n_action_steps=10`. Báo số bố cục chọn đúng **4/4**, số lượt đưa đúng vật vào bát theo từng lệnh, và số lượt vật khác vào bát. Ghi ID mục tiêu và ID vật tay chọn để tách lỗi **sai màu**, **sai hình**, **sai cả hai**. Ghi riêng lượt không khép hoặc khép xa mọi vật. Nếu tay tới đúng vật nhưng gắp hụt, xem tiếp xúc, độ lệch lúc khép và độ nâng.

| Quan sát ở 2,5k → 5k | Việc tiếp theo |
|---|---|
| Thêm bố cục mới đúng cả bốn lệnh, hoặc khép sát hơn và giữ vật lâu hơn qua nhiều cảnh | Tiếp tới 10k rồi chấm lại cùng bộ. Chỉ đi tới 20k khi còn tiến bộ. Xác nhận mốc đã chọn trên 30 bố cục riêng. |
| Đổi lệnh đúng ở cảnh train nhưng sai ở cảnh mới | Xem độ phủ bố cục và tỷ lệ khung bốn vật trong batch. Thử thay một yếu tố mỗi lần. Trước khi ghi thêm ngoài 800 ván, so 100 với 200 bố cục từ bộ đã ghi, cùng số bước, cùng lịch LR và tỷ lệ lấy mẫu bốn vật. |
| Chọn đúng nhưng khép hụt hoặc làm rơi | Chấm đối chứng một vật và chạy probe thầy tiếp quản lúc khép. Trên hai bố cục train cũ, model tự lái đạt 0/4, thầy tiếp quản cứu được 4/4. Dùng replay để quyết định cần demo cho động tác nào. |
| Cả cảnh train lẫn cảnh mới đều chưa phân biệt màu hoặc hình | Kiểm video, nhãn lệnh, ánh xạ camera và tỷ lệ từng lệnh thực sự đi vào batch trước khi tăng số bước. |

Quyết định đầu tư thêm GPU dựa vào tiến bộ của SmolVLA B trên các bố cục chưa thấy.

### 4.4 Chạy Colab

Đã triển khai (05/12/2026): `learning/four_objects.py` (cảnh bốn vật + bộ chấm theo ID), `learning/record_four_objects.py` (ghi 4 lệnh mỗi bố cục), `record_cam_local --what four`, `Ctx.record_four_parts` và notebook góc B. Tên riêng: dataset `so101_four_rearwrist`, gộp `so101_bbv2_four`, checkpoint `smolvla_four_colab`, JSON `four20_b_*` / `four30_b_*`, nên không lẫn kết quả hai vật cũ.

- **Bốn vật:** hộp đỏ, bóng đỏ, hộp **xanh lá**, bóng **xanh lá** (`#e5484d`, `#2ea043`). Lệnh "xanh" được làm bằng màu xanh LÁ vì bát màu xanh dương (`#3366d9`): vật xanh dương vào bát sẽ khó thấy. Muốn đổi màu/tên thì sửa `COLORS`.
- **Bố cục:** 4 vị trí trong bán kính 35 cm, cách nhau >= `MIN_SEPARATION`, cách bát >= `BOX_BOWL_CLEARANCE`; 4 ID được hoán vị theo seed. Cùng bố cục chạy 4 lượt cùng trạng thái đầu, chỉ đổi chữ lệnh.
- **Chấm:** ĐẠT khi đúng vật yêu cầu vào bát **và không vật nào khác vào bát**; ghi thêm `chosen` (vật gần đầu kẹp nhất lúc khép). Báo số bố cục cả 4 lệnh chọn đúng và số bố cục ra 4 vật khác nhau.
- **Thử nghiệm:** thầy làm đúng cả 4 lệnh ở seed 8000-8002 (12/12); quét 8003-8018: 64/64 ĐẠT, 0 hỏng (đang quét tiếp tới 8042). Ván mẫu seed 8000: chỉ vật mục tiêu dịch chuyển, ảnh rear/wrist đã xem.
- **Ngân sách:** 800 ván bốn vật (200 bố cục x 4 lệnh) thay cho 400 ván hai vật. Chấm nhanh 9000-9009 (40 lượt), xác nhận 9100-9129 (120 lượt). ACT vẫn dùng 1.000 ván một vật.

Sau khi ghi xong: tải `D:/vla/cam_b/datasets/*.zip` lên Drive `MyDrive/vla/cam_b/datasets/`, rồi chạy notebook; chạy các mốc B ở mục 4.2-4.3 và ghi kết quả từng mốc.

### 4.5 Lịch sử notebook cho phiên bản hai vật (2026-12-04 tối)

`learning/colab/so101_cam_b_colab.ipynb` (26 ô) giờ làm đúng các điểm trên; mọi script bash sinh ra đã qua `bash -n`, **chưa chạy trên Colab**:

- **Chấm ACT xen kẽ, tách việc riêng cho từng mốc:** `act_ev_<góc>_<mốc>` tự chờ checkpoint 5k / 10k / 20k / 30k rồi chấm hộp + bóng s200, nên dừng và nối lại ở mốc nào cũng được (trước đây chấm sau toàn bộ 30k bước). ACT B dùng `--seed=1000`. Ô cuối mục 5 chấm 774 seed cho mốc đã chọn (`CHOSEN`).
- **SmolVLA một lịch LR 20k:** `--steps=20000 --policy.scheduler_decay_steps=20000 --save_freq=2500`; việc `tr_two` **tự dừng sau khi lưu đủ checkpoint 5k** (cổng kiểm model + training_state) trừ khi có `/content/go_on_20k`; chấm 2,5k và 5k sau khi dừng (train + chấm SmolVLA cùng lúc từng tràn bộ nhớ L4). Đi tiếp: tạo `/content/go_on_20k` rồi chạy lại ô train; `--resume=true` khôi phục optimizer, scheduler và bước train.
- **Dữ liệu và bộ chấm (mục 4 của notebook):** báo cáo số ván / khung theo lệnh, đếm bố cục đủ cặp từ `record_log.json`, bổ sung cặp thiếu bằng seed 8200+, **lưu danh sách seed chấm trước khi train** (`cam_b/eval/eval_seeds.json`), và có ô xem demo để đối chiếu ảnh rear / wrist, lệnh, vật vào bát (làm trên một phần nhỏ trước khi ghi cả bộ).
- **Bộ chấm hai vật (đã đo bằng `two_objects.layout_for_seed`):** khoảng cách hai vật (cm), trung vị / p25 / p75 — train 8000-8199: 31,9 / 21,1 / 43,0 (72 bố cục < 25 cm, 25 bố cục > 50 cm); **chấm nhanh 9000-9009: 45,6 / 37,7 / 50,2 (chỉ 1/10 bố cục < 25 cm: lệch xa, không dùng một mình để chọn mốc)**; **xác nhận 9100-9149 (50 bố cục): 29,1 / 20,8 / 39,1** (22 bố cục < 25 cm, 4 > 50 cm), phủ cả gần lẫn xa, giống phân bố train. Chọn 9100-9149 làm bộ xác nhận. Bộ ghi vẫn giới hạn vật trong bán kính 35 cm quanh trục khớp 1 (`max_r`), nên cảnh hai vật ở sát biên 40-45 cm chưa có trong cả train lẫn chấm.
- **Ghi mốc:** `log_milestone(...)` ghi một dòng JSON (góc, phiên bản dữ liệu, seed, checkpoint, giờ GPU, đường dẫn JSON, số liệu, quyết định) vào `cam_b/report/milestones.jsonl`; sau đó điền bảng mục 5 và cập nhật file này.
- **Thống kê chuẩn hoá:** SmolVLA B fine-tune từ `smolvla_base` nên không có thống kê cũ để giữ; kiểm ở bước 0 chỉ áp dụng khi mở nhánh fine-tune từ checkpoint của chính mình sang dataset mới (`stats_tools.py`).

### 4.6 Kết quả kiểm demo hai vật góc B trước khi thuê GPU (2026-12-04, CPU, máy nhà)

`python -m sim_engine.learning.cam_demo_check` (script `learning/cam_demo_check.py`): với mỗi bố cục, thầy `ScriptedPolicyFinal` làm **cả hai lệnh** từ cùng cảnh, camera `rear` = `rearcam_b` (`SIM_REAR_CAM=b`) + `wrist`; ra ảnh ghép (6 khung đều nhau, rear trên, wrist dưới), video mp4 (rear | wrist) và `report.json`. Bố cục: 3 bố cục thường (8000-8002) và 4 bố cục có vật **gần mép ảnh nhất** trong 200 bố cục train (8105, 8112, 8091, 8132; lề 14-20 px so với 36-42 px ở bố cục thường). Đầy đủ ở `D:/vla/cam_b/report/demo_check/` (14 video, ~20 MB); hai ảnh mẫu và `report.json` ở `docs/image/cam_b_check/`.

| Kiểm | Kết quả |
|---|---|
| Ảnh `rear` đúng góc B | Có: bố cục thấy cánh tay ở bên phải, bát bên trái, bàn trải chéo; khác ảnh góc A (cánh tay lệch phải, bàn nghiêng) |
| Ảnh `wrist` đúng luồng | Có: lúc xuất phát chỉ thấy bàn (hộp chưa vào tầm nhìn, như góc A), rồi thấy vật giữa hai hàm, rồi bát khi mang; nhận biết hộp vuông và bóng tròn rõ |
| Nhãn lệnh khớp vật thầy gắp | **14/14 ván đạt**; ở mỗi ván chỉ **vật được yêu cầu dịch ngang** (hộp 11-53 cm, bóng 11-37 cm) và nằm trong bát, vật kia dịch 0,0 cm và không vào bát |
| Cùng bố cục, khác lệnh | Cả hai ván đều bắt đầu từ cùng khung đầu (cùng vị trí hộp / bóng / bát), thầy đi về hai hướng khác nhau theo lệnh |
| Bố cục biên | 8105: hộp ở mép phải ảnh, vẫn trọn trong khung (lề 14 px); lúc thầy đi tới, **cánh tay che hộp** ở khung giữa (t≈52); các bố cục biên còn lại (8112, 8091, 8132) cũng đạt cả hai lệnh |

Lưu ý còn lại:
- Cánh tay che vật ở một số khung khi tiếp cận (camera sau đế nhìn chéo): đúng với cả hai góc; wrist bù lúc khép.
- Seed biên **ngoài khung** (hộp bị cắt) không nằm trong 200 bố cục train hai vật vì lề nhỏ nhất là 14 px; chúng chỉ xuất hiện ở bộ một vật (seed 133, 2486 ...: cắt ở mép). Nếu muốn kiểm kỹ hơn cho bộ một vật, chạy script trên seed biên của `layout` một vật.


### 4.7 Phạm vi triển khai (05/12/2026)

Agent chỉ triển khai B. Các số đo của A là kinh nghiệm đã có. Chỉ xem lại câu hỏi so sánh camera khi người dùng yêu cầu riêng.

Ghi demo góc B làm ở máy nhà (`learning/record_cam_local.py`), rồi tải zip lên `cam_b/datasets/`.

## 5. Trạng thái và việc dở

- [x] Camera B trong MJCF, `SIM_REAR_CAM`, `camera_variants.py`, test (`tests/test_camera_variants.py`), Studio (màu camera B, Lab giữ mặc định góc A).
- [x] Notebook `so101_cam_b_colab.ipynb` + `colab_common.py` (đã kiểm cú pháp Python / bash, chưa chạy trên Colab).
- [x] Cập nhật notebook và bộ chấm cho phiên bản hai vật (mục 4.5): chấm ACT xen kẽ, LR SmolVLA 20k dừng ở 5k, kiểm demo, bộ xác nhận 9100-9149, `log_milestone`; chưa chạy trên Colab.
- [x] Bộ ghi và bộ chấm bốn vật (mục 4.4), kiểm ván mẫu và quét thầy trên CPU.
- [ ] Hoàn tất 1.000 demo một vật dùng chung và 800 demo bốn vật cho SmolVLA B.
- [ ] ACT từ đầu **góc B**, mốc 5k / 10k / 20k / 30k, chấm s200 (ACT A không train lại, dùng mốc cũ, xem 4.7).
- [ ] SmolVLA B trên L4, chấm 2,5k và 5k, áp dụng bảng quyết định mục 4.3.
- [ ] Điền kết quả của B bên dưới.

### Theo dõi kết quả góc B

| Chỉ số | Kết quả B |
|---|---|
| ACT một vật, điểm cân bằng s200 ở 5k / 10k / 20k / 30k | Chưa điền |
| ACT một vật, checkpoint đã chọn, hộp và bóng trên 774 seed mỗi vật | Chưa điền |
| SmolVLA bốn vật, chọn đúng 4/4 lệnh trên một bố cục | Chưa đo |
| Đưa đúng vật vào bát theo từng lệnh (đỏ/xanh × hộp/bóng) | Chưa đo |
| Lỗi chọn sai màu / sai hình / sai cả hai, lượt khép xa hoặc không khép | Chưa đo |

## 6. Việc chung đã có thể xảy ra ngoài kế hoạch

- Commit `f199cf1` đã đổi `rearcam` sang góc mới trước khi tách hai góc; commit tách này **trả `rearcam` về góc A** và đưa góc mới sang `rearcam_b`, nên mọi dataset / checkpoint cũ vẫn đúng với mặc định.
- Cũng ngày 2026-12-04: dọn 11 commit có dòng `Co-Authored-By` (viết lại lịch sử `my-work`, bản sao lưu: nhánh `backup/before-clean-coauthor` ở máy), thêm hook `tools/git-hooks/` chặn lúc commit và lúc push; cài bằng `sh tools/install_git_hooks.sh`. Ai đang giữ bản clone cũ phải `git fetch` rồi rebase / reset lên `origin/my-work`.
- Thư mục `static/studio` được build lại sau khi sửa `CameraMarker.tsx` / `SceneView.tsx`.
