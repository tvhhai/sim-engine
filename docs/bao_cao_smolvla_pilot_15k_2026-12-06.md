# SmolVLA góc B · lô sửa lỗi và kế hoạch chấm sau mốc 10k

## Lô 48 ván dùng cho mục 6c

Chạy thêm checkpoint 10k trên 62 seed thu dữ liệu riêng trong khoảng 62 phút. Giữ thêm 8/22 hộp (151000–151021) và 24/40 bóng (152000–152039). Cộng với lô thử là 48 demo đạt trên 90 seed. Mọi ván được giữ đều có hai má kẹp, nâng ít nhất 2 cm và bỏ vào bát từ tình huống vật đã dịch trên bàn. Chỉ lấy quan sát và action từ lúc thầy tiếp quản. Đây là dữ liệu sửa cú gắp, điểm tự lái của checkpoint mới sẽ đo sau train.

| Vật | Tổng giữ | Dịch dưới 3 cm | Từ 3 đến dưới 10 cm | Từ 10 cm trở lên | Trung vị |
|---|---:|---:|---:|---:|---:|
| Hộp | 16 | 7 | 9 | 0 | 3,94 cm |
| Bóng | 32 | 2 | 16 | 14 | 9,31 cm |

Độ dịch là khoảng cách XY từ vị trí vật đầu ván tới vị trí vật ở bước thầy kẹp lại. Khi chia theo trục chiếm ưu thế (+X, −X, +Y, −Y), hộp có 5/4/3/4 ván và bóng có 8/12/6/6 ván. Bốn ván hộp hướng −Y đều đến từ lô mới. Với bóng, ca lệch dưới 3 cm vẫn ít. Seed 152032, 152008 và 152030 là ba ví dụ mới lệch lần lượt 2,52 cm, 9,36 cm và 41,88 cm.

Bộ sửa có **6.942 khung cho mỗi camera**. Đã so từng tệp của 16 ván ban đầu với ZIP cũ, kiểm 90 seed khác nhau, giải mã toàn bộ khung rear và wrist, so dấu vân tay từng ván trước và sau khi gộp, đối chiếu timestamp, nhãn, action và state. ZIP mục 6c là `D:/vla/cam_b/datasets/smol10k_recovery48.zip`, 46.954.535 byte, SHA-256 `ef0f871caa790a6c490dd0357b190252e427870446cbb185a923fd4a7d1da2f2`. Mục 6c lưu vào run `smolvla_b_paired15k_r48`. Với bộ cũ 302.364 khung trên Drive, tổng mới cần đúng **309.306 khung**.

Mã thu nằm ở `learning/recovery_pilot.py --extend`. `learning/recovery_release.py` kiểm dữ liệu khi đóng ZIP và đối chiếu 48 ván ở cuối bộ train. Đường gộp trong `learning/merge_datasets.py` và ô B giữ tệp video gốc để đối chiếu hình ảnh và timestamp sau bước lọc ván lỗi. Ô A kiểm SHA của ZIP, ô B đối chiếu SHA của model 10k dùng để thu. Ô E ghi cả số ván AI tự nâng lại và số ván AI tự nâng lại rồi bỏ vào bát.

Kiểm cuối trên máy đã gộp 1.000 ván một vật, 797 ván bốn vật và 48 ván sửa, rồi loại đúng episode 1576 (hộp đỏ, 500 khung). LeRobot đọc được batch thực từ 1.844 ván, 283.932 khung sau lọc, đúng bốn lệnh cùng bố cục, hai camera và chuỗi 50 action. Đã so lại toàn bộ state, action, nhãn, tệp video và mốc thời gian của cả 48 ván trong bộ sau lọc với dữ liệu nguồn. Bảy kiểm thử bàn giao và so checkpoint đều đạt. Các phần dữ liệu chỉ có trên Drive được kiểm khi chạy ô B. Chưa chạy train hoặc chấm checkpoint mới trên Colab.

## Hai hành vi cần kiểm tra

- **Colab/Drive, lượt chấm gốc:** 5k chọn đúng 10/40, 10k chọn đúng 11/40. [Báo cáo mốc 10k](bao_cao_smolvla_10k_2026-12-06.md)
- **Local, lượt chẩn đoán khác trên checkpoint 10k:** 10/40 đúng ở lần khép đầu, và 0/20 cặp đổi màu đúng cả hai lệnh. Cùng nhiễu cho bốn lệnh trong mỗi seed 9000–9009. Mỗi seed cho hai cặp đổi màu, một cặp hộp và một cặp bóng. Chọn vật được quy theo ID gần tay nhất ở lần khép đầu. Bảng dưới là giá trị `chosen` trích từ `outputs/four_10k_paired_dec06.json`, mỗi cột là lệnh. Đây là chẩn đoán lượt chọn đầu, mốc đối chứng cho vòng 48 ván lấy từ ô D với cùng cấu hình chấm ở cả ba checkpoint.

