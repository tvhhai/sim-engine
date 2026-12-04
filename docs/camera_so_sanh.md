# So sánh hai góc camera `rear` (A cũ, B mới)

Bắt đầu 2026-12-04. Mục tiêu: biết góc B có giúp SmolVLA / ACT gắp tốt hơn góc A không, **mà không làm lẫn dữ liệu** của hai góc. Trạng thái: **đã dựng khung, chưa ghi dữ liệu, chưa train** (Colab hết máy giờ cao điểm).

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
Không có dòng nào trong số đo thể hiện góc B tốt hơn về chất lượng gắp: phải đo bằng train + chấm (mục 4).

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
- **Seed và bộ chấm:** 774 seed chuẩn, validation 2500-2999, s200 (2500-2699), bố cục chấm hai vật 9000-9009, bố cục ghi hai vật 8000-8024 ở bộ cũ, 8000-8199 ở kế hoạch mới, seed ghi một vật 3000+k bước 10.
- **Cấu hình train:** `smolvla_rear_unfrozen.yaml`, `act_*.yaml`.
- **Hàm Colab:** `learning/colab/colab_common.py` (`Ctx(variant)`: `bg`, `unzip`, `merge`, `upload`, `record_parts`, `train`, `ev`). Notebook góc B: `learning/colab/so101_cam_b_colab.ipynb`.
- **Camera `wrist`:** không đổi giữa hai góc.

## 4. Kế hoạch bàn giao cho agent (04/12/2026)

**Mục tiêu ACT** là đo ảnh hưởng của góc camera tới khả năng gắp một vật. **Mục tiêu SmolVLA** là đo cả khả năng đổi vật theo lệnh trên cùng một cảnh và khả năng đưa vật đó vào bát. Góc B hiện mới có số đo hình ảnh ở mục 1.

### 4.1 Chuẩn bị dữ liệu và bộ chấm

1. Dùng cùng thầy `ScriptedPolicyFinal`, seed và camera `rear,wrist` cho cả hai góc. Ghi B với `SIM_REAR_CAM=b`. Xem vài video đầu, cả cảnh ở biên, rồi đối chiếu ảnh rear, ảnh wrist, câu lệnh và vật thầy thực sự đưa vào bát trước khi ghi cả bộ.
2. Ghi **500 hộp + 500 bóng một vật** cho cả ACT và SmolVLA. Riêng SmolVLA ghi thêm **200 bố cục × 2 lệnh** (seed 8000–8199). Bộ ghi bỏ từng ván hỏng, nên kiểm `record_log.json` từng phần, đếm số bố cục đủ cặp và bổ sung cặp thiếu bằng seed train mới. Ghi số ván và số khung theo tác vụ. 400 ván là khoảng 29% số ván trộn, tỷ lệ khung thực tế có thể khác.
3. Giữ 9000–9009 × 2 lệnh để chấm nhanh như lần cũ. Chốt riêng **50 bố cục mới × 2 lệnh** để xác nhận sau khi chọn checkpoint, lưu danh sách seed trước khi train. Phủ cả cảnh hai vật gần nhau và cách xa nhau. Khoảng cách trung vị giữa hai vật ở 10 cảnh chấm nhanh là 45,6 cm, so với 31,9 cm ở 200 cảnh train. Bộ hai vật hiện chỉ lấy vật trong bán kính 35 cm.

### 4.2 ACT trên một vật

- Train từ đầu cả A và B với `act_scratch.yaml`, batch 32, LR 3e-5, cùng seed train. Dùng lại dataset A sẵn có. ACT v2 cũ đạt 652/774 hộp và 434/774 bóng sau nhiều vòng fine-tune, chỉ dùng làm mốc lịch sử.
- Lưu mỗi 5k, chấm xen ở **5k, 10k, 20k, tối đa 30k**. Dùng s200 (2500–2699) cho mỗi vật, chọn theo trung bình tỷ lệ đạt bốn nhóm hộp gần, hộp xa, bóng gần, bóng xa (xa từ 37 cm). Chấm cuối checkpoint đã chọn của mỗi góc trên **774 seed mỗi vật**, báo số seed mới đạt và mới hỏng. Nếu hai góc sát nhau, lặp với seed train khác trước khi kết luận. Bốn lần train ACT cùng dữ liệu từng dao động khoảng ±18 ván bóng và ±20 ván hộp.
- Nếu bóng hay tuột sau khi khép, xem replay và số bước giữ vật. Trên góc A, train thêm 20k đạt 448/774 bóng, thêm 500 demo thường đạt 450, thêm 180 ván thầy tiếp quản đạt 492. Nếu B tái hiện lỗi này, thử thu phục hồi từ chính ACT B sau khi hoàn tất phép so A/B. [Đối chứng ACT, mục 7.8–7.10](bao_cao_ai_2026-12-01.md)

