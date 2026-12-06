# Báo cáo SmolVLA góc B: nối 5k -> 10k trên dataset v2 (05-06/12/2026)

Để agent review. Mọi số lấy từ file kết quả chấm trên Drive (`cam_b/.../eval`), chấm bằng `eval_policy` / `four_objects` / `check_turn.py` (Colab, L4 rồi T4). Mẫu nhỏ (20 seed một vật, 40 ván bốn vật): chênh vài ván nằm trong sai số thường (±4 điểm trên 100 seed, lớn hơn nhiều trên 20).

## 1. Đã làm

- Dataset v2: bỏ ván 8047 red_box (hộp tự trượt vào bát, 0 bước kẹp; `NB+576` trong bản gộp), thêm 192 demo phục hồi ("gắp hụt thì tìm lại": `before-close` và `miss-or-drop`, thầy chỉ được giữ khi thật sự kẹp và nâng >= 2 cm). Ghim thống kê chuẩn hoá của checkpoint 5k vào dataset (`dataset_edit pin-stats`). Trainer đọc đúng 302 364 khung (bằng `total_frames` của dataset v2).
- Train nối từ checkpoint 005000 tới 010000 (lịch LR 20k giữ nguyên, batch 16, `n_action_steps=10`), lưu 007500 và 010000. Dừng bằng chốt `ckpt_tools ready` hai lần.
- Chấm: hướng rẽ 5k/7,5k/10k, tự lái hộp + bóng (seed 2500-2519) 5k/7,5k/10k, bàn giao cố định (thầy tới trước cú kẹp, AI làm tiếp) 5k/10k, bốn lệnh trên 10 bố cục (seed 9000-9009) 5k/10k.

## 2. Kết quả

Hướng rẽ: QUA ở 7,5k và 10k (3/3 mức nhiễu 202, 911, 1531, MAE nhóm dương giảm, nhóm âm không xấu đi). Ví dụ nhiễu 1531: 0,264 -> 0,123 (7,5k) -> 0,129 (10k).

Tự lái một vật, 20 seed, 5k -> mốc mới:

| | Hộp 7,5k | Hộp 10k | Bóng 7,5k | Bóng 10k |
|---|---|---|---|---|
| Kẹp | 2->3 | 2->12 | 1->0 | 1->2 |
| Nâng >= 2 cm | 1->2 | 1->10 | 0->0 | 0->0 |
| Đạt | 1->2 | 1->7 | 0->0 | 0->0 |
| XY trung vị (cm) | 13,3->4,3 | 13,3->4,3 | 13,2->3,5 | 13,2->3,9 |

Hộp 10k: seed mới đạt 2505, 2506, 2508, 2510, 2515, 2518; không seed nào mới hỏng. Bóng: không seed nào mới đạt hay mới hỏng.

Bàn giao cố định (đo riêng khâu gắp), 20 seed, 5k -> 10k:

| | Hộp | Bóng |
|---|---|---|
| Kẹp | 17->17 | 14->12 |
| Nâng >= 2 cm | 17->17 | 12->10 |
| Đạt | 14->16 | 12->9 |
| XY trung vị (cm) | 2,9->2,8 | 3,0->2,6 |

Hộp: mới đạt 2502, 2505, 2506, 2512; mới hỏng 2515, 2518. Bóng: mới hỏng 2511, 2513, 2519, không seed mới đạt.

Bốn lệnh, 10 bố cục x 4 lệnh = 40 ván:

| | 5k | 10k |
|---|---|---|
| Đạt | 0/40 | 2/40 |
| Chọn đúng vật | 10/40 | 11/40 |
| Bố cục cả 4 lệnh chọn đúng | 0/10 | 0/10 |
| Bố cục 4 lệnh ra 4 vật khác nhau | 0/10 | 0/10 |

10k theo lệnh (đạt / chọn đúng): green_box 2/5 trên 10, green_ball 0/4, red_ball 0/1, red_box 0/1. Vật khác lọt vào bát ở 10k: green_ball 3, red_ball 2, red_box 2.

## 3. Đọc kết quả (phân biệt số đo và suy đoán)

