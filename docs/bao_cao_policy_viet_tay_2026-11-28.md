# Báo cáo benchmark policy viết tay: gắp hộp và bóng 4 cm

Ngày: 2026-11-28 · Phạm vi: `ScriptedPolicyFinal` (mặc định, commit `f10a585`) · Môi trường: MuJoCo 4.0.1, một vật 4 cm trên bàn, bát cố định.

## 1. Tóm tắt

Policy viết tay (gọi là "thầy") sinh dữ liệu demo cho ACT và SmolVLA nên độ ổn định và tính nhất quán của nó quyết định chất lượng dữ liệu. Qua
sáu đợt sửa, thầy đạt **774/774 ván cho cả hộp và bóng**, đồng thời số bước điều khiển trung bình giảm từ 184,8 xuống 145,7 (hộp) và từ 186,4 xuống
144,7 (bóng). Kiểm tra ngoài bộ chấm (160 seed không dùng khi chỉnh) cho 160/160 ván đạt, loại trừ khả năng quá khớp bộ 774 seed.

| Đợt | Commit | Hộp (/774) | Bóng (/774) | Số bước trung bình hộp / bóng | Nội dung chính |
|---|---|---:|---:|---:|---|
| 0. Mốc đầu | `4169d3e`, `820b70f` | 753 | 763 | | Kết hợp V1 + V2 |
| 1. Sửa bóng | `46745a3` | 753 | **774** | | Thử quỹ đạo trên bản sao MuJoCo, đổi điểm kẹp, đón bóng lăn |
| 2. Sửa hộp | `cf103c0` | **774** | 774 | | Rời tư thế nghỉ bằng chuyển động đồng thời, đổi điểm kẹp ±4 mm |
| 3. Gắp một lần cho hộp xa | `c31fa61`, `5a5513a` | 774 | 774 | | Ca gắp một lần (r ≥ 40 cm) từ 1/90 lên 90/90 |
| 4. Rút chu kỳ | `310710f` | 774 | 774 | 184,80 → 159,37 / 186,43 → 158,73 | Đổi nhịp mang ngang, về nghỉ, tiếp cận |
| 5. Kiểm tra từng pha | `bcc0817` | 774 | 774 | 159,37 → 158,36 / 158,73 → 157,38 | Chọn hướng kẹp theo tiếp xúc, bỏ lặp pha |
| 6. Thầy cuối | `f10a585` | 774 | 774 | 158,38 → 145,68 / 157,38 → 144,68 | Nhịp 0,030 / 0,024, điểm thả thấp hơn, bộ lọc tiếp xúc |
| PPO (thử nghiệm, không đưa vào mặc định) | | 767 (774 khi có kiểm tra trước) | 774 | 145,99 / 144,66 | Học chọn nhịp, thực tế luôn chọn `carry30` |

Không đợt nào làm hỏng seed đã đạt trước đó (seed mới hỏng = 0), và số bước của các seed đã đạt không tăng ở đợt 1–2.

## 2. Phương pháp

**Bộ chấm.** 774 seed mỗi loại vật: seed 0–199, `config.BOX_FIXED_SEEDS` từ 200 trở lên, và 2000–2499. Mỗi seed cố định vị trí vật và bát. Seed demo
train (3000+), validation (2500–2999) và DAgger (6000+) nằm ngoài bộ này.

**Tiêu chí đạt.** Vật rời hàm và nằm yên trong lòng bát sau khi ổn định. Với bát chuẩn, miệng bát ở z = 46,0 cm; tâm vật phải trong lòng bát theo XY, thấp hơn
miệng ít nhất 5 mm (z < 45,5 cm) và vận tốc tịnh tiến dưới 0,05 m/s. Tiêu chí độ sâu loại các ca vật gác cao sát miệng bát (seed 227, 2047, 2401 từng
kết thúc với tâm hộp cao 45,6–45,9 cm). Số bước đếm tới hành động cuối của policy, gồm cả đoạn về nghỉ; 1 bước = 1/30 giây.

