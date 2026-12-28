# Sổ tay LeRobot: hai tay SO-101 thật trên laptop này

Hướng dẫn cắm leader + follower SO-101 vào laptop Windows này, kiểm tra từng tay, teleop, rồi ghi dataset. Mọi lệnh đã đối chiếu với
**LeRobot 0.7.0** cài trong `D:/vla/venv-lerobot` (mã nguồn `lerobot/robots/so_follower`, `lerobot/motors/motors_bus.py`) và tài liệu
chính thức [SO-101](https://huggingface.co/docs/lerobot/so101). Danh sách chuẩn bị phía mô phỏng (camera, ACT) xem
[`chuan_bi_tay_that.md`](chuan_bi_tay_that.md). Cấu hình đã chỉnh cho tay (hiệu chuẩn, bảng quy đổi, tinh chỉnh) và cách mang sang máy khác: `real_arm/README.md` và mục 3b. **Thứ tự lệnh từ đầu đến cuối: mục 8.**

## 0. Đã cài sẵn trên máy (2026-12-10)

| Thứ | Trạng thái |
|---|---|
| Python 3.12 + LeRobot 0.7.0 + torch 2.14 CUDA | có sẵn trong `D:/vla/venv-lerobot` |
| Driver động cơ Feetech | **mới cài**: `uv pip install --python D:/vla/venv-lerobot/Scripts/python.exe "lerobot[feetech,hardware]==0.7.0"` thêm `rustypot 1.16.0`, `pyserial 3.5`, `deepdiff 8.6.2`, `pynput 1.8.2` (+ `orderly-set`, `six`). Không đổi gói nào khác. |
| Lệnh CLI | `lerobot-find-port`, `lerobot-setup-motors`, `lerobot-calibrate`, `lerobot-teleoperate`, `lerobot-find-joint-limits`, `lerobot-find-cameras`, `lerobot-record`, `lerobot-replay`, `lerobot-rollout` trong `D:/vla/venv-lerobot/Scripts` |
| Script chẩn đoán | `learning/check_real_arms.py` (mục 5) |
| File hiệu chuẩn | có trong repo `sim-engine/real_arm/my_follower/`; chép vào cache LeRobot bằng `real_arm_config apply` (mục 3b). Chưa có thì hiệu chuẩn (mục 3.3) |
| Cổng COM hiện có | COM3, COM4 là Bluetooth, **không phải** tay robot. Đã đo 2026-12-11: **COM5 = follower**, **COM6 = leader** (cả hai `USB-SERIAL CH340`, VID:PID 1A86:7523, driver Windows tự nhận) |
| Xem dữ liệu Rerun | **đã cài** 2026-12-10: `lerobot[viz]` → `rerun-sdk 0.33.1` (cho `--display_data=true`). Không bật khi đang dò trễ vì làm chậm vòng lặp |
| Ghi / đọc video | `av 15.1` (PyAV, có sẵn bộ mã AV1 `libsvtav1`, H.264) mà `lerobot-record` dùng để nén video; `opencv 5.1` đọc camera. **Không cần cài ffmpeg riêng** |
| GPU | GTX 1650, `torch.cuda.is_available()` = True (chạy policy / train nhỏ) |
| Camera | `lerobot-find-cameras opencv` chạy được, thấy 2 camera 640x480 (camera laptop + webcam USB đang cắm qua hub) |
| conda | **Không cần.** Tài liệu LeRobot dùng conda chỉ để có Python riêng; ở đây `D:/vla/venv-lerobot` (venv) làm đúng việc đó |

Kiểm lại cả bộ trong 10 giây (in OK / MISS từng gói):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -c "import lerobot, serial, rustypot, cv2, av, rerun, torch; print('OK', lerobot.__version__, torch.cuda.is_available())"
```

Driver USB: bo điều khiển servo SO-101 thường dùng chip CH343/CH340; Windows 11 tự nhận thành `USB-SERIAL CH34x (COMx)` hoặc
`USB Serial Device (COMx)`. Nếu Device Manager hiện dấu vàng, cài driver CH343 từ trang WCH.

## 1. Mở môi trường (mỗi lần mở PowerShell)

```powershell
D:\vla\venv-lerobot\Scripts\Activate.ps1
```

```powershell
$env:PYTHONUTF8 = "1"
```

Dòng thứ hai **bắt buộc** trên máy này: console Windows đang dùng bảng mã cp1258, thiếu nó thì `lerobot-record --help` và các lệnh in ký
tự đặc biệt bị sập `UnicodeEncodeError` (đã gặp 2026-12-10). Muốn đặt vĩnh viễn: `setx PYTHONUTF8 1` rồi mở PowerShell mới.

Nếu PowerShell chặn script: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` một lần, hoặc gọi thẳng `D:\vla\venv-lerobot\Scripts\lerobot-teleoperate.exe ...`.
Lệnh `python -m sim_engine...` phải đứng ở thư mục `VLA` (cha của `sim-engine`).

## 2. Cắm dây và nguồn (kiểm trước khi chạy lệnh)

| | Follower | Leader |
|---|---|---|
| Động cơ | 6 x STS3215, tỉ số **1/345** | ID1 1/191, ID2 1/345, ID3 1/191, ID4-6 1/147 |
| Nguồn | **12 V** (bản 12 V, nên ≥ 5 A) hoặc 7,4 V tùy bản động cơ | **5 V** |

- Bản 5/7,4 V và bản 12 V **không thay nhau được**. Sai nguồn: đèn động cơ nhấp nháy, lỗi timeout, tay yếu.
- Đèn đỏ trên động cơ: sáng đều từ kẹp tới đế là dây ổn; một con tắt = dây 3 chân lỏng; **nhấp nháy = động cơ đang báo lỗi**
  (quá tải hoặc sai điện áp).
- Cắm nguồn trước, cắm USB sau. Đặt tay ở tư thế nghỉ, bàn trống trong tầm với.

### 2b. Cổng USB của laptop này (HP Victus 16-e0xxx, AMD) và cách cắm

Máy có 4 cổng dữ liệu, đều USB 3.2 Gen 1 (5 Gbps): **trái** 1 USB-A (Sleep & Charge, sạc được khi tắt máy) + 1 USB-C (có DisplayPort);
**phải** 2 USB-A. Windows thấy hai bộ điều khiển USB AMD riêng: một bộ lo cổng USB-C cùng camera / Bluetooth trong máy, bộ kia lo các
cổng USB-A.

Mỗi thứ cần gì:

| Thiết bị | Băng thông | Ghi chú |
|---|---|---|
| Bo servo leader, bo servo follower | Rất nhỏ (serial 1 Mbps) | Động cơ lấy điện từ **bộ nguồn riêng**, USB chỉ nuôi chip CH34x: qua hub được |
| Camera cổ tay, camera góc rộng | Lớn: mỗi camera 640x480 @ 30 fps khoảng 70-150 Mbps (USB 2.0) | Hai camera chung một đường USB 2.0 dễ lỗi "không mở được camera" / rớt khung |
| Chuột | Không đáng kể | Có thể dùng chuột Bluetooth để đỡ một cổng |

Cách cắm đề xuất (mỗi camera một cổng riêng của laptop, phần nhẹ dồn vào hub):

| Cổng | Cắm |
|---|---|
| Phải 1 (USB-A) | **Camera cổ tay** |
| Phải 2 (USB-A) | **Hub**: bo leader + bo follower + chuột |
| Trái (USB-A) | **Camera góc rộng** |
| Trái (USB-C) | Để trống, hoặc thêm camera / hub thứ hai qua đầu chuyển USB-C → A |

- Hub rời: được. Nên dùng hub **USB 3.0 có nguồn riêng** (adapter) nếu cắm cả camera vào; hub không nguồn chỉ nên cắm hai bo servo và
  chuột. Tránh cắm cả hai camera vào cùng một hub USB 2.0.
- Hub đang cắm trên máy (có webcam "WEBCAM", thiết bị "TP35 Pro", chuột / bàn phím) dùng tiếp được cho chuột + hai bo servo.
- Nếu `lerobot-teleoperate` báo lỗi timeout / đọc chậm khi qua hub: cắm thẳng bo **follower** vào cổng laptop (đổi chỗ với camera góc rộng).
- Cả hai camera cắm vào **laptop** (máy chạy LeRobot), **không** cắm vào bo servo: bo servo chỉ có đường dây động cơ. Dây camera cổ tay
  chạy dọc tay follower, chừa đủ chùng ở khớp vai / khuỷu để không bị kéo khi tay xoay.
- Driver: bo servo SO-101 thường dùng chip CH343 (Windows 11 nhận sẵn thành `USB Serial Device (COMx)`) hoặc CH340 (Windows Update tự cài
  khi có mạng). Máy chưa có driver CH34x trong kho driver, nên **đã tải sẵn** hai bộ cài vào `D:\vla\drivers` (2026-12-10); chỉ chạy khi Device Manager
  hiện dấu vàng:
  - `ch343\CH343SER.EXE` (v2.2, cho CH343/CH9102): SHA-256 `99f16f9c4cf9c315dc9a17b29021d82d522014ecc053d9ee1c7b38c214dea40b`.
  - `ch341\CH341SER.EXE` (v3.8, cho CH340/CH341): SHA-256 `74d12019023390d27739625773005ecccf1bc6c4547e0c46088e86665e519524`.
  - Cả hai đã kiểm chữ ký số: hợp lệ, người ký Nanjing Qinheng Microelectronics (WCH). Tải từ bản sao trên GitHub vì máy chủ WCH quá chậm;
    kiểm lại bằng `Get-AuthenticodeSignature` trước khi chạy.

## 3. Lần đầu trên laptop này

**3.1 Tìm cổng** (làm cho từng tay; lệnh bảo rút USB rồi Enter):

```powershell
lerobot-find-port
```

Ghi lại. Trên máy này đã đo: follower `COM5`, leader `COM6`. Cổng có thể đổi khi cắm sang lỗ USB khác: cắm cố định mỗi tay một lỗ.
Lệnh không có tham số. Nó liệt kê cổng, bảo rút cáp USB của tay cần tìm rồi Enter, cổng vừa biến mất chính là cổng của tay đó.

**Xem nhanh các cổng đang có** (không cần rút dây, không mở cổng):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -c "from serial.tools import list_ports; [print(p.device, p.description) for p in list_ports.comports()]"
```

Tay cắm đúng sẽ hiện dòng `USB-SERIAL CH340 (COMx)`; COM Bluetooth bỏ qua. Hai tay cùng một loại chip nên chỉ phân biệt được leader / follower
bằng cách rút từng tay (hoặc nhìn Studio: màn "Tay thật" báo "Vừa cắm COMx" khi cắm). Không chạy lệnh này cùng lúc với bridge đang mở cổng
cũng không sao, vì nó chỉ liệt kê.

**3.2 ID động cơ**: tay đã cài ID 1-6 thì **bỏ qua** `lerobot-setup-motors` (lệnh này bắt cắm từng động cơ một). Kiểm nhanh bằng
`check_real_arms info` (mục 5): đọc đủ 6 động cơ là ID ổn.

**3.3 Hiệu chuẩn** — `id` là tên file hiệu chuẩn, phải dùng **cùng id ở mọi lệnh** sau này:

```powershell
lerobot-calibrate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower
```

```powershell
lerobot-calibrate --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

| Tham số | Nghĩa | Giá trị dùng ở đây |
|---|---|---|
| `--robot.type` / `--teleop.type` | Loại thiết bị. `robot` = tay **bị điều khiển** (follower), `teleop` = tay **người cầm** (leader) | `so101_follower`, `so101_leader` |
| `--robot.port` / `--teleop.port` | Cổng COM tìm ở 3.1 | `COM5`, `COM6` |
| `--robot.id` / `--teleop.id` | Tên file hiệu chuẩn `<id>.json`. Đổi id = LeRobot coi là tay khác, bắt hiệu chuẩn lại | `my_follower`, `my_leader` |
| `--robot.calibration_dir` (tuỳ chọn) | Thư mục chứa file hiệu chuẩn, mặc định thư mục cache bên dưới | để mặc định |

Trình tự (mã `record_calibration`): đặt **mọi khớp ở giữa dải** (tư thế như hình in ra) → Enter → xoay **từng khớp tới tận hai đầu**
(kể cả kẹp mở hết / khép hết) → Enter. File lưu ở:

- `C:\Users\Admin\.cache\huggingface\lerobot\calibration\robots\so_follower\my_follower.json`
- `C:\Users\Admin\.cache\huggingface\lerobot\calibration\teleoperators\so_leader\my_leader.json`

Đã hiệu chuẩn ở máy khác: dùng `real_arm_config apply` (mục 3b), hoặc chép hai file json sang đúng hai thư mục trên (giữ tên id). Bản 0.7.0 dùng thư mục `so_follower` / `so_leader`;
bản LeRobot cũ có thể để ở `so101_follower` / `so101_leader`, nhớ chuyển sang. Khi kết nối, LeRobot hỏi: Enter = ghi file vào động cơ,
`c` = hiệu chuẩn lại.

## 3b. Đổi máy (Jetson, laptop khác): nạp cấu hình bằng hai lệnh

Mọi thứ đã chỉnh cho tay thật nằm trong repo ở `sim-engine/real_arm/my_follower/`, nên máy nào kéo repo về cũng có cùng số. Chỉ hai file hiệu chuẩn LeRobot phải **chép vào cache của máy** (LeRobot đọc ở đó); lệnh `apply` làm việc này.

| File trong `real_arm/my_follower/` | Nội dung | Cần `apply`? |
|---|---|---|
| `calibration.json`, `leader_calibration.json` | Hiệu chuẩn follower và leader | **Có**: chép vào `~/.cache/huggingface/lerobot/calibration/...` (bản cũ trên máy được lưu thành `.bak-<giờ>`) |
| `mapping.json`, `mapping_history.jsonl` | Bảng quy đổi sim ↔ thật, lịch sử 3 bản gần nhất | Không: Studio đọc thẳng từ repo |
| `tuning.json` | P / I / D, gia tốc, mô-men đã chỉnh | Không: cầu nối đọc thẳng từ repo và tự ghi lại vào động cơ khi kết nối |

**Máy mới, hai lệnh** (đứng ở `VLA`, dùng Python của venv Studio hoặc venv LeRobot đều được):

```powershell
python -m sim_engine.tools.real_arm_config apply
```

```powershell
python -m sim_engine.tools.real_arm_config status
```

`status` phải báo `khớp` cho `calibration.json` và `leader_calibration.json`, và `có trong repo (dùng thẳng)` cho `mapping.json`. `KHÁC NHAU` nghĩa là cache của máy khác repo: chọn một bên (chạy `apply` để lấy bản repo, hoặc `export` bên dưới để đẩy bản máy này lên repo). Muốn xem trước không ghi gì: thêm `--dry-run`. Id khác mặc định: thêm `--id <id follower>` và `--leader-id <id leader>`.

**Sau khi hiệu chuẩn lại tay** (hoặc đổi tay), mang số mới về repo để mọi máy dùng chung:

```powershell
python -m sim_engine.tools.real_arm_config export
```

Rồi `git add sim-engine/real_arm`, commit, push. Máy kia `git pull` và chạy lại `apply`.

Không nằm trong repo, phải làm tay trên máy mới:
- **Cổng COM**: COM5 / COM6 là của laptop này; Jetson thường là `/dev/ttyACM0`, `/dev/ttyACM1` (thêm người dùng vào nhóm `dialout`). Chạy `lerobot-find-port` rồi nhập cổng ở Studio hoặc lệnh. Calibration gắn với **cánh tay**, không gắn với máy, nên cổng đổi thì hiệu chuẩn vẫn dùng được.
- **Môi trường**: LeRobot đúng bản `0.7.0` với `use_degrees=True` (đổi bản hay đổi cờ này là đổi đơn vị góc). Venv LeRobot ở chỗ khác `D:/vla/venv-lerobot` thì đặt biến `SIM_REAL_PYTHON` trỏ tới Python của nó trước khi mở Studio.
- **Camera**: chưa có cấu hình trong repo; chạy `lerobot-find-cameras opencv` trên máy mới rồi ghi số (mục 4, 7).
- **Cảnh vật lý**: mặt bàn, chỗ đặt đế, loại kẹp. Đổi bàn thì làm lại mục 7c.

## 4. Teleop và các lệnh kiểm tra

**Teleop chuẩn** (60 Hz mặc định):

```powershell
lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

Sáu tham số giống hệt lệnh hiệu chuẩn (loại, cổng, id cho từng tay). **id phải trùng id lúc hiệu chuẩn**, sai id thì LeRobot không tìm
thấy file và bắt hiệu chuẩn lại.

**Teleop bớt trễ** (tăng độ cứng bám vị trí; mặc định LeRobot là P=16, D=32 để tay đỡ rung):

```powershell
lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --robot.position_p_coefficient=24 --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

Thử 24 rồi 32. Rung/giật thì hạ lại hoặc tăng `--robot.position_d_coefficient`.

Toàn bộ cờ hữu ích của `lerobot-teleoperate` (đã đối chiếu `SOFollowerConfig` và `--help` bản 0.7.0):

| Cờ | Mặc định | Nghĩa | Khi nào đổi |
|---|---|---|---|
| `--fps` | 60 | Số vòng đọc leader → ghi follower mỗi giây (giới hạn trên, máy chậm thì thấp hơn) | Giữ 60. Hạ 30 nếu USB báo lỗi đọc liên tục |
| `--teleop_time_s` | không giới hạn | Tự dừng sau N giây | Đo có thời gian, ví dụ `30` |
| `--display_data` | false | Mở Rerun xem camera và số liệu (cần gói `lerobot[viz]`) | Chỉ khi cần nhìn, vì làm chậm vòng lặp |
| `--robot.position_p_coefficient` | 16 | Hệ số P của bộ điều khiển vị trí trong động cơ: lệch 1 đơn vị thì đẩy mạnh bao nhiêu. Cao = bám sát, ít trễ, dễ rung | 24 hoặc 32 khi follower chậm |
| `--robot.position_d_coefficient` | 32 | Hệ số D: hãm theo tốc độ, chống vọt và rung | Tăng khi P cao bị rung |
| `--robot.position_i_coefficient` | 0 | Hệ số I: bù sai số kéo dài (ví dụ do trọng lực) | Để 0; bật dễ dao động |
| `--robot.max_relative_target` | không | Mỗi lệnh chỉ được lệch tối đa N độ so với vị trí đang đọc. An toàn hơn nhưng **thêm một lần đọc mỗi vòng** nên trễ hơn | Lần đầu thử tay lạ: `5`. Teleop bình thường: bỏ |
| `--robot.disable_torque_on_disconnect` | true | Ngắt lực khi thoát lệnh (tay sẽ rơi xuống) | Giữ true; đỡ tay trước khi Ctrl+C |
| `--robot.use_degrees` | true | Góc khớp tính bằng **độ, lấy giữa dải hiệu chuẩn làm 0**. false = thang -100..100 | Giữ true (dataset cũ của LeRobot có thể dùng false) |
| `--robot.num_read_retries` | 2 | Số lần đọc lại khi gói tin động cơ hỏng | Tăng lên 4 nếu hay gặp `Incorrect status packet` |

**Đo giới hạn khớp thật** (di leader, follower đi theo, in min/max):

```powershell
lerobot-find-joint-limits --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

Cùng sáu tham số như teleop, thêm `--teleop_time_s` (mặc định **30 giây**, hết giờ tự in kết quả). Trong 30 giây đó đưa leader tới
hết dải từng khớp. Kết quả là góc min/max **follower thật sự tới được**, dùng để so với dải hiệu chuẩn (lỗi 6.2).

**Camera** (sau này ghi dataset): `lerobot-find-cameras opencv` liệt kê camera và lưu ảnh thử. Tham số `opencv` là loại camera
(webcam USB thường); số thứ tự camera nó in ra chính là `index_or_path` dùng ở mục 7. Lệnh lưu ảnh vào `outputs/captured_images/` của
**thư mục đang đứng**: chạy ở `D:\vla` để ảnh không rơi vào OneDrive. Camera laptop cũng chiếm một số (hôm nay có 0 và 1); cắm thêm hay
rút camera thì số thứ tự đổi, nên mỗi lần đổi dây phải chạy lại và mở ảnh xem số nào là cổ tay, số nào là góc rộng.

## 5. Script chẩn đoán `check_real_arms` (viết cho lỗi trễ / bật về)

Đứng ở `VLA`, dùng Python của venv LeRobot:

### `roles`: nhận follower / leader theo điện áp

Chạy đầu tiên mỗi lần cắm lại tay. Chỉ đọc điện áp, không bật lực. **Số COM đổi theo lỗ USB** (chip CH340 không có số serial riêng), nên đừng nhớ "COM5 là follower":

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms roles
```

In từng cổng, điện áp và vai (`follower` khoảng 12 V, `leader` khoảng 5 V), kèm lệnh `lerobot-teleoperate` đã điền đúng hai cổng. Ví dụ `COM5  5.5 V  leader`, `COM6  12.4 V  follower`. Bản follower 7,4 V (6 đến 8,4 V) không nằm trong ngưỡng nên vai ghi `unknown`: đặt biến `SIM_FOLLOWER_MIN_VOLT` thấp hơn (ví dụ 6) trước khi chạy cầu nối.

**`info`: đọc thanh ghi, không bật lực** (dùng cổng vừa nhận):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms info --port COM5
```

In mỗi động cơ: vị trí, `Min/Max_Position_Limit` trong EEPROM, **điện áp** (0,1 V), nhiệt, tải, **cờ lỗi** (`VOLT`, `OVERLOAD`,
`CURRENT`, `TEMP`), P/I/D, gia tốc. Không bật lực, không ghi gì. Chạy cho cả leader.

Tham số duy nhất `--port`: cổng COM của tay cần đọc. Cột `Goal_Velocity` là giới hạn tốc độ (0 = không giới hạn), xem lệnh `speed` dưới đây.

**`speed`: đọc / ghi giới hạn tốc độ động cơ** (`Goal_Velocity`, bước/giây; 100 ≈ 8,8°/s; **0 = không giới hạn**):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms speed --port COM5
```

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms speed --port COM5 --set 0
```

Lệnh đầu chỉ đọc; lệnh sau ghi `0` cho cả 6 động cơ rồi đọc lại để xác nhận. Chỉ ghi khi **tắt lực** (khớp đang bật lực thì bỏ qua và báo).
`--joints shoulder_pan elbow_flex` chỉ ghi khớp chỉ định. LeRobot không ghi thanh ghi này. **Ca thật 2026-12-11:** follower có 5 động cơ
`Goal_Velocity = 100` (chỉ `wrist_flex` = 0) nên đi đều ~9°/s dù P=32; ghi `0` để xử lý (mục 6.1). Sau mỗi lần tắt nguồn rồi bật lại tay,
chạy lệnh đọc một lần để chắc giá trị vẫn là 0.

**`Goal_Velocity` nằm ở đâu, LeRobot dùng thế nào** (địa chỉ thanh ghi theo bản đồ chung của STS3215, chưa đối chiếu datasheet trên máy):

| Thứ | Nơi lưu | Mất khi tắt nguồn tay? | Mất khi tắt laptop? |
|---|---|---|---|
| `Goal_Velocity` | RAM của động cơ (địa chỉ 46) | **Có thể** (về mặc định lúc bật); cần thử, xem dưới | Không |
| P/I/D, giới hạn vị trí, `Max_Torque_Limit` | EEPROM động cơ | Không; riêng P/I/D thì `lerobot-teleoperate` ghi lại mỗi lần kết nối | Không |
| File hiệu chuẩn `my_*.json` | `~/.cache/huggingface/lerobot/calibration` | Không | Không |

LeRobot **không truyền** tốc độ: `SOFollower.configure()` (0.7.0) chỉ ghi chế độ vị trí, P/I/D, gia tốc và riêng kẹp (`Max_Torque_Limit` 500,
`Protection_Current` 250, `Overload_Torque` 25); `SOFollowerConfig` không có cờ nào cho `Goal_Velocity`. Nên `lerobot-teleoperate` / `lerobot-record`
dùng đúng giá trị động cơ đang giữ, không ghi đè cũng không tự khôi phục.
**Thử:** tắt nguồn follower, bật lại, chạy `check_real_arms speed --port COM5` (không `--set`). Còn `0` thì xong; về `100` thì mỗi lần bật nguồn chạy
`--set 0` trước khi teleop / ghi dữ liệu, hoặc dùng script bao dưới đây (chỉ thay `lerobot-teleoperate`, không có camera, không ghi dữ liệu;
**chưa chạy thử trên tay thật**):

```python
import time
from lerobot.robots.so_follower import SOFollower, SOFollowerRobotConfig
from lerobot.teleoperators.so_leader import SOLeader, SOLeaderTeleopConfig

follower = SOFollower(SOFollowerRobotConfig(port="COM5", id="my_follower"))   # thêm position_p_coefficient=24 để đổi P
leader = SOLeader(SOLeaderTeleopConfig(port="COM6", id="my_leader"))
follower.connect()          # đọc file hiệu chuẩn theo id, ghi P/I/D, bật lực
leader.connect()
try:
    for motor in follower.bus.motors:           # sau connect() để không bị ghi đè
        follower.bus.write("Goal_Velocity", motor, 0, normalize=False)
    while True:
        t0 = time.perf_counter()
        follower.send_action(leader.get_action())   # khóa dạng "shoulder_pan.pos"
        time.sleep(max(0.0, 1 / 60 - (time.perf_counter() - t0)))
except KeyboardInterrupt:
    pass
finally:
    leader.disconnect()
    follower.disconnect()       # ngắt lực: đỡ tay trước khi dừng
```

Mỗi dòng in ra là một thanh ghi, mỗi cột một động cơ (số thô, chưa đổi đơn vị). Các dòng cần nhìn:

| Thanh ghi | Đơn vị | Bình thường |
|---|---|---|
| `Present_Position` | bước encoder 0-4095 (4096 bước = 360°) | Nằm giữa `Min_Position_Limit` và `Max_Position_Limit` |
| `Min/Max_Position_Limit` | bước encoder, ghi lúc hiệu chuẩn | Dải gần bằng hành trình cơ khí của khớp |
| `Homing_Offset` | bước encoder | Khác 0 sau hiệu chuẩn |
| `Present_Voltage` | 0,1 V (121 = 12,1 V) | Follower 12 V: 115-126 lúc nghỉ; leader 5 V: 48-52 |
| `Present_Temperature` | °C | < 50 |
| `Present_Load` | 0-1000, bit 10 là chiều | Gần 0 khi không bật lực |
| `Status` | cờ lỗi (dòng cuối in thành chữ `VOLT`, `OVERLOAD`...) | 0 |
| `P/I/D_Coefficient` | hệ số bộ điều khiển vị trí | Follower sau khi LeRobot kết nối: 16 / 0 / 32 |
| `Max_Torque_Limit`, `Overload_Torque`, `Protection_Current` | ngưỡng bảo vệ quá tải | LeRobot hạ riêng cho kẹp (500 / 25 / 250) |

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms ranges --leader-id my_leader --follower-id my_follower
```

So dải hiệu chuẩn hai tay theo độ; báo khớp nào leader đi xa hơn giới hạn follower.
`--leader-id` / `--follower-id`: id hiệu chuẩn (đọc file json, không cần cắm tay). Khớp có chênh lệch > 2° được đánh dấu.

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms probe --leader-port COM6 --follower-port COM5 --leader-id my_leader --follower-id my_follower --seconds 30 --log D:/vla/real_arm/probe_p16.csv
```

Teleop 30 giây có đo: mỗi khớp in sai số follower so với leader (độ), điện áp, tải, cờ lỗi, `LIM` khi lệnh vượt giới hạn follower.
Cuối cùng in nhịp thực (Hz) và sai số lớn nhất. Trong lúc chạy, **duỗi leader hết cỡ vài lần**. Chạy lại với `--p 24` và `--p 32` để so.

| Tham số | Mặc định | Nghĩa |
|---|---|---|
| `--leader-port`, `--follower-port` | bắt buộc | Cổng COM hai tay |
| `--leader-id`, `--follower-id` | bắt buộc | id hiệu chuẩn, giống lệnh teleop |
| `--seconds` | 30 | Thời gian đo |
| `--fps` | 60 | Nhịp vòng teleop mong muốn (so với nhịp thực in cuối) |
| `--p`, `--d` | 16, 32 | P và D ghi vào follower trước khi đo, cùng nghĩa với `--robot.position_p/d_coefficient` |
| `--max-rel` | không | Như `--robot.max_relative_target` (độ) |
| `--diag-every` | 6 | Đọc điện áp/tải/cờ mỗi N vòng. Nhỏ = thấy nhanh hơn nhưng vòng lặp chậm đi |
| `--log` | không | Ghi mỗi vòng một dòng CSV (thời gian, góc hai tay, sai số, điện áp, tải, cờ) để vẽ lại sau |

## 6. Hai lỗi đang gặp: nguyên nhân có thể và cách xác định

Cơ chế trong mã 0.7.0 (chế độ độ, mặc định): leader đọc góc = (vị trí thô − **giữa dải leader**) đổi ra độ; follower nhận đích =
**giữa dải follower** + góc đó. Phần mềm **không cắt** góc; động cơ follower tự kẹp đích trong `Min/Max_Position_Limit` đã ghi lúc hiệu
chuẩn. Kẹp (gripper) dùng thang 0-100 % riêng từng tay nên không lệch kiểu này.

### 6.1 Follower chậm hơn leader

| Nguyên nhân | Cách xác định | Cách sửa |
|---|---|---|
| **Giới hạn tốc độ `Goal_Velocity` ≠ 0** (kiểm tra đầu tiên) | `check_real_arms speed --port COM5` (hoặc `info`) cho `Goal_Velocity` = 100 ở khớp chậm; trong log `probe`, khớp đi **đều ~9°/s** ở cả hai chiều bất kể sai số lớn bao nhiêu | `check_real_arms speed --port COM5 --set 0` (tắt lực; ghi lại 0, đọc xác nhận) |
| P mặc định thấp (16) | `probe`: sai số lớn, không cờ lỗi; thử `--p 24/32` thấy giảm | `--robot.position_p_coefficient=24` hoặc `32` |
| Nguồn follower yếu / sai loại | `info`: điện áp nghỉ thấp hơn danh định; `probe`: điện áp sụt khi tay chạy nhanh | Nguồn 12 V đủ dòng (≥ 5 A), dây nguồn ngắn chắc |
| Vòng lặp chậm | `probe` in nhịp thực < 50 Hz | Tắt `--display_data`, bỏ `--robot.max_relative_target`, cắm thẳng USB (không qua hub), cắm sạc laptop |
| Lắp nhầm động cơ leader (1/147, 1/191) vào follower | Khớp đó yếu, sụt khi mang tải; nhìn nhãn tỉ số trên thân | Follower phải toàn 1/345 |

Một chút trễ là bình thường: follower đi theo bằng bộ điều khiển vị trí, luôn trễ vài chục ms so với tay người.

### 6.2 Leader duỗi hết, follower thiếu một chút rồi quay về chỗ cũ

Hai cơ chế có thể chồng nhau, `probe` phân biệt được:

1. **Dải hiệu chuẩn lệch** → follower dừng ở giới hạn EEPROM trước khi leader hết ("thiếu một xíu"). Dấu hiệu: `ranges` báo khớp thiếu
   > 2 độ, `probe` hiện `LIM`. Sửa: hiệu chuẩn lại **cả hai** tay trên máy này, tư thế giữa giống nhau, quét hết dải từng khớp.
2. **Động cơ tự ngắt lực do quá tải** → tay rơi / bật về. Duỗi hết là lúc `shoulder_lift` và `elbow_flex` gánh mô-men trọng lực lớn
   nhất; nếu khớp còn bị ép vào chặn cơ khí (đích nằm ngoài chỗ tay thật tới được) thì động cơ đẩy mãi, chạm ngưỡng bảo vệ quá tải và
   nhả lực. Dấu hiệu: `probe` hiện `OVERLOAD` hoặc `VOLT`/`CURRENT` đúng lúc đó, tải gần ±1000, đèn động cơ nhấp nháy. Sửa: nguồn đúng
   và đủ dòng; hiệu chuẩn sao cho giới hạn follower không vượt chặn cơ khí; tránh giữ tay duỗi thẳng lâu.

Ghi lại kết quả `ranges` và `probe` (file CSV) vào mục 9 rồi mới chọn cách sửa; đừng đổi nhiều thứ một lúc.

## 7. Ghi dataset (sau khi teleop ổn)

```powershell
lerobot-record --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --robot.cameras="{ front: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}}" --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader --dataset.repo_id=<hf_user>/so101_real_test --dataset.num_episodes=5 --dataset.single_task="Pick the ball and put it in the bowl" --dataset.push_to_hub=false
```

Hai camera (cổ tay + góc rộng), đứng ở thư mục `VLA`. Trên máy này camera cổ tay ở 640×480 chỉ trả một góc cắt lệch của cảm biến nên phải chạy qua
`learning/lerobot_cli.py` với `type: opencv_crop` (lấy khung 1280×720, cắt 4:3 quanh khe ngàm, giống ảnh trên Studio; lúc chạy policy cũng dùng
`lerobot_cli rollout` với đúng khai báo này). Cổng và số camera dưới đây đo ngày 2026-12-27 (follower `COM6`, leader `COM5`, cổ tay `2`, góc rộng `1`);
cắm lại thì kiểm bằng `check_real_arms roles` và nút **Quét lại** của Studio. Trước khi chạy: bấm **Ngắt** và **Tắt camera** trên Studio.

```powershell
python -m sim_engine.learning.lerobot_cli record --robot.type=so101_follower --robot.port=COM6 --robot.id=my_follower --robot.cameras="{ wrist: {type: opencv_crop, index_or_path: 2, width: 640, height: 480, fps: 30}, front: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" --teleop.type=so101_leader --teleop.port=COM5 --teleop.id=my_leader --dataset.repo_id=local/so101_real_test --dataset.root=D:/vla/datasets/so101_real_test --dataset.num_episodes=5 --dataset.single_task="Pick the ball and put it in the bowl" --dataset.push_to_hub=false --dataset.no_stamp=true
```

`--dataset.root` đặt dataset ở ổ D (không vào OneDrive); `--dataset.no_stamp=true` giữ nguyên tên, không gắn ngày giờ.

Phím khi ghi: mũi tên phải = kết thúc ván sớm, mũi tên trái = ghi lại ván, Esc = dừng.

| Cờ | Mặc định (0.7.0) | Nghĩa |
|---|---|---|
| `--robot.cameras` | không camera | Từ điển camera gắn vào follower. Mỗi camera: tên (thành khoá `observation.images.<tên>` trong dataset), `type: opencv`, `index_or_path` (số từ `lerobot-find-cameras`), `width`, `height`, `fps`. Tên camera phải trùng tên policy mong đợi khi train/chạy |
| `--dataset.repo_id` | bắt buộc | Tên dataset dạng `<tài khoản HF>/<tên>`. **Bị tự gắn thêm ngày giờ** (`..._20261211_093000`) trừ khi có `--dataset.no_stamp=true` |
| `--dataset.single_task` | bắt buộc | Câu mô tả nhiệm vụ, lưu vào mọi khung hình; SmolVLA dùng câu này làm lệnh ngôn ngữ |
| `--dataset.num_episodes` | 50 | Số ván cần ghi |
| `--dataset.episode_time_s` | 60 | Thời gian tối đa một ván (giây); mũi tên phải để kết thúc sớm |
| `--dataset.reset_time_s` | 60 | Thời gian dọn lại bàn giữa hai ván (không ghi) |
| `--dataset.fps` | 30 | Nhịp ghi khung hình; nên bằng `fps` camera |
| `--dataset.root` | `~/.cache/huggingface/lerobot/<repo_id>` | Thư mục lưu. Trên máy này nên đặt `D:/vla/datasets/<tên>` cho ổ C khỏi đầy |
| `--dataset.push_to_hub` | **true** | Đẩy lên Hugging Face khi xong. Đặt false khi thử |
| `--dataset.private` | theo tổ chức | true = dataset riêng tư trên Hub |
| `--dataset.video` | true | Nén ảnh thành MP4 (nhẹ hơn PNG nhiều lần) |
| `--dataset.no_stamp` | false | true = giữ nguyên `repo_id`, không gắn ngày giờ |
| `--resume` | false | Ghi tiếp vào dataset đã có (cùng `repo_id` đầy đủ, kể cả phần ngày giờ) |
| `--display_data` | false | Xem camera bằng Rerun khi ghi |
| `--play_sounds` | true | Đọc to trạng thái (bắt đầu ván, dọn bàn) |

Phát lại một ván lên follower để kiểm dữ liệu: `lerobot-replay` với cùng `--robot.*` và `--dataset.repo_id=... --dataset.episode=0`
(số thứ tự ván, tính từ 0).

Khác biệt với dữ liệu sim: state/action tay thật tính bằng **độ** (và kẹp 0-100), còn sim dùng radian và action [-1, 1]
(`learning/sim_setup.py`). Muốn chạy checkpoint sim lên tay thật phải viết lớp đổi đơn vị và kiểm chiều từng khớp (xem
`chuan_bi_tay_that.md` mục 2.3).

## 7b. Điều khiển tay thật từ Studio (màn "Tay thật")

Studio không nói chuyện trực tiếp với động cơ (venv của Studio không có LeRobot). Một **cầu nối** chạy trong venv LeRobot giữ kết nối
follower và chạy vòng điều khiển 30 Hz; Studio chuyển tiếp lệnh `/studio/real/*` tới nó.

```text
Trình duyệt (màn Tay thật) -> Studio :8765 /studio/real/* -> cầu nối :8781 (venv LeRobot) -> SO101Follower -> động cơ
                                  |  tính tư thế 3D bằng MuJoCo (bản sao riêng, không đụng cảnh Lab)
```

**Chạy.** Chỉ cần mở Studio (đứng ở thư mục `VLA`); **cầu nối bật ngay trên web**. **Không** chạy cùng lúc với `lerobot-teleoperate`
hay `check_real_arms` vì chúng tranh nhau cổng COM:

```powershell
C:\Users\Admin\.venvs\sim-engine\Scripts\python.exe -m sim_engine.studio
```

Mở Studio → mục **Tay thật**. Khi cầu nối chưa chạy có khung "Cầu nối chưa chạy" với hai nút:
- **Bật cầu nối (tay thật)**: Studio mở tiến trình `real_bridge` trong `D:/vla/venv-lerobot` (đổi bằng biến môi trường `SIM_REAL_PYTHON`),
  chờ tới khi nó trả lời (vài giây vì phải nạp LeRobot), rồi hiện nút **Kết nối tay thật**.
- **Bật giả lập (thử, không cần tay)**: như trên nhưng thêm `--fake`: khung tím "Giả lập: không điều khiển động cơ nào" và nút
  **Kết nối tay giả**.

Cầu nối do Studio mở thì có nút **Tắt cầu nối** (khi chưa kết nối tay): Studio ngắt kết nối (tắt lực, nhả cổng COM) rồi dừng tiến trình;
tắt Studio cũng tự tắt cầu nối. Muốn đổi chế độ thật / giả: Tắt cầu nối rồi bật lại. Nhật ký cầu nối: `results/studio/real_bridge.log`
(Studio đọc vài dòng cuối khi bật lỗi). Cầu nối mở tay ở cửa sổ khác thì Studio dùng được nhưng không tắt được (Ctrl+C ở cửa sổ đó).
Vẫn chạy tay được khi cần:

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.real_bridge
```

**Thẻ Kịch bản (sim → thật).** Nạp quỹ đạo một ván trong replay (chọn nguồn + seed) để follower làm theo. Luồng: **Xem kế hoạch** (bảng
min / max từng khớp so với giới hạn hiệu chuẩn, % thời gian bị kẹp, thời lượng) → tick "đã dọn vùng làm việc, tay kia sẵn sàng dừng khẩn" →
**Chạy trên tay**. Cầu nối đưa tay tới điểm đầu (sai số dưới 4°, tối đa 30 s) rồi mới chạy; **Dừng**, Esc, kéo thanh trượt hay Home đều huỷ.
Tốc độ phát 10-100% thời gian sim (mặc định 25%). Góc lấy từ `jq` (độ) và `fo` (độ mở kẹp) của replay, đổi qua `real_units.sim_to_real`, rồi
cầu nối còn kẹp giới hạn và `max_step`. API: `GET /studio/real/seed-plan`, `POST /studio/real/play-seed`, `POST /studio/real/play_stop`.

> Nút **Vị trí nghỉ (Lab)** đưa tay về tư thế nghỉ của Lab (`config.HOME_QPOS_RAD`, kẹp khép); khác **Về Home** (tư thế lúc kết nối).
> Báo "Yêu cầu quá lớn" khi chạy kịch bản = cầu nối đang chạy là bản cũ (chưa có `/play`): Ngắt, tắt cầu nối rồi bật lại.

**Thẻ Đối chiếu (khớp sim với tay thật).** Chọn seed, kéo thanh trượt qua từng bước: bảng hiện góc sim, giá trị quy đổi gửi cho tay, góc đo được và độ lệch
(đỏ khi lệch quá 3° / 5 đơn vị kẹp). **Đưa tay tới bước này** đặt đích bằng giá trị quy đổi. Bảng đối chiếu `góc sim = dấu x góc thật + độ lệch` (và hai đầu kẹp 0-100)
sửa được ngay trong thẻ, lưu ở `real_arm/<id>/mapping.json` (có commit, dùng chung mọi máy), nạp lại mỗi lần mở Studio và áp cho cả thẻ Kịch bản. Cách khớp: chọn bước dễ nhận (kẹp chạm bàn), đưa tay tới,
kéo thanh trượt từng khớp cho tay giống cảnh sim, bấm **Lấy độ lệch** ở khớp đó, rồi **Lưu bảng**. Kẹp: đặt kẹp thật bằng độ mở trong sim rồi **Lấy giá trị đo** cho đầu khép / mở.
Thẻ Tinh chỉnh có biểu tượng (i) giải thích từng thông số, phạm vi và mặc định. `Goal_Velocity` không nằm trong thẻ này (xem `check_real_arms speed`).

**Đo độ lệch sim ↔ thật (thẻ Kịch bản).** Mỗi lần phát, cầu nối ghi đích (quỹ đạo sim) và góc đo được mỗi nhịp 30 Hz, rồi thống kê từng khớp:
`Lệch RMS`, `Lệch lớn nhất`, `Lệch hệ thống` (trung bình có dấu: khác 0 nhiều = sai độ lệch / dấu, hoặc võng do trọng lực), `Trễ` (bù trễ nào khớp đích nhất),
`RMS sau bù trễ` (phần lệch không do trễ: biên độ, hình học) và `Rung` (độ lệch chuẩn đạo hàm bậc hai, so với đích). Mỗi lần đo lưu một dòng ở
`results/studio/real_measure.jsonl` kèm thông số lúc đó (tốc độ phát, max_step, toàn bộ PID / gia tốc / Goal_Velocity..., bảng đối chiếu, ghi chú bạn gõ) và CSV
thô ở `results/studio/play_logs/`. Mục "Nhật ký đo" trong thẻ xếp các lần gần nhất để so trước / sau khi đổi thông số.

**Đồng bộ nhiều điểm (thẻ Đối chiếu).** Mục tiêu là sai số thấp nhất, không cần tuyệt đối: ghi 4-6 điểm rải rộng (nút "Bước gợi ý" chọn các bước khác nhau nhất),
mỗi điểm đặt tay thật giống tư thế sim (thước đo độ cao đầu kẹp so với số mm hiện trên thẻ, hàm mở đúng độ), bấm **Ghi điểm này**; rồi **Tính bảng**: tìm dấu và độ lệch từng
khớp (bình phương tối thiểu) và hai đầu kẹp. **Sai số dư** từng khớp là sai số thấp nhất đạt được; trên 3° nghĩa là các điểm mâu thuẫn. Cuối cùng **Lưu bảng**, kiểm chéo
bằng một bước chưa ghi (cột Lệch), rồi phát kịch bản chậm và xem số đo.

**Thông số trong thẻ Tinh chỉnh** (đều đọc từ tay khi kết nối): P, I, D, Gia tốc, Mô-men tối đa, Gia tốc tối đa, Trần tốc độ (`Goal_Velocity`), Vùng chết (+/−), Dòng bảo vệ,
Mô-men khi quá tải, Trễ phản hồi. Chỗ chưa biết số mặc định của LeRobot thì ghi "không đặt". **Tắt lực** chỉ bấm được khi tay ở tư thế nghỉ hoặc Home.

**Hub / USB lỏng, báo "đã kết nối" mà giao diện vẫn hiện nút Kết nối.** Cầu nối tự ngắt sau khoảng 3 giây đọc lỗi liên tục (hiện khung "Đã ngắt kết nối" kèm lý do) để nhả cổng COM;
`/state` không còn chờ khoá của vòng điều khiển nên giao diện không tưởng cầu nối chết; kết nối thất bại giữa chừng không để lại trạng thái nửa vời. Nếu vẫn kẹt, dùng
**Đặt lại và kết nối lại** (ngắt kết nối cũ rồi nối lại) hoặc **Dọn kết nối cũ**.

> **Đã đo ngày 2026-12-11** (mục 7c, 9): chiều và độ lệch sim → thật lấy từ `real_arm/my_follower/mapping.json`. Lần đầu trên tay mới hoặc sau khi đổi bàn: tốc độ 10-25 %, vùng làm việc trống; nếu bảng kế hoạch báo bị kẹp nhiều thì bảng quy đổi chưa khớp, đo lại (mục 7c) trước khi chạy.

Chọn cổng follower: nút **Nhận tay** đọc điện áp từng cổng (chỉ đọc, không bật lực) rồi điền cổng ~12 V vào ô; Studio tự chạy nó khi mở màn và khi cắm / rút USB; ô cổng chỉ còn follower (ẩn Bluetooth và leader). Đừng dựa vào số cổng vì COM đổi theo lỗ USB. Kết nối cũng **từ chối** cổng đọc dưới 9 V (báo "giống tay leader") để không áp hiệu chuẩn follower lên leader rồi bật lực; bản follower 7,4 V thì đặt `SIM_FOLLOWER_MIN_VOLT` thấp hơn trước khi mở cầu nối. Studio còn quét cổng mỗi 2 giây (chỉ liệt kê, không mở cổng), báo "Vừa cắm COMx" và "Mất cổng ...: USB bị rút hoặc mất nguồn" khi đang nối. Nhập id hiệu chuẩn (`my_follower`) → **Kết nối tay thật**.

| Tham số cầu nối | Mặc định | Nghĩa |
|---|---|---|
| `--port` | 8781 | Cổng HTTP của cầu nối (chỉ nghe 127.0.0.1). Đổi thì đặt biến `SIM_REAL_BRIDGE=http://127.0.0.1:<cổng>` trước khi chạy Studio |
| `--fake` | tắt | Tay giả trong bộ nhớ, giới hạn khớp lấy từ MJCF; không cần phần cứng |
| `--max-step` | 2.0 | Độ tối đa mỗi khớp đi được trong một nhịp 30 Hz (2 = 60°/giây). Đổi được trên Studio (thẻ Tinh chỉnh) |

Giới hạn thanh trượt lấy từ **file hiệu chuẩn của tay** (nửa dải hiệu chuẩn mỗi phía, trừ 3° chừa an toàn; kẹp 0-100). Chế độ
`--fake` lấy từ `range` khớp trong MJCF (ví dụ xoay đế ±107°). Chưa kết nối thì thanh bị khoá, không còn dải đoán ±170° như bản đầu.

| Nút | Tác dụng |
|---|---|
| **DỪNG KHẨN** (hoặc phím **Esc**) | Tắt lực mọi động cơ ngay, xoá đích. Tay không có phanh nên **sẽ rơi**: để tay ở tư thế thấp, tay kia sẵn sàng đỡ |
| Bật lực | Bật lại lực sau dừng khẩn; đích = vị trí hiện tại nên không giật |
| Về Home | Đi về **tư thế lúc kết nối** (không đoán góc home của tay thật) |
| Giữ nguyên | Đích = vị trí hiện tại, vẫn giữ lực |
| Thanh trượt | Đặt góc đích từng khớp (đơn vị LeRobot: độ, kẹp 0-100). Tay đi tới đó tối đa `--max-step` độ mỗi nhịp (mặc định 2 = 60 độ/giây) |
| Điều khiển bằng phím | A/D xoay đế, W/S vai, ↑/↓ khuỷu, R/F gập cổ tay, Q/E xoay cổ tay, Z/X khép / mở kẹp dần, Space đóng / mở hết kẹp. Giữ phím để chạy ở 40 / 80 / 100 độ mỗi giây (không qua giới hạn tốc độ ở thẻ Tinh chỉnh), nhả phím hoặc rời cửa sổ thì dừng; cầu nối mất tín hiệu 0,35 giây cũng tự dừng. Tay bị vướng thì lệnh đi trước tối đa 13-25° tuỳ tốc độ. Tắt sẵn khi mở màn, khoá lúc đang phát kịch bản; Esc luôn là dừng khẩn |
| Kẹp chạm vật | Khép mà đứng yên khoảng 0,3 giây thì cầu nối coi là chạm vật và chỉ ép quá vị trí đó 3 % (ước tính ~22 % tải) thay vì ép tới quá tải; vật tuột ra thì khép tiếp. Áp dụng cho phím, thanh trượt và kịch bản. Vật trơn hoặc nặng bị tuột thì tăng GRIP_SQUEEZE trong real_bridge.py. Chưa đo trên tay thật |
| Ngắt | Tắt lực và đóng cổng |

Cột phải có ba thẻ:

| Thẻ | Nội dung |
|---|---|
| Góc khớp | Thật / Đích / Home (độ LeRobot) và Sim (sau khi đổi đơn vị) |
| Động cơ | Tải (% mô-men tối đa, dấu = chiều), nhiệt độ, điện áp từng động cơ, đọc 2 lần/giây. Dòng vàng: tải > 70 % hoặc > 55 °C; đỏ: động cơ báo lỗi trong thanh ghi `Status` (điện áp, cảm biến góc, quá nhiệt, quá dòng, quá tải) |
| Tinh chỉnh | Tốc độ tối đa (°/giây) đổi ngay. P, D, I, gia tốc, mô-men tối đa cho một khớp hoặc cả 6 |

Thông số tinh chỉnh:

| Ô | Thanh ghi | Dải | LeRobot đặt | Ý nghĩa |
|---|---|---|---|---|
| P (độ cứng) | `P_Coefficient` | 0-254 | 16 | Cao: bám đích nhanh, dễ rung. Thấp: mềm, dễ lệch khi mang tải |
| D (giảm rung) | `D_Coefficient` | 0-254 | 32 | Hãm vọt lố, rung quanh đích |
| I (bù lệch) | `I_Coefficient` | 0-254 | 0 | Bù sai lệch tĩnh lâu dài |
| Gia tốc | `Acceleration` | 0-254 | 254 | Đơn vị 100 bước/s²; 0 = không giới hạn. Thấp: khởi động / dừng êm |
| Mô-men tối đa | `Max_Torque_Limit` | 0-1000 | 1000, kẹp 500 | Đơn vị 0,1 %. Hạ để kẹp không bóp quá tay, động cơ không quá tải |

- Năm thanh ghi này nằm trong EEPROM của STS3215: động cơ chỉ cho ghi khi **đã tắt lực**. Hạ tay xuống thấp → Dừng khẩn (Esc) →
  sửa → **Ghi vào động cơ** → Bật lực. Tốc độ thì đổi được lúc đang giữ lực.
- `lerobot` đặt lại P / I / D mặc định mỗi lần kết nối (`configure()`), nên cầu nối lưu phần đã chỉnh theo id vào
  `real_arm/<id>/tuning.json` (có commit, dùng chung mọi máy; chuyển máy xem `real_arm/README.md`) và tự ghi lại sau khi kết nối. **Về mặc định LeRobot** xoá file đó.
- Chỉnh ở đây chỉ ảnh hưởng cầu nối. `lerobot-teleoperate` / `lerobot-record` vẫn dùng PID mặc định (hoặc `--robot.position_p_coefficient`, `--robot.position_d_coefficient`).

An toàn đã có trong cầu nối:

- Lúc kết nối, ghi `Goal_Position` = vị trí hiện tại **trước** khi bật lực (`connect()` gốc của LeRobot bật lực trong `configure()` khi
  thanh ghi đích có thể còn giá trị cũ, làm tay giật).
- Giới hạn bước mỗi nhịp, kẹp đích trong dải hiệu chuẩn trừ 3°, chỉ nhận POST JSON từ máy này, từ chối trang web lạ (Origin khác localhost).
- Thiếu file hiệu chuẩn, sai cổng, mất kết nối: báo lỗi lên màn hình, không đoán.

Lần đầu với tay thật: đặt tốc độ 30 °/giây ở thẻ Tinh chỉnh (hoặc `--max-step 1`), kéo từng khớp một đoạn nhỏ, thử Esc trước khi làm gì khác.

**Đổi đơn vị sim ↔ thật.** LeRobot tính độ từ giữa dải hiệu chuẩn, sim tính từ số 0 của MJCF. Đổi đơn vị nằm ở một chỗ (`sim_engine/real_units.py`): `góc sim = dấu x góc thật + độ lệch`, bảng lưu ở `real_arm/<id>/mapping.json` và chỉnh bằng thẻ Đối chiếu / Chạm bàn (mục 7c). `config.REAL_JOINT_SIGN` và `REAL_JOINT_OFFSET_DEG` chỉ là giá trị khởi đầu khi chưa có file.

Giai đoạn sau (chưa làm): gõ câu lệnh → policy (SmolVLA fine-tune trên demo thật) sinh góc khớp → cầu nối. Cầu nối đã nhận đích dạng
`{joints}` nên policy chỉ cần gửi vào cùng cổng.

## 7c. Khớp sim với tay thật: đánh dấu chạm bàn

Mục tiêu: cùng một góc khớp thì sim và tay thật ở cùng tư thế (chiều cao mũi kẹp, hở / chạm giữa các thân). Công cụ nằm ở Studio → **Tay thật** → thẻ **Chạm bàn**. Cần kết nối tay thật, bàn trống.

1. **Đưa tay tới tư thế gợi ý**: nút "Điểm 1 · tầm 28 cm" và "Điểm 2 · tầm 34 cm" (cầu nối đi tới đó, kẹp khép), hoặc chỉnh từng khớp bằng nút ±0,5 … ±5°. Ẩn hai nút này khi không cần (nhớ lựa chọn trong trình duyệt).
2. **Đánh dấu chạm bàn**: chỉnh tới khi mũi kẹp (khép) vừa chạm mặt bàn thật, bấm "Đánh dấu chạm bàn". Ghi góc, tải, độ cao sim vào `results/studio/touch_log.jsonl`. Sim coi là chạm bàn khi điểm cuối `ee_site` cao 6,5 mm (quét tiếp xúc), nên sai số một điểm = độ cao sim − 6,5 mm. Làm ở **ít nhất 3 tầm với khác nhau** (20-34 cm).
3. **Chạm khớp 2 / tay trên** (tách cổ tay khỏi vai và khuỷu): ở tư thế mà tay thật đang kẹp chạm khớp 2 mà sim còn hở (ví dụ seed 2, hộp 4 cm, bước 4: sim hở 6,1 mm), bấm "Kẹp chạm khớp 2" (hoặc "Kẹp chạm tay trên"). Điểm này ràng buộc khe hở sim tới thân đó bằng 0. Ô "Khe đo" cho nhập khe hở thật nếu chưa chạm hẳn. Bấm nhầm thì "Xoá" từng dòng.
4. **Xem kết quả**: từ 3 ràng buộc trở lên, khung kết quả hiện độ lệch đề nghị cho vai / khuỷu / cổ tay (Gauss-Newton, mỗi khớp tối đa ±10°) và sai số còn lại. Bấm "Áp dụng vào bảng quy đổi": bảng ghi vào `real_arm/<id>/mapping.json` (có commit) và Studio đổi ngay.
5. **Theo dõi bảng lịch sử**: mỗi bảng đã lưu được đánh giá lại trên **cùng tập điểm**, ghi RMS và sai số lớn nhất (mm); chỉ giữ 3 bản gần nhất. Bản nào sát nhất thì "Dùng lại". Nếu bảng mới tệ hơn bảng cũ, thường do một điểm đánh dấu sai.
6. **Kiểm chéo**: thẻ Đối chiếu (bước chưa dùng để khớp) và nút **Vị trí nghỉ (Lab)**; tay thật phải ở gần tư thế nghỉ của sim.

Kết quả hiện tại (2026-12-11, xoay cổ tay sửa 2026-12-27, `real_arm/my_follower/mapping.json`): `offset_deg` = [0, +3,03, −9,11, −2,74, +24,48] (xoay đế, vai, khuỷu, cổ tay gập, xoay cổ tay), kẹp mở thật 58 % ↔ lệnh mở của sim. Sai số 4 điểm bàn + 2 điểm chạm khớp 2: RMS 0,97 mm, lớn nhất 1,5 mm (bảng mặc định lệch 2,6 / 10,9 / 17,3 mm). Dữ liệu đánh dấu gốc lưu ở `real_arm/my_follower/touch_log_2026-12-11.jsonl`.

Giới hạn đã biết:
- Kẹp sim chạm giới hạn khớp ở khoảng 82 %, tay thật mở tiếp tới 100 %: chấp nhận, vì trên 82 % không dùng khi gắp.
- Tư thế nghỉ sim đặt khuỷu 85,1° (`config.HOME_QPOS_RAD`), vì cầu nối chặn khuỷu thật ở 94,2°; đặt cao hơn thì nút Vị trí nghỉ bị kẹp và lệch 3-4° so với sim.
- Xoay cổ tay chỉ canh bằng mắt (kẹp thẳng ở tư thế nghỉ, 2026-12-27). Khớp này quay cả vòng nên không có chặn cơ khí để kiểm, và chạm bàn không phát hiện được nó lệch. Chưa có mốc đo cho xoay đế, đầu khép của kẹp và sai số theo phương ngang.

## 7d. Chạy model ACT trên tay thật (thẻ "Model AI")

1. Tải thư mục `checkpoints/<step>/pretrained_model` từ Drive (`MyDrive/vla/real_red_trim_act/`) vào `D:\vla\checkpoints\<tên>\` (đổi nơi để:
   biến `SIM_CHECKPOINTS`). Studio chỉ liệt kê checkpoint ACT có `config.json` và `model.safetensors`.
2. Màn Tay thật: chọn cổng follower, bật camera và chọn đúng cổ tay / góc rộng (model nhận ảnh theo hai lựa chọn này).
3. Đặt hộp, camera như lúc ghi demo; đưa tay về tư thế nghỉ; để sẵn tay ở công tắc nguồn.
4. Thẻ **Model AI**: chọn checkpoint, thời lượng (5-120 giây), tích xác nhận, bấm **Chạy model**. Studio tự ngắt kết nối (chỉ khi tay ở
   tư thế nghỉ / Home hoặc đã tắt lực) và nhả camera, rồi chạy `lerobot-rollout` qua `learning/lerobot_cli.py`.
5. Dừng: **Dừng, về chỗ cũ** = tay quay lại tư thế lúc bắt đầu rồi tắt lực. **Dừng ngay** (hoặc `Esc`) = giết tiến trình, tay đứng yên và
   VẪN giữ lực; bấm Kết nối lại để đưa về nghỉ. Hết thời lượng thì tự làm như "về chỗ cũ". Nhật ký: `results/studio/rollout.log`.

Chế độ giả lập (cầu nối `--fake`) chỉ chạy tiến trình giả, không nạp model. Chưa thử trên tay thật (2026-12-28): đã kiểm lệnh thật tới bước
mở cổng bằng một model chưa train và cổng không tồn tại.

## 8. Thứ tự làm: lệnh từ đầu đến cuối

Lệnh chạy ở thư mục `VLA` (cha của `sim-engine`) trừ khi ghi khác. Hai môi trường: **venv LeRobot** `D:\vla\venv-lerobot` (động cơ, teleop, dataset, cầu nối) và **venv Studio** `C:\Users\Admin\.venvs\sim-engine` (Studio, công cụ cấu hình). Tay phải chạy **một chương trình một lúc** vì chung cổng COM: đóng teleop / `check_real_arms` trước khi mở cầu nối.

| # | Giai đoạn | Việc chính | Môi trường | Mục |
|---|---|---|---|---|
| 1 | Máy mới (một lần) | `git pull`, `real_arm_config apply`, `status` | Studio hoặc LeRobot | 3b |
| 2 | Mở môi trường | Activate venv LeRobot + `PYTHONUTF8=1` | LeRobot | 1 |
| 3 | Cắm dây, tìm cổng | Nguồn đúng loại, cắm từng tay, `lerobot-find-port` | LeRobot | 2, 3.1 |
| 4 | Kiểm từng tay | `check_real_arms info` | LeRobot | 5 |
| 5 | Hiệu chuẩn (lần đầu hoặc đổi tay) | `lerobot-calibrate` x2, `check_real_arms ranges`, `real_arm_config export` | LeRobot | 3.3, 5 |
| 6 | Teleop thử | `lerobot-teleoperate` | LeRobot | 4 |
| 7 | Studio + cầu nối | `python -m sim_engine.studio`, Tay thật → Bật cầu nối → Kết nối | Studio (cầu nối tự mở trong LeRobot) | 7b |
| 8 | Tinh chỉnh động cơ | Thẻ Tinh chỉnh, thẻ Động cơ | Studio | 7b |
| 9 | Khớp sim với tay thật | Thẻ Chạm bàn → Áp dụng; thẻ Đối chiếu kiểm | Studio | 7c |
| 10 | Chạy kịch bản sim → thật | Thẻ Kịch bản (tốc độ 10-25 % lần đầu) | Studio | 7b |
| 11 | Camera và dataset | `lerobot-find-cameras`, `lerobot-record`, `lerobot-replay` | LeRobot | 4, 7 |
| 12 | Lưu và chuyển máy | `real_arm_config export`, commit, push | Studio hoặc LeRobot | 3b |

**1. Máy mới** (bỏ qua nếu là laptop này):

```powershell
python -m sim_engine.tools.real_arm_config apply
```

```powershell
python -m sim_engine.tools.real_arm_config status
```

**2. Mở môi trường** (mỗi lần mở PowerShell):

```powershell
D:\vla\venv-lerobot\Scripts\Activate.ps1
```

```powershell
$env:PYTHONUTF8 = "1"
```

**3. Tìm cổng**: nối nguồn đúng loại (follower 12 V, leader 5 V), nhìn đèn, cắm USB **từng bo một**:

```powershell
lerobot-find-port
```

Hoặc cắm cả hai rồi nhận vai theo điện áp (không phụ thuộc lỗ USB):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms roles
```

**4. Kiểm từng tay** (đủ 6 động cơ, điện áp đúng, không cờ lỗi; không bật lực):

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms info --port COM5
```

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms info --port COM6
```

**5. Hiệu chuẩn** (đã có file trong repo và `status` báo `khớp` thì bỏ qua):

```powershell
lerobot-calibrate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower
```

```powershell
lerobot-calibrate --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

```powershell
D:\vla\venv-lerobot\Scripts\python.exe -m sim_engine.learning.check_real_arms ranges --leader-id my_leader --follower-id my_follower
```

Sau đó mang file mới về repo: `python -m sim_engine.tools.real_arm_config export`, rồi commit `sim-engine/real_arm`.

**6. Teleop thử** (đóng lệnh này, giải phóng cổng COM, trước khi sang bước 7). Follower trễ: thêm `--robot.position_p_coefficient=24` hoặc chạy `check_real_arms probe` (mục 5-6):

```powershell
lerobot-teleoperate --robot.type=so101_follower --robot.port=COM5 --robot.id=my_follower --teleop.type=so101_leader --teleop.port=COM6 --teleop.id=my_leader
```

**7. Studio và cầu nối**: mở Studio, vào **Tay thật**, bấm **Bật cầu nối (tay thật)** rồi **Kết nối tay thật** (id `my_follower`). Thẻ Động cơ phải có đủ 6 khớp. Lần đầu: thẻ Tinh chỉnh đặt tốc độ 30 °/s, kéo từng khớp một đoạn nhỏ, thử Esc.

```powershell
C:\Users\Admin\.venvs\sim-engine\Scripts\python.exe -m sim_engine.studio
```

**8-10. Trong Studio**: tinh chỉnh P / D / gia tốc khi tắt lực (mục 7b) → đánh dấu chạm bàn và áp dụng (mục 7c) → phát một seed ở tốc độ thấp ở thẻ Kịch bản, xem số đo Lệch RMS / Trễ.

**11. Camera và dataset** (cắm theo bảng 2b, chạy ở `D:\vla`, đóng Studio / cầu nối trước vì chung cổng COM):

```powershell
lerobot-find-cameras opencv
```

Rồi `lerobot-record` 2-3 ván ngắn (mục 7) và `lerobot-replay` một ván để kiểm.

**12. Lưu**: ghi kết quả vào mục 9, rồi:

```powershell
python -m sim_engine.tools.real_arm_config export
```

### Tắt máy và mở lại

**Trước khi tắt:**

1. Bấm **Vị trí nghỉ (Lab)**, đợi tay đứng yên ở tư thế thấp, rồi **Ngắt** (hoặc **Tắt cầu nối**). Ngắt tắt lực nên tay sẽ rơi: đỡ tay nếu cần.
2. Tắt nguồn tay **sau** khi đã Ngắt.
3. `real_arm/my_follower/mapping.json` và `mapping_history.jsonl` do Studio ghi khi áp dụng bảng quy đổi: nhớ commit và push nếu muốn máy khác dùng.

**Khi mở lại:**

1. Cắm nguồn tay trước, USB sau. Cổng COM đổi khi cắm sang lỗ khác; Studio báo "Vừa cắm COMx" và tự chọn.
2. Bấm đúp `sim-engine/open_studio.cmd` → Tay thật → **Bật cầu nối (tay thật)** → **Kết nối tay thật** (id `my_follower`). Không chạy `lerobot-teleoperate` hay `check_real_arms` cùng lúc (chung cổng COM).
3. Dòng cấu hình tay ở thẻ Kết nối: xanh là đã nạp đủ. Máy thiếu hiệu chuẩn thì Studio tự nạp từ repo khi kết nối; bản trên máy khác bản trong repo thì Studio không ghi đè mà hỏi chọn bản nào. Bảng quy đổi và tinh chỉnh động cơ luôn tự nạp.
4. Nếu có cảnh báo màu cam về giới hạn tốc độ (Goal_Velocity khác 0), đặt lại 0 ở thẻ Tinh chỉnh khi đã tắt lực.
5. Bấm **Vị trí nghỉ (Lab)** một lần: khuỷu sim nghỉ ở 85,1° nên khuỷu thật kỳ vọng khoảng 94,2° (chạm giới hạn cầu nối). Lệch hơn 2° thì đo lại ở mục 7c. Nhìn kẹp ở vị trí nghỉ: phải thẳng như sim, cột Thật của xoay cổ tay khoảng −24,5°. Số đúng mà kẹp xoay lệch là trượt cơ khí: siết ốc trước, rồi mới sửa độ lệch.
6. `tuning.json` chưa có nên P/I/D là mặc định (16 / 0 / 32): khuỷu tụt khoảng 3° khi mở ra là do P thấp. Muốn thử P khuỷu 24-32: tắt lực, ghi, bật lực (mục 7b), rồi đo lại bước nhảy khuỷu và ghi vào mục 9.

## 9. Nhật ký đo trên tay thật

Ghi vào bản md (`docs/so_tay_lerobot_tay_that.md` mục 9), rồi cập nhật trang TSX `reports/soTay.tsx` cùng lượt.

| Ngày | Việc | Kết quả |
|---|---|---|
| 2026-12-11 | Đọc thanh ghi follower (`check_real_arms info`) | P/I/D 16/0/32, `Goal_Velocity` 0 (đã ghi), dead zone 1, Protection_Current 310 (kẹp 250), Overload_Torque 80 (kẹp 25), 12,2-12,4 V, 35-38 °C |
| 2026-12-11 | Bước nhảy 10° quanh vị trí nghỉ, `max_step` 2°/nhịp | Sai số tĩnh dưới 0,7° ở xoay đế, vai, cổ tay, xoay cổ tay, kẹp (+15); thời gian lên 90 % khoảng 0,3-0,5 s; không khớp nào vượt đích |
| 2026-12-11 | Bước nhảy khuỷu −5 / −10 / −20° | Sai số tĩnh +2,7 / +3,1 / +2,8° (đứng yên, tải 14-15 %) khi mở ra ngược trọng lực, +0,26° khi gập; về nghỉ cũng dừng cách +3°. Nghi P=16 thấp so với tải trọng lực cộng vùng chết; chưa chỉnh, thử P khuỷu 24-32 (ghi thanh ghi cần tắt lực) |
| 2026-12-11 | Chạm bàn 4 điểm, tầm 20-34 cm | Bảng mặc định cho sim cao hơn thật 2,6 / 10,9 / 17,3 mm; bảng khớp 4 điểm có `offset_deg` [0, 3,94, −7,92, −7,12, 0], sai số còn dưới 0,5 mm |
| 2026-12-11 | Thêm 2 điểm "Kẹp chạm khớp 2" (seed 2, hộp 4 cm, bước 4) | Bảng 5 ràng buộc (đang dùng) `offset_deg` [0, 3,03, −9,11, −2,74, 0]: RMS 0,97 mm, lớn nhất 1,5 mm. Bảng 4 điểm để hở 5,9 mm ở điểm này |
| 2026-12-11 | Kẹp | Lệnh mở sim 1,2 rad khớp thật 58 %; trên 82 % sim chạm giới hạn khớp còn thật mở tiếp (chấp nhận) |
| 2026-12-11 | Tư thế nghỉ | Thật −91,6 / 89,3 / 51,5° so với sim −91,7 / 88,8 / 51,6°. Cầu nối kẹp khuỷu thật ở 94,2°; hạ khuỷu nghỉ của sim xuống 85,1° cho khớp |
| 2026-12-27 | Xoay cổ tay lệch so với sim (ảnh chụp + canh kẹp thẳng bằng tay khi tắt lực) | Kẹp thẳng thì động cơ báo −24,48°; đặt độ lệch xoay cổ tay 0 → +24,48. Chưa rõ sai từ lúc hiệu chuẩn hay do trượt cơ khí sau 2026-12-11 |
| Chưa đo | Xoay đế, đầu khép của kẹp, sai số theo phương ngang; `Goal_Velocity` có mất sau khi tắt nguồn tay không; P khuỷu 24-32 | |