Số đo:
- Hộp tự lái tốt lên rõ ở 10k (1/20 -> 7/20, kẹp 2 -> 12), nhưng gần như toàn bộ phần tăng đến sau 7,5k (7,5k mới 2/20).
- Bóng tự lái không cải thiện (đạt 0/20); đầu kẹp tới gần hơn (13 -> ~4 cm).
- Bàn giao bóng kém đi (đạt 12 -> 9), hộp không đổi đáng kể (14 -> 16).
- Cảnh bốn lệnh vẫn chưa phân biệt được vật theo lệnh: chọn đúng 11/40 (mức ngẫu nhiên giữa 4 vật là 10/40).

Suy đoán, chưa kiểm:
- Phần tăng của hộp có thể do demo phục hồi (hộp 96, bóng 96) hay chỉ do train thêm: chưa có lượt đối chứng (train 5k -> 10k trên dataset cũ), nên không tách được hai nguyên nhân.
- Bàn giao bóng giảm 12 -> 9 (3 seed) có thể là nhiễu của 20 seed; chưa lặp lại.
- Lệnh chữ chưa được học là vấn đề dữ liệu / tín hiệu lệnh hay chưa đủ bước: chưa điều tra.

## 4. Việc không làm hoặc chưa làm

- Chưa chấm đủ 774 seed; chưa chấm 10k trên bộ validation 2500-2999 như quy ước (`AGENTS.md`).
- Chưa chấm four30 (seed 9100-9129) để xác nhận mốc.
- Chưa tách ảnh hưởng của demo phục hồi bằng đối chứng.
- Chưa nối 10k -> 20k (hết unit Colab).

## 5. Sự cố khi chạy (ảnh hưởng tới chi phí, không ảnh hưởng kết quả)

- Lượt train 5k -> 10k đầu tiên bị chính đoạn kiểm tra đọc dataset trong `Ctx.train_until` kill sau khoảng 30 phút: log chạy `set -x` in lại lệnh grep, mẫu `dataset.num_frames=[0-9]*` khớp dòng đó với 0 chữ số nên `N` rỗng. Chẩn đoán lần đầu (mã màu ANSI) sai. Lượt train thứ hai chạy lại từ 005000 (kết quả ở trên là của lượt này), được giữ bằng cách dừng script bọc rồi dùng watcher dừng ở 010000. Sửa regex ở commit `0ab447b`.
- Khoảng 30 phút L4 của lượt đầu mất trắng.

## 6. Tái lập

Checkpoint: `cam_b/outputs/train/smolvla_four_colab/checkpoints/{005000,007500,010000}`. Notebook: `learning/colab/so101_cam_b_colab.ipynb` mục 6b. Công cụ: `learning/colab/ckpt_tools.py`, `milestone_compare.py`, `learning/dataset_edit.py`, `learning/dagger.py` (`miss-or-drop`), `learning/eval_policy.py --teacher-until-close`.

## 7. Debug theo seed và theo từ trong lệnh (06/12)

Đối chiếu trực tiếp bảy JSON trong thư mục Drive `cam_b/eval`: `four20_b_{005000,010000}`, `smol1_{5k,010000}_box`, `smol1_010000_ball`, `hand_{005000,010000}_ball`. Các số dưới đây lấy từ lượt chấm gốc. Chưa có replay 10k từng khung để xác định lúc bóng bắt đầu lăn.

### Lệnh màu có đi vào dữ liệu và bộ chấm?

Đã đọc `meta/tasks.parquet` và metadata episode của hai bộ nguồn trên D. Câu lệnh là “Pick up the {red/green} {box/ball} and place it in the bowl”. Xanh là **xanh lá**. Bộ bốn vật có 200 hộp đỏ, 199 bóng đỏ, 199 hộp xanh, 199 bóng xanh trước lọc. Đối chiếu record_log của các shard và bỏ đúng ván 8047 hộp đỏ còn **199 bố cục đủ cả bốn lệnh**. Bộ một vật ban đầu có 500 hộp đỏ và 500 bóng đỏ. Do đó tổng số ván theo màu của hai bộ nguồn lệch về đỏ, trong khi riêng phần dạy lựa chọn bốn vật đã cân bằng.

Bộ ghi lấy câu từ `four_objects.COMMANDS[target]`. Khi chấm, evaluator đặt `fn.command`, reset policy rồi chuyển đúng câu vào `predict_action(..., task=task)`. Dựng lại cam B tại seed 9000 và 9005 cho từng lệnh. Ở bước đầu, cả trạng thái khớp lẫn ảnh rear và wrist đều giống hệt giữa bốn lệnh ở mỗi seed (0 phần tử khác nhau). Kiểm tra này xác nhận đầu vào cảnh và đường truyền câu lệnh trong code. Mức model phản ứng với từng từ còn cần đo với cùng nhiễu.