**Cơ chế chọn phương án.** Thầy thử nhiều phương án trên bản sao trạng thái MuJoCo trước khi chạy ván thật: quỹ đạo min-jerk mặc định, rồi đổi cách rời tư thế
nghỉ, độ cao hoặc độ lệch điểm kẹp, hướng kẹp, nhịp mang. Một phương án chỉ được nhận khi ván vẫn đặt được vật vào bát, có kẹp vật thật và **không tăng**
số bước, số lần hạ, số lần khép kẹp hay số lần quay lại pha. Phương án được chọn theo trạng thái vật lý của cảnh, không tra theo seed. Cái giá là thêm
lượt mô phỏng thử khi ghi demo (CPU), không ảnh hưởng số bước của ván.

**Nội suy.** Minimum-jerk cho đoạn điểm–điểm có vận tốc và gia tốc đầu cuối bằng 0: `s(u) = 10u³ − 15u⁴ + 6u⁵`, đỉnh đạo hàm 1,875, nên thời lượng tối
thiểu theo vận tốc đỉnh là `ceil(1,875 × quãng đường / tốc độ đỉnh mỗi bước)`. Bộ giải IK, mô hình vật lý, camera và tiêu chí chấm giữ nguyên ở mọi đợt.

## 3. Kết quả theo đợt

### 3.1 Đợt 1: bóng 4 cm (763 → 774)

Chấm lại trên 774 seed: bóng 763/774 (98,58 %) → **774/774**; so với nhánh min-jerk gốc (752/774) sửa được 22 seed, so với V1 + V2 sửa được 11 seed
(`55, 152, 201, 205, 209, 1015, 1016, 1018, 2263, 2317, 2326`). 752 seed vốn đạt có số bước y hệt sau sửa. Nguyên nhân hỏng của 22 seed min-jerk gốc và
phương án chạy lại:

| Phương án chạy lại thành công | Seed | Dấu hiệu ở min-jerk gốc |
|---|---|---|
| Hạ điểm kẹp 4 mm | `147, 210, 244, 2020, 2047, 2147, 2220, 2263, 2296, 2347, 2420` | Cụm kẹp chạm bóng lúc hạ, hoặc bóng tuột sau khi nhấc rồi lăn ra ngoài tầm |
| Nâng điểm kẹp 4 mm | `8, 201, 209, 1022, 2325, 2447, 2450` | Hàm động đẩy bóng lúc khép; hai hàm báo tiếp xúc nhưng bóng chỉ nhấc vài mm |
| Đổi hướng kẹp sang 30° | `96` | Bóng lăn sát vai, chỉ giữ được ở bước 469 |
| Chuyển sang V1 | `2144` | Các lần hạ và khép lại không giữ được bóng |
| Kẹp theo phương bán kính | `2326` | Hàm động chạm nhưng không ghi nhận kẹp hai hàm |
| Đón bóng đang lăn | `2317` | Hình học bóng giao với hàm cố định khoảng 17,7 mm lúc đặt cảnh; sau 50 bước ổn định bóng đã lăn 0,31 m/s |

Với seed 2317, thầy dự đoán điểm gặp `xy_đích = xy_bóng + v_xy × (số_bước / tần_số)` rồi gộp tiếp cận, hạ và khép trong pha 3; kẹp được thì nhảy sang pha 5.
Ván mất 90 bước.

### 3.2 Đợt 2: hộp 4 cm (753 → 774)

Hộp 753/774 → **774/774**, 21 seed sửa được, 0 seed mới hỏng; 774 ván bóng không đổi số bước. Phần lớn ca hỏng cũ mất điểm kẹp ở pha tiếp cận hoặc khép
hàm (seed 244 hộp dời khi cụm kẹp chạm; seed 246 chạm cả hai hàm nhưng các lần khép đều đẩy hộp ra; seed 204 giữ được hộp nhưng hết thời gian).

