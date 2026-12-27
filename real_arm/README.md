# Cấu hình tay thật dùng chung mọi máy

Mục tiêu: sim và tay SO-101 thật chạy **giống nhau trên mọi máy**. Mọi thứ riêng của một cánh tay nằm ở đây, trong git, không để ở thư mục cache từng máy.

> **Dành cho agent:** máy mới thì làm theo mục "Chuyển sang máy mới" bên dưới, chạy `python -m sim_engine.tools.real_arm_config status` để kiểm, rồi báo lại kết quả. Không sửa số trong `mapping.json` / `tuning.json` bằng tay; đo lại bằng Studio (tab Đối chiếu, Chạm bàn, Tinh chỉnh) để Studio ghi file.

## Có gì trong `real_arm/<id>/` (mặc định id `my_follower`)

| File | Là gì | Ai đọc / ghi | Cần `apply` trên máy mới? |
|---|---|---|---|
| `mapping.json` | Bảng quy đổi sim ↔ thật: `sign` (5 khớp), `offset_deg` (5 khớp), `gripper_closed`, `gripper_open`. Công thức: `sim = dấu × thật + độ lệch` | Studio ghi khi bấm "Lưu bảng" / "Áp dụng" (tab Đối chiếu, Chạm bàn); `real_units.py` đọc khi khởi động | Không, đọc thẳng từ repo |
| `tuning.json` | Tinh chỉnh động cơ đã đổi khỏi mặc định LeRobot (PID, gia tốc, mô-men…) và `max_step` | Cầu nối `learning/real_bridge.py` ghi khi bạn chỉnh ở tab Tinh chỉnh, và nạp lại mỗi lần kết nối | Không, đọc thẳng từ repo |
| `calibration.json` | Hiệu chuẩn LeRobot của follower (`homing_offset`, `range_min`, `range_max`) | `lerobot-calibrate`; LeRobot chỉ đọc ở `~/.cache/huggingface/lerobot/calibration/robots/so_follower/<id>.json` | **Có** |
| `leader_calibration.json` | Hiệu chuẩn tay leader (nếu dùng teleop) | như trên, thư mục `teleoperators/so_leader/` | Có (nếu dùng leader) |
| `touch_log_*.jsonl` | Bằng chứng: các điểm chạm bàn đã đánh dấu | tab Chạm bàn | Không |

Không có `mapping.json` thì dùng mặc định trong `config.py` (dấu +1, lệch 0, kẹp 0-100), **chưa đo**. Không có `tuning.json` thì giữ mặc định LeRobot.

## Chuyển sang máy mới

1. Clone repo, nhánh `my-work`. Cài môi trường như `AGENTS.md` (Studio) và LeRobot **0.7.0** cho cầu nối (`config.REAL_BRIDGE_PYTHON`, mặc định `D:/vla/venv-lerobot/Scripts/python.exe`, đặt lại bằng biến `SIM_REAL_PYTHON` nếu đường dẫn khác).
2. Từ thư mục cha của `sim-engine/`:
   ```powershell
   python -m sim_engine.tools.real_arm_config status
   python -m sim_engine.tools.real_arm_config apply --dry-run
   python -m sim_engine.tools.real_arm_config apply
   ```
   Studio cũng tự làm bước này khi kết nối tay nếu máy chưa có file (thẻ Kết nối, dòng cấu hình tay). `apply` chép `calibration.json` (và `leader_calibration.json`) vào chỗ LeRobot đọc; nếu máy đã có bản khác, bản cũ được lưu thành `*.bak-<giờ>`. Id khác mặc định: `--id`, `--leader-id` (hoặc đặt biến `SIM_REAL_ARM_ID`).
3. Chạy `status` lần nữa: mọi dòng phải là "khớp" hoặc "có trong repo (dùng thẳng)".
4. Mở Studio, màn Tay thật, "Bật cầu nối" rồi kết nối. Kiểm:
   - tab Đối chiếu hiện đúng bảng quy đổi trong `mapping.json`;
   - tab Tinh chỉnh khớp `tuning.json` (nếu có) hoặc mặc định LeRobot;
   - `GET /studio/real/mapping` trả cùng số với `mapping.json`.