### Mạng nhầm màu hay nhầm hình?

Ma trận 10k, mỗi hàng là 10 lần yêu cầu cùng một vật. Cột là vật gần tay nhất ở lần đầu ra lệnh khép. Bộ chấm vẫn gán vật khi khép giữa khoảng trống.

| Yêu cầu | Chọn hộp đỏ | Chọn bóng đỏ | Chọn hộp xanh | Chọn bóng xanh |
|---|---:|---:|---:|---:|
| Hộp đỏ | 1 | 5 | 2 | 2 |
| Bóng đỏ | 2 | 1 | 3 | 4 |
| Hộp xanh | 2 | 0 | 5 | 3 |
| Bóng xanh | 3 | 3 | 0 | 4 |

Ở 5k → 10k, đúng màu **20 → 21/40**, đúng hình **22 → 22/40**, đúng cả hai **10 → 11/40**. Mốc đoán đều lần lượt là 20, 20 và 10. Ở 9005 ba lệnh cho cùng lựa chọn bóng xanh. Ở 9000 có ba lựa chọn đúng, riêng lệnh hộp xanh dẫn tới hộp đỏ. Bốn rollout hiện tại lấy nhiễu SmolVLA riêng, vì vậy thay đổi lựa chọn giữa hai lượt chưa chứng minh ảnh hưởng của từ màu.

### Bóng một vật

Tự lái 10k có 18/20 seed không có bước hai má cùng chạm. Seed 2509 chạm 1 bước và nâng 0 mm. Seed 2515 chạm 5 bước, nâng 12 mm. Cả 20 đều dưới ngưỡng 20 mm. Tại cú khép đầu, đầu kẹp nằm về phía X âm so với tâm bóng ở 16/20 seed (tọa độ thế giới). Nên kiểm tra lệch có phụ thuộc vùng đặt bóng trước khi cân nhắc bất cứ bù trừ tọa độ nào.

Chín seed bàn giao đạt trong khi tự lái hỏng là **2503, 2504, 2505, 2507, 2508, 2509, 2510, 2514, 2517**. Bảng ghi (đầu kẹp − tâm vật) ở lần khép đầu. Hai cột cuối là tổng số bước kẹp và độ nâng lớn nhất trong cả ván.

| Vật, seed | Chế độ | XYZ (mm) | Bước kẹp | Nâng (mm) | Đạt |
|---|---|---|---:|---:|---|
| Bóng 2504 | 10k tự lái | −68, −14, +32 | 0 | 0 | Không |
| Bóng 2504 | 10k bàn giao | −6, −33, −11 | 42 | 86 | Có |
| Bóng 2509 | 10k tự lái | −11, +5, +19 | 1 | 0 | Không |
| Bóng 2509 | 10k bàn giao | −21, −2, −8 | 72 | 75 | Có |
| Bóng 2513 | 5k bàn giao | +9, −27, −14 | 40 | 79 | Có |
| Bóng 2513 | 10k bàn giao | 0, −24, +2 | 1 | 0 | Không |
| Hộp 2510 | 5k tự lái | −433, −94, +15 | 0 | 0 | Không |
| Hộp 2510 | 10k tự lái | −60, +15, +20 | 28 | 50 | Có |

2504 ưu tiên xem quá trình căn ngang và hạ tay. 2509 đặc biệt hữu ích vì khi tự lái, XY còn gần hơn bàn giao nhưng đầu kẹp cao hơn và tiếp xúc chỉ một bước. Hộp 2510 cho thấy điểm khép đầu đã gần hơn và ván kết thúc thành công. Chỉ timeline mới cho biết có gắp hụt rồi tìm lại hay không.

### Quyết định trước lần train tiếp