| Phương án thành công | Seed |
|---|---|
| Rời home bằng chuyển động đồng thời (vai, khuỷu, cổ tay) | `100, 204, 227, 248, 1016, 2005, 2062, 2169, 2266, 2388, 2462` |
| Nâng điểm kẹp 4 mm | `87, 2047, 2287, 2401` |
| Tăng độ lệch theo trục kẹp 4 mm | `244, 2100, 2300, 2325` |
| Hạ điểm kẹp 4 mm | `2474` |
| Hạ 4 mm và tăng độ lệch 4 mm | `246` |

Đổi cách rời home làm thay đổi tư thế và nhịp tiếp cận toàn đoạn, nên 11 seed đầu chưa quy được về riêng pha rời home.

### 3.3 Đợt 3: gắp một lần cho hộp xa

`ScriptedPolicyHybridMinJerk._choose_profile()` trước đây trả phương án thành công đầu tiên. Bản mới vẫn thử đường mặc định trước; với hộp 4 cm ngoài nhóm kéo vòng
cung, nó ưu tiên kết quả cuối thành công, có kẹp thật, **một lần hạ (chuyển pha 2 → 3) và một lần khép (lệnh hàm qua ngưỡng 0 theo chiều đóng ở pha 4)**. Từ bán
kính 40 cm, thầy bỏ bước kéo hộp hoặc nhấc 2 cm rồi thu tay về khi còn giữ hộp (`_drag_clearance_lift()`). Điểm kẹp cơ sở của hộp 4 cm: z = 43,5 cm, độ lệch
ngang 27 mm theo trục kẹp; seed 87 và 100 chọn độ lệch 31 mm; seed 245 chọn z = 43,1 cm, `wrist_roll = −100°`.

| Chỉ số (90 ca r ≥ 40 cm, ngoài nhóm kéo vòng cung) | Trước | Sau |
|---|---:|---:|
| Ca gắp một lần | 1/90 | **90/90** |
| Ca phải nhả trong lúc kéo | 89 | 0 |
| Số bước trung vị | 236,5 | 185 |

10 ca kéo vòng cung sát giới hạn khớp 1 (ví dụ seed 55, 1022) giữ nguyên số bước. Mẫu: seed 87 khép 4 → 1 lần, 310 → 178 bước; seed 100: 3 → 1, 305 → 167; seed 245
(r = 42 cm): 2 → 1, 313 → 237.

### 3.4 Đợt 4: rút ngắn chu kỳ (310710f)

Cả 1.548 ván đều đạt và đều ngắn hơn: **hộp 184,80 → 159,37 bước (−13,76 %)**, trung vị 174 → 154; **bóng 186,43 → 158,73 (−14,86 %)**, trung vị 175 → 154. Không seed mới hỏng,
không tăng số lần hạ hoặc khép.

Thay đổi (thử trên bản sao, chỉ nhận khi vẫn đạt và không tăng thao tác):

| Tham số | Mặc định | Mức thử |
|---|---:|---|
| Giới hạn thay đổi lệnh khớp ở pha 6 (mang ngang), thang chuẩn hoá mỗi bước | 0,010 | 0,018 / 0,014 / 0,012 |
| Đỉnh lệnh khớp ở đoạn về nghỉ (min-jerk), mỗi bước | 0,12 | 0,17–0,20 |
| V2: tốc độ mang ngang / về nghỉ | 1,20 / 2,00 rad/s | 1,40–1,60 / 2,25–2,50 rad/s |
| Tốc độ đỉnh pha tiếp cận | 30 mm/bước | 45 mm/bước (khi hai đổi trên chưa đủ) |

Pha mang ngang của seed hộp 133: 137 → 80 bước (cả ván 430 → 373); bóng 2317: 36 → 21 (104 → 90). Chu kỳ bóng từ 300 bước trở lên được thử thêm V1 và V2 để tránh gắp
lại kéo dài: seed 2278 từ 500 xuống 138 bước, seed 2296 từ 500 xuống 211.