| Seed | red_box | red_ball | green_box | green_ball |
|---|---|---|---|---|
| 9000 | red_ball | red_ball | red_box | red_ball |
| 9001 | red_ball | red_box | red_ball | green_box |
| 9002 | green_box | green_ball | green_box | green_ball |
| 9003 | red_box | red_box | red_box | green_box |
| 9004 | red_box | red_box | red_box | red_box |
| 9005 | green_ball | green_ball | green_ball | green_ball |
| 9006 | red_ball | red_ball | red_ball | red_ball |
| 9007 | red_box | red_box | red_box | red_box |
| 9008 | red_box | red_ball | green_ball | red_ball |
| 9009 | green_ball | red_box | green_ball | green_box |


## Lô thử 16 ván ban đầu

Lô đầu đạt 3 hộp và 3 bóng, sau đó tăng lên 8 mỗi loại. Tổng cộng đã thử 28 seed độc lập với bộ chấm, giữ 16 ván. Mỗi cột khoảng cách dưới đây là trung vị trên các ván được giữ, đo theo XY từ điểm cuối tay máy ở lần kẹp hai má đầu tiên của thầy.

| Vật | Seed thử | Ván giữ | Tay cách vị trí ban đầu | Tay cách vị trí lúc kẹp | Độ nâng trung vị |
|---|---:|---:|---:|---:|---:|
| Hộp | 8 | 8 | 41,7 mm | 21,2 mm | 75,9 mm |
| Bóng | 20 | 8 | 122,4 mm | 19,9 mm | 73,4 mm |

Trong 12 seed bóng bị loại, thầy hỏng 8 ván, 1 ván thầy đạt nhưng không qua tiêu chí căn lại, 1 ván AI tự làm được, 1 ván bóng rời bàn và 1 ván không xảy ra dịch chuyển đủ ngưỡng. Có 2.169 khung quan sát kèm action thầy, đã giải mã đủ 2.169 khung cho từng camera và kiểm tra thứ tự khung, nhãn lệnh, dữ liệu số hữu hạn cho toàn bộ 16 ván. Ảnh mẫu hộp 141000 và bóng 142019 ghi thời điểm bàn giao, tiếp xúc và sau khi kẹp.

Tệp thử 16 ván `D:/vla/cam_b/datasets/smol10k_recovery.zip` có 14.593.261 byte, SHA-256 `803c8801d6ee229b6c7566edd4dbf03f3b0e57f5bffa3db0355ff5a88b2021ae`. Mã này dùng để đối chiếu bản 16 ván khi gộp.

Đã thử gộp bộ bốn vật với lô sửa trên máy. Việc đối chiếu từng nhãn và mã băm action riêng lẻ ban đầu không phân biệt được các demo trùng quỹ đạo. Đã sửa bằng cách lưu chỉ số ván gốc và kiểm tra theo thứ tự toàn bộ 796 ván. Sau khi bỏ ván lỗi, LeRobot đọc được batch thật từ bộ thử 812 ván, 136.910 khung, đúng bốn lệnh, hai camera và action 50 × 6. Bảy kiểm thử hiện có về bàn giao và so checkpoint đã đạt. Bộ dự kiến của vòng 16 ván có 304.533 khung.

## Cách tạo dữ liệu