1. Giữ 10k làm đối chứng. Với bóng, dựng hai cặp tự lái/bàn giao 2504 và 2509, cặp bàn giao 2513 ở hai checkpoint, và hộp 2510 ở hai checkpoint. Đồng bộ theo cú khép đầu, đọc cả quỹ đạo XYZ, dịch chuyển bóng và tiếp xúc từng ngón. Nếu bóng đã bị đẩy trước khi khép thì sửa đoạn tiếp cận trong demo. Nếu tới đúng vị trí nhưng mất tiếp xúc trong lúc đóng hoặc nâng thì sửa đoạn giữ kẹp tương ứng.
2. Với bốn vật, giữ ảnh, trạng thái và cùng chuỗi nhiễu cho bốn lệnh ở mỗi bố cục. Reset cả hàng đợi action trước mỗi lượt. So hai cặp chỉ đổi màu và hai cặp chỉ đổi hình. Đo hướng đi trước khép, khoảng cách đến từng vật, ID tiếp xúc và ID vào bát. Dùng 9000 và 9005 để xem ví dụ, dùng cả 10 bố cục để quyết định.
3. Nếu đổi từ màu vẫn cho gần cùng quỹ đạo ngay khi tay bắt đầu rẽ, thử tăng tần suất lấy **các đoạn tiếp cận cùng bố cục nhưng khác lệnh** từ 199 bộ bốn đã có. Giữ các demo gắp một vật để theo dõi kỹ năng hộp/bóng. Nếu hướng đi đổi đúng theo lệnh nhưng cú khép sai, ưu tiên sửa điều khiển cuối quỹ đạo. Chọn hướng theo phép đo trước khi thu thêm demo hoặc nối lên 20k.

## 8. Replay kiểm chứng trên máy, góc B

Nạp checkpoint `D:/vla/cam_b/10k/pretrained_model`, rear + wrist, 10 action mỗi lần dự đoán, tối đa 500 bước. Replay một vật dùng evaluator chuẩn với nhiễu mặc định và seed của ván như lượt chấm. Bảng dưới là các bước trong replay local (khung 0 là trạng thái ban đầu). “Dịch” là bước đầu tâm vật dịch ngang hơn 5 mm so với ban đầu.

| Replay | Khép lần đầu | Chạm vật lần đầu | Dịch | Hai ngón cùng kẹp | Kết quả |
|---|---:|---:|---:|---|---|
| Hộp 2510, 5k tự lái | 79 | – | – | 0 bước | Hỏng |
| Hộp 2510, 10k tự lái | 79 | 130 | 131 | 0 bước | Hỏng trên máy, Colab đạt |
| Hộp 2505, 10k tự lái | 56 | 62 | 65 | 105 bước | Nâng 87 mm, đạt sau 186 bước |
| Bóng 2504, 10k tự lái | 40 | 52 | 53 | 0 bước | Hỏng |
| Bóng 2504, 10k bàn giao | 38 | 44 | 45 | 43 bước | Nâng 86 mm, đạt |
| Bóng 2509, 10k tự lái | 65 | 65 | 66 | 0 bước | Hỏng |
| Bóng 2509, 10k bàn giao | 54 | 54 | 55 | 71 bước | Nâng 75 mm, đạt |
| Bóng 2513, 5k bàn giao | 47 | 52 | 53 | 40 bước | Nâng 77 mm, đạt |
| Bóng 2513, 10k bàn giao | 47 | 52 | 53 | 1 bước | Nâng 0 mm, hỏng |

**2504:** ngay khi ra lệnh khép, tay còn cách tâm bóng khoảng 65 mm theo phương ngang, cao hơn 29 mm. Đến bước 52 má động chạm một phía khi lệnh kẹp đã chuyển sang mở. Bóng lăn đi ở bước kế. **2509:** tay tới gần hơn, nhưng ở bước 65 thân gripper chạm bóng khi hai má chưa ôm được bóng. Từ bước 66 bóng dịch đi trong lúc hàm còn đang đóng. Hai ván đều hỏng trước khi có một lần giữ bóng ổn định. Cùng checkpoint và cùng vị trí bóng, hai lượt bàn giao đều giữ được bóng và hoàn thành.

**2510:** sai lệch ngang ở cú khép đầu giảm từ khoảng 435 mm xuống 77 mm trên máy. Đến bước 130 má động đẩy hộp, sau đó robot vẫn chưa kẹp được bằng cả hai má. Colab 10k từng đạt trên seed này. Replay local chỉ xác nhận phần tiếp cận đã gần hơn và kết quả cuối có thể thay đổi giữa các lần tái lập.