### 3.5 Đợt 5: kiểm tra từng pha (bcc0817, mốc `2ad67cb`)

Ghi thêm thời lượng từng pha và các đoạn con (kéo vòng cung, kéo ngang). Một pha được tính là **lặp** khi policy rời pha đó rồi quay lại, kể cả chưa khép hàm.

| Vật | Trên 180 bước | Có pha lặp | Số bước trung bình |
|---|---:|---:|---:|
| Hộp | 177 → 175 | 19 → 16 | 159,37 → 158,36 |
| Bóng | 185 → 177 | 18 → 4 | 158,73 → 157,38 |

- **Bóng kẹp cao.** Điểm chịu lực pháp tuyến lớn nhất của mỗi má lấy từ `mj_contactForce` (ngưỡng 0,05 N mỗi má), độ lệch = `z_điểm_chạm − z_tâm_bóng`, lấy mẫu khi bóng
  vừa nhấc 10 mm. Bóng 2278 trước sửa: hai má +3,98 / +14,40 mm so với tâm, tỉ số lực tiếp tuyến/pháp tuyến 0,63; sau khi kẹp theo hướng bán kính và dịch 4 mm dọc trục kẹp:
  +1,01 / +4,64 mm, tỉ số 0,17. Với hệ số ma sát trượt thấp hơn mặc định 2,0, đường kẹp cao hỏng ở 1,0, 0,6 và 0,4; đường kẹp gần tâm hoàn tất ở cả bốn mức 1,0–0,4 và hỏng
  ở 0,25. Bốn seed kẹp cao theo mốc 3/12 mm (84, 214, 2278, 2349) ra khỏi nhóm sau sửa.
- **Hộp 133 và biên khớp đế.** Seed 133 (góc 109,86°, r = 40,10 cm) từng bị chèn 102 bước kéo vòng cung dù hạ kẹp được ở roll −87°. Thử hạ từ roll thực đo cuối pha 1, dịch đích 4 mm
  theo trục hàm, gắp một lần: 373 → 213 bước, pha 2 từ 110 xuống 3 bước.
- **Kéo ngang sau vòng cung.** Seed 55 và 1018 chờ đủ 120 bước vì tay dừng cách đích 6,8 và 7,7 mm (ngưỡng 6 mm); cho phép kết thúc kéo sau 24 bước
  (`BOX_EDGE_PULL_TIMEOUT = 24`): 435 → 342 và 345 bước.
- Cơ chế an toàn (mục 2) khiến các hằng số chỉnh theo vài seed khó làm hỏng ván khác; kết quả ngoài bộ 774 khớp nhận định này (mục 4).

### 3.6 Đợt 6: thầy cuối `ScriptedPolicyFinal` (f10a585)

Thêm vào thầy đợt 5: nhịp mang ngang 0,030 (V2: 2,0 rad/s), dự phòng 0,024 (1,8 rad/s); hộp trượt khi đặt thử hạ điểm thả 3 / 6 / 9 mm (9 mm kèm ngưỡng đến đích 25 mm);
hộp xa sát giới hạn pan thử vòng cung 82 bước thay vì 102. **Bộ lọc tiếp xúc pha 5–7** loại phương án làm tăng số khung tay chạm bàn, camera cổ tay hoặc bát: trên 41 ván có tiếp xúc,
số ván có tiếp xúc giảm 35 → 22, riêng chạm camera giảm 14 → 1.

| Vật | Số bước trung bình | Ván trên 180 bước | Ván có pha lặp | Ván rút được bước | Ván tăng bước |
|---|---:|---:|---:|---:|---:|
| Hộp | 158,38 → 145,68 | 175 → 71 | 16 → 14 | 764/774 | 0 |
| Bóng | 157,38 → 144,68 | 177 → 49 | 4 → 4 | 774/774 | 0 |

