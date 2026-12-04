# Giai đoạn làm theo lệnh chữ (hộp + bóng, SmolVLA)

Mục tiêu: robot đổi vật gắp theo câu lệnh ("gắp hộp" / "gắp bóng") trên cùng một cảnh. ACT không đọc lệnh chữ nên giai đoạn này dùng SmolVLA; kết quả ACT giữ trong `bao_cao_ai_2026-12-01.md`, không làm thêm ở đây.

## Công cụ

- `learning/two_objects.py`: cảnh hai vật (hộp + bóng 4 cm, cùng màu đỏ, bát cố định), bố cục cố định A / B (đổi chỗ hộp và bóng) và bố cục theo seed (`layout_for_seed`).
- Bộ chấm theo ID vật: **đạt** khi đúng vật được yêu cầu vào bát; ghi thêm vật tay chọn (gần đầu kẹp nhất lúc khép lần đầu) và vật kia có vào bát không.
- Kiểm cảnh bằng thầy viết tay: `python -m sim_engine.learning.two_objects --teacher` phải ra 4/4 (2 bố cục × 2 lệnh). Test: `sim_engine/tests/test_two_objects.py`.
- Chạy trên Colab: `learning/colab/so101_lenh_colab.ipynb` (chuẩn bị, kiểm thầy, thăm dò SmolVLA, đọc kết quả).

## Kết quả thăm dò (2026-12-04, SmolVLA 30k, L4)

Checkpoint chỉ học hộp (lệnh "red box"), `--n-action-steps 10`. Thầy viết tay: 4/4, chọn đúng vật 4/4.

| Bố cục | Lệnh | Đạt | Tay chọn | Vật kia vào bát |
|---|---|---|---|---|
| A (hộp ở góc 35°) | hộp | không (500 bước) | hộp | không |
| A | bóng | không | hộp | không |
| B (hộp ở góc 5°) | hộp | không (500 bước) | hộp | không |
| B | bóng | không | hộp | không |

- **Tổng: 0/4 đạt, chọn đúng vật 2/4.** Cả hai lệnh bóng đều chọn hộp, ở cả hai bố cục (hộp nằm hai phía khác nhau): robot **không đổi vật theo lệnh**, và không phải do "luôn đi cùng một phía".
- Lệnh hộp chọn đúng vật nhưng vẫn không đưa vào bát được trong 500 bước. Chưa rõ do vật kia làm nhiễu cảnh hay do cùng độ khó như bóng/hộp ở r ≈ 27-30 cm; chưa tách.
- Chỉ 4 lượt, một checkpoint: đủ để quyết định hướng, chưa đủ ước lượng tỉ lệ.

## Train SmolVLA trên demo hai vật và chấm 20 lượt (2026-12-04, L4)

**Cấu hình.** `learning/configs/smolvla_rear_unfrozen.yaml` (mở khoá cả VLM, lr 5e-5), từ `lerobot/smolvla_base`, camera `rear` + `wrist` (`rename_map` rear -> camera1, wrist -> camera2), batch 16, 20 000 bước, lưu mỗi 5 000. Mất 5 giờ 22 phút (1,05 bước/s), loss 0,042 ở bước 18K. Lưu ý: dòng `CAMERAS.update(camera1="topcam", ...)` trong `sim_setup.py` chỉ là dự phòng cho checkpoint không có bảng `rename_map`, **không** phải camera đã train.

**Dataset `so101_bbv2_two`** (đã kiểm trên Colab): 1050 ván, 150 847 khung, 30 fps. Hai câu lệnh gán đúng: "Pick up the red box..." 525 ván, "Pick up the red ball..." 525 ván; ván dài trung bình 144 bước (104-319). Gồm 500 hộp + 500 bóng một vật (chữ thừa: nhìn ảnh là biết gắp gì) và 50 ván hai vật (25 bố cục x 2 lệnh, seed 8000-8024, chỉ ~4,8% theo số ván). `epch:1.92` của log tính trên cả bộ trộn: mỗi khung trung bình thấy ~2 lần.

**Chấm 20 lượt** (seed bố cục 9000-9009 x 2 lệnh, `--n-action-steps 10`):

| Checkpoint | Lệnh | Đạt | Chọn đúng vật | Vật sai vào bát |
|---|---|---|---|---|
| 5k | hộp | 1/10 | 4/10 | 0 |
| 5k | bóng | 0/10 | 6/10 | 0 |
| 15k | hộp | 0/10 | 3/10 | 0 |
| 15k | bóng | 0/10 | 5/10 | 1 |
| 20k | hộp | 0/10 | 4/10 | 2 |
| 20k | bóng | 0/10 | 6/10 | 1 |