**2513 bàn giao:** hai mốc cùng bắt đầu lái ở bước 46 và ra lệnh khép ngay bước 47. Ở 5k, đầu kẹp thấp hơn tâm bóng 14 mm, giữ được 40 bước. Ở 10k, đầu kẹp cao hơn tâm bóng 1 mm và chỉ kẹp thoáng qua. Khác biệt ở tư thế và chuyển động trong lúc đóng đáng xem hơn giả thuyết khép muộn trên seed này.

Mở từng cặp trong Studio, các link bắt đầu tại bước khép hoặc ngay trước va chạm.

| Tình huống | Lượt thứ nhất | Lượt đối chứng |
|---|---|---|
| Bóng 2504 | [Tự lái](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_sphere_auto_dec06&episode=0&step=40&view=analysis) | [Bàn giao](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_sphere_hand_dec06&episode=0&step=38&view=analysis) |
| Bóng 2509 | [Tự lái](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_sphere_auto_dec06&episode=1&step=64&view=analysis) | [Bàn giao](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_sphere_hand_dec06&episode=1&step=53&view=analysis) |
| Bóng 2513 bàn giao | [5k](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_5k_sphere_hand_dec06&episode=0&step=47&view=analysis) | [10k](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_sphere_hand_dec06&episode=2&step=47&view=analysis) |
| Hộp 2510 tự lái | [5k](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_5k_box_n10_debug&episode=0&step=79&view=analysis) | [10k](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_box_auto_dec06&episode=0&step=79&view=analysis) |

[Hộp 2505, một lượt 10k tự lái thành công trên máy](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_box_check_dec06&episode=0&step=55&view=analysis).

### Đổi lệnh trong cùng cảnh, giữ nguyên nhiễu dự đoán

Chạy 40 lượt trên 9000–9009. Mỗi bố cục reset về cùng trạng thái, cùng chuỗi nhiễu sinh từ CPU theo seed và reset hàng đợi action trước mỗi lệnh. Lưu nguyên ván cho 9000 và 9005 (8 replay). Ở tám bố cục còn lại chỉ chạy tới khi có số đo ở bước 30 và lần khép đầu. Vì vậy mẫu 40 dùng để chấm lựa chọn đầu tiên. Chỉ tám replay đầy đủ dùng để xem chuyện gì xảy ra sau đó.

| Phép đo cặp | Chỉ đổi màu, giữ hình | Chỉ đổi hình, giữ màu |
|---|---:|---:|
| Số cặp trên 10 bố cục | 20 | 20 |
| Hai lệnh vẫn dẫn về cùng ID ở cú khép đầu | 15/20 | 10/20 |
| Cả hai lệnh trong cặp đều chọn đúng ID | 0/20 | 2/20 |
| Khoảng cách ngang giữa hai vị trí tay ở bước 30, trung vị | 9,4 mm | 12,5 mm |
| Cặp có thay đổi vị trí tay đúng chiều giữa hai vật ở bước 30 | 11/20 | 8/20 |

Đúng cả màu và hình **10/40**, đúng riêng màu **24/40**, đúng riêng hình **20/40**. Đây là phép thử local với nhiễu ghép cặp. Lượt chấm gốc trên Drive cho 11/40 với cách lấy nhiễu khác. Vật gần nhất tại lần khép đầu cách tay trung vị 48,5 mm theo XY. Trong 25/40 lượt khoảng cách này lớn hơn 40 mm. ID gần nhất vì thế chỉ mô tả hướng chọn. Khi đổi chữ, tay có thay đổi quỹ đạo; thay đổi ở bước 30 thường nhỏ và thiếu nhất quán theo vị trí của vật được yêu cầu.