Lựa chọn nhịp: hộp mang 0,030 (754 ván), 0,024 (10), vòng cung 82 (6), hạ điểm thả 3 mm (4), 6 mm (2), 9 mm (1); bóng mang 0,030 (772), 0,024 (2). Ván có tiếp xúc tay/bàn, camera hoặc
bát ở pha 5–7: hộp 3, bóng 19.

## 4. Kiểm chứng ngoài bộ chấm

160 seed không dùng khi chỉnh thầy (hộp 40 validation + 40 train, bóng 40 + 40), so `bcc0817` với `ScriptedPolicyFinal`:

| Bộ | Đạt | Bước trung bình | Ván trên 180 bước | Giây / ván (kể cả thử trước) |
|---|---|---:|---:|---:|
| Hộp validation | 40 → 40 | 155,5 → 143,4 | 7 → 1 | 7,3 → 8,7 |
| Hộp train | 40 → 40 | 158,1 → 144,8 | 9 → 3 | 7,7 → 8,9 |
| Bóng validation | 40 → 40 | 152,9 → 141,0 | 9 → 1 | 9,4 → 9,5 |
| Bóng train | 40 → 40 | 158,4 → 145,5 | 9 → 3 | 10,3 → 9,9 |

Thầy cuối ngắn hơn khoảng 8 %, không hỏng ván nào ngoài bộ 774, chi phí CPU gần như không đổi. Bộ kiểm thử Python đạt 22/22 (đợt 4–5) và 25 đạt, 15 subtest đạt ở `07867a5`.

## 5. PPO chọn phương án (thử nghiệm)

Mạng MLP 32 nút chọn một phương án đầu ván trong bốn lựa chọn (thầy hiện tại, mang 0,024, mang 0,030, vòng cung 82) từ tọa độ vật và bát, loại vật, vùng biên và vận tốc ban đầu.
PPO 160 lần cập nhật, 512 mẫu mỗi lần, 4 epoch, batch 64, lr 3e-3, clip 0,2; thưởng thất bại −5, ván đạt nhận (số bước tiết kiệm so với thầy / 100, giới hạn ±2) trừ 0,5 cho mỗi lượt lặp pha
hoặc khép hàm tăng thêm. Train 58 cảnh-vật (seed 3000–5999), validation 26 cảnh-vật (2500–2999).

| Vật | Thành công | Bước trung bình | Ván trên 180 bước | Ván lặp pha |
|---|---:|---:|---:|---:|
| Hộp | 774 → 767 | 158,36 → 145,99 | 175 → 64 | 16 → 17 |
| Bóng | 774 → 774 | 157,38 → 144,66 | 177 → 49 | 4 → 4 |

- Checkpoint chọn `carry30` cho cả 1.548 ván, tức tương đương cố định nhịp 0,030; lợi ích của việc chọn nhịp theo cảnh **chưa được chứng minh** (validation chỉ có hai cảnh phù hợp để thử vòng
  cung; hộp 1016: 362 bước với PPO, 242 bước khi chọn vòng cung ngắn).
- Bảy hộp hỏng (229, 230, 1014, 2026, 2087, 2286, 2379) đều giữ vật tới pha 8 rồi hỏng ở khâu đặt và thả: tâm hộp cách tâm bát 8–18 mm theo XY nhưng cao hơn gốc bát 35–47 mm, hoặc vận tốc vật
  0,079 và 0,515 m/s (seed 1014, 2026) vượt ngưỡng nằm yên 0,05 m/s.
- Thêm kiểm tra trước khi chạy (thử lựa chọn trên bản sao, không đạt thì dùng thầy gốc): hộp 774/774 với 7 ván quay về thầy, bước trung bình 146,11; bóng 774/774.
- Bảy ca hỏng đều có một phương án đặt đạt và nhanh hơn thầy cũ, nên được đưa vào thầy cuối (hạ điểm thả 3 / 6 / 9 mm). Ví dụ: seed 229 212 → 185 bước, 1014 177 → 165, 2087 152 → 148.
- Chấm PPO thuần mất khoảng 42 phút với tám tiến trình CPU.

## 6. Hạn chế

