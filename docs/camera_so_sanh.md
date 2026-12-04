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
- **Seed và bộ chấm:** 774 seed chuẩn, validation 2500-2999, s200 (2500-2699), bố cục chấm hai vật 9000-9009, bố cục ghi hai vật 8000-8024, seed ghi một vật 3000+k bước 10.
- **Cấu hình train:** `smolvla_rear_unfrozen.yaml`, `act_*.yaml`.
- **Hàm Colab:** `learning/colab/colab_common.py` (`Ctx(variant)`: `bg`, `unzip`, `merge`, `upload`, `record_parts`, `train`, `ev`). Notebook góc B: `learning/colab/so101_cam_b_colab.ipynb`.
- **Camera `wrist`:** không đổi giữa hai góc.

## 4. Kế hoạch so sánh (cập nhật 2026-12-04 tối)

**Hai mô hình, cả hai góc, cùng công thức:**

| | ACT | SmolVLA (lệnh chữ) |
|---|---|---|
| Dữ liệu | 1 000 ván một vật (500 hộp + 500 bóng), `rear,wrist` | 1 000 ván một vật + **400 ván hai vật** (200 bố cục x 2 lệnh) |
| Train | **từ đầu** (`act_scratch.yaml`, batch 32, lr 3e-5), 30k bước, lưu mỗi 5k | từ `smolvla_base`, batch 16, 5k bước trước (L4) |
| Mốc | **5k, 10k, 20k, 30k** (≈ 1,1 / 2,2 / 4,5 / 6,7 lượt qua 142k khung) | 5k (rồi 10k, 20k nếu có dấu hiệu) |
| Máy | T4 đủ (≈ 4,8 giờ / góc; L4 ≈ 1,8 giờ) | cần L4 (batch 16 ≈ 16,5 GB) |
| Chấm | s200 (2500-2699) hộp + bóng, điểm cân bằng 4 nhóm; 774 seed cho mốc tốt nhất | 20 lượt hai vật (9000-9009 x 2 lệnh) |

- **ACT cũng cần góc B**: ACT là mốc chuẩn của mọi thí nghiệm (hộp 84,2 %, bóng 56,1 % ở góc A), và lỗi chính (khép sai chỗ) cần so ở cả hai mô hình. ACT góc A phải **train lại từ đầu** trên đúng dữ liệu, vì ACT v2 cũ là chuỗi fine-tune nhiều vòng nên không so thẳng được với một lần train từ đầu của góc B.
- **Bao nhiêu ván là đủ cho các mốc ACT:** 1 000 ván một vật (142 385 khung). Bằng chứng từ góc A: đường cong phẳng từ ~180 ván phục hồi, thêm 500 ván bóng chỉ cải thiện ~450 ván / 774; train từ đầu 500 ván hộp 60k bước chỉ 59-67 %. Nên 1 000 ván là đủ để các mốc 5k-30k cho điểm đọc được và so được; không cần thêm cho phép thử này.
- **Hai vật: 50 ván là quá ít** (4,8 % dữ liệu, chỉ 25 bố cục khác nhau). Thực tế hay làm: (1) giữ các tác vụ **cân bằng** trong batch (không để một lệnh chiếm 95 %), (2) dữ liệu nhiều biến thể bố cục cho mỗi lệnh (hướng dẫn LeRobot nêu khoảng 50 ván cho mỗi biến thể), (3) huấn luyện từng giai đoạn: học kỹ năng gắp trên dữ liệu một vật rồi fine-tune thêm dữ liệu hai vật có lệnh, hoặc trộn cả hai từ đầu nhưng lấy mẫu lại phần hiếm. Ở đây chọn **200 bố cục = 400 ván (≈ 29 % của 1 400)**, trộn cùng dữ liệu một vật; nếu 5k chưa đọc được lệnh thì thử lấy mẫu lại (x2-x3) phần hai vật hoặc fine-tune tiếp từ checkpoint 5k chỉ trên hai vật.
- Phép so sánh hai vật **chỉ có thể công bằng khi góc A cũng có 400 ván hai vật**; nếu B ra kết quả đọc được lệnh trước thì ghi 400 ván hai vật cho góc A (CPU) rồi train SmolVLA A cùng cấu hình.
- Chênh dưới nhiễu (±14 ván / 774 seed với ACT; 20 lượt chỉ là chỉ dấu) **không** kết luận được góc nào tốt hơn.

## 5. Trạng thái và việc dở

- [x] Camera B trong MJCF, `SIM_REAR_CAM`, `camera_variants.py`, test (`tests/test_camera_variants.py`), Studio (màu camera B, Lab giữ mặc định góc A).
- [x] Notebook `so101_cam_b_colab.ipynb` + `colab_common.py` (đã kiểm cú pháp Python / bash, chưa chạy trên Colab).
- [ ] Ghi demo góc B: 500 hộp + 500 bóng + 400 ván hai vật (CPU).
- [ ] ACT từ đầu góc A và góc B, mốc 5k / 10k / 20k / 30k, chấm s200 (T4 đủ).
- [ ] SmolVLA 5k góc B (cần L4), chấm 20 lượt.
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
