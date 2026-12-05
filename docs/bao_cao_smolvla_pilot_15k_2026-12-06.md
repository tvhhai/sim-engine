# SmolVLA góc B · lô sửa lỗi và kế hoạch chấm sau mốc 10k

## Hai hành vi cần kiểm tra

Khi giữ nguyên bố cục rồi đổi lệnh, mốc 10k chọn đúng vật 10/40 lần trong phép chấm local giữ cùng nhiễu, và chọn đúng cả hai lần trong 0/20 cặp chỉ đổi màu. Mục tiêu thứ hai là gắp lại sau khi chính tay máy làm vật dịch chỗ. Bàn giao có thể xác minh rằng một tình huống còn cứu được. Điểm sau fine-tune chỉ tính khi SmolVLA tự điều khiển từ đầu đến hết ván. [Báo cáo mốc 10k](bao_cao_smolvla_10k_2026-12-06.md)

## Kết quả thu trên máy

Lô đầu đạt 3 hộp và 3 bóng, sau đó tăng lên 8 mỗi loại. Tổng cộng đã thử 28 seed độc lập với bộ chấm, giữ 16 ván. Mỗi cột khoảng cách dưới đây là trung vị trên các ván được giữ, đo theo XY từ điểm cuối tay máy ở lần kẹp hai má đầu tiên của thầy.

| Vật | Seed thử | Ván giữ | Tay cách vị trí ban đầu | Tay cách vị trí lúc kẹp | Độ nâng trung vị |
|---|---:|---:|---:|---:|---:|
| Hộp | 8 | 8 | 41,7 mm | 21,2 mm | 75,9 mm |
| Bóng | 20 | 8 | 122,4 mm | 19,9 mm | 73,4 mm |

Trong 12 seed bóng bị loại, thầy hỏng 8 ván, 1 ván thầy đạt nhưng không qua tiêu chí căn lại, 1 ván AI tự làm được, 1 ván bóng rời bàn và 1 ván không xảy ra dịch chuyển đủ ngưỡng. Có 2.169 khung quan sát kèm action thầy, đã giải mã đủ 2.169 khung cho từng camera và kiểm tra thứ tự khung, nhãn lệnh, dữ liệu số hữu hạn cho toàn bộ 16 ván. Ảnh mẫu hộp 141000 và bóng 142019 ghi thời điểm bàn giao, tiếp xúc và sau khi kẹp.

Tệp bàn giao `D:/vla/cam_b/datasets/smol10k_recovery.zip` có 14.593.261 byte, SHA-256 `803c8801d6ee229b6c7566edd4dbf03f3b0e57f5bffa3db0355ff5a88b2021ae`. Ô A so khớp mã này trước khi cho dùng ZIP.

Đã thử gộp bộ bốn vật với lô sửa trên máy. Việc đối chiếu từng nhãn và mã băm action riêng lẻ ban đầu không phân biệt được các demo trùng quỹ đạo. Đã sửa bằng cách lưu chỉ số ván gốc và kiểm tra theo thứ tự toàn bộ 796 ván. Sau khi bỏ ván lỗi, LeRobot đọc được batch thật từ bộ thử 812 ván, 136.910 khung, đúng bốn lệnh, hai camera và action 50 × 6. Bảy kiểm thử hiện có về bàn giao và so checkpoint đã đạt. Ô B lặp lại phép kiểm batch trên bộ đầy đủ của Drive và yêu cầu chính xác **304.533 khung** trước khi train.

## Cách tạo dữ liệu

