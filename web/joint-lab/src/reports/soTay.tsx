// Sinh một lần từ docs/html/so_tay_lerobot_tay_that.html rồi giữ làm bản viết tay: sửa trực tiếp file này (bản gốc cho agent: docs/so_tay_lerobot_tay_that.md).
import { Cmd, type ReportDef } from "./ReportPage";

export const soTay: ReportDef = {
  title: "Sổ tay LeRobot: hai tay SO-101 thật",
  toc: [
    {"id": "cai-san", "label": "0. Đã cài sẵn"},
    {"id": "moi-truong", "label": "1. Mở môi trường"},
    {"id": "cam-day", "label": "2. Cắm dây và nguồn"},
    {"id": "lan-dau", "label": "3. Lần đầu trên laptop"},
    {"id": "doi-may", "label": "3b. Đổi máy: apply config"},
    {"id": "teleop", "label": "4. Teleop và kiểm tra"},
    {"id": "check", "label": "5. Script check_real_arms"},
    {"id": "hai-loi", "label": "6. Hai lỗi đang gặp"},
    {"id": "record", "label": "7. Ghi dataset"},
    {"id": "studio", "label": "7b. Studio: màn Tay thật"},
    {"id": "cham-ban", "label": "7c. Khớp sim với tay thật"},
    {"id": "chay-model", "label": "7d. Chạy model ACT"},
    {"id": "thu-tu", "label": "8. Thứ tự lệnh đầu-cuối"},
    {"id": "nhat-ky", "label": "9. Nhật ký đo"},
  ],
  Body: () => (
    <>
<header>
<h1>
Sổ tay LeRobot: hai tay{" "}
<span className="nowrap">
SO-101
</span>
{" "}thật trên laptop này
</h1>
<p>
Cắm leader + follower vào laptop Windows, kiểm tra từng tay, teleop, rồi ghi dataset. Mọi lệnh đã đối chiếu với{" "}
<b>
LeRobot 0.7.0
</b>
{" "}trong{" "}
<code>
D:/vla/venv-lerobot
</code>
{" "}(mã{" "}
<code>
lerobot/robots/so_follower
</code>
,{" "}
<code>
lerobot/motors/motors_bus.py
</code>
) và tài liệu{" "}
<a href="https://huggingface.co/docs/lerobot/so101">
SO-101
</a>
{" "}chính thức. Thứ tự lệnh từ đầu đến cuối: mục 8; đổi máy: mục 3b.
</p>
<p className="source">
Bản gốc:{" "}
<code>
docs/so_tay_lerobot_tay_that.md
</code>
{" "}· cập nhật 2026-12-11 · phần mô phỏng (camera, ACT) xem{" "}
<code>
docs/chuan_bi_tay_that.md
</code>
</p>
</header>
<h2 id="cai-san">
0. Đã cài sẵn trên máy (2026-12-10)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Thứ
</th>
<th>
Trạng thái
</th>
</tr>
<tr>
<td>
Python 3.12 + LeRobot 0.7.0 + torch 2.14 CUDA
</td>
<td>
Có sẵn trong{" "}
<code>
D:/vla/venv-lerobot
</code>
</td>
</tr>
<tr>
<td>
Driver động cơ Feetech
</td>
<td>
<b>
Mới cài
</b>
{" "}bằng lệnh dưới, thêm{" "}
<code>
rustypot 1.16.0
</code>
,{" "}
<code>
pyserial 3.5
</code>
,{" "}
<code>
deepdiff 8.6.2
</code>
,{" "}
<code>
pynput 1.8.2
</code>
{" "}(+{" "}
<code>
orderly-set
</code>
,{" "}
<code>
six
</code>
). Không đổi gói nào khác.
</td>
</tr>
<tr>
<td>
Lệnh CLI
</td>
<td>
<code>
lerobot-find-port
</code>
,{" "}
<code>
lerobot-setup-motors
</code>
,{" "}
<code>
lerobot-calibrate
</code>
,{" "}
<code>
lerobot-teleoperate
</code>
,{" "}
<code>
lerobot-find-joint-limits
</code>
,{" "}
<code>
lerobot-find-cameras
</code>
,{" "}
<code>
lerobot-record
</code>
,{" "}
<code>
lerobot-replay
</code>
,{" "}
<code>
lerobot-rollout
</code>
{" "}trong{" "}
<code>
D:/vla/venv-lerobot/Scripts
</code>
</td>
</tr>
<tr>
<td>
Script chẩn đoán
</td>
<td>
<code>
learning/check_real_arms.py
</code>
{" "}(mục 5)
</td>
</tr>
<tr>
<td>
File hiệu chuẩn
</td>
<td>
có trong repo
{" "}
<code>
sim-engine/real_arm/my_follower/
</code>
; chép vào cache LeRobot bằng
{" "}
<code>
real_arm_config apply
</code>
{" "}
(mục 3b). Chưa có thì hiệu chuẩn (mục 3.3)
</td>
</tr>
<tr>
<td>
Cổng COM hiện có
</td>
<td>
COM3, COM4 là Bluetooth,{" "}
<b>
không phải
</b>
{" "}tay robot. Đã đo 2026-12-11:{" "}
<b>
COM5 = follower
</b>
,{" "}
<b>
COM6 = leader
</b>
{" "}(cả hai{" "}
<code>
USB-SERIAL CH340
</code>
, VID:PID 1A86:7523, driver Windows tự nhận)
</td>
</tr>
<tr>
<td>
Xem dữ liệu Rerun
</td>
<td>
<b>
Đã cài
</b>
{" "}2026-12-10:{" "}
<code>
lerobot[viz]
</code>
{" "}→{" "}
<code>
rerun-sdk 0.33.1
</code>
{" "}(cho{" "}
<code>
--display_data=true
</code>
). Không bật khi đang dò trễ
</td>
</tr>
<tr>
<td>
Ghi / đọc video
</td>
<td>
<code>
av 15.1
</code>
{" "}(PyAV, có bộ mã AV1{" "}
<code>
libsvtav1
</code>
, H.264) mà{" "}
<code>
lerobot-record
</code>
{" "}dùng để nén video;{" "}
<code>
opencv 5.1
</code>
{" "}đọc camera.{" "}
<b>
Không cần cài ffmpeg riêng
</b>
</td>
</tr>
<tr>
<td>
GPU
</td>
<td>
GTX 1650, CUDA dùng được (chạy policy / train nhỏ)
</td>
</tr>
<tr>
<td>
Camera
</td>
<td>
<code>
lerobot-find-cameras opencv
</code>
{" "}chạy được, thấy 2 camera 640x480 (camera laptop + webcam USB đang cắm qua hub)
</td>
</tr>
<tr>
<td>
conda
</td>
<td>
<b>
Không cần.
</b>
{" "}LeRobot dùng conda chỉ để có Python riêng;{" "}
<code>
D:/vla/venv-lerobot
</code>
{" "}(venv) làm đúng việc đó
</td>
</tr>
</tbody>
</table>
</div>
<Cmd>
<pre>
<code>
{"uv pip install --python D:/vla/venv-lerobot/Scripts/python.exe \"lerobot[feetech,hardware]==0.7.0\""}
</code>
</pre>
</Cmd>
<p>
Kiểm lại cả bộ trong 10 giây:
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -c \"import lerobot, serial, rustypot, cv2, av, rerun, torch; print('OK', lerobot.__version__, torch.cuda.is_available())\""}
</code>
</pre>
</Cmd>
<h2 id="moi-truong">
1. Mở môi trường (mỗi lần mở PowerShell)
</h2>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\Activate.ps1"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"$env:PYTHONUTF8 = \"1\""}
</code>
</pre>
</Cmd>
<div className="warn">
<p>
Dòng thứ hai{" "}
<b>
bắt buộc
</b>
{" "}trên máy này: console Windows dùng bảng mã cp1258, thiếu nó thì{" "}
<code>
lerobot-record --help
</code>
{" "}và các lệnh in ký tự đặc biệt sập{" "}
<code>
UnicodeEncodeError
</code>
{" "}(đã gặp 2026-12-10). Đặt vĩnh viễn:{" "}
<code>
setx PYTHONUTF8 1
</code>
{" "}rồi mở PowerShell mới.
</p>
</div>
<p>
PowerShell chặn script: chạy{" "}
<code>
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
</code>
{" "}một lần, hoặc gọi thẳng{" "}
<code>
D:\vla\venv-lerobot\Scripts\lerobot-teleoperate.exe ...
</code>
. Lệnh{" "}
<code>
python -m sim_engine...
</code>
{" "}phải đứng ở thư mục{" "}
<code>
VLA
</code>
{" "}(cha của{" "}
<code>
sim-engine
</code>
).
</p>
<h2 id="cam-day">
2. Cắm dây và nguồn (kiểm trước khi chạy lệnh)
</h2>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
</th>
<th>
Follower
</th>
<th>
Leader
</th>
</tr>
<tr>
<td>
Động cơ
</td>
<td>
6 × STS3215, tỉ số{" "}
<b>
1/345
</b>
</td>
<td>
ID1 1/191, ID2 1/345, ID3 1/191, ID4-6 1/147
</td>
</tr>
<tr>
<td>
Nguồn
</td>
<td>
<b>
12 V
</b>
{" "}(bản 12 V, nên ≥ 5 A) hoặc 7,4 V tuỳ bản động cơ
</td>
<td>
<b>
5 V
</b>
</td>
</tr>
</tbody>
</table>
</div>
<ul>
<li>
Bản 5/7,4 V và bản 12 V{" "}
<b>
không thay nhau được
</b>
. Sai nguồn: đèn động cơ nhấp nháy, lỗi timeout, tay yếu.
</li>
<li>
Đèn đỏ trên động cơ: sáng đều từ kẹp tới đế là dây ổn; một con tắt = dây 3 chân lỏng;{" "}
<b>
nhấp nháy = động cơ đang báo lỗi
</b>
{" "}(quá tải hoặc sai điện áp).
</li>
<li>
Cắm nguồn trước, USB sau. Đặt tay ở tư thế nghỉ, bàn trống trong tầm với.
</li>
</ul>
<h3 id="cong-usb">
2b. Cổng USB của laptop này (HP Victus 16-e0xxx, AMD) và cách cắm
</h3>
<p>
Máy có 4 cổng dữ liệu, đều USB 3.2 Gen 1 (5 Gbps):{" "}
<b>
trái
</b>
{" "}1 USB-A (Sleep & Charge) + 1 USB-C (có DisplayPort);{" "}
<b>
phải
</b>
{" "}2 USB-A. Windows thấy hai bộ điều khiển USB AMD riêng: một bộ lo cổng USB-C cùng camera / Bluetooth trong máy, bộ kia lo các cổng USB-A.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Thiết bị
</th>
<th>
Băng thông
</th>
<th>
Ghi chú
</th>
</tr>
<tr>
<td>
Bo servo leader, follower
</td>
<td>
Rất nhỏ (serial 1 Mbps)
</td>
<td>
Động cơ lấy điện từ{" "}
<b>
bộ nguồn riêng
</b>
, USB chỉ nuôi chip CH34x: qua hub được
</td>
</tr>
<tr>
<td>
Camera cổ tay, góc rộng
</td>
<td>
Lớn: mỗi camera 640x480 @ 30 fps khoảng 70-150 Mbps (USB 2.0)
</td>
<td>
Hai camera chung một đường USB 2.0 dễ lỗi "không mở được camera" / rớt khung
</td>
</tr>
<tr>
<td>
Chuột
</td>
<td>
Không đáng kể
</td>
<td>
Có thể dùng chuột Bluetooth để đỡ một cổng
</td>
</tr>
</tbody>
</table>
</div>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Cổng
</th>
<th>
Cắm
</th>
</tr>
<tr>
<td>
Phải 1 (USB-A)
</td>
<td>
<b>
Camera cổ tay
</b>
</td>
</tr>
<tr>
<td>
Phải 2 (USB-A)
</td>
<td>
<b>
Hub
</b>
: bo leader + bo follower + chuột
</td>
</tr>
<tr>
<td>
Trái (USB-A)
</td>
<td>
<b>
Camera góc rộng
</b>
</td>
</tr>
<tr>
<td>
Trái (USB-C)
</td>
<td>
Để trống, hoặc thêm camera / hub thứ hai qua đầu chuyển USB-C → A
</td>
</tr>
</tbody>
</table>
</div>
<ul>
<li>
Hub rời: được. Nên dùng hub{" "}
<b>
USB 3.0 có nguồn riêng
</b>
{" "}nếu cắm cả camera; hub không nguồn chỉ nên cắm hai bo servo và chuột. Tránh cắm cả hai camera vào cùng một hub USB 2.0.
</li>
<li>
Hub đang cắm trên máy (có webcam "WEBCAM", "TP35 Pro", chuột / bàn phím) dùng tiếp được cho chuột + hai bo servo.
</li>
<li>
Nếu{" "}
<code>
lerobot-teleoperate
</code>
{" "}báo timeout / đọc chậm khi qua hub: cắm thẳng bo{" "}
<b>
follower
</b>
{" "}vào cổng laptop (đổi chỗ với camera góc rộng).
</li>
<li>
Cả hai camera cắm vào{" "}
<b>
laptop
</b>
{" "}(máy chạy LeRobot),{" "}
<b>
không
</b>
{" "}cắm vào bo servo: bo servo chỉ có đường dây động cơ. Dây camera cổ tay chạy dọc tay follower, chừa đủ chùng ở vai / khuỷu.
</li>
<li>
Driver: bo servo thường dùng chip CH343 (Windows 11 nhận sẵn thành{" "}
<code>
USB Serial Device (COMx)
</code>
) hoặc CH340 (Windows Update tự cài khi có mạng). Máy chưa có driver CH34x trong kho driver, nên{" "}
<b>
đã tải sẵn
</b>
{" "}hai bộ cài vào{" "}
<code>
D:\vla\drivers
</code>
{" "}(2026-12-10); chỉ chạy khi Device Manager hiện dấu vàng:{" "}
<ul>
<li>
<code>
ch343\CH343SER.EXE
</code>
{" "}(v2.2, cho CH343/CH9102): SHA-256{" "}
<code>
99f16f9c4cf9c315dc9a17b29021d82d522014ecc053d9ee1c7b38c214dea40b
</code>
</li>
<li>
<code>
ch341\CH341SER.EXE
</code>
{" "}(v3.8, cho CH340/CH341): SHA-256{" "}
<code>
74d12019023390d27739625773005ecccf1bc6c4547e0c46088e86665e519524
</code>
</li>
<li>
Cả hai đã kiểm chữ ký số: hợp lệ, người ký Nanjing Qinheng Microelectronics (WCH). Tải từ bản sao trên GitHub vì máy chủ WCH quá chậm.
</li>
</ul>
</li>
</ul>
<h2 id="lan-dau">
3. Lần đầu trên laptop này
</h2>
<h3>
3.1 Tìm cổng (từng tay)
</h3>
<Cmd>
<pre>
<code>
{"lerobot-find-port"}
</code>
</pre>
</Cmd>
<p>
Lệnh không có tham số. Nó liệt kê cổng, bảo rút cáp USB của tay cần tìm rồi Enter; cổng vừa biến mất là cổng của tay đó. Ghi lại. Trên máy này đã đo: follower{" "}
<code>
COM5
</code>
, leader{" "}
<code>
COM6
</code>
. Cổng có thể đổi khi cắm lỗ USB khác: cắm cố định mỗi tay một lỗ.
</p>
<p>
<b>
Xem nhanh các cổng đang có
</b>
{" "}(không cần rút dây, không mở cổng):
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -c \"from serial.tools import list_ports; [print(p.device, p.description) for p in list_ports.comports()]\""}
</code>
</pre>
</Cmd>
<p>
Tay cắm đúng sẽ hiện dòng{" "}
<code>
USB-SERIAL CH340 (COMx)
</code>
; COM Bluetooth bỏ qua. Hai tay cùng loại chip nên chỉ phân biệt leader / follower bằng cách rút từng tay (hoặc nhìn Studio: màn "Tay thật" báo "Vừa cắm COMx" khi cắm). Lệnh này chỉ liệt kê nên chạy lúc bridge đang mở cổng cũng không sao.
</p>
<h3>
3.2 ID động cơ
</h3>
<p>
Tay đã cài ID 1-6 thì{" "}
<b>
bỏ qua
</b>
{" "}
<code>
lerobot-setup-motors
</code>
{" "}(lệnh này bắt cắm từng động cơ một). Kiểm nhanh bằng{" "}
<code>
check_real_arms info
</code>
{" "}(mục 5): đọc đủ 6 động cơ là ID ổn.
</p>
<h3>
3.3 Hiệu chuẩn
</h3>
<p>
<code>
id
</code>
{" "}là tên file hiệu chuẩn, phải dùng{" "}
<b>
cùng id ở mọi lệnh
</b>
{" "}sau này.
</p>
<Cmd>
<pre>
<code>
{"lerobot-calibrate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"lerobot-calibrate --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Tham số
</th>
<th>
Nghĩa
</th>
<th>
Giá trị dùng ở đây
</th>
</tr>
<tr>
<td>
<code>
--robot.type
</code>
{" "}/{" "}
<code>
--teleop.type
</code>
</td>
<td>
Loại thiết bị.{" "}
<code>
robot
</code>
{" "}= tay{" "}
<b>
bị điều khiển
</b>
{" "}(follower),{" "}
<code>
teleop
</code>
{" "}= tay{" "}
<b>
người cầm
</b>
{" "}(leader)
</td>
<td>
<code>
so101_follower
</code>
,{" "}
<code>
so101_leader
</code>
</td>
</tr>
<tr>
<td>
<code>
--robot.port
</code>
{" "}/{" "}
<code>
--teleop.port
</code>
</td>
<td>
Cổng COM tìm ở 3.1
</td>
<td>
<code>
COM5
</code>
,{" "}
<code>
COM6
</code>
</td>
</tr>
<tr>
<td>
<code>
--robot.id
</code>
{" "}/{" "}
<code>
--teleop.id
</code>
</td>
<td>
Tên file hiệu chuẩn{" "}
<code>
{"<"}id{">"}.json
</code>
. Đổi id = LeRobot coi là tay khác, bắt hiệu chuẩn lại
</td>
<td>
<code>
my_follower
</code>
,{" "}
<code>
my_leader
</code>
</td>
</tr>
<tr>
<td>
<code>
--robot.calibration_dir
</code>
</td>
<td>
Tuỳ chọn. Thư mục chứa file hiệu chuẩn, mặc định thư mục cache bên dưới
</td>
<td>
để mặc định
</td>
</tr>
</tbody>
</table>
</div>
<ol className="steps">
<li>
Đặt{" "}
<b>
mọi khớp ở giữa dải
</b>
{" "}(tư thế như hình in ra) → Enter.
</li>
<li>
Xoay{" "}
<b>
từng khớp tới tận hai đầu
</b>
{" "}(kể cả kẹp mở hết / khép hết) → Enter.
</li>
<li>
File lưu ở{" "}
<code>
C:\Users\Admin\.cache\huggingface\lerobot\calibration\robots\so_follower\my_follower.json
</code>
{" "}và{" "}
<code>
...\teleoperators\so_leader\my_leader.json
</code>
.
</li>
</ol>
<p>
Đã hiệu chuẩn ở máy khác: dùng real_arm_config apply (mục 3b), hoặc chép hai file json sang đúng hai thư mục trên (giữ tên id). Bản 0.7.0 dùng thư mục{" "}
<code>
so_follower
</code>
{" "}/{" "}
<code>
so_leader
</code>
; bản cũ có thể là{" "}
<code>
so101_follower
</code>
{" "}/{" "}
<code>
so101_leader
</code>
, nhớ chuyển sang. Khi kết nối, LeRobot hỏi: Enter = ghi file vào động cơ,{" "}
<code>
c
</code>
{" "}= hiệu chuẩn lại.
</p>
<h2 id="doi-may">
3b. Đổi máy (Jetson, laptop khác): nạp cấu hình bằng hai lệnh
</h2>
<p>
Mọi thứ đã chỉnh cho tay thật nằm trong repo ở
{" "}
<code>
sim-engine/real_arm/my_follower/
</code>
, nên máy nào kéo repo về cũng có cùng số. Chỉ hai file hiệu chuẩn LeRobot phải
{" "}
<b>
chép vào cache của máy
</b>
{" "}
(LeRobot đọc ở đó); lệnh
{" "}
<code>
apply
</code>
{" "}
làm việc này.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
File trong
{" "}
<code>
real_arm/my_follower/
</code>
</th>
<th>
Nội dung
</th>
<th>
Cần
{" "}
<code>
apply
</code>
?
</th>
</tr>
<tr>
<td>
<code>
calibration.json
</code>
,
{" "}
<code>
leader_calibration.json
</code>
</td>
<td>
Hiệu chuẩn follower và leader
</td>
<td>
<b>
Có
</b>
: chép vào
{" "}
<code>
~/.cache/huggingface/lerobot/calibration/...
</code>
{" "}
(bản cũ trên máy được lưu thành
{" "}
<code>
.bak-{"<"}giờ{">"}
</code>
)
</td>
</tr>
<tr>
<td>
<code>
mapping.json
</code>
,
{" "}
<code>
mapping_history.jsonl
</code>
</td>
<td>
Bảng quy đổi sim ↔ thật, lịch sử 3 bản gần nhất
</td>
<td>
Không: Studio đọc thẳng từ repo
</td>
</tr>
<tr>
<td>
<code>
tuning.json
</code>
</td>
<td>
P / I / D, gia tốc, mô-men đã chỉnh
</td>
<td>
Không: cầu nối đọc thẳng từ repo và tự ghi lại vào động cơ khi kết nối
</td>
</tr>
</tbody>
</table>
</div>
<p>
<b>
Máy mới, hai lệnh
</b>
{" "}
(đứng ở
{" "}
<code>
VLA
</code>
, dùng Python của venv Studio hoặc venv LeRobot đều được):
</p>
<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config apply"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config status"}
</code>
</pre>
</Cmd>
<p>
<code>
status
</code>
{" "}
phải báo
{" "}
<code>
khớp
</code>
{" "}
cho
{" "}
<code>
calibration.json
</code>
{" "}
và
{" "}
<code>
leader_calibration.json
</code>
, và
{" "}
<code>
có trong repo (dùng thẳng)
</code>
{" "}
cho
{" "}
<code>
mapping.json
</code>
.
{" "}
<code>
KHÁC NHAU
</code>
{" "}
nghĩa là cache của máy khác repo: chọn một bên (chạy
{" "}
<code>
apply
</code>
{" "}
để lấy bản repo, hoặc
{" "}
<code>
export
</code>
{" "}
bên dưới để đẩy bản máy này lên repo). Muốn xem trước không ghi gì: thêm
{" "}
<code>
--dry-run
</code>
. Id khác mặc định: thêm
{" "}
<code>
--id {"<"}id follower{">"}
</code>
{" "}
và
{" "}
<code>
--leader-id {"<"}id leader{">"}
</code>
.
</p>
<p>
<b>
Sau khi hiệu chuẩn lại tay
</b>
{" "}
(hoặc đổi tay), mang số mới về repo để mọi máy dùng chung:
</p>
<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config export"}
</code>
</pre>
</Cmd>
<p>
Rồi
{" "}
<code>
git add sim-engine/real_arm
</code>
, commit, push. Máy kia
{" "}
<code>
git pull
</code>
{" "}
và chạy lại
{" "}
<code>
apply
</code>
.
</p>
<p>
Không nằm trong repo, phải làm tay trên máy mới:
</p>
<ul>
<li>
<b>
Cổng COM
</b>
: COM5 / COM6 là của laptop này; Jetson thường là
{" "}
<code>
/dev/ttyACM0
</code>
,
{" "}
<code>
/dev/ttyACM1
</code>
{" "}
(thêm người dùng vào nhóm
{" "}
<code>
dialout
</code>
). Chạy
{" "}
<code>
lerobot-find-port
</code>
{" "}
rồi nhập cổng ở Studio hoặc lệnh. Calibration gắn với
{" "}
<b>
cánh tay
</b>
, không gắn với máy, nên cổng đổi thì hiệu chuẩn vẫn dùng được.
</li>
<li>
<b>
Môi trường
</b>
: LeRobot đúng bản
{" "}
<code>
0.7.0
</code>
{" "}
với
{" "}
<code>
use_degrees=True
</code>
{" "}
(đổi bản hay đổi cờ này là đổi đơn vị góc). Venv LeRobot ở chỗ khác
{" "}
<code>
D:/vla/venv-lerobot
</code>
{" "}
thì đặt biến
{" "}
<code>
SIM_REAL_PYTHON
</code>
{" "}
trỏ tới Python của nó trước khi mở Studio.
</li>
<li>
<b>
Camera
</b>
: chưa có cấu hình trong repo; chạy
{" "}
<code>
lerobot-find-cameras opencv
</code>
{" "}
trên máy mới rồi ghi số (mục 4, 7).
</li>
<li>
<b>
Cảnh vật lý
</b>
: mặt bàn, chỗ đặt đế, loại kẹp. Đổi bàn thì làm lại mục 7c.
</li>
</ul>
<h2 id="teleop">
4. Teleop và các lệnh kiểm tra
</h2>
<h3>
Teleop chuẩn (60 Hz)
</h3>
<Cmd>
<pre>
<code>
{"lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<p>
Sáu tham số giống lệnh hiệu chuẩn (loại, cổng, id cho từng tay).{" "}
<b>
id phải trùng id lúc hiệu chuẩn
</b>
, sai id thì LeRobot không tìm thấy file và bắt hiệu chuẩn lại.
</p>
<h3>
Teleop bớt trễ
</h3>
<p>
Tăng độ cứng bám vị trí; mặc định LeRobot P=16, D=32 để tay đỡ rung.
</p>
<Cmd>
<pre>
<code>
{"lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --robot.position_p_coefficient=24 --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<p>
Thử 24 rồi 32. Rung/giật thì hạ lại hoặc tăng{" "}
<code>
--robot.position_d_coefficient
</code>
.
</p>
<h3>
Mọi cờ hữu ích của lerobot-teleoperate
</h3>
<p className="source">
Đối chiếu{" "}
<code>
SOFollowerConfig
</code>
{" "}và{" "}
<code>
--help
</code>
{" "}bản 0.7.0.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Cờ
</th>
<th>
Mặc định
</th>
<th>
Nghĩa
</th>
<th>
Khi nào đổi
</th>
</tr>
<tr>
<td>
<code>
--fps
</code>
</td>
<td className="num">
60
</td>
<td>
Số vòng đọc leader → ghi follower mỗi giây (giới hạn trên, máy chậm thì thấp hơn)
</td>
<td>
Giữ 60. Hạ 30 nếu USB báo lỗi đọc liên tục
</td>
</tr>
<tr>
<td>
<code>
--teleop_time_s
</code>
</td>
<td>
không giới hạn
</td>
<td>
Tự dừng sau N giây
</td>
<td>
Đo có thời gian, ví dụ{" "}
<code>
30
</code>
</td>
</tr>
<tr>
<td>
<code>
--display_data
</code>
</td>
<td>
false
</td>
<td>
Mở Rerun xem camera và số liệu (cần{" "}
<code>
lerobot[viz]
</code>
)
</td>
<td>
Chỉ khi cần nhìn, vì làm chậm vòng lặp
</td>
</tr>
<tr>
<td>
<code>
--robot.position_p_coefficient
</code>
</td>
<td className="num">
16
</td>
<td>
Hệ số P của bộ điều khiển vị trí trong động cơ: lệch 1 đơn vị thì đẩy mạnh bao nhiêu. Cao = bám sát, ít trễ, dễ rung
</td>
<td>
24 hoặc 32 khi follower chậm
</td>
</tr>
<tr>
<td>
<code>
--robot.position_d_coefficient
</code>
</td>
<td className="num">
32
</td>
<td>
Hệ số D: hãm theo tốc độ, chống vọt và rung
</td>
<td>
Tăng khi P cao bị rung
</td>
</tr>
<tr>
<td>
<code>
--robot.position_i_coefficient
</code>
</td>
<td className="num">
0
</td>
<td>
Hệ số I: bù sai số kéo dài (ví dụ do trọng lực)
</td>
<td>
Để 0; bật dễ dao động
</td>
</tr>
<tr>
<td>
<code>
--robot.max_relative_target
</code>
</td>
<td>
không
</td>
<td>
Mỗi lệnh chỉ lệch tối đa N độ so với vị trí đang đọc. An toàn hơn nhưng{" "}
<b>
thêm một lần đọc mỗi vòng
</b>
{" "}nên trễ hơn
</td>
<td>
Lần đầu thử tay lạ:{" "}
<code>
5
</code>
. Teleop thường: bỏ
</td>
</tr>
<tr>
<td>
<code>
--robot.disable_torque_on_disconnect
</code>
</td>
<td>
true
</td>
<td>
Ngắt lực khi thoát lệnh (tay sẽ rơi)
</td>
<td>
Giữ true; đỡ tay trước khi Ctrl+C
</td>
</tr>
<tr>
<td>
<code>
--robot.use_degrees
</code>
</td>
<td>
true
</td>
<td>
Góc khớp tính bằng{" "}
<b>
độ, lấy giữa dải hiệu chuẩn làm 0
</b>
. false = thang -100..100
</td>
<td>
Giữ true (dataset cũ có thể dùng false)
</td>
</tr>
<tr>
<td>
<code>
--robot.num_read_retries
</code>
</td>
<td className="num">
2
</td>
<td>
Số lần đọc lại khi gói tin động cơ hỏng
</td>
<td>
Tăng 4 nếu hay gặp{" "}
<code>
Incorrect status packet
</code>
</td>
</tr>
</tbody>
</table>
</div>
<h3>
Đo giới hạn khớp thật
</h3>
<Cmd>
<pre>
<code>
{"lerobot-find-joint-limits --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<p>
Cùng sáu tham số như teleop, thêm{" "}
<code>
--teleop_time_s
</code>
{" "}(mặc định{" "}
<b>
30 giây
</b>
, hết giờ tự in kết quả). Trong 30 giây đó đưa leader tới hết dải từng khớp. Kết quả là góc min/max{" "}
<b>
follower thật sự tới được
</b>
, để so với dải hiệu chuẩn (lỗi 6.2).
</p>
<h3>
Camera
</h3>
<Cmd>
<pre>
<code>
{"lerobot-find-cameras opencv"}
</code>
</pre>
</Cmd>
<p>
Liệt kê camera và lưu ảnh thử.{" "}
<code>
opencv
</code>
{" "}là loại camera (webcam USB thường); số thứ tự camera in ra là{" "}
<code>
index_or_path
</code>
{" "}dùng ở mục 7. Ảnh lưu vào{" "}
<code>
outputs/captured_images/
</code>
{" "}của{" "}
<b>
thư mục đang đứng
</b>
: chạy ở{" "}
<code>
D:\vla
</code>
{" "}để ảnh không rơi vào OneDrive. Camera laptop cũng chiếm một số (hôm nay có 0 và 1); cắm / rút camera thì số đổi, nên mỗi lần đổi dây chạy lại và mở ảnh xem số nào là cổ tay, số nào là góc rộng.
</p>
<h2 id="check">
5. Script chẩn đoán check_real_arms
</h2>
<p>
Viết cho lỗi trễ / bật về. Đứng ở{" "}
<code>
VLA
</code>
, dùng Python của venv LeRobot.
</p>
<h3>
roles: nhận follower / leader theo điện áp
</h3>
<p>
Chạy đầu tiên mỗi lần cắm lại tay. Chỉ đọc điện áp, không bật lực.
{" "}
<b>
Số COM đổi theo lỗ USB
</b>
{" "}
(chip CH340 không có số serial riêng), nên đừng nhớ "COM5 là follower":
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms roles"}
</code>
</pre>
</Cmd>
<p>
In từng cổng, điện áp và vai (
<code>
follower
</code>
{" "}
khoảng 12 V,
{" "}
<code>
leader
</code>
{" "}
khoảng 5 V), kèm lệnh
{" "}
<code>
lerobot-teleoperate
</code>
{" "}
đã điền đúng hai cổng. Ví dụ
{" "}
<code>
COM5  5.5 V  leader
</code>
,
{" "}
<code>
COM6  12.4 V  follower
</code>
. Bản follower 7,4 V (6 đến 8,4 V) không nằm trong ngưỡng nên vai ghi
{" "}
<code>
unknown
</code>
: đặt biến
{" "}
<code>
SIM_FOLLOWER_MIN_VOLT
</code>
{" "}
thấp hơn (ví dụ 6) trước khi chạy cầu nối.
</p>
<h3>
info: đọc thanh ghi, không bật lực
</h3>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms info --port COM5"}
</code>
</pre>
</Cmd>
<h3>
speed: đọc / ghi giới hạn tốc độ động cơ
</h3>
<p>
<code>
Goal_Velocity
</code>
{" "}tính bằng bước/giây (100 ≈ 8,8°/s);{" "}
<b>
0 = không giới hạn
</b>
. Lệnh đầu chỉ đọc, lệnh sau ghi{" "}
<code>
0
</code>
{" "}cho cả 6 động cơ rồi đọc lại để xác nhận.
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms speed --port COM5"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms speed --port COM5 --set 0"}
</code>
</pre>
</Cmd>
<p>
Chỉ ghi khi{" "}
<b>
tắt lực
</b>
{" "}(khớp đang bật lực thì bỏ qua và báo).{" "}
<code>
--joints shoulder_pan elbow_flex
</code>
{" "}chỉ ghi khớp chỉ định. LeRobot không ghi thanh ghi này.{" "}
<b>
Ca thật 2026-12-11:
</b>
{" "}follower có 5 động cơ{" "}
<code>
Goal_Velocity = 100
</code>
{" "}(chỉ{" "}
<code>
wrist_flex
</code>
{" "}= 0) nên đi đều ~9°/s dù P=32; ghi{" "}
<code>
0
</code>
{" "}để xử lý (mục 6.1). Sau mỗi lần tắt nguồn rồi bật lại tay, chạy lệnh đọc một lần để chắc giá trị vẫn là 0.
</p>
<h3>
Goal_Velocity nằm ở đâu, LeRobot dùng thế nào
</h3>
<p>
Địa chỉ thanh ghi theo bản đồ chung của STS3215, chưa đối chiếu datasheet trên máy.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Thứ
</th>
<th>
Nơi lưu
</th>
<th>
Mất khi tắt nguồn tay?
</th>
<th>
Mất khi tắt laptop?
</th>
</tr>
<tr>
<td>
<code>
Goal_Velocity
</code>
</td>
<td>
RAM của động cơ (địa chỉ 46)
</td>
<td>
<b>
Có thể
</b>
{" "}(về mặc định lúc bật); cần thử, xem dưới
</td>
<td>
Không
</td>
</tr>
<tr>
<td>
P/I/D, giới hạn vị trí,{" "}
<code>
Max_Torque_Limit
</code>
</td>
<td>
EEPROM động cơ
</td>
<td>
Không; riêng P/I/D thì{" "}
<code>
lerobot-teleoperate
</code>
{" "}ghi lại mỗi lần kết nối
</td>
<td>
Không
</td>
</tr>
<tr>
<td>
File hiệu chuẩn{" "}
<code>
my_*.json
</code>
</td>
<td>
<code>
~/.cache/huggingface/lerobot/calibration
</code>
</td>
<td>
Không
</td>
<td>
Không
</td>
</tr>
</tbody>
</table>
</div>
<p>
LeRobot{" "}
<b>
không truyền
</b>
{" "}tốc độ:{" "}
<code>
SOFollower.configure()
</code>
{" "}(0.7.0) chỉ ghi chế độ vị trí, P/I/D, gia tốc và riêng kẹp (
<code>
Max_Torque_Limit
</code>
{" "}500,{" "}
<code>
Protection_Current
</code>
{" "}250,{" "}
<code>
Overload_Torque
</code>
{" "}25);{" "}
<code>
SOFollowerConfig
</code>
{" "}không có cờ nào cho{" "}
<code>
Goal_Velocity
</code>
. Nên{" "}
<code>
lerobot-teleoperate
</code>
{" "}/{" "}
<code>
lerobot-record
</code>
{" "}dùng đúng giá trị động cơ đang giữ, không ghi đè cũng không tự khôi phục.
</p>
<p>
<b>
Thử:
</b>
{" "}tắt nguồn follower, bật lại, chạy{" "}
<code>
check_real_arms speed --port COM5
</code>
{" "}(không{" "}
<code>
--set
</code>
). Còn{" "}
<code>
0
</code>
{" "}thì xong; về{" "}
<code>
100
</code>
{" "}thì mỗi lần bật nguồn chạy{" "}
<code>
--set 0
</code>
{" "}trước khi teleop / ghi dữ liệu, hoặc dùng script bao dưới đây (chỉ thay{" "}
<code>
lerobot-teleoperate
</code>
, không có camera, không ghi dữ liệu;{" "}
<b>
chưa chạy thử trên tay thật
</b>
):
</p>
<Cmd>
<pre>
<code>
{"import time\nfrom lerobot.robots.so_follower import SOFollower, SOFollowerRobotConfig\nfrom lerobot.teleoperators.so_leader import SOLeader, SOLeaderTeleopConfig\n\nfollower = SOFollower(SOFollowerRobotConfig(port=\"COM5\", id=\"my_follower\"))   # thêm position_p_coefficient=24 để đổi P\nleader = SOLeader(SOLeaderTeleopConfig(port=\"COM6\", id=\"my_leader\"))\nfollower.connect()          # đọc file hiệu chuẩn theo id, ghi P/I/D, bật lực\nleader.connect()\ntry:\n    for motor in follower.bus.motors:           # sau connect() để không bị ghi đè\n        follower.bus.write(\"Goal_Velocity\", motor, 0, normalize=False)\n    while True:\n        t0 = time.perf_counter()\n        follower.send_action(leader.get_action())   # khóa dạng \"shoulder_pan.pos\"\n        time.sleep(max(0.0, 1 / 60 - (time.perf_counter() - t0)))\nexcept KeyboardInterrupt:\n    pass\nfinally:\n    leader.disconnect()\n    follower.disconnect()       # ngắt lực: đỡ tay trước khi dừng"}
</code>
</pre>
</Cmd>
<p>
Tham số duy nhất{" "}
<code>
--port
</code>
. Không bật lực, không ghi gì. Chạy cho cả leader. Mỗi dòng là một thanh ghi, mỗi cột một động cơ (số thô):
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Thanh ghi
</th>
<th>
Đơn vị
</th>
<th>
Bình thường
</th>
</tr>
<tr>
<td>
<code>
Present_Position
</code>
</td>
<td>
bước encoder 0-4095 (4096 bước = 360°)
</td>
<td>
Giữa{" "}
<code>
Min_Position_Limit
</code>
{" "}và{" "}
<code>
Max_Position_Limit
</code>
</td>
</tr>
<tr>
<td>
<code>
Min/Max_Position_Limit
</code>
</td>
<td>
bước encoder, ghi lúc hiệu chuẩn
</td>
<td>
Dải gần bằng hành trình cơ khí khớp
</td>
</tr>
<tr>
<td>
<code>
Homing_Offset
</code>
</td>
<td>
bước encoder
</td>
<td>
Khác 0 sau hiệu chuẩn
</td>
</tr>
<tr>
<td>
<code>
Present_Voltage
</code>
</td>
<td>
0,1 V (121 = 12,1 V)
</td>
<td>
Follower 12 V: 115-126 lúc nghỉ; leader 5 V: 48-52
</td>
</tr>
<tr>
<td>
<code>
Present_Temperature
</code>
</td>
<td>
°C
</td>
<td>
{"<"} 50
</td>
</tr>
<tr>
<td>
<code>
Present_Load
</code>
</td>
<td>
0-1000, bit 10 là chiều
</td>
<td>
Gần 0 khi không bật lực
</td>
</tr>
<tr>
<td>
<code>
Status
</code>
</td>
<td>
cờ lỗi (dòng cuối in thành chữ{" "}
<code>
VOLT
</code>
,{" "}
<code>
OVERLOAD
</code>
…)
</td>
<td>
0
</td>
</tr>
<tr>
<td>
<code>
P/I/D_Coefficient
</code>
</td>
<td>
hệ số bộ điều khiển vị trí
</td>
<td>
Follower sau khi LeRobot kết nối: 16 / 0 / 32
</td>
</tr>
<tr>
<td>
<code>
Max_Torque_Limit
</code>
,{" "}
<code>
Overload_Torque
</code>
,{" "}
<code>
Protection_Current
</code>
</td>
<td>
ngưỡng bảo vệ quá tải
</td>
<td>
LeRobot hạ riêng cho kẹp (500 / 25 / 250)
</td>
</tr>
</tbody>
</table>
</div>
<h3>
ranges: so dải hiệu chuẩn hai tay
</h3>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms ranges --leader-id my_leader --follower-id my_follower"}
</code>
</pre>
</Cmd>
<p>
<code>
--leader-id
</code>
{" "}/{" "}
<code>
--follower-id
</code>
: id hiệu chuẩn (đọc file json, không cần cắm tay). Báo khớp nào leader đi xa hơn giới hạn follower; chênh {">"} 2° được đánh dấu.
</p>
<h3>
probe: teleop có đo
</h3>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms probe --leader-port COM6 --follower-port COM5 --leader-id my_leader --follower-id my_follower --seconds 30 --log D:/vla/real_arm/probe_p16.csv"}
</code>
</pre>
</Cmd>
<p>
Mỗi khớp in sai số follower so với leader (độ), điện áp, tải, cờ lỗi,{" "}
<code>
LIM
</code>
{" "}khi lệnh vượt giới hạn follower. Cuối cùng in nhịp thực (Hz) và sai số lớn nhất. Trong lúc chạy,{" "}
<b>
duỗi leader hết cỡ vài lần
</b>
. Chạy lại với{" "}
<code>
--p 24
</code>
{" "}và{" "}
<code>
--p 32
</code>
{" "}để so.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Tham số
</th>
<th>
Mặc định
</th>
<th>
Nghĩa
</th>
</tr>
<tr>
<td>
<code>
--leader-port
</code>
,{" "}
<code>
--follower-port
</code>
</td>
<td>
bắt buộc
</td>
<td>
Cổng COM hai tay
</td>
</tr>
<tr>
<td>
<code>
--leader-id
</code>
,{" "}
<code>
--follower-id
</code>
</td>
<td>
bắt buộc
</td>
<td>
id hiệu chuẩn, giống lệnh teleop
</td>
</tr>
<tr>
<td>
<code>
--seconds
</code>
</td>
<td className="num">
30
</td>
<td>
Thời gian đo
</td>
</tr>
<tr>
<td>
<code>
--fps
</code>
</td>
<td className="num">
60
</td>
<td>
Nhịp vòng teleop mong muốn (so với nhịp thực in cuối)
</td>
</tr>
<tr>
<td>
<code>
--p
</code>
,{" "}
<code>
--d
</code>
</td>
<td className="num">
16, 32
</td>
<td>
P và D ghi vào follower trước khi đo, cùng nghĩa{" "}
<code>
--robot.position_p/d_coefficient
</code>
</td>
</tr>
<tr>
<td>
<code>
--max-rel
</code>
</td>
<td>
không
</td>
<td>
Như{" "}
<code>
--robot.max_relative_target
</code>
{" "}(độ)
</td>
</tr>
<tr>
<td>
<code>
--diag-every
</code>
</td>
<td className="num">
6
</td>
<td>
Đọc điện áp/tải/cờ mỗi N vòng. Nhỏ = thấy nhanh hơn nhưng vòng lặp chậm đi
</td>
</tr>
<tr>
<td>
<code>
--log
</code>
</td>
<td>
không
</td>
<td>
Ghi mỗi vòng một dòng CSV để vẽ lại sau
</td>
</tr>
</tbody>
</table>
</div>
<h2 id="hai-loi">
6. Hai lỗi đang gặp: nguyên nhân và cách xác định
</h2>
<div className="note">
<p>
Cơ chế trong mã 0.7.0 (chế độ độ, mặc định): leader đọc góc = (vị trí thô −{" "}
<b>
giữa dải leader
</b>
) đổi ra độ; follower nhận đích ={" "}
<b>
giữa dải follower
</b>
{" "}+ góc đó. Phần mềm{" "}
<b>
không cắt
</b>
{" "}góc; động cơ follower tự kẹp đích trong{" "}
<code>
Min/Max_Position_Limit
</code>
{" "}ghi lúc hiệu chuẩn. Kẹp dùng thang 0-100 % riêng từng tay nên không lệch kiểu này.
</p>
</div>
<h3>
6.1 Follower chậm hơn leader
</h3>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Nguyên nhân
</th>
<th>
Cách xác định
</th>
<th>
Cách sửa
</th>
</tr>
<tr>
<td>
<b>
Giới hạn tốc độ{" "}
<code>
Goal_Velocity
</code>
{" "}≠ 0
</b>
{" "}(kiểm tra đầu tiên)
</td>
<td>
<code>
check_real_arms speed --port COM5
</code>
{" "}(hoặc{" "}
<code>
info
</code>
) cho{" "}
<code>
Goal_Velocity
</code>
{" "}= 100 ở khớp chậm; trong log{" "}
<code>
probe
</code>
, khớp đi{" "}
<b>
đều ~9°/s
</b>
{" "}ở cả hai chiều bất kể sai số lớn bao nhiêu
</td>
<td>
<code>
check_real_arms speed --port COM5 --set 0
</code>
{" "}(tắt lực; ghi lại 0, đọc xác nhận)
</td>
</tr>
<tr>
<td>
P mặc định thấp (16)
</td>
<td>
<code>
probe
</code>
: sai số lớn, không cờ lỗi; thử{" "}
<code>
--p 24/32
</code>
{" "}thấy giảm
</td>
<td>
<code>
--robot.position_p_coefficient=24
</code>
{" "}hoặc{" "}
<code>
32
</code>
</td>
</tr>
<tr>
<td>
Nguồn follower yếu / sai loại
</td>
<td>
<code>
info
</code>
: điện áp nghỉ thấp hơn danh định;{" "}
<code>
probe
</code>
: điện áp sụt khi tay chạy nhanh
</td>
<td>
Nguồn 12 V đủ dòng (≥ 5 A), dây nguồn ngắn chắc
</td>
</tr>
<tr>
<td>
Vòng lặp chậm
</td>
<td>
<code>
probe
</code>
{" "}in nhịp thực {"<"} 50 Hz
</td>
<td>
Tắt{" "}
<code>
--display_data
</code>
, bỏ{" "}
<code>
--robot.max_relative_target
</code>
, cắm thẳng USB (không hub), cắm sạc laptop
</td>
</tr>
<tr>
<td>
Lắp nhầm động cơ leader (1/147, 1/191) vào follower
</td>
<td>
Khớp đó yếu, sụt khi mang tải; xem nhãn tỉ số trên thân
</td>
<td>
Follower phải toàn 1/345
</td>
</tr>
</tbody>
</table>
</div>
<p>
Một chút trễ là bình thường: follower đi theo bằng bộ điều khiển vị trí, luôn trễ vài chục ms so với tay người.
</p>
<h3>
6.2 Leader duỗi hết, follower thiếu một chút rồi quay về chỗ cũ
</h3>
<p>
Hai cơ chế có thể chồng nhau,{" "}
<code>
probe
</code>
{" "}phân biệt được:
</p>
<ol className="steps">
<li>
<b>
Dải hiệu chuẩn lệch
</b>
{" "}→ follower dừng ở giới hạn EEPROM trước khi leader hết ("thiếu một xíu"). Dấu hiệu:{" "}
<code>
ranges
</code>
{" "}báo khớp thiếu {">"} 2°,{" "}
<code>
probe
</code>
{" "}hiện{" "}
<code>
LIM
</code>
. Sửa: hiệu chuẩn lại{" "}
<b>
cả hai
</b>
{" "}tay trên máy này, tư thế giữa giống nhau, quét hết dải từng khớp.
</li>
<li>
<b>
Động cơ tự ngắt lực do quá tải
</b>
{" "}→ tay rơi / bật về. Duỗi hết là lúc{" "}
<code>
shoulder_lift
</code>
{" "}và{" "}
<code>
elbow_flex
</code>
{" "}gánh mô-men trọng lực lớn nhất; nếu khớp còn bị ép vào chặn cơ khí thì động cơ đẩy mãi, chạm ngưỡng bảo vệ và nhả lực. Dấu hiệu:{" "}
<code>
probe
</code>
{" "}hiện{" "}
<code>
OVERLOAD
</code>
{" "}hoặc{" "}
<code>
VOLT
</code>
/
<code>
CURRENT
</code>
{" "}đúng lúc đó, tải gần ±1000, đèn nhấp nháy. Sửa: nguồn đúng, đủ dòng; hiệu chuẩn sao cho giới hạn follower không vượt chặn cơ khí; tránh giữ tay duỗi thẳng lâu.
</li>
</ol>
<p>
Ghi kết quả{" "}
<code>
ranges
</code>
{" "}và{" "}
<code>
probe
</code>
{" "}(CSV) vào mục 9 rồi mới chọn cách sửa; đừng đổi nhiều thứ một lúc.
</p>
<h2 id="record">
7. Ghi dataset (sau khi teleop ổn)
</h2>
<Cmd>
<pre>
<code>
{"lerobot-record --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --robot.cameras=\"{ front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}}\" --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader --dataset.repo_id=<hf_user>/so101_real_test --dataset.num_episodes=5 --dataset.single_task=\"Pick the ball and put it in the bowl\" --dataset.push_to_hub=false"}
</code>
</pre>
</Cmd>
<p>
  Hai camera (cổ tay + góc rộng), đứng ở thư mục <code>VLA</code>. Camera cổ tay ở 640×480 chỉ trả một góc cắt lệch của cảm biến nên phải chạy qua{" "}
  <code>lerobot_cli</code> với <code>type: opencv_crop</code> (lấy khung 1280×720, cắt 4:3 quanh khe ngàm, giống ảnh trên Studio; lúc chạy policy cũng dùng{" "}
  <code>lerobot_cli rollout</code> với đúng khai báo này). Cổng và số camera đo ngày 2026-12-27: follower <code>COM6</code>, leader <code>COM5</code>, cổ tay{" "}
  <code>2</code>, góc rộng <code>1</code>; cắm lại thì kiểm bằng <code>check_real_arms roles</code> và nút <strong>Quét lại</strong>. Trước khi chạy: bấm{" "}
  <strong>Ngắt</strong> và <strong>Tắt camera</strong> trên Studio.
</p>
<Cmd>
<pre>
<code>
{"python -m sim_engine.learning.lerobot_cli record --robot.type=so101_follower --robot.port=COM6 --robot.id=my_follower --robot.cameras=\"{ wrist: {type: opencv_crop, index_or_path: 2, width: 640, height: 480, fps: 30}, front: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}\" --teleop.type=so101_leader --teleop.port=COM5 --teleop.id=my_leader --dataset.repo_id=local/so101_real_test --dataset.root=D:/vla/datasets/so101_real_test --dataset.num_episodes=5 --dataset.single_task=\"Pick the ball and put it in the bowl\" --dataset.push_to_hub=false --dataset.no_stamp=true"}
</code>
</pre>
</Cmd>
<p>
<code>
--dataset.root
</code>
{" "}đặt dataset ở ổ D (không vào OneDrive);{" "}
<code>
--dataset.no_stamp=true
</code>
{" "}giữ nguyên tên, không gắn ngày giờ.
</p>
<p>
Phím khi ghi: mũi tên phải = kết thúc ván sớm, mũi tên trái = ghi lại ván, Esc = dừng.
</p>
<div className="warn">
<p>
Hai mặc định dễ bất ngờ:{" "}
<code>
--dataset.push_to_hub
</code>
{" "}là{" "}
<b>
true
</b>
{" "}(tự đẩy lên Hugging Face), và{" "}
<code>
repo_id
</code>
{" "}
<b>
bị gắn thêm ngày giờ
</b>
{" "}(
<code>
so101_real_test_20261211_093000
</code>
) trừ khi thêm{" "}
<code>
--dataset.no_stamp=true
</code>
.
</p>
</div>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Cờ
</th>
<th>
Mặc định (0.7.0)
</th>
<th>
Nghĩa
</th>
</tr>
<tr>
<td>
<code>
--robot.cameras
</code>
</td>
<td>
không camera
</td>
<td>
Từ điển camera gắn vào follower. Mỗi camera: tên (thành khoá{" "}
<code>
observation.images.{"<"}tên{">"}
</code>
),{" "}
<code>
type: opencv
</code>
,{" "}
<code>
index_or_path
</code>
,{" "}
<code>
width
</code>
,{" "}
<code>
height
</code>
,{" "}
<code>
fps
</code>
. Tên phải trùng tên policy mong đợi khi train/chạy
</td>
</tr>
<tr>
<td>
<code>
--dataset.repo_id
</code>
</td>
<td>
bắt buộc
</td>
<td>
Tên dataset{" "}
<code>
{"<"}tài khoản HF{">"}/{"<"}tên{">"}
</code>
, bị gắn ngày giờ (xem trên)
</td>
</tr>
<tr>
<td>
<code>
--dataset.single_task
</code>
</td>
<td>
bắt buộc
</td>
<td>
Câu mô tả nhiệm vụ, lưu vào mọi khung; SmolVLA dùng làm lệnh ngôn ngữ
</td>
</tr>
<tr>
<td>
<code>
--dataset.num_episodes
</code>
</td>
<td className="num">
50
</td>
<td>
Số ván cần ghi
</td>
</tr>
<tr>
<td>
<code>
--dataset.episode_time_s
</code>
</td>
<td className="num">
60
</td>
<td>
Thời gian tối đa một ván (giây)
</td>
</tr>
<tr>
<td>
<code>
--dataset.reset_time_s
</code>
</td>
<td className="num">
60
</td>
<td>
Thời gian dọn bàn giữa hai ván (không ghi)
</td>
</tr>
<tr>
<td>
<code>
--dataset.fps
</code>
</td>
<td className="num">
30
</td>
<td>
Nhịp ghi khung hình; nên bằng fps camera
</td>
</tr>
<tr>
<td>
<code>
--dataset.root
</code>
</td>
<td>
<code>
~/.cache/huggingface/lerobot/{"<"}repo_id{">"}
</code>
</td>
<td>
Thư mục lưu. Máy này nên đặt{" "}
<code>
D:/vla/datasets/{"<"}tên{">"}
</code>
{" "}cho ổ C khỏi đầy
</td>
</tr>
<tr>
<td>
<code>
--dataset.push_to_hub
</code>
</td>
<td>
<b>
true
</b>
</td>
<td>
Đẩy lên Hub khi xong. Đặt false khi thử
</td>
</tr>
<tr>
<td>
<code>
--dataset.private
</code>
</td>
<td>
theo tổ chức
</td>
<td>
true = dataset riêng tư trên Hub
</td>
</tr>
<tr>
<td>
<code>
--dataset.video
</code>
</td>
<td>
true
</td>
<td>
Nén ảnh thành MP4 (nhẹ hơn PNG nhiều lần)
</td>
</tr>
<tr>
<td>
<code>
--dataset.no_stamp
</code>
</td>
<td>
false
</td>
<td>
true = giữ nguyên{" "}
<code>
repo_id
</code>
</td>
</tr>
<tr>
<td>
<code>
--resume
</code>
</td>
<td>
false
</td>
<td>
Ghi tiếp vào dataset đã có (cùng{" "}
<code>
repo_id
</code>
{" "}đầy đủ, kể cả phần ngày giờ)
</td>
</tr>
<tr>
<td>
<code>
--display_data
</code>
</td>
<td>
false
</td>
<td>
Xem camera bằng Rerun khi ghi
</td>
</tr>
<tr>
<td>
<code>
--play_sounds
</code>
</td>
<td>
true
</td>
<td>
Đọc to trạng thái (bắt đầu ván, dọn bàn)
</td>
</tr>
</tbody>
</table>
</div>
<p>
Phát lại một ván lên follower để kiểm dữ liệu:{" "}
<code>
lerobot-replay
</code>
{" "}với cùng{" "}
<code>
--robot.*
</code>
{" "}và{" "}
<code>
--dataset.repo_id=... --dataset.episode=0
</code>
{" "}(số thứ tự ván, từ 0).
</p>
<p>
Khác với dữ liệu sim: state/action tay thật tính bằng{" "}
<b>
độ
</b>
{" "}(và kẹp 0-100), sim dùng radian và action [-1, 1] (
<code>
learning/sim_setup.py
</code>
). Chạy checkpoint sim lên tay thật cần lớp đổi đơn vị và kiểm chiều từng khớp (
<code>
chuan_bi_tay_that.md
</code>
{" "}mục 2.3).
</p>
<h2 id="studio">
7b. Điều khiển tay thật từ Studio (màn "Tay thật")
</h2>
<p>
Studio không nói chuyện trực tiếp với động cơ (venv Studio không có LeRobot). Một{" "}
<b>
cầu nối
</b>
{" "}chạy trong venv LeRobot giữ kết nối follower và chạy vòng điều khiển 30 Hz; Studio chuyển tiếp lệnh{" "}
<code>
/studio/real/*
</code>
{" "}tới nó.
</p>
<div className="flow">
Trình duyệt (màn Tay thật) -{">"} Studio :8765 /studio/real/* -{">"} cầu nối :8781 (venv LeRobot) -{">"} SO101Follower -{">"} động cơ | tính tư thế 3D bằng MuJoCo (bản sao riêng, không đụng cảnh Lab)
</div>
<p>
Chỉ cần mở Studio (đứng ở{" "}
<code>
VLA
</code>
);{" "}
<b>
cầu nối bật ngay trên web
</b>
.
</p>
<div className="danger">
<p>
<b>
Không
</b>
{" "}chạy cùng lúc với{" "}
<code>
lerobot-teleoperate
</code>
{" "}hay{" "}
<code>
check_real_arms
</code>
: chúng tranh nhau cổng COM.
</p>
</div>
<Cmd>
<pre>
<code>
{"C:\\Users\\Admin\\.venvs\\sim-engine\\Scripts\\python.exe -m sim_engine.studio"}
</code>
</pre>
</Cmd>
<p>
Mở Studio →{" "}
<b>
Tay thật
</b>
. Khi cầu nối chưa chạy có khung "Cầu nối chưa chạy" với hai nút:
</p>
<ul>
<li>
<b>
Bật cầu nối (tay thật)
</b>
: Studio mở tiến trình{" "}
<code>
real_bridge
</code>
{" "}trong{" "}
<code>
D:/vla/venv-lerobot
</code>
{" "}(đổi bằng biến môi trường{" "}
<code>
SIM_REAL_PYTHON
</code>
), chờ tới khi nó trả lời (vài giây vì phải nạp LeRobot), rồi hiện nút{" "}
<b>
Kết nối tay thật
</b>
.
</li>
<li>
<b>
Bật giả lập (thử, không cần tay)
</b>
: như trên nhưng thêm{" "}
<code>
--fake
</code>
: khung tím "Giả lập: không điều khiển động cơ nào" và nút{" "}
<b>
Kết nối tay giả
</b>
.
</li>
</ul>
<p>
Cầu nối do Studio mở thì có nút{" "}
<b>
Tắt cầu nối
</b>
{" "}(khi chưa kết nối tay): Studio ngắt kết nối (tắt lực, nhả cổng COM) rồi dừng tiến trình; tắt Studio cũng tự tắt cầu nối. Đổi chế độ thật / giả: Tắt cầu nối rồi bật lại. Nhật ký:{" "}
<code>
results/studio/real_bridge.log
</code>
{" "}(Studio đọc vài dòng cuối khi bật lỗi). Cầu nối mở ở cửa sổ khác thì Studio dùng được nhưng không tắt được (Ctrl+C ở cửa sổ đó). Vẫn chạy tay được khi cần:
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.real_bridge"}
</code>
</pre>
</Cmd>
<h3>
Thẻ Kịch bản (sim → thật)
</h3>
<p>
Nạp quỹ đạo một ván trong replay (chọn nguồn + seed) để follower làm theo. Luồng:{" "}
<b>
Xem kế hoạch
</b>
{" "}(bảng min / max từng khớp so với giới hạn hiệu chuẩn, % thời gian bị kẹp, thời lượng) → tick "đã dọn vùng làm việc, tay kia sẵn sàng dừng khẩn" →{" "}
<b>
Chạy trên tay
</b>
. Cầu nối đưa tay tới điểm đầu (sai số dưới 4°, tối đa 30 s) rồi mới chạy;{" "}
<b>
Dừng
</b>
, Esc, kéo thanh trượt hay Home đều huỷ. Tốc độ phát 10-100% thời gian sim (mặc định 25%). Góc lấy từ{" "}
<code>
jq
</code>
{" "}(độ) và{" "}
<code>
fo
</code>
{" "}(độ mở kẹp) của replay, đổi qua{" "}
<code>
real_units.sim_to_real
</code>
, rồi cầu nối còn kẹp giới hạn và{" "}
<code>
max_step
</code>
. API:{" "}
<code>
GET /studio/real/seed-plan
</code>
,{" "}
<code>
POST /studio/real/play-seed
</code>
,{" "}
<code>
POST /studio/real/play_stop
</code>
.
</p>
<p>
Nút{" "}
<b>
Vị trí nghỉ (Lab)
</b>
{" "}đưa tay về tư thế nghỉ của Lab (
<code>
config.HOME_QPOS_RAD
</code>
, kẹp khép); khác{" "}
<b>
Về Home
</b>
{" "}(tư thế lúc kết nối). Báo "Yêu cầu quá lớn" khi chạy kịch bản nghĩa là cầu nối đang chạy là bản cũ (chưa có{" "}
<code>
/play
</code>
): Ngắt, tắt cầu nối rồi bật lại.
</p>
<h3>
Thẻ Đối chiếu (khớp sim với tay thật)
</h3>
<p>
Chọn seed, kéo thanh trượt qua từng bước: bảng hiện góc sim, giá trị quy đổi gửi cho tay, góc đo được và độ lệch (đỏ khi lệch quá 3° / 5 đơn vị kẹp).{" "}
<b>
Đưa tay tới bước này
</b>
{" "}đặt đích bằng giá trị quy đổi. Bảng đối chiếu{" "}
<code>
góc sim = dấu x góc thật + độ lệch
</code>
{" "}(và hai đầu kẹp 0-100) sửa được ngay trong thẻ, lưu ở{" "}
<code>
real_arm/{"<"}id{">"}/mapping.json
</code>
, nạp lại mỗi lần mở Studio và áp cho cả thẻ Kịch bản.
</p>
<ol className="steps">
<li>
Chọn bước dễ nhận trong sim (kẹp chạm bàn), bấm{" "}
<b>
Đưa tay tới bước này
</b>
.
</li>
<li>
Kéo thanh trượt từng khớp cho tay thật trông giống cảnh sim, bấm{" "}
<b>
Lấy độ lệch
</b>
{" "}ở khớp đó.
</li>
<li>
Kẹp: đặt kẹp thật bằng độ mở trong sim rồi{" "}
<b>
Lấy giá trị đo
</b>
{" "}cho đầu khép / mở. Cuối cùng{" "}
<b>
Lưu bảng
</b>
.
</li>
</ol>
<p>
Thẻ Tinh chỉnh có biểu tượng (i) giải thích từng thông số, phạm vi và mặc định.{" "}
<code>
Goal_Velocity
</code>
{" "}không nằm trong thẻ này (xem{" "}
<code>
check_real_arms speed
</code>
).
</p>
<h3>
Đo độ lệch sim ↔ thật và đồng bộ nhiều điểm
</h3>
<p>
Mỗi lần phát kịch bản, cầu nối ghi đích (quỹ đạo sim) và góc đo được mỗi nhịp 30 Hz, rồi thống kê từng khớp:
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Số đo
</th>
<th>
Nghĩa
</th>
</tr>
<tr>
<td>
Lệch RMS / lớn nhất
</td>
<td>
Sai số bình phương trung bình / lớn nhất giữa góc đo được và đích cùng thời điểm
</td>
</tr>
<tr>
<td>
Lệch hệ thống
</td>
<td>
Trung bình có dấu. Khác 0 nhiều: sai độ lệch / dấu trong bảng đối chiếu, hoặc võng do trọng lực
</td>
</tr>
<tr>
<td>
Trễ
</td>
<td>
Dịch đường đo được sớm bao nhiêu thì khớp đích nhất
</td>
</tr>
<tr>
<td>
RMS sau bù trễ
</td>
<td>
Phần lệch không do trễ: biên độ, hình học. Trễ lớn mà số này nhỏ = tay chỉ chậm
</td>
</tr>
<tr>
<td>
Rung
</td>
<td>
Độ lệch chuẩn đạo hàm bậc hai của góc đo được, so với của đích. Cao hơn nhiều = P quá cao hoặc D thấp
</td>
</tr>
</tbody>
</table>
</div>
<p>
Mỗi lần đo lưu một dòng ở{" "}
<code>
results/studio/real_measure.jsonl
</code>
{" "}kèm thông số lúc đó (tốc độ phát, max_step, toàn bộ PID / gia tốc / Goal_Velocity, bảng đối chiếu, ghi chú bạn gõ) và CSV thô ở{" "}
<code>
results/studio/play_logs/
</code>
. Mục "Nhật ký đo" trong thẻ xếp các lần gần nhất để so trước / sau khi đổi thông số.
</p>
<p>
<b>
Đồng bộ nhiều điểm (thẻ Đối chiếu).
</b>
{" "}Mục tiêu là sai số thấp nhất, không cần tuyệt đối:
</p>
<ol className="steps">
<li>
Chọn seed, bấm các{" "}
<b>
Bước gợi ý
</b>
{" "}(các bước khác nhau nhất trong ván), mỗi bước bấm{" "}
<b>
Đưa tay tới bước này
</b>
.
</li>
<li>
Chỉnh thanh trượt cho tay thật giống tư thế sim: đo độ cao đầu kẹp bằng thước so với số mm hiện trên thẻ, hàm mở đúng độ. Bấm{" "}
<b>
Ghi điểm này
</b>
{" "}(4-6 điểm rải rộng).
</li>
<li>
<b>
Tính bảng
</b>
: tìm dấu và độ lệch từng khớp (bình phương tối thiểu) và hai đầu kẹp.{" "}
<b>
Sai số dư
</b>
{" "}là sai số thấp nhất đạt được; trên 3° nghĩa là các điểm mâu thuẫn nhau.
</li>
<li>
<b>
Lưu bảng
</b>
, kiểm chéo bằng một bước chưa ghi (cột Lệch), rồi phát kịch bản chậm và xem số đo.
</li>
</ol>
<p>
Thẻ Tinh chỉnh (đều đọc từ tay khi kết nối): P, I, D, Gia tốc, Mô-men tối đa, Gia tốc tối đa, Trần tốc độ (
<code>
Goal_Velocity
</code>
), Vùng chết (+/−), Dòng bảo vệ, Mô-men khi quá tải, Trễ phản hồi. Chỗ chưa biết số mặc định của LeRobot thì ghi "không đặt". Nút{" "}
<b>
Tắt lực
</b>
{" "}chỉ bấm được khi tay ở tư thế nghỉ hoặc Home.
</p>
<p>
<b>
Hub / USB lỏng, báo "đã kết nối" mà giao diện vẫn hiện nút Kết nối.
</b>
{" "}Cầu nối tự ngắt sau khoảng 3 giây đọc lỗi liên tục (hiện khung "Đã ngắt kết nối" kèm lý do) để nhả cổng COM;{" "}
<code>
/state
</code>
{" "}không còn chờ khoá của vòng điều khiển nên giao diện không tưởng cầu nối chết; kết nối thất bại giữa chừng không để lại trạng thái nửa vời. Nếu vẫn kẹt, dùng{" "}
<b>
Đặt lại và kết nối lại
</b>
{" "}(ngắt kết nối cũ rồi nối lại) hoặc{" "}
<b>
Dọn kết nối cũ
</b>
.
</p>
<div className="note">
<p>
<b>
Đã đo ngày 2026-12-11
</b>
{" "}
(mục 7c, 9): chiều và độ lệch sim → thật lấy từ
{" "}
<code>
real_arm/my_follower/mapping.json
</code>
. Lần đầu trên tay mới hoặc sau khi đổi bàn: tốc độ 10-25 %, vùng làm việc trống; nếu bảng kế hoạch báo bị kẹp nhiều thì bảng quy đổi chưa khớp, đo lại (mục 7c) trước khi chạy.
</p>
</div>
<p>
Chọn cổng follower: nút
{" "}
<b>
Nhận tay
</b>
{" "}
đọc điện áp từng cổng (chỉ đọc, không bật lực) rồi điền cổng ~12 V vào ô; Studio tự chạy nó khi mở màn và khi cắm / rút USB; ô cổng chỉ còn follower (ẩn Bluetooth và leader). Đừng dựa vào số cổng vì COM đổi theo lỗ USB. Kết nối cũng
{" "}
<b>
từ chối
</b>
{" "}
cổng đọc dưới 9 V (báo "giống tay leader") để không áp hiệu chuẩn follower lên leader rồi bật lực; bản follower 7,4 V thì đặt
{" "}
<code>
SIM_FOLLOWER_MIN_VOLT
</code>
{" "}
thấp hơn trước khi mở cầu nối. Studio còn quét cổng mỗi 2 giây (chỉ liệt kê, không mở cổng), báo "Vừa cắm COMx" và "Mất cổng ...: USB bị rút hoặc mất nguồn" khi đang nối. Nhập id hiệu chuẩn (
<code>
my_follower
</code>
) →
{" "}
<b>
Kết nối tay thật
</b>
.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Tham số cầu nối
</th>
<th>
Mặc định
</th>
<th>
Nghĩa
</th>
</tr>
<tr>
<td>
<code>
--port
</code>
</td>
<td className="num">
8781
</td>
<td>
Cổng HTTP (chỉ nghe 127.0.0.1). Đổi thì đặt{" "}
<code>
SIM_REAL_BRIDGE=http://127.0.0.1:{"<"}cổng{">"}
</code>
{" "}trước khi chạy Studio
</td>
</tr>
<tr>
<td>
<code>
--fake
</code>
</td>
<td>
tắt
</td>
<td>
Tay giả trong bộ nhớ, giới hạn khớp lấy từ MJCF; không cần phần cứng
</td>
</tr>
<tr>
<td>
<code>
--max-step
</code>
</td>
<td className="num">
2.0
</td>
<td>
Độ tối đa mỗi khớp đi trong một nhịp 30 Hz (2 = 60°/giây). Đổi được trên Studio (thẻ Tinh chỉnh)
</td>
</tr>
</tbody>
</table>
</div>
<p>
Giới hạn thanh trượt lấy từ{" "}
<b>
file hiệu chuẩn của tay
</b>
{" "}(nửa dải hiệu chuẩn mỗi phía, trừ 3° chừa an toàn; kẹp 0-100). Chế độ{" "}
<code>
--fake
</code>
{" "}lấy từ{" "}
<code>
range
</code>
{" "}khớp trong MJCF (ví dụ xoay đế ±107°). Chưa kết nối thì thanh bị khoá.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Nút
</th>
<th>
Tác dụng
</th>
</tr>
<tr>
<td>
<b>
DỪNG KHẨN
</b>
{" "}(phím{" "}
<b>
Esc
</b>
)
</td>
<td>
Tắt lực mọi động cơ ngay, xoá đích. Tay không có phanh nên{" "}
<b>
sẽ rơi
</b>
: để tay ở tư thế thấp, tay kia sẵn sàng đỡ
</td>
</tr>
<tr>
<td>
Bật lực
</td>
<td>
Bật lại lực sau dừng khẩn; đích = vị trí hiện tại nên không giật
</td>
</tr>
<tr>
<td>
Về Home
</td>
<td>
Đi về{" "}
<b>
tư thế lúc kết nối
</b>
{" "}(không đoán góc home của tay thật)
</td>
</tr>
<tr>
<td>
Giữ nguyên
</td>
<td>
Đích = vị trí hiện tại, vẫn giữ lực
</td>
</tr>
<tr>
<td>
Thanh trượt
</td>
<td>
Góc đích từng khớp (độ LeRobot, kẹp 0-100). Tay đi tới đó tối đa{" "}
<code>
--max-step
</code>
{" "}độ mỗi nhịp
</td>
</tr>
<tr>
<td>
Điều khiển bằng phím
</td>
<td>
A/D xoay đế, W/S vai, ↑/↓ khuỷu, R/F gập cổ tay, Q/E xoay cổ tay, Z/X khép / mở kẹp dần, Space đóng / mở hết kẹp. Giữ phím để chạy ở 40 / 80 / 100 độ mỗi giây (không qua giới hạn tốc độ ở thẻ Tinh chỉnh), nhả phím hoặc rời cửa sổ thì dừng; cầu nối mất tín hiệu 0,35 giây cũng tự dừng. Tay bị vướng thì lệnh đi trước tối đa 13-25° tuỳ tốc độ. Tắt sẵn khi mở màn, khoá lúc đang phát kịch bản; Esc luôn là dừng khẩn
</td>
</tr>
<tr>
<td>
Kẹp chạm vật
</td>
<td>
Khép mà đứng yên khoảng 0,3 giây thì cầu nối coi là chạm vật và chỉ ép quá vị trí đó 3 % (ước tính ~22 % tải) thay vì ép tới quá tải; vật tuột ra thì khép tiếp. Áp dụng cho phím, thanh trượt và kịch bản. Vật trơn hoặc nặng bị tuột thì tăng GRIP_SQUEEZE trong real_bridge.py. Chưa đo trên tay thật
</td>
</tr>
<tr>
<td>
Ngắt
</td>
<td>
Tắt lực và đóng cổng
</td>
</tr>
</tbody>
</table>
</div>
<p>
Cột phải có ba thẻ:
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Thẻ
</th>
<th>
Nội dung
</th>
</tr>
<tr>
<td>
Góc khớp
</td>
<td>
Thật / Đích / Home (độ LeRobot) và Sim (sau khi đổi đơn vị)
</td>
</tr>
<tr>
<td>
Động cơ
</td>
<td>
Tải (% mô-men tối đa, dấu = chiều), nhiệt độ, điện áp từng động cơ, đọc 2 lần/giây. Dòng vàng: tải {">"} 70 % hoặc {">"} 55 °C; đỏ: động cơ báo lỗi trong{" "}
<code>
Status
</code>
{" "}(điện áp, cảm biến góc, quá nhiệt, quá dòng, quá tải)
</td>
</tr>
<tr>
<td>
Tinh chỉnh
</td>
<td>
Tốc độ tối đa (°/giây) đổi ngay. P, D, I, gia tốc, mô-men tối đa cho một khớp hoặc cả 6
</td>
</tr>
</tbody>
</table>
</div>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Ô
</th>
<th>
Thanh ghi
</th>
<th>
Dải
</th>
<th>
LeRobot đặt
</th>
<th>
Ý nghĩa
</th>
</tr>
<tr>
<td>
P (độ cứng)
</td>
<td>
<code>
P_Coefficient
</code>
</td>
<td className="num">
0-254
</td>
<td className="num">
16
</td>
<td>
Cao: bám đích nhanh, dễ rung. Thấp: mềm, dễ lệch khi mang tải
</td>
</tr>
<tr>
<td>
D (giảm rung)
</td>
<td>
<code>
D_Coefficient
</code>
</td>
<td className="num">
0-254
</td>
<td className="num">
32
</td>
<td>
Hãm vọt lố, rung quanh đích
</td>
</tr>
<tr>
<td>
I (bù lệch)
</td>
<td>
<code>
I_Coefficient
</code>
</td>
<td className="num">
0-254
</td>
<td className="num">
0
</td>
<td>
Bù sai lệch tĩnh lâu dài
</td>
</tr>
<tr>
<td>
Gia tốc
</td>
<td>
<code>
Acceleration
</code>
</td>
<td className="num">
0-254
</td>
<td className="num">
254
</td>
<td>
Đơn vị 100 bước/s²; 0 = không giới hạn. Thấp: khởi động / dừng êm
</td>
</tr>
<tr>
<td>
Mô-men tối đa
</td>
<td>
<code>
Max_Torque_Limit
</code>
</td>
<td className="num">
0-1000
</td>
<td className="num">
1000, kẹp 500
</td>
<td>
Đơn vị 0,1 %. Hạ để kẹp không bóp quá tay, động cơ không quá tải
</td>
</tr>
</tbody>
</table>
</div>
<div className="warn">
<p>
Năm thanh ghi này nằm trong EEPROM của STS3215: động cơ chỉ cho ghi khi{" "}
<b>
đã tắt lực
</b>
. Hạ tay xuống thấp → Dừng khẩn (Esc) → sửa →{" "}
<b>
Ghi vào động cơ
</b>
{" "}→ Bật lực. Tốc độ thì đổi được lúc đang giữ lực.
</p>
</div>
<ul>
<li>
<code>
lerobot
</code>
{" "}đặt lại P / I / D mặc định mỗi lần kết nối (
<code>
configure()
</code>
), nên cầu nối lưu phần đã chỉnh theo id vào{" "}
<code>
real_arm/{"<"}id{">"}/tuning.json
</code>
{" "}và tự ghi lại sau khi kết nối.{" "}
<b>
Về mặc định LeRobot
</b>
{" "}xoá file đó.
</li>
<li>
Chỉnh ở đây chỉ ảnh hưởng cầu nối.{" "}
<code>
lerobot-teleoperate
</code>
{" "}/{" "}
<code>
lerobot-record
</code>
{" "}vẫn dùng PID mặc định.
</li>
</ul>
<p>
An toàn đã có trong cầu nối:
</p>
<ul>
<li>
Lúc kết nối, ghi{" "}
<code>
Goal_Position
</code>
{" "}= vị trí hiện tại{" "}
<b>
trước
</b>
{" "}khi bật lực (
<code>
connect()
</code>
{" "}gốc bật lực trong{" "}
<code>
configure()
</code>
{" "}khi thanh ghi đích có thể còn giá trị cũ, làm tay giật).
</li>
<li>
Giới hạn bước mỗi nhịp, kẹp đích trong dải hiệu chuẩn trừ 3°, chỉ nhận POST JSON từ máy này, từ chối trang web lạ (Origin khác localhost).
</li>
<li>
Thiếu file hiệu chuẩn, sai cổng, mất kết nối: báo lỗi lên màn hình, không đoán.
</li>
</ul>
<p>
Lần đầu với tay thật: đặt tốc độ 30 °/giây ở thẻ Tinh chỉnh (hoặc{" "}
<code>
--max-step 1
</code>
), kéo từng khớp một đoạn nhỏ, thử Esc trước khi làm gì khác.
</p>
<div className="note">
<p>
<b>
Đổi đơn vị sim ↔ thật.
</b>
{" "}
LeRobot tính độ từ giữa dải hiệu chuẩn, sim tính từ số 0 của MJCF. Đổi đơn vị nằm ở một chỗ (
<code>
sim_engine/real_units.py
</code>
):
{" "}
<code>
góc sim = dấu x góc thật + độ lệch
</code>
, bảng lưu ở
{" "}
<code>
real_arm/{"<"}id{">"}/mapping.json
</code>
{" "}
và chỉnh bằng thẻ Đối chiếu / Chạm bàn (mục 7c).
{" "}
<code>
config.REAL_JOINT_SIGN
</code>
{" "}
và
{" "}
<code>
REAL_JOINT_OFFSET_DEG
</code>
{" "}
chỉ là giá trị khởi đầu khi chưa có file.
</p>
</div>
<p>
Giai đoạn sau (chưa làm): gõ câu lệnh → policy (SmolVLA fine-tune trên demo thật) sinh góc khớp → cầu nối. Cầu nối đã nhận đích dạng{" "}
<code>
{"{"}joints{"}"}
</code>
{" "}nên policy chỉ cần gửi vào cùng cổng.
</p>
<h2 id="cham-ban">
7c. Khớp sim với tay thật: đánh dấu chạm bàn
</h2>
<p>
Mục tiêu: cùng một góc khớp thì sim và tay thật ở cùng tư thế (chiều cao mũi kẹp, hở / chạm giữa các thân). Công cụ nằm ở Studio →
{" "}
<b>
Tay thật
</b>
{" "}
→ thẻ
{" "}
<b>
Chạm bàn
</b>
. Cần kết nối tay thật, bàn trống.
</p>
<ol className="steps">
<li>
<b>
Đưa tay tới tư thế gợi ý
</b>
: nút "Điểm 1 · tầm 28 cm" và "Điểm 2 · tầm 34 cm" (cầu nối đi tới đó, kẹp khép), hoặc chỉnh từng khớp bằng nút ±0,5 … ±5°. Ẩn hai nút này khi không cần (nhớ lựa chọn trong trình duyệt).
</li>
<li>
<b>
Đánh dấu chạm bàn
</b>
: chỉnh tới khi mũi kẹp (khép) vừa chạm mặt bàn thật, bấm "Đánh dấu chạm bàn". Ghi góc, tải, độ cao sim vào
{" "}
<code>
results/studio/touch_log.jsonl
</code>
. Sim coi là chạm bàn khi điểm cuối
{" "}
<code>
ee_site
</code>
{" "}
cao 6,5 mm (quét tiếp xúc), nên sai số một điểm = độ cao sim − 6,5 mm. Làm ở
{" "}
<b>
ít nhất 3 tầm với khác nhau
</b>
{" "}
(20-34 cm).
</li>
<li>
<b>
Chạm khớp 2 / tay trên
</b>
{" "}
(tách cổ tay khỏi vai và khuỷu): ở tư thế mà tay thật đang kẹp chạm khớp 2 mà sim còn hở (ví dụ seed 2, hộp 4 cm, bước 4: sim hở 6,1 mm), bấm "Kẹp chạm khớp 2" (hoặc "Kẹp chạm tay trên"). Điểm này ràng buộc khe hở sim tới thân đó bằng 0. Ô "Khe đo" cho nhập khe hở thật nếu chưa chạm hẳn. Bấm nhầm thì "Xoá" từng dòng.
</li>
<li>
<b>
Xem kết quả
</b>
: từ 3 ràng buộc trở lên, khung kết quả hiện độ lệch đề nghị cho vai / khuỷu / cổ tay (Gauss-Newton, mỗi khớp tối đa ±10°) và sai số còn lại. Bấm "Áp dụng vào bảng quy đổi": bảng ghi vào
{" "}
<code>
real_arm/{"<"}id{">"}/mapping.json
</code>
{" "}
(có commit) và Studio đổi ngay.
</li>
<li>
<b>
Theo dõi bảng lịch sử
</b>
: mỗi bảng đã lưu được đánh giá lại trên
{" "}
<b>
cùng tập điểm
</b>
, ghi RMS và sai số lớn nhất (mm); chỉ giữ 3 bản gần nhất. Bản nào sát nhất thì "Dùng lại". Nếu bảng mới tệ hơn bảng cũ, thường do một điểm đánh dấu sai.
</li>
<li>
<b>
Kiểm chéo
</b>
: thẻ Đối chiếu (bước chưa dùng để khớp) và nút
{" "}
<b>
Vị trí nghỉ (Lab)
</b>
; tay thật phải ở gần tư thế nghỉ của sim.
</li>
</ol>
<p>
Kết quả hiện tại (2026-12-11,
{" "}
<code>
real_arm/my_follower/mapping.json
</code>
):
{" "}
<code>
offset_deg
</code>
{" "}
= [0, +3,03, −9,11, −2,74, +24,48] (xoay đế, vai, khuỷu, cổ tay gập, xoay cổ tay), kẹp mở thật 58 % ↔ lệnh mở của sim. Sai số 4 điểm bàn + 2 điểm chạm khớp 2: RMS 0,97 mm, lớn nhất 1,5 mm (bảng mặc định lệch 2,6 / 10,9 / 17,3 mm). Độ lệch xoay cổ tay sửa ngày 2026-12-27. Dữ liệu đánh dấu gốc lưu ở
{" "}
<code>
real_arm/my_follower/touch_log_2026-12-11.jsonl
</code>
.
</p>
<p>
Giới hạn đã biết:
</p>
<ul>
<li>
Kẹp sim chạm giới hạn khớp ở khoảng 82 %, tay thật mở tiếp tới 100 %: chấp nhận, vì trên 82 % không dùng khi gắp.
</li>
<li>
Tư thế nghỉ sim đặt khuỷu 85,1° (
<code>
config.HOME_QPOS_RAD
</code>
), vì cầu nối chặn khuỷu thật ở 94,2°; đặt cao hơn thì nút Vị trí nghỉ bị kẹp và lệch 3-4° so với sim.
</li>
<li>
Xoay cổ tay chỉ canh bằng mắt (kẹp thẳng ở tư thế nghỉ, 2026-12-27). Khớp này quay cả vòng nên không có chặn cơ khí để kiểm, và chạm bàn không phát hiện được nó lệch. Chưa có mốc đo cho xoay đế, đầu khép của kẹp và sai số theo phương ngang.
</li>
</ul>
<h2 id="chay-model">
7d. Chạy model ACT trên tay thật (thẻ "Model AI")
</h2>
<ol>
<li>
Tải thư mục <code>checkpoints/&lt;step&gt;/pretrained_model</code> từ Drive (<code>MyDrive/vla/real_red_trim_act/</code>) vào <code>{"D:\\vla\\checkpoints\\<tên>\\"}</code> (đổi nơi để: biến <code>SIM_CHECKPOINTS</code>). Studio chỉ liệt kê checkpoint ACT có <code>config.json</code> và <code>model.safetensors</code>.
</li>
<li>
Màn Tay thật: chọn cổng follower, bật camera và chọn đúng cổ tay / góc rộng (model nhận ảnh theo hai lựa chọn này).
</li>
<li>
Đặt hộp, camera như lúc ghi demo; đưa tay về tư thế nghỉ; để sẵn tay ở công tắc nguồn.
</li>
<li>
Thẻ <b>Model AI</b>: chọn checkpoint, thời lượng (5-120 giây), tích xác nhận, bấm <b>Chạy model</b>. Studio tự ngắt kết nối (chỉ khi tay ở tư thế nghỉ / Home hoặc đã tắt lực) và nhả camera, rồi chạy <code>lerobot-rollout</code> qua <code>learning/lerobot_cli.py</code>.
</li>
<li>
<b>Dừng, về chỗ cũ</b>: tay quay lại tư thế lúc bắt đầu rồi tắt lực. <b>Dừng ngay</b> (hoặc <code>Esc</code>): giết tiến trình, tay đứng yên và vẫn giữ lực; bấm Kết nối lại để đưa về nghỉ. Hết thời lượng thì tự làm như "về chỗ cũ". Nhật ký: <code>results/studio/rollout.log</code>.
</li>
</ol>
<p>
Chế độ giả lập chỉ chạy tiến trình giả, không nạp model. Chưa thử trên tay thật (2026-12-28): đã kiểm lệnh thật tới bước mở cổng bằng một model chưa train và cổng không tồn tại.
</p>
<h2 id="thu-tu">
8. Thứ tự làm: lệnh từ đầu đến cuối
</h2>
<p>
Lệnh chạy ở thư mục
{" "}
<code>
VLA
</code>
{" "}
(cha của
{" "}
<code>
sim-engine
</code>
) trừ khi ghi khác. Hai môi trường:
{" "}
<b>
venv LeRobot
</b>
{" "}
{" "}
<code>
D:\vla\venv-lerobot
</code>
{" "}
(động cơ, teleop, dataset, cầu nối) và
{" "}
<b>
venv Studio
</b>
{" "}
{" "}
<code>
C:\Users\Admin\.venvs\sim-engine
</code>
{" "}
(Studio, công cụ cấu hình). Tay phải chạy
{" "}
<b>
một chương trình một lúc
</b>
{" "}
vì chung cổng COM: đóng teleop /
{" "}
<code>
check_real_arms
</code>
{" "}
trước khi mở cầu nối.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
#
</th>
<th>
Giai đoạn
</th>
<th>
Việc chính
</th>
<th>
Môi trường
</th>
<th>
Mục
</th>
</tr>
<tr>
<td>
1
</td>
<td>
Máy mới (một lần)
</td>
<td>
<code>
git pull
</code>
,
{" "}
<code>
real_arm_config apply
</code>
,
{" "}
<code>
status
</code>
</td>
<td>
Studio hoặc LeRobot
</td>
<td>
3b
</td>
</tr>
<tr>
<td>
2
</td>
<td>
Mở môi trường
</td>
<td>
Activate venv LeRobot +
{" "}
<code>
PYTHONUTF8=1
</code>
</td>
<td>
LeRobot
</td>
<td>
1
</td>
</tr>
<tr>
<td>
3
</td>
<td>
Cắm dây, tìm cổng
</td>
<td>
Nguồn đúng loại, cắm từng tay,
{" "}
<code>
lerobot-find-port
</code>
</td>
<td>
LeRobot
</td>
<td>
2, 3.1
</td>
</tr>
<tr>
<td>
4
</td>
<td>
Kiểm từng tay
</td>
<td>
<code>
check_real_arms info
</code>
</td>
<td>
LeRobot
</td>
<td>
5
</td>
</tr>
<tr>
<td>
5
</td>
<td>
Hiệu chuẩn (lần đầu hoặc đổi tay)
</td>
<td>
<code>
lerobot-calibrate
</code>
{" "}
x2,
{" "}
<code>
check_real_arms ranges
</code>
,
{" "}
<code>
real_arm_config export
</code>
</td>
<td>
LeRobot
</td>
<td>
3.3, 5
</td>
</tr>
<tr>
<td>
6
</td>
<td>
Teleop thử
</td>
<td>
<code>
lerobot-teleoperate
</code>
</td>
<td>
LeRobot
</td>
<td>
4
</td>
</tr>
<tr>
<td>
7
</td>
<td>
Studio + cầu nối
</td>
<td>
<code>
python -m sim_engine.studio
</code>
, Tay thật → Bật cầu nối → Kết nối
</td>
<td>
Studio (cầu nối tự mở trong LeRobot)
</td>
<td>
7b
</td>
</tr>
<tr>
<td>
8
</td>
<td>
Tinh chỉnh động cơ
</td>
<td>
Thẻ Tinh chỉnh, thẻ Động cơ
</td>
<td>
Studio
</td>
<td>
7b
</td>
</tr>
<tr>
<td>
9
</td>
<td>
Khớp sim với tay thật
</td>
<td>
Thẻ Chạm bàn → Áp dụng; thẻ Đối chiếu kiểm
</td>
<td>
Studio
</td>
<td>
7c
</td>
</tr>
<tr>
<td>
10
</td>
<td>
Chạy kịch bản sim → thật
</td>
<td>
Thẻ Kịch bản (tốc độ 10-25 % lần đầu)
</td>
<td>
Studio
</td>
<td>
7b
</td>
</tr>
<tr>
<td>
11
</td>
<td>
Camera và dataset
</td>
<td>
<code>
lerobot-find-cameras
</code>
,
{" "}
<code>
lerobot-record
</code>
,
{" "}
<code>
lerobot-replay
</code>
</td>
<td>
LeRobot
</td>
<td>
4, 7
</td>
</tr>
<tr>
<td>
12
</td>
<td>
Lưu và chuyển máy
</td>
<td>
<code>
real_arm_config export
</code>
, commit, push
</td>
<td>
Studio hoặc LeRobot
</td>
<td>
3b
</td>
</tr>
</tbody>
</table>
</div>
<p>
<b>
1. Máy mới
</b>
{" "}
(bỏ qua nếu là laptop này):
</p>
<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config apply"}
</code>
</pre>
</Cmd>
<p>
Hoặc cắm cả hai rồi nhận vai theo điện áp (không phụ thuộc lỗ USB):
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms roles"}
</code>
</pre>
</Cmd>

<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config status"}
</code>
</pre>
</Cmd>
<p>
<b>
2. Mở môi trường
</b>
{" "}
(mỗi lần mở PowerShell):
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\Activate.ps1"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"$env:PYTHONUTF8 = \"1\""}
</code>
</pre>
</Cmd>
<p>
<b>
3. Tìm cổng
</b>
: nối nguồn đúng loại (follower 12 V, leader 5 V), nhìn đèn, cắm USB
{" "}
<b>
từng bo một
</b>
:
</p>
<Cmd>
<pre>
<code>
{"lerobot-find-port"}
</code>
</pre>
</Cmd>
<p>
<b>
4. Kiểm từng tay
</b>
{" "}
(đủ 6 động cơ, điện áp đúng, không cờ lỗi; không bật lực):
</p>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms info --port COM5"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms info --port COM6"}
</code>
</pre>
</Cmd>
<p>
<b>
5. Hiệu chuẩn
</b>
{" "}
(đã có file trong repo và
{" "}
<code>
status
</code>
{" "}
báo
{" "}
<code>
khớp
</code>
{" "}
thì bỏ qua):
</p>
<Cmd>
<pre>
<code>
{"lerobot-calibrate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"lerobot-calibrate --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<Cmd>
<pre>
<code>
{"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.check_real_arms ranges --leader-id my_leader --follower-id my_follower"}
</code>
</pre>
</Cmd>
<p>
Sau đó mang file mới về repo:
{" "}
<code>
python -m sim_engine.tools.real_arm_config export
</code>
, rồi commit
{" "}
<code>
sim-engine/real_arm
</code>
.
</p>
<p>
<b>
6. Teleop thử
</b>
{" "}
(đóng lệnh này, giải phóng cổng COM, trước khi sang bước 7). Follower trễ: thêm
{" "}
<code>
--robot.position_p_coefficient=24
</code>
{" "}
hoặc chạy
{" "}
<code>
check_real_arms probe
</code>
{" "}
(mục 5-6):
</p>
<Cmd>
<pre>
<code>
{"lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader"}
</code>
</pre>
</Cmd>
<p>
<b>
7. Studio và cầu nối
</b>
: mở Studio, vào
{" "}
<b>
Tay thật
</b>
, bấm
{" "}
<b>
Bật cầu nối (tay thật)
</b>
{" "}
rồi
{" "}
<b>
Kết nối tay thật
</b>
{" "}
(id
{" "}
<code>
my_follower
</code>
). Thẻ Động cơ phải có đủ 6 khớp. Lần đầu: thẻ Tinh chỉnh đặt tốc độ 30 °/s, kéo từng khớp một đoạn nhỏ, thử Esc.
</p>
<Cmd>
<pre>
<code>
{"C:\\Users\\Admin\\.venvs\\sim-engine\\Scripts\\python.exe -m sim_engine.studio"}
</code>
</pre>
</Cmd>
<p>
<b>
8-10. Trong Studio
</b>
: tinh chỉnh P / D / gia tốc khi tắt lực (mục 7b) → đánh dấu chạm bàn và áp dụng (mục 7c) → phát một seed ở tốc độ thấp ở thẻ Kịch bản, xem số đo Lệch RMS / Trễ.
</p>
<p>
<b>
11. Camera và dataset
</b>
{" "}
(cắm theo bảng 2b, chạy ở
{" "}
<code>
D:\vla
</code>
, đóng Studio / cầu nối trước vì chung cổng COM):
</p>
<Cmd>
<pre>
<code>
{"lerobot-find-cameras opencv"}
</code>
</pre>
</Cmd>
<p>
Rồi
{" "}
<code>
lerobot-record
</code>
{" "}
2-3 ván ngắn (mục 7) và
{" "}
<code>
lerobot-replay
</code>
{" "}
một ván để kiểm.
</p>
<p>
<b>
12. Lưu
</b>
: ghi kết quả vào mục 9, rồi:
</p>
<Cmd>
<pre>
<code>
{"python -m sim_engine.tools.real_arm_config export"}
</code>
</pre>
</Cmd>
<h3>
Tắt máy và mở lại
</h3>
<p>
<b>
Trước khi tắt:
</b>
</p>
<ol className="steps">
<li>
Bấm
{" "}
<b>
Vị trí nghỉ (Lab)
</b>
, đợi tay đứng yên ở tư thế thấp, rồi
{" "}
<b>
Ngắt
</b>
{" "}
(hoặc
{" "}
<b>
Tắt cầu nối
</b>
). Ngắt tắt lực nên tay sẽ rơi: đỡ tay nếu cần.
</li>
<li>
Tắt nguồn tay
{" "}
<b>
sau
</b>
{" "}
khi đã Ngắt.
</li>
<li>
<code>
real_arm/my_follower/mapping.json
</code>
{" "}
và
{" "}
<code>
mapping_history.jsonl
</code>
{" "}
do Studio ghi khi áp dụng bảng quy đổi: nhớ commit và push nếu muốn máy khác dùng.
</li>
</ol>
<p>
<b>
Khi mở lại:
</b>
</p>
<ol className="steps">
<li>
Cắm nguồn tay trước, USB sau. Cổng COM đổi khi cắm sang lỗ khác; Studio báo "Vừa cắm COMx" và tự chọn.
</li>
<li>
Bấm đúp{" "}
<code>
sim-engine/open_studio.cmd
</code>
{" "}
→ Tay thật →
{" "}
<b>
Bật cầu nối (tay thật)
</b>
{" "}
→
{" "}
<b>
Kết nối tay thật
</b>
{" "}
(id
{" "}
<code>
my_follower
</code>
). Không chạy
{" "}
<code>
lerobot-teleoperate
</code>
{" "}
hay
{" "}
<code>
check_real_arms
</code>
{" "}
cùng lúc (chung cổng COM).
</li>
<li>
Dòng cấu hình tay ở thẻ Kết nối: xanh là đã nạp đủ. Máy thiếu hiệu chuẩn thì Studio tự nạp từ repo khi kết nối; bản trên máy khác bản trong repo thì Studio không ghi đè mà hỏi chọn bản nào. Bảng quy đổi và tinh chỉnh động cơ luôn tự nạp.
</li>
<li>
Nếu có cảnh báo màu cam về giới hạn tốc độ (Goal_Velocity khác 0), đặt lại 0 ở thẻ Tinh chỉnh khi đã tắt lực.
</li>
<li>
Bấm
{" "}
<b>
Vị trí nghỉ (Lab)
</b>
{" "}
một lần: khuỷu sim nghỉ ở 85,1° nên khuỷu thật kỳ vọng khoảng 94,2° (chạm giới hạn cầu nối). Lệch hơn 2° thì đo lại ở mục 7c. Nhìn kẹp ở vị trí nghỉ: phải thẳng như sim, cột Thật của xoay cổ tay khoảng −24,5°. Số đúng mà kẹp xoay lệch là trượt cơ khí: siết ốc trước, rồi mới sửa độ lệch.
</li>
<li>
<code>
tuning.json
</code>
{" "}
chưa có nên P/I/D là mặc định (16 / 0 / 32): khuỷu tụt khoảng 3° khi mở ra là do P thấp. Muốn thử P khuỷu 24-32: tắt lực, ghi, bật lực (mục 7b), rồi đo lại bước nhảy khuỷu và ghi vào mục 9.
</li>
</ol>
<h2 id="nhat-ky">
9. Nhật ký đo trên tay thật
</h2>
<p>
Ghi vào bản md (
<code>
docs/so_tay_lerobot_tay_that.md
</code>
{" "}
mục 9), rồi cập nhật trang TSX
{" "}
<code>
reports/soTay.tsx
</code>
{" "}
cùng lượt.
</p>
<div className="table-wrap">
<table>
<tbody>
<tr>
<th>
Ngày
</th>
<th>
Việc
</th>
<th>
Kết quả
</th>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Đọc thanh ghi follower (
<code>
check_real_arms info
</code>
)
</td>
<td>
P/I/D 16/0/32,
{" "}
<code>
Goal_Velocity
</code>
{" "}
0 (đã ghi), dead zone 1, Protection_Current 310 (kẹp 250), Overload_Torque 80 (kẹp 25), 12,2-12,4 V, 35-38 °C
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Bước nhảy 10° quanh vị trí nghỉ,
{" "}
<code>
max_step
</code>
{" "}
2°/nhịp
</td>
<td>
Sai số tĩnh dưới 0,7° ở xoay đế, vai, cổ tay, xoay cổ tay, kẹp (+15); thời gian lên 90 % khoảng 0,3-0,5 s; không khớp nào vượt đích
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Bước nhảy khuỷu −5 / −10 / −20°
</td>
<td>
Sai số tĩnh +2,7 / +3,1 / +2,8° (đứng yên, tải 14-15 %) khi mở ra ngược trọng lực, +0,26° khi gập; về nghỉ cũng dừng cách +3°. Nghi P=16 thấp so với tải trọng lực cộng vùng chết; chưa chỉnh, thử P khuỷu 24-32 (ghi thanh ghi cần tắt lực)
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Chạm bàn 4 điểm, tầm 20-34 cm
</td>
<td>
Bảng mặc định cho sim cao hơn thật 2,6 / 10,9 / 17,3 mm; bảng khớp 4 điểm có
{" "}
<code>
offset_deg
</code>
{" "}
[0, 3,94, −7,92, −7,12, 0], sai số còn dưới 0,5 mm
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Thêm 2 điểm "Kẹp chạm khớp 2" (seed 2, hộp 4 cm, bước 4)
</td>
<td>
Bảng 5 ràng buộc (đang dùng)
{" "}
<code>
offset_deg
</code>
{" "}
[0, 3,03, −9,11, −2,74, 0]: RMS 0,97 mm, lớn nhất 1,5 mm. Bảng 4 điểm để hở 5,9 mm ở điểm này
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Kẹp
</td>
<td>
Lệnh mở sim 1,2 rad khớp thật 58 %; trên 82 % sim chạm giới hạn khớp còn thật mở tiếp (chấp nhận)
</td>
</tr>
<tr>
<td>
2026-12-11
</td>
<td>
Tư thế nghỉ
</td>
<td>
Thật −91,6 / 89,3 / 51,5° so với sim −91,7 / 88,8 / 51,6°. Cầu nối kẹp khuỷu thật ở 94,2°; hạ khuỷu nghỉ của sim xuống 85,1° cho khớp
</td>
</tr>
<tr>
<td>
2026-12-27
</td>
<td>
Xoay cổ tay lệch so với sim (ảnh chụp + canh kẹp thẳng bằng tay khi tắt lực)
</td>
<td>
Kẹp thẳng thì động cơ báo −24,48°; đặt độ lệch xoay cổ tay 0 → +24,48. Chưa rõ sai từ lúc hiệu chuẩn hay do trượt cơ khí sau 2026-12-11
</td>
</tr>
<tr>
<td>
Chưa đo
</td>
<td>
Xoay đế, đầu khép của kẹp, sai số theo phương ngang;
{" "}
<code>
Goal_Velocity
</code>
{" "}
có mất sau khi tắt nguồn tay không; P khuỷu 24-32
</td>
<td>

</td>
</tr>
</tbody>
</table>
</div>
    </>
  ),
};