### 4.3 SmolVLA trên hai vật

- Fine-tune B từ `lerobot/smolvla_base` với `smolvla_rear_unfrozen.yaml`, batch 16, L4. Đặt **một lịch LR dài 20k**, lưu ở 2,5k và 5k, chấm cả hai mốc trước khi cấp thêm giờ GPU. Nếu tiếp tục, khôi phục cả optimizer, scheduler và bước train. Khi mở nhánh fine-tune với dataset mới, kiểm thống kê chuẩn hoá và chấm checkpoint ở bước 0. Thay thống kê từng làm điểm hộp tụt từ 73/100 xuống 46/100 ngay trước bước cập nhật đầu tiên. [Phép thử chuẩn hoá, mục 5.2](bao_cao_ai_2026-12-01.md)
- Chấm hai lệnh từ cùng bố cục với `n_action_steps=10`. Báo **số bố cục mà cả hai lệnh đều chọn đúng**, kết quả từng lệnh, số lượt đưa đúng vật vào bát và số lượt vật sai vào bát. Dùng probe ghi khoảng lệch lúc khép, số bước hai hàm chạm vật và độ nâng khi cần phân biệt lỗi chọn với lỗi gắp. `chosen` chỉ cho biết vật gần đầu kẹp nhất theo XY lúc khép. Góc A cũ đạt 1/20 ở 5k, 0/20 ở 15k và 20k. Tại 20k, 10/20 lượt chọn đúng nhưng **0/10 bố cục đổi vật theo lệnh**. [Kết quả hai vật và phép thử tiếp quản](giai_doan_lenh_chu.md)

| Quan sát ở 2,5k → 5k | Việc tiếp theo |
|---|---|
| Thêm bố cục mới đúng cả hai lệnh, hoặc khép sát hơn và giữ vật lâu hơn qua nhiều cảnh | Tiếp tới 10k rồi chấm lại cùng bộ. Chỉ đi tới 20k khi còn tiến bộ. Xác nhận mốc đã chọn trên 50 bố cục riêng. |
| Đổi lệnh đúng ở cảnh train nhưng sai ở cảnh mới | Xem độ phủ bố cục và tỷ lệ khung hai vật trong batch. Thử thay một yếu tố mỗi lần. Trước khi tăng lên 800 ván, so 100 với 200 bố cục từ bộ đã ghi, cùng số bước, cùng lịch LR và tỷ lệ lấy mẫu hai vật. |
| Chọn đúng nhưng khép hụt hoặc làm rơi | Chấm đối chứng một vật và chạy probe thầy tiếp quản lúc khép. Trên hai bố cục train cũ, model tự lái đạt 0/4, thầy tiếp quản cứu được 4/4. Dùng replay để quyết định cần demo cho động tác nào. |
| Cả cảnh train lẫn cảnh mới đều chưa phân biệt hai lệnh | Kiểm video, nhãn lệnh, ánh xạ camera và số cặp thực sự đi vào batch trước khi tăng số bước. |

Chỉ chạy SmolVLA A đối chứng khi B cho tín hiệu đáng xác nhận và cần kết luận về góc camera. Khi đó dùng cùng 200 bố cục train, cùng mô hình gốc, lịch LR và bộ chấm cho cả hai góc. Kết quả A cũ dùng 25 bố cục train.

### 4.4 Trước khi chạy Colab

