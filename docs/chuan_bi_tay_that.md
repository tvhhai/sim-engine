# Chuẩn bị chạy ACT trên tay SO-101 thật (sim sang thật)

Cắm hai tay, hiệu chuẩn, teleop, lệnh kiểm tra và chẩn đoán trễ: xem [`so_tay_lerobot_tay_that.md`](so_tay_lerobot_tay_that.md).

Danh sách kiểm trước khi đưa checkpoint ACT (camera `rear` + cổ tay, `act_bbv2_recover_*`) lên tay thật. Phần "Đã biết từ mã" lấy từ `config.py`, `learning/sim_setup.py` và `assets/`; phần "Cần đo / quyết định" **chưa có số liệu**, phải làm trên tay thật. Chưa có thử nghiệm trên tay thật nào (báo cáo AI mục 8, điểm 12).

## 1. Đã biết từ mã (phía mô phỏng)

| Hạng mục | Giá trị trong mô phỏng | Nguồn |
|---|---|---|
| Tần số điều khiển | 30 Hz (đo thực 31,25 Hz) | `config.CONTROL_FREQ`, `sim_setup.FPS` |
| Quan sát | 6 số state: `shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper` + 2 ảnh | `sim_setup.STATE_NAMES` |
| Camera `rear` | gắn sau đế, nhìn xuống bàn; góc A (`rearcam`): vị trí (0,05; -0,31; 1,07) m, fov dọc 55 độ, hộp khoảng 12-15 điểm ảnh; góc B (`rearcam_b`, thử từ 2026-12-04): (-0,14; -0,31; 0,98) m, xoay Z -27°, fov 56, hộp 13-15 điểm ảnh. So hai góc: `docs/nhat_ky_thi_nghiem.md` | `assets/*.xml` (`rearcam`), `sim_setup.CAMERAS` |
| Camera cổ tay | `arm_cam`, đi theo tay, lúc ở home không thấy hộp | `sim_setup.CAMERAS` |
| Ảnh vào mạng | 240 x 320, uint8, ba kênh | `sim_setup.IMAGE_H, IMAGE_W` |
| Action | 6 số trong [-1, 1] (mạng) -> 7 số cho env (kẹp lặp hai lần) | `sim_setup.to_env_action` |
| Kẹp | `action[5] = +1` mở hết (1,2 rad), `-1` đóng (-0,1 rad); tư thế nghỉ là kẹp khép | `config.GRIPPER_*` |
| Tư thế nhà | `[0, -1,6, 1,55, 0,9, 0, 1,2]` rad | `config.HOME_QPOS_RAD` |
| Vật thử | bóng 4 cm, hộp 4 cm; tay với tới r < khoảng 37 cm là vùng gần | báo cáo mục 2 |

## 2. Cần đo / quyết định trên tay thật (chưa có số liệu)

1. **Camera `rear` thật:** vị trí, độ cao, góc nghiêng và độ phân giải phải khớp mô phỏng (hộp cỡ 12-15 điểm ảnh ở 320 x 240). Sai lệch vài centimet làm đổi vị trí vật trong ảnh; ACT chưa được huấn luyện với nhiễu camera. Cần chụp ảnh đối chiếu cùng một cảnh sim và thật.
2. **Camera cổ tay thật:** góc gập giá đỡ (`WRIST_CAM_TILT_DEG` là 0 trong sim), vị trí so với mũi hàm.
3. **Hiệu chuẩn khớp:** ánh xạ giá trị thô của động cơ sang radian và sang khoảng [-1, 1] của action phải khớp thứ tự và dấu của `JOINT_NAMES`; kiểm tra từng khớp bằng lệnh nhỏ trước.
4. **Độ trễ và nhịp:** đo thời gian từ lúc chụp ảnh tới lúc động cơ nhận lệnh. Mô phỏng không có trễ; ACT dự đoán 50 action và chạy 20 bước mỗi lần (`n_action_steps`), nên trễ lớn làm ACT điều khiển dựa trên ảnh cũ.
5. **Giới hạn và an toàn:** chạy chậm trước (giới hạn tốc độ, giới hạn khớp thật hẹp hơn `JOINT_LIMITS_RAD`), có nút dừng khẩn, bắt đầu từ tư thế nhà, vùng bàn trống ngoài vùng gắp.
6. **Khác biệt vật lý:** ma sát hàm kẹp, độ trượt của bóng, ánh sáng, nền bàn khác mô phỏng; chưa biết ảnh hưởng.
7. **Lệnh kẹp:** trong mô phỏng lệnh kẹp bão hoà (-1) và ACT hụt lần khép đầu (báo cáo mục 7.1-7.3); ngoài đời cần kiểm lực kẹp và hiện tượng bóng lăn.

## 3. Thứ tự thử đề xuất

1. **Không tải:** phát lại quỹ đạo của thầy (không dùng ACT) để kiểm hiệu chuẩn, chiều khớp, tư thế nhà.
2. **Ghi ảnh thật:** chụp cùng bộ camera, so với ảnh mô phỏng cùng vị trí vật; chỉnh camera tới khi khớp.
3. **ACT chạy khô:** cho ACT nhìn ảnh thật và in action, không gửi cho động cơ; kiểm tra action có hợp lý (tiếp cận về phía vật).
4. **ACT chạy chậm, một vật, vị trí gần:** bóng 4 cm gần r < 25 cm, nhiều lần; ghi tỉ lệ đạt và quỹ đạo.
5. **Mở rộng:** vị trí xa, hộp, nhiều vị trí; ghi nhận chỗ hỏng và dùng làm dữ liệu (ván phục hồi từ tay thật).

## 4. Tiêu chí

Dùng cùng định nghĩa "đạt" như mô phỏng (vật vào bát trong số bước tối đa), báo số ván đạt / tổng và đừng kết luận khi dưới khoảng 30 ván (sai số lớn). So với mốc mô phỏng: ACT v2 + ván phục hồi, hộp khoảng 84-88 %, bóng khoảng 62-66 % (báo cáo mục 7.10); tay thật chắc chắn thấp hơn, mốc thực tế cần đo.

## 5. Tham khảo

- [SinfonIA SO-101 MuJoCo](https://github.com/SinfonIAUniandes/lerobot_robot_so101_mujoco): bọc sim thành `Robot` của LeRobot, cùng giao diện với robot thật.
- [Buttergipfeli/robotics](https://github.com/Buttergipfeli/robotics): ACT chỉ từ dữ liệu sim chạy trên SO-101 thật.
- [XLeRobot](https://github.com/Vector-Wangel/XLeRobot): cách tổ chức phần cứng, phần mềm, tài liệu.