- `learning/turn_manifest.py` đối chiếu lệnh và số khung với nhật ký ghi demo, loại ván hộp đỏ seed 8047 đã xác định lỗi. Còn 199 bố cục × 4 lệnh = 796 demo đầy đủ. Mốc rẽ là bước đầu tiên trước khi khép mà độ chênh lớn nhất giữa bốn action xoay đế vượt 0,06. Trên dữ liệu thật, bước rẽ sớm nhất là 17, trung vị 20, muộn nhất 30. Đây là dấu hiệu bắt đầu tách hướng trong bộ bốn, có thể có hai vật nằm gần cùng hướng.
- `learning/recovery_pilot.py` cho checkpoint 10k tự lái cảnh một vật đỏ, hộp từ seed 141000, bóng từ 142000. `learning/dagger.py` bàn giao khi vật còn trên bàn, ngoài bát, đã dịch ít nhất 10 mm trước lần kẹp hai má đầu tiên. Tình huống gắp hụt trong đó vật vẫn nằm yên thuộc nhóm khác. Các ván trước khép và sau gắp hụt từ vòng cũ vẫn có trong bộ train.
- Thầy dùng trạng thái mô phỏng sau cú đẩy. Chỉ ghi từ lúc tiếp quản, mỗi quan sát ghép với action tiếp theo của thầy. Giữ ván khi có tiếp xúc hai má, nâng ít nhất 20 mm, vào bát trong giới hạn 400 khung thầy, và ở cú kẹp đầu tâm tay gần vị trí thực của vật hơn vị trí ban đầu ít nhất 3 mm theo XY. Camera rear B và cổ tay, 30 fps. Nhật ký trong ZIP bao gồm cả các seed bị loại.
- `learning/paired_train.py` đối chiếu nhãn lệnh và mã băm toàn chuỗi action sau khi gộp dữ liệu. Mỗi batch đủ 16 lấy bốn mẫu từ cùng bố cục tại cùng độ lệch −4 đến +4 bước quanh mốc rẽ, một mẫu từ lô sửa, 11 mẫu từ toàn bộ dữ liệu. Nhãn train vẫn là 50 action tương lai theo từng demo. Cách này thay đổi tần suất lấy mẫu, giữ nguyên hàm loss của SmolVLA.

## Chạy Colab

Mở notebook góc B trên nhánh `my-work`, chạy mục 1 rồi chuyển thẳng tới **6c**. Ô **A** nhận ZIP nhỏ một lần. Ô **B** chuẩn bị dữ liệu, dùng lại 192 demo sửa cũ trên Drive, ghim thống kê theo checkpoint 10k rồi đọc thử một batch thật. Ô **P** tự cập nhật mỗi phút, hiển thị tiến độ, thời gian đã chạy, ETA và log gần nhất khi lỗi. Đợi B báo xong rồi mới bấm **C** để nối 10k → 12,5k → 15k, giữ optimizer và lịch học, lưu run riêng. Chạy **P** sau C. Khi train xong bấm **D** để chấm, **P** để theo dõi và **E** để đọc kết quả. Ước tính trước khi có log là khoảng 91 phút train nếu giữ 1,09 giây/bước và 100 phút chấm nếu trung bình 25 giây/lượt.

## Khi nào dừng

Chấm cả ba mốc trên cùng 20 seed hộp và 20 seed bóng (tối đa 300 bước cho sàng lọc), cùng 10 bố cục × 4 lệnh (500 bước, cố định nhiễu theo bố cục). Tổng 240 lượt. Báo số cặp đổi màu cùng đúng /20, đúng vật /40, kẹp hai má, nâng 2 cm, bỏ vào bát, và trong các ván vật dịch trước khi kẹp có bao nhiêu ván AI tự nâng lại được. Với tỷ lệ phục hồi phải xem cả tử số lẫn số ván bị đẩy vì mẫu số có thể đổi theo checkpoint. Chỉ số chọn vật là vật gần tay ở lần khép đầu, cần đọc cùng kết quả gắp và bỏ bát.

Nếu cả hai mốc vẫn cho kết quả tương đương 10k, dừng ở 15k, đối chiếu những seed mới đạt và mới hỏng trước khi cấp thêm GPU. Nếu có tín hiệu lặp lại qua nhiều bố cục hoặc nhiều ván gắp lại, chấm checkpoint tốt hơn trên validation rộng hơn (400 bước cho một vật); chỉ dùng bộ 774 seed khi chốt kết quả. Tập 10 bố cục phù hợp để sàng lọc. Hai thay đổi cùng được đưa vào một lần train nên một lần chấm chỉ cho biết hiệu quả chung.