Notebook `learning/colab/so101_cam_b_colab.ipynb` hiện xếp các lượt chấm ACT sau toàn bộ 30k bước và đặt lịch LR SmolVLA kết thúc ở 5k. **Agent triển khai cần chỉnh hai ô này trước khi chạy**, để có thể tạm dừng chấm và nối lại đúng lịch ở các mốc trên. Chấm cả checkpoint SmolVLA 2,5k. Sau mỗi mốc ghi vào báo cáo góc camera, phiên bản dữ liệu, seed, checkpoint, thời gian GPU, đường dẫn JSON, số liệu và quyết định tiếp tục hoặc dừng.

### 4.5 Đã chỉnh notebook theo mục 4.4 (2026-12-04 tối)

`learning/colab/so101_cam_b_colab.ipynb` (26 ô) giờ làm đúng các điểm trên; mọi script bash sinh ra đã qua `bash -n`, **chưa chạy trên Colab**:

- **Chấm ACT xen kẽ, tách việc riêng cho từng mốc:** `act_ev_<góc>_<mốc>` tự chờ checkpoint 5k / 10k / 20k / 30k rồi chấm hộp + bóng s200, nên dừng và nối lại ở mốc nào cũng được (trước đây chấm sau toàn bộ 30k bước). ACT cả hai góc cùng `--seed=1000`. Ô cuối mục 5 chấm 774 seed cho mốc đã chọn (`CHOSEN`).
- **SmolVLA một lịch LR 20k:** `--steps=20000 --policy.scheduler_decay_steps=20000 --save_freq=2500`; việc `tr_two` **tự dừng sau khi lưu đủ checkpoint 5k** (cổng kiểm model + training_state) trừ khi có `/content/go_on_20k`; chấm 2,5k và 5k sau khi dừng (train + chấm SmolVLA cùng lúc từng tràn bộ nhớ L4). Đi tiếp: tạo `/content/go_on_20k` rồi chạy lại ô train; `--resume=true` khôi phục optimizer, scheduler và bước train.
- **Dữ liệu và bộ chấm (mục 4 của notebook):** báo cáo số ván / khung theo lệnh, đếm bố cục đủ cặp từ `record_log.json`, bổ sung cặp thiếu bằng seed 8200+, **lưu danh sách seed chấm trước khi train** (`cam_b/eval/eval_seeds.json`), và có ô xem demo để đối chiếu ảnh rear / wrist, lệnh, vật vào bát (làm trên một phần nhỏ trước khi ghi cả bộ).
- **Bộ chấm hai vật (đã đo bằng `two_objects.layout_for_seed`):** khoảng cách hai vật (cm), trung vị / p25 / p75 — train 8000-8199: 31,9 / 21,1 / 43,0 (72 bố cục < 25 cm, 25 bố cục > 50 cm); **chấm nhanh 9000-9009: 45,6 / 37,7 / 50,2 (chỉ 1/10 bố cục < 25 cm: lệch xa, không dùng một mình để chọn mốc)**; **xác nhận 9100-9149 (50 bố cục): 29,1 / 20,8 / 39,1** (22 bố cục < 25 cm, 4 > 50 cm), phủ cả gần lẫn xa, giống phân bố train. Chọn 9100-9149 làm bộ xác nhận. Bộ ghi vẫn giới hạn vật trong bán kính 35 cm quanh trục khớp 1 (`max_r`), nên cảnh hai vật ở sát biên 40-45 cm chưa có trong cả train lẫn chấm.
- **Ghi mốc:** `log_milestone(...)` ghi một dòng JSON (góc, phiên bản dữ liệu, seed, checkpoint, giờ GPU, đường dẫn JSON, số liệu, quyết định) vào `cam_b/report/milestones.jsonl`; sau đó điền bảng mục 5 và cập nhật file này.
- **Thống kê chuẩn hoá:** SmolVLA B fine-tune từ `smolvla_base` nên không có thống kê cũ để giữ; kiểm ở bước 0 chỉ áp dụng khi mở nhánh fine-tune từ checkpoint của chính mình sang dataset mới (`stats_tools.py`).

### 4.6 Kiểm demo góc B trước khi thuê GPU (2026-12-04, CPU, máy nhà)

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
- Chưa so ảnh ghép cạnh nhau góc A với góc B ở cùng bố cục; muốn thì chạy script với `SIM_REAR_CAM=a`.

### 4.7 Điều chỉnh hướng (2026-12-05): tập trung góc B, so với góc A sau