- [Bố cục 9005, lệnh bóng đỏ](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_four_9005_fixed&episode=1&step=43&view=analysis) và [cùng bố cục, lệnh bóng xanh](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_four_9005_fixed&episode=3&step=54&view=analysis). Cả bốn lệnh có cùng ID gần nhất là bóng xanh. Lệnh bóng đỏ chạm bóng xanh ở bước 49, không giữ được. Với lệnh bóng xanh, hai má kẹp bóng xanh ở bước 61 và cuối cùng bỏ đúng vật vào bát. Trong cả bốn lượt, chỉ lượt này hoàn thành.
- [Bố cục 9000, lệnh hộp đỏ](http://127.0.0.1:8765/lab/#/replay?source=file%3Asmol_b_10k_four_9000_fixed&episode=0&step=30&view=analysis). Cả bốn lượt đều không có lần hai má cùng kẹp bất kỳ vật nào. Lệnh bóng đỏ có ID gần nhất đúng nhưng tay còn cách bóng 71 mm ở lần khép đầu.

**Hướng thử cho vòng sau.** Dùng 199 bộ bốn demo có sẵn. Tăng tần suất lấy mẫu đoạn thầy bắt đầu rẽ, cân bằng theo bốn lệnh và ghép các đoạn cùng bố cục để kiểm tra hướng action khi chỉ đổi màu hoặc hình. Đánh giá checkpoint bằng số cặp **cả hai lệnh đều chọn đúng**, giữ cùng nhiễu. Với bóng, ưu tiên demo chỉnh lại tư thế khi má động hoặc thân kẹp sắp đẩy bóng, rồi gắp từ vị trí mới. Theo dõi hai chỉ số riêng: chọn đúng hướng và giữ được vật bằng hai má. Các replay hiện tại xác định hành vi hỏng; hiệu quả của cách lấy mẫu và demo sửa sai cần được kiểm tra ở vòng sau.

### Sau cú hụt và giới hạn chấm

Ở 2504 tự lái, 2509 tự lái và 2513 bàn giao, tâm bóng xuống dưới 10 cm so với gốc tọa độ thế giới ở bước 145, 93 và 210. Trong 100 bước cuối của cả ba lượt, bóng ở độ cao 2 cm trên sàn. Đầu kẹp vẫn đi tổng cộng 1,36 m, 1,42 m và 1,32 m theo XY, quanh một vùng nhỏ trên bàn. Đây là chuyển động lặp sau khi mất vật. Snapshot replay không đo được mức đóng góp của từng camera. Hộp 2510 khác ba quả bóng: hộp còn trên bàn ở cuối ván và vẫn có thể dạy tìm lại.

Tự lái và bàn giao đều là phép **chấm** checkpoint đã cố định. Tự lái dùng AI ngay từ bước đầu. Bàn giao dùng thầy đến ngay trước cú khép của thầy, rồi AI tự khép, nâng, mang đi và thả. DAgger trong bộ v2 đi theo chiều ngược lại: AI 5k lái trước, thầy sửa từ trạng thái AI đã tới, rồi đoạn sửa được dùng cho lần fine-tune lên 10k. Bộ lọc chỉ giữ lượt kẹp, nâng ít nhất 2 cm và thành công. Kiểu dữ liệu đó chưa cung cấp nhãn cho hành vi dừng sau khi vật rớt khỏi bàn.

Đề xuất dùng AI 10k sinh tình huống mới trên seed thu demo riêng. Can thiệp khi tay có nguy cơ đẩy bóng, hoặc ngay sau va chạm khi vật còn trên bàn. Với cảnh wrist mất mục tiêu nhưng rear còn thấy, ghi thầy mở kẹp, lùi lên, tiếp cận vị trí mới rồi dùng wrist căn tâm. Thêm cả ca bị tay che tạm thời nhưng mục tiêu vẫn còn trên bàn. Nếu cả hai mất dấu, ghi một hành vi nhất quán: lùi về tư thế quan sát đã định, tìm lại trong khoảng ngắn, hết lượt tìm thì giữ tư thế. Dạy giữ cần nhãn lệnh giữ ở trạng thái đó. Nếu cần trả về trạng thái kết thúc, thêm điều kiện kết thúc riêng vì đầu ra policy hiện là sáu lệnh điều khiển. Trường hợp sim xác nhận vật đã rơi xuống sàn có thể kết thúc ngay và ghi lý do thất bại. Đánh giá riêng policy thuần và hệ có điều kiện dừng.

Trên 16 replay mới có lưu toàn ván, 5 lượt thành công ở 94–186 bước. Mô phỏng cắt ở 300 giữ đủ 5 lượt, giảm từ 6.134 xuống 3.934 bước (35,9%). Mẫu đã chọn để debug. Dùng `--max-steps 300` cho chấm nhanh một vật; chấm chính thức một vật ở 400 bước theo quy ước mới. Chỉ dùng 500 để tái lập số cũ hoặc khi quyết định chốt lại sau này. Giới hạn rollout ảnh hưởng chấm và thu dữ liệu. Fine-tune offline đọc các khung đã lưu với số bước optimizer định trước.