- **Tổng: 5k đạt 1/20, 15k và 20k đạt 0/20.** 19-20/20 ván chạy hết 500 bước. Số "đúng vật vào bát": 5k có 1, 15k và 20k có 0.
- **20k, từng dòng trong `eval/two20_20k.json`:** ở cả 10 bố cục, vật `chosen` của lệnh hộp và lệnh bóng **giống hệt nhau** (0/10 bố cục đổi vật theo lệnh). Chọn đúng 10/20 vì thế đúng bằng mức một robot luôn chọn cùng một vật (mỗi bố cục đúng 1 trong 2 lệnh), không phải bằng chứng "đoán mò" riêng.
- **Cảnh báo cách đo:** `chosen` = vật gần đầu kẹp nhất theo XY ngay trước lệnh khép đầu (`two_objects.run_episode`). Tay khép từ xa vẫn bị gán một vật. Kết quả cho thấy *hành vi đo được* chưa phân biệt hai lệnh, chưa đủ để kết luận model bỏ qua hoàn toàn chữ.
- Một lần đọc số 20k trước đó ghi nhầm 11/20 và 2 vật sai vào bát; số đúng theo file (ghi 09:25) là 10/20 và 3.

## Thăm dò thêm trên bố cục train (checkpoint 20k, cùng seed nhiễu, tối đa 300 bước)

Mục đích: tách "chọn vật" khỏi "gắp vật". Mỗi (bố cục, lệnh) một lượt, nên mới là chỉ dấu.

| Bố cục | Lệnh | Khép lúc t | Cách hộp / bóng lúc khép (m) | Tay đi về |
|---|---|---|---|---|
| 8000 | hộp | 85 | 0,035 / 0,616 | sang trái (-0,35; -0,07) |
| 8000 | bóng | 55 | 0,544 / 0,053 | sang phải (0,17; 0,10) |
| 8001 | hộp | 118 | 0,184 / 0,136 | (0,21; 0,18) |
| 8001 | bóng | 96 | 0,240 / 0,138 | (0,30; 0,12) |

- **8000:** đổi lệnh thì tay đi về hai phía khác nhau, khép sát đúng vật (3,5 cm và 5,3 cm). Câu lệnh có tác dụng trên ít nhất một cảnh train.
- **8001:** hai lệnh đi gần cùng hướng và khép cách cả hai vật hơn 13 cm: chưa chọn rõ, đừng gán nhãn "chọn hộp / bóng".
- **Cả 4 lượt `ok` False**, kể cả lượt 8000 khép sát đúng vật: gắp / nâng / thả vẫn là lỗi riêng. 3,5 cm và 5,3 cm chưa nói vật đã nằm giữa hai hàm hay tay còn cao.
- Mẫu cực nhỏ: seed 8000 có thể chỉ là học thuộc cảnh train. Hướng giải thích đang nghiêng về **tổng quát hóa sang bố cục mới** và **độ tin cậy lúc gắp**, chưa kết luận chắc.

**Chưa chạy xong:** (1) `learning/colab/two_objects_pair_probe.py` (thầy, model tự lái, model + thầy tiếp quản trước lúc khép, ở seed 8000, 8001; ghi nâng tối đa, lệch đầu kẹp x/y/z lúc khép); (2) đối chứng cảnh một vật: `eval_policy --policy <20k> --kind box|sphere --seeds val --limit 20 --noise fixed --n-action-steps 10`, có và không `--teacher-before-close`. Cả hai được khởi chạy rồi runtime Colab khởi động lại, nên log trong `/content` có thể mất; cần chạy lại.

## Bước tiếp theo

1. Chốt camera **trước** khi ghi thêm demo: đổi vị trí / góc `rearcam` làm 1050 ván cũ và checkpoint không còn dùng được.
2. Chạy lại hai việc "chưa chạy xong" ở trên, chọn hướng theo chỗ model lệch thầy đầu tiên: khép khi còn cao / lệch ngang (xem ảnh, `n_action_steps`), nâng trước khi giữ chắc (tăng trọng số đoạn khép-giữ-nâng), hay lỗi ở đoạn mang / thả.
3. Nếu đổi vật đúng trên cảnh train nhưng sai ở bố cục mới: ghi thêm **nhiều bố cục hai vật khác nhau** (mỗi bố cục đủ hai lệnh). 50 ván chưa đủ; cần bao nhiêu thì chưa đo, nên ghi theo đợt (ví dụ 100, 200, 400 ván) rồi chấm 20 lượt sau mỗi đợt. Mốc để coi là "đã đọc được lệnh": chọn đúng vật rõ trên mức 50% (đặt >= 70-80%) **và** bố cục đổi vật theo lệnh.
4. Fine-tune tiếp từ checkpoint 20k (không train lại từ đầu): GTX 1650 4 GB không đủ bộ nhớ cho SmolVLA (log Colab ghi ~15,4 GB ở batch 16), nên vẫn train trên Colab.

## Camera và phần cứng thật (ghi chú, chưa áp dụng vào MJCF)