- `learning/turn_manifest.py` đối chiếu lệnh và số khung với nhật ký ghi demo, loại ván hộp đỏ seed 8047 đã xác định lỗi. Còn 199 bố cục × 4 lệnh = 796 demo đầy đủ. Mốc rẽ là bước đầu tiên trước khi khép mà độ chênh lớn nhất giữa bốn action xoay đế vượt 0,06. Trên dữ liệu thật, bước rẽ sớm nhất là 17, trung vị 20, muộn nhất 30. Đây là dấu hiệu bắt đầu tách hướng trong bộ bốn, có thể có hai vật nằm gần cùng hướng.
- `learning/recovery_pilot.py` cho checkpoint 10k tự lái cảnh một vật đỏ, hộp từ seed 141000, bóng từ 142000. `learning/dagger.py` bàn giao khi vật còn trên bàn, ngoài bát, đã dịch ít nhất 10 mm trước lần kẹp hai má đầu tiên. Tình huống gắp hụt trong đó vật vẫn nằm yên thuộc nhóm khác. Các ván trước khép và sau gắp hụt từ vòng cũ vẫn có trong bộ train.
- Thầy dùng trạng thái mô phỏng sau cú đẩy. Chỉ ghi từ lúc tiếp quản, mỗi quan sát ghép với action tiếp theo của thầy. Giữ ván khi có tiếp xúc hai má, nâng ít nhất 20 mm, vào bát trong giới hạn 400 khung thầy, và ở cú kẹp đầu tâm tay gần vị trí thực của vật hơn vị trí ban đầu ít nhất 3 mm theo XY. Camera rear B và cổ tay, 30 fps. Nhật ký trong ZIP bao gồm cả các seed bị loại.
- `learning/paired_train.py` đối chiếu nhãn lệnh và mã băm toàn chuỗi action sau khi gộp dữ liệu. Mỗi batch đủ 16 lấy bốn mẫu từ cùng bố cục tại cùng độ lệch −4 đến +4 bước quanh mốc rẽ, một mẫu từ lô sửa, 11 mẫu từ toàn bộ dữ liệu. Nhãn train vẫn là 50 action tương lai theo từng demo. Cách này thay đổi tần suất lấy mẫu, giữ nguyên hàm loss của SmolVLA.

## Chạy Colab

Mở notebook góc B trên nhánh `my-work`, chạy mục 1 rồi chuyển thẳng tới **6c**. Ô **A** nhận ZIP nhỏ một lần. Ô **B** chuẩn bị dữ liệu, dùng lại 192 demo sửa cũ trên Drive, ghim thống kê theo checkpoint 10k rồi đọc thử một batch thật. Bấm ô **P** mỗi khi muốn xem tiến độ, thời gian đã chạy, ETA và log gần nhất khi lỗi. Mỗi lần bấm chỉ in một lượt. Đợi B báo xong rồi mới bấm **C** để nối 10k → 12,5k → 15k, giữ optimizer và lịch học, lưu run riêng. Chạy **P** sau C. Khi train xong bấm **D** để chấm, **P** để theo dõi và **E** để đọc kết quả. Ước tính trước khi có log là khoảng 91 phút train nếu giữ 1,09 giây/bước và 100 phút chấm nếu trung bình 25 giây/lượt.

## Khi nào dừng

Chấm cả ba mốc trên cùng 20 seed hộp và 20 seed bóng (tối đa 300 bước cho sàng lọc), cùng 10 bố cục × 4 lệnh (500 bước, cố định nhiễu theo bố cục). Tổng 240 lượt. Báo số cặp đổi màu cùng đúng /20, đúng vật /40, kẹp hai má, nâng 2 cm, bỏ vào bát, và trong các ván vật dịch trước khi kẹp có bao nhiêu ván AI tự nâng lại được. Với tỷ lệ phục hồi phải xem cả tử số lẫn số ván bị đẩy vì mẫu số có thể đổi theo checkpoint. Chỉ số chọn vật là vật gần tay ở lần khép đầu, cần đọc cùng kết quả gắp và bỏ bát.

Chốt ngưỡng sàng lọc trước khi chạy. So từng checkpoint 12,5k và 15k với 10k ở ô D trên cùng seed và nhiễu:

- **Đổi màu:** tăng ròng ít nhất **4/20 cặp** đúng cả hai lệnh, với cặp mới đúng trải trên ít nhất **3 bố cục**.
- **Gắp lại bóng:** tăng ròng ít nhất **4 ván tự nâng lại rồi bỏ vào bát trên 20 seed bóng cố định**. Khi quyết định, dùng số đếm trên cả 20 seed. Tỷ lệ trên số ván có cú đẩy chỉ dùng để giải thích vì mẫu số có thể thay đổi.
- Một checkpoint chỉ đi tiếp nếu đạt ít nhất một ngưỡng và số ván bỏ vào bát không giảm từ **3 ván trở lên** ở bất kỳ nhóm hộp, bóng hoặc bốn vật nào. Nếu cả hai checkpoint đều dưới ngưỡng hoặc bị giảm như trên, dừng ở 15k. Nếu có checkpoint qua ngưỡng, chấm validation rộng hơn trước khi cấp thêm GPU. Các mốc này là tiêu chí sàng lọc thực dụng, cần xác nhận trên mẫu rộng hơn trước khi kết luận cải thiện.