5. Cổng COM đổi theo máy (không lưu trong repo): chọn lại ở ô "Cổng follower".

## Sau khi đo / chỉnh lại

- Đổi bảng quy đổi hoặc tinh chỉnh: Studio đã ghi thẳng vào `real_arm/<id>/`, chỉ cần `git add real_arm && git commit`.
- Hiệu chuẩn lại tay (`lerobot-calibrate`): chạy `python -m sim_engine.tools.real_arm_config export` để chép về repo rồi commit. Hiệu chuẩn mới làm bảng quy đổi cũ sai: đo lại bằng tab Chạm bàn.
- Chạy ở máy khác trước khi commit thì `git pull` trước; hai máy đổi cùng file thì chọn bản đo sau cùng, đừng gộp số.

## Cái gì khác máy thì phải giống

Sim và tay thật khớp nhau khi các thứ sau giống nhau trên mọi máy:
- Mã và mô hình sim: có sẵn trong repo (`config.py`, `assets/`). Không đổi hằng số cục bộ ngoài git.
- `real_arm/<id>/` ở trên, cùng một cánh tay vật lý.
- Phiên bản LeRobot (0.7.0) và `use_degrees=True` (mặc định bản này): đổi là đơn vị tay thật đổi.
- Điều kiện vật lý: mặt bàn, vị trí đế tay, loại kẹp. Đổi bàn thì đánh dấu chạm lại.

## Chuyển sang máy khác (Jetson, laptop khác)

1. `git pull`, rồi `python -m sim_engine.tools.real_arm_config apply` để nạp hiệu chuẩn từ repo vào cache LeRobot của máy đó.
2. `python -m sim_engine.tools.real_arm_config status` phải báo `khớp` cho calibration và leader_calibration; `mapping.json` và `tuning.json` được đọc thẳng từ repo.
3. Cổng nối tay (COM5 trên Windows, `/dev/ttyACM0` trên Jetson) không lưu trong repo, truyền khi chạy cầu nối. Cắm đúng cánh tay đã hiệu chuẩn.
4. Camera chưa có cấu hình trong repo; thêm sau khi lắp.
5. Tư thế nghỉ sim (`config.HOME_QPOS_RAD`, khuỷu 85,1°) nằm trong mã nên đi cùng git.

## Số đo hiện có (ghi lại để đối chiếu, không dùng làm nguồn)

- Hiệu chuẩn follower (`calibration.json`): nửa hành trình thật ±115,6° (pan), ±102,8° (vai), ±97,2° (khuỷu), ±104,2° (cổ tay); sim: ±110°, ±100°, ±96,8°, ±95°.
- Thanh ghi đọc 2026-12-11: P/I/D 16/0/32, Acceleration 254, Max_Torque_Limit 1000 (kẹp 500), Goal_Velocity 0, dead zone 1, Protection_Current 310 (kẹp 250), Overload_Torque 80 (kẹp 25).
- Khuỷu dừng cách đích khoảng +3° khi mở ra (P=16 thấp so với tải trọng lực); chưa chỉnh.
- Chạm bàn 2026-12-11 (`touch_log_2026-12-11.jsonl`, 4 điểm, 3 tầm với 20-34 cm): bảng cũ cho sim cao hơn thật 2,6 / 10,9 / 17,3 mm; gợi ý `offset_deg` = [0, +3,94, −7,92, −7,12, 0] (vai, khuỷu, cổ tay), sai số còn lại < 0,5 mm. Bảng này đã áp, sau đó thay bằng bản 5 ràng buộc (4 điểm bàn + chạm khớp 2): `offset_deg` = [0, +3,03, −9,11, −2,74, 0], sai số còn lại ≤ 1,5 mm, là nội dung `mapping.json` hiện tại.
- Pan, roll, kẹp: chưa có mốc đo.