- `rearcam` hiện tại (từ 2026-12-04): pos (-0,14; -0,31; 0,98), xoay Z -27°, cúi 68,6 độ, fovy 56. Hộp 4 cm khoảng 13-15 px ở ảnh 320x240; hộp trọn trong khung (lề 10 px) 714/774 seed (camera cũ 726/774). **Mọi dataset / checkpoint `rear` ghi trước ngày này dùng góc cũ (pos (0,05; -0,31; 1,07), fovy 55) và không dùng được với camera mới.**
- Ứng viên 1 (nhìn ngược từ phía trước, cao 0,39 m trên bàn): `pos="0 0.28 0.81" xyaxes="-1 0 0 0 -0.866 0.5" fovy="62"`: cúi 60 độ, vùng bàn thấy từ y +0,29 tới -0,42; tầm với tối đa y = +0,27 sát mép dưới ảnh, nửa sau vùng gắp ngoài khung.
- Ứng viên 2 (sau đế, cao 0,58 m trên bàn): `pos="-0.07 -0.25 1" xyaxes="0.9272 -0.3746 0 0.3601 0.8913 0.2756" fovy="55"`: cúi ~74 độ, xoay Z ~-22 độ. Đo trên MuJoCo: viền vùng gắp trong ảnh 43/46 điểm, hộp trong ảnh 57/60 seed, giống camera hiện tại; hộp to hơn ~12-15%. Chưa chứng minh rõ hơn.
- Trang Witmotion (SO-ARM101 Kit Pro, 245 USD): 6 DOF, ~1,0 kg, tầm với ~280 mm, lặp lại +-0,5 mm, 12 V, USB/Serial, servo Feetech STS3215. **Không có thông số camera** (FOV, độ phân giải, vị trí gắn). Vùng gắp sim (r tới 0,42 m) lớn hơn tầm với 280 mm của hãng: cần đo lại tầm với thật rồi thu hẹp `PICK_GREEN`. FOV thật chưa biết: cần mã camera hoặc đo bằng thước ở khoảng cách đã biết (4:3: `fovy = 2*atan(0,6*tan(DFOV/2))`).
- Lab (đã commit): Camera rear 3D chỉnh được (X, Y, Z, cúi, xoay Z, FOV; nhấn giữ nhãn rồi kéo ngang để chỉnh nhanh), hiện toàn bộ camera MJCF, ảnh xem từ từng camera, khung vùng bàn mỗi camera nhìn thấy. Replay không cho nhìn từ dưới bàn.

## Kết quả pair probe (2026-12-04, SmolVLA 20k `smolvla_two_colab`, T4)

`two_objects_pair_probe.py`, bố cục train 8000 và 8001, mỗi lệnh ba chế độ (thầy lái / model tự lái / model lái tới lúc ra lệnh khép đầu rồi thầy tiếp quản).
Cột: ok, bước, số bước hai hàm chạm vật, độ nâng tối đa (mm), lệch đầu kẹp - vật lúc khép đầu (x, y, z mm).

| Seed | Vật | Thầy | Model tự lái | Thầy tiếp quản lúc khép |
|---|---|---|---|---|
| 8000 | hộp | ok, 125 bước, nâng 69 | **hỏng**, chạm 2 bước, nâng 13, lệch (-46, 49, 4) | **ok**, 212 bước, nâng 74, tiếp quản bước 100 |
| 8000 | bóng | ok, 150, nâng 66 | **hỏng**, chạm 0, lệch (-6, 50, -16) | **ok**, 185, nâng 66, tiếp quản bước 58 |
| 8001 | hộp | ok, 114, nâng 67 | **hỏng**, chạm 0, lệch (183, 25, -12) | **ok**, 203, nâng 72, tiếp quản bước 100 |
| 8001 | bóng | ok, 150, nâng 66 | **hỏng**, chạm 0, lệch (95, 110, -8) | **ok**, 238, nâng 70, tiếp quản bước 97 |

- **Thầy 4/4, model tự lái 0/4, model + thầy tiếp quản lúc khép 4/4.** Phần "lái tới gần vật" của model đủ để thầy gắp xong; chỗ hỏng là **đoạn khép và giữ**: model ra lệnh khép khi đầu kẹp còn lệch 5-18 cm ở 3/4 ván (8000 bóng lệch 5 cm theo y), chạm vật 0-2 bước, không nâng được.
- Nghĩa là không phải "không đi tới vật" mà là "khép sai chỗ / sai lúc". Khớp với phân tích ACT (82 % ván bóng hỏng là tay đã tới nhưng khép sai).
- Mẫu cực nhỏ (2 bố cục train, 1 lượt mỗi ô) và model đã thấy hai bố cục này lúc train: chưa nói gì về tổng quát hoá. Chưa chạy đối chứng cảnh một vật.
- Gợi ý bước tiếp: tăng trọng số đoạn khép-giữ-nâng khi train, hoặc dùng `--teacher-before-close` làm bộ chấm trung gian để so các checkpoint / cấu hình (đo đoạn tiếp cận riêng khỏi đoạn khép).
