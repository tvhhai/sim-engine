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

## 4. Kế hoạch so sánh

1. **Ghi demo góc B** (CPU, T4 đủ): 500 hộp + 500 bóng một vật + 50 ván hai vật, camera `rear,wrist`.
2. **Train SmolVLA 5k bước từ `lerobot/smolvla_base`** trên dữ liệu góc B (cần L4: batch 16 ≈ 16,5 GB, T4 15 GB không đủ). Điểm đối chiếu góc A: SmolVLA 5k ≈ 20k trên cảnh hai vật (đều 0-1/20 đạt), nên 5k là đủ để thấy khác biệt.
3. **Chấm 20 lượt hai vật** (seed 9000-9009 x 2 lệnh, `--n-action-steps 10`) cho 5k góc B; so với góc A: 5k đạt 1/20, 15k và 20k đạt 0/20 (chọn đúng vật 10/20).
4. Nếu B có dấu hiệu tốt hơn: chấm cảnh một vật (hộp 100 seed validation) và pair probe (thầy / model / model + thầy tiếp quản) để so đoạn khép-giữ-nâng; sau đó mới đáng train ACT và chấm 774 seed.
5. Chênh dưới nhiễu (±14 ván / 774 seed với ACT; 20 lượt chỉ là chỉ dấu) **không** kết luận được góc nào tốt hơn.

## 5. Trạng thái và việc dở

- [x] Camera B trong MJCF, `SIM_REAR_CAM`, `camera_variants.py`, test (`tests/test_camera_variants.py`), Studio (màu camera B, Lab giữ mặc định góc A).
- [x] Notebook `so101_cam_b_colab.ipynb` + `colab_common.py` (đã kiểm cú pháp Python / bash, chưa chạy trên Colab).
- [ ] Ghi demo góc B (cần runtime Colab).
- [ ] Train SmolVLA 5k góc B (cần L4).
- [ ] Chấm 20 lượt và điền bảng so sánh bên dưới.

### Bảng so sánh (điền khi có kết quả)

| Chỉ số | Góc A | Góc B |
|---|---|---|
| SmolVLA hai vật, 20 lượt: đạt | 5k: 1/20 · 15k: 0/20 · 20k: 0/20 | 5k: ? |
| Chọn đúng vật theo lệnh | 5k: 10/20 | ? |
| Pair probe: model tự lái / thầy tiếp quản (4 ván) | 0/4 / 4/4 | ? |
| Thời gian train 5k bước (L4) | ≈1,4 giờ | ? |

## 6. Việc chung đã có thể xảy ra ngoài kế hoạch

- Commit `f199cf1` đã đổi `rearcam` sang góc mới trước khi tách hai góc; commit tách này **trả `rearcam` về góc A** và đưa góc mới sang `rearcam_b`, nên mọi dataset / checkpoint cũ vẫn đúng với mặc định.
- Thư mục `static/studio` được build lại sau khi sửa `CameraMarker.tsx` / `SceneView.tsx`.