1. Năm seed dùng để thử ứng viên của PPO nằm trong bộ 774, nên chúng đã ảnh hưởng thiết kế tập hành động.
2. Hằng số chỉnh theo seed cụ thể (24 bước theo seed 55 / 1018, dải 3/12 mm theo 2278, ngưỡng 180 bước theo 2447) được bảo vệ bằng cơ chế chọn trên bản sao và bằng kết quả 160/160 ngoài bộ,
   nhưng chưa được chứng minh tổng quát cho kích thước vật khác 4 cm.
3. Thầy chọn đường theo kết quả thử, trong khi ACT chỉ thấy ảnh và góc khớp. Ở ranh giới giữa hai cách làm (giữ roll −87° hay kéo vòng cung), mạng có thể học lưng chừng (dữ liệu đa mốt).
4. Tỉ lệ đo thầy với lệnh điều khiển sạch; năng lực của ACT và SmolVLA phải đo riêng theo từng checkpoint (xem [bao_cao_ai_2026-12-01.md](bao_cao_ai_2026-12-01.md)).
5. Quỹ đạo cho hộp sát giới hạn khớp 1 (seed 55, 1022: 456 và 369 bước) vẫn là các ván dài nhất.
6. Seed còn có pha lặp: hộp 14 ván, bóng 4 ván.

## 7. Tái lập và dữ liệu

| Nội dung | Lệnh / vị trí |
|---|---|
| Chấm lại bóng / hộp | `python -m sim_engine.tools.object_replay --kind sphere --size 0.04` (thêm `--kind box`) |
| Tạo lại replay bộ chuẩn | `python -m sim_engine.tools.final_replay` (thêm `--publish` để xuất danh sách ván cần rà) |
| PPO | `python -m sim_engine.learning.ppo_grasp <collect|fit|eval|guard-check>`, dữ liệu ở `results/replays/ppo-grasp4/` |
| Bảng từng seed | [Bảng 1.548 ván (cuối)](../results/benchmark_final_grasp4.csv) · [Kiểm tra pha](../results/benchmark_phase_4cm.csv) · [PPO](../results/benchmark_ppo_grasp4.csv) |
| Replay trong Studio | Nguồn `box4-history`, `sphere4-history` (nhóm Đợt 1–4: trước / sau của từng đợt), `box4`, `sphere4` (seed theo dõi trong `results/object_pins.json`) |
| Bản lưu replay đầy đủ | `results/replays/archive/before-cycle-cleanup/` (trên máy chạy benchmark) |

## 8. Tài liệu tham khảo

- Flash, T. và Hogan, N. (1985), mô hình minimum-jerk cho chuyển động tay: <https://pmc.ncbi.nlm.nih.gov/articles/PMC6565116/>
- ICL-so101 (máy trạng thái và kiểm tra tiếp xúc trước khi nâng): <https://github.com/desmondzee/ICL-so101>
- SO101 Real2Sim (tăng ma sát hoặc lực kẹp không giải quyết ca carton trong MuJoCo): <https://github.com/Yangjingyuan-HK/so101-real2sim>
- so101-act-pick-place (đa thức bậc năm cho waypoint SO-101): <https://github.com/muditbhalla/so101-act-pick-place>
- so101-policy-lab (tách chặng đưa ngang, hạ, nhả): <https://github.com/noah-wardlow/so101-policy-lab/blob/main/src/controllers/ScriptedExpert.tsx>
- Ruckig, tối ưu thời gian theo giới hạn vận tốc, gia tốc, jerk: <https://github.com/pantor/ruckig> · <https://www.roboticsproceedings.org/rss17/p015.pdf>
- Schulman et al. (2017), PPO: <https://arxiv.org/abs/1707.06347>
- MuJoCo, `mj_contactForce`: <https://mujoco.readthedocs.io/en/stable/APIreference/APIfunctions.html#mj-contactforce> · Lynch và Park, *Modern Robotics*, mục 12.2.1 (nón ma sát)