Quyết định của người dùng: **không train lại ACT góc A**. Kết quả góc A đã có (ACT v2: hộp 652/774 = 84,2 %, bóng 434/774 = 56,1 %; SmolVLA hai vật 0-1/20) dùng làm **mốc tham chiếu**, nên mục 4.2 chỉ chạy góc B; ô ACT A trong notebook để `RUN_A = False` (bật khi cần so cùng công thức).
Hệ quả khi đọc kết quả: ACT B là một lần train từ đầu trên 1 000 demo thầy Final, còn ACT v2 của A là chuỗi nhiều vòng, nên **chênh lệch B so với A chưa thể quy hoàn toàn cho góc camera**. Hướng làm B theo công thức tốt nhất của A: (1) train từ đầu 30k trên demo thầy Final (mục 4.2); (2) nếu hộp / bóng tiến gần mốc A thì thêm ván phục hồi (thầy tiếp quản sau lần khép hụt, nâng bóng 434 → khoảng 491 ở góc A) và fine-tune theo `act_finetune.yaml`; (3) chỉ khi cần kết luận "góc nào tốt hơn" mới train ACT A cùng công thức (`RUN_A = True`, ≈ 1,8 giờ L4).
Ghi demo góc B làm ở máy nhà (`learning/record_cam_local.py`), rồi tải zip lên `cam_b/datasets/`.

## 5. Trạng thái và việc dở

- [x] Camera B trong MJCF, `SIM_REAR_CAM`, `camera_variants.py`, test (`tests/test_camera_variants.py`), Studio (màu camera B, Lab giữ mặc định góc A).
- [x] Notebook `so101_cam_b_colab.ipynb` + `colab_common.py` (đã kiểm cú pháp Python / bash, chưa chạy trên Colab).
- [x] Cập nhật notebook và bộ chấm theo mục 4.4 (mục 4.5): chấm ACT xen kẽ, LR SmolVLA 20k dừng ở 5k, kiểm demo, bộ xác nhận 9100-9149, `log_milestone`; chưa chạy trên Colab.
- [ ] Ghi demo góc B: 500 hộp + 500 bóng + 400 ván hai vật (CPU).
- [ ] ACT từ đầu **góc B**, mốc 5k / 10k / 20k / 30k, chấm s200 (ACT A không train lại, dùng mốc cũ, xem 4.7).
- [ ] SmolVLA B trên L4, chấm 2,5k và 5k, áp dụng bảng quyết định mục 4.3.
- [ ] Điền bảng so sánh bên dưới.

### Bảng so sánh (điền khi có kết quả)

| Chỉ số | Góc A | Góc B |
|---|---|---|
| SmolVLA hai vật, 20 lượt: đạt | 5k: 1/20 · 15k: 0/20 · 20k: 0/20 | 5k: ? |
| Chọn đúng vật theo lệnh | 5k: 10/20 | ? |
| Pair probe: model tự lái / thầy tiếp quản (4 ván) | 0/4 / 4/4 | ? |
| ACT từ đầu, điểm cân bằng s200 @ 5k / 10k / 20k / 30k | ? (cần train lại từ đầu) | ? |
| Thời gian train SmolVLA 5k bước (L4) | ≈1,4 giờ | ? |

## 6. Việc chung đã có thể xảy ra ngoài kế hoạch

- Commit `f199cf1` đã đổi `rearcam` sang góc mới trước khi tách hai góc; commit tách này **trả `rearcam` về góc A** và đưa góc mới sang `rearcam_b`, nên mọi dataset / checkpoint cũ vẫn đúng với mặc định.
- Cũng ngày 2026-12-04: dọn 11 commit có dòng `Co-Authored-By` (viết lại lịch sử `my-work`, bản sao lưu: nhánh `backup/before-clean-coauthor` ở máy), thêm hook `tools/git-hooks/` chặn lúc commit và lúc push; cài bằng `sh tools/install_git_hooks.sh`. Ai đang giữ bản clone cũ phải `git fetch` rồi rebase / reset lên `origin/my-work`.
- Thư mục `static/studio` được build lại sau khi sửa `CameraMarker.tsx` / `SceneView.tsx`.
