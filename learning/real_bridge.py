"""Cầu nối Studio <-> tay follower SO-101 thật qua LeRobot 0.7.0: python -m sim_engine.learning.real_bridge [--fake]

Chạy tay thật (cần venv có lerobot[feetech]):  D:/vla/venv-lerobot/Scripts/python.exe -m sim_engine.learning.real_bridge
Chạy giả lập (không cần phần cứng, venv nào cũng được):  ... -m sim_engine.learning.real_bridge --fake

Mở HTTP chỉ trên 127.0.0.1 (mặc định cổng 8781). Studio chuyển tiếp /studio/real/* tới đây. Đơn vị là đơn vị LeRobot: 5 khớp tay bằng
độ (tính từ giữa dải hiệu chuẩn), kẹp 0-100. Đổi sang sim nằm ở sim_engine/real_units.py, không ở đây.

  GET  /state                 trạng thái: kết nối, lực, góc hiện tại, đích, home, lỗi, nhịp thực
  POST /connect  {port, id}   kết nối (tay thật cần file hiệu chuẩn của id, chạy lerobot-calibrate trước). Home = tư thế lúc kết nối
  POST /target   {joints}     đặt góc đích (một phần hay đủ 6 khớp); vòng điều khiển đi tới đó, tối đa max_step độ mỗi nhịp
  POST /home                  đích = tư thế lúc kết nối
  POST /hold                  đích = vị trí hiện tại (dừng tại chỗ, vẫn giữ lực)
  POST /estop                 DỪNG KHẨN: tắt lực mọi động cơ ngay, xoá đích. Tay KHÔNG có phanh: tay sẽ rơi theo trọng lực
  POST /enable                bật lực lại sau dừng khẩn (đích = vị trí hiện tại, không giật)
  POST /jog      {speeds: {khớp: độ/giây}, seq?}   chạy đều khi giữ phím; phải gửi lại trong JOG_TTL giây, {} = dừng. Tốc độ tự chọn, không qua max_step
  POST /disconnect            ngắt (tắt lực)
  GET  /ports                 cổng serial đang cắm (Studio hỏi mỗi 2 giây để thấy ngay khi cắm / rút USB)
  GET  /probe                 đọc điện áp từng cổng bo servo (chỉ đọc, không bật lực) để nhận tay nào là follower (~12 V) / leader (~5 V);
                              bỏ qua cổng đang kết nối. Kết nối cũng từ chối cổng điện áp thấp (nhầm leader)
  POST /play     {points, dt, speed?, label?}   phát một quỹ đạo (points: danh sách {6 khớp}, cách nhau dt giây gốc) với tốc độ speed (0,1-1;
                              mặc định 0,25). Tay đi tới điểm đầu (qua max_step) rồi mới phát; đích vẫn bị kẹp giới hạn khớp. /state có "play"
  POST /play_stop             dừng phát, giữ nguyên tại chỗ (như /hold). Dừng khẩn, ngắt, /hold, /home, /target cũng huỷ lần phát
  POST /tuning   {max_step?, motors?: {tên: {thanh ghi: số}}, reset?}
                              tinh chỉnh. max_step đổi ngay; thanh ghi động cơ (PID, gia tốc, giới hạn mô-men) là EEPROM nên CHỈ ghi
                              khi đã tắt lực. Tay thật: lưu theo id vào real_arm/<id>/tuning.json (có commit), kết nối lần sau
                              tự ghi lại (LeRobot configure() luôn đặt lại PID mặc định khi kết nối)
An toàn: chỉ nhận POST JSON, từ chối Origin lạ; đích bị kẹp trong giới hạn của chính tay đó (file hiệu chuẩn; tay giả: MJCF), chừa 3°;
bước mỗi nhịp bị giới hạn; mất kết nối thì báo lỗi, không đoán.
"""
import argparse
import csv
import json
import os
import sys
import math
import re
import threading
import time
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
# Giới hạn khớp KHÔNG tự đặt: tay thật lấy từ file hiệu chuẩn LeRobot của chính tay đó (calibration_limits), tay giả lấy từ MJCF
# (mjcf_limits). LeRobot tính độ từ GIỮA dải hiệu chuẩn nên giới hạn là ±nửa dải. Chừa LIMIT_MARGIN độ để không ép vào chặn cơ khí
# (ép vào chặn -> quá tải -> động cơ nhả lực, xem sổ tay mục 6.2).
LIMIT_MARGIN = 3.0
RESOLUTION = 4096          # STS3215: 4096 bước / vòng
CONTROL_HZ = 30
DEFAULT_MAX_STEP = 2.0   # độ (hoặc % kẹp) mỗi nhịp 30 Hz = 60 độ/giây: đủ chậm để kịp bấm dừng khẩn
ALLOWED_ORIGINS = ("http://127.0.0.1", "http://localhost")
MAX_STEP_RANGE = (0.2, 6.0)   # 6 - 180 độ/giây; trên 6 khó kịp bấm dừng khẩn
# Chạy theo phím (/jog): cầu nối tự cộng vận tốc từng nhịp nên đều, không phụ thuộc nhịp gửi của trình duyệt
JOG_MAX_SPEED = 120.0         # độ (hoặc % kẹp) mỗi giây
JOG_ACCEL = 400.0             # độ/giây²: lên 100 độ/giây trong 0,25 giây, không giật lúc bắt đầu
JOG_TTL = 0.35                # giây: trình duyệt treo / đóng tab / mất mạng thì tự dừng
JOG_LEAD = (5.0, 0.2)         # lệnh đi trước tay thật tối đa a + b·tốc độ (tay trễ 0,13-0,2 giây, đo 2026-12-11); bị vướng thì không dồn xa thêm
JOG_STOP_LEAD = (4.0, 0.05)   # nhả phím: lệnh lùi về cách tay thật tối đa chừng này để dừng sớm; 4 độ = chừa phần khuỷu võng ~3 độ, tránh tụt mỗi lần nhả
# Kẹp chạm vật: đích khép sâu hơn vật thì động cơ gồng tới quá tải. Kẹp đứng yên đủ lâu thì chỉ ép quá vị trí hiện tại GRIP_SQUEEZE %
GRIP_SQUEEZE = 3.0            # % kẹp, ước tính ~22 % tải (đo 2026-12-27: lệch 0,755 % ứng 5,6 % tải, P = 16)
GRIP_STALL_TICKS = 8          # ~0,27 giây không nhúc nhích = đã chạm
GRIP_STALL_MOVE = 0.4         # % kẹp: nhích ít hơn mức này coi là đứng yên
LINK_LOST_TICKS = 90           # 90 nhịp lỗi liên tiếp (~3 giây) thì coi là mất liên lạc và tự ngắt
TELEMETRY_EVERY = 15          # đọc tải / nhiệt / điện áp mỗi 15 nhịp (2 lần/giây) để không làm chậm vòng 30 Hz
# Phát kịch bản (quỹ đạo từ mô phỏng): bộ phát chạy trong vòng 30 Hz, chỉ ĐẶT ĐÍCH; đích vẫn bị kẹp giới hạn khớp và đi qua max_step
PLAY_MAX_POINTS = 4000        # số điểm tối đa của một kịch bản
PLAY_DT_RANGE = (0.005, 1.0)  # giây giữa hai điểm liên tiếp
PLAY_SPEED_RANGE = (0.1, 1.0) # 10-100 % tốc độ gốc của mô phỏng
PLAY_APPROACH_TOL = 4.0       # độ (hoặc % kẹp): tay tới sát điểm đầu rồi mới bắt đầu phát
PLAY_APPROACH_TIMEOUT = 30.0  # giây chờ tay tới điểm đầu
PLAY_BODY_LIMIT = 8_000_000   # byte của POST /play (4000 điểm x 6 khớp, ~1 MB; giới hạn 1 MB cũ làm kịch bản dài báo quá lớn); các POST khác tối đa 4096
# Thanh ghi chỉnh được từ Studio: (nhỏ nhất, lớn nhất). Đều nằm vùng EEPROM của STS3215: LeRobot chỉ mở khoá ghi khi tắt lực.
TUNING_REGISTERS = {
    "P_Coefficient": (0, 254),     # cứng: cao bám đích nhanh nhưng dễ rung
    "I_Coefficient": (0, 254),     # bù sai lệch tĩnh; LeRobot để 0
    "D_Coefficient": (0, 254),     # giảm rung / vọt lố
    "Acceleration": (0, 254),      # gia tốc tối đa (đơn vị 100 bước/s²); 0 = không giới hạn
    "Max_Torque_Limit": (0, 1000), # mô-men tối đa, đơn vị 0,1 %
    "Maximum_Acceleration": (0, 254),  # trần gia tốc của động cơ
    "CW_Dead_Zone": (0, 32),       # vùng chết (bước 0,088°): đích sai nhỏ hơn thế thì động cơ không chỉnh; tăng để bớt rung quanh đích
    "CCW_Dead_Zone": (0, 32),
    "Protection_Current": (0, 511),    # ngưỡng dòng bảo vệ (đơn vị ~6,5 mA); LeRobot đặt 250 cho kẹp
    "Overload_Torque": (0, 100),   # % mô-men giữ khi quá tải bảo vệ; LeRobot đặt 25 cho kẹp
    "Return_Delay_Time": (0, 254), # độ trễ phản hồi (đơn vị 2 µs); 0 = trả lời ngay, đọc nhanh nhất
    "Goal_Velocity": (0, 3000),    # trần tốc độ (bước/giây, 100 ~ 8,8 °/s); 0 = không giới hạn. LeRobot không đặt: máy có thể đang để 100
}
# Giá trị LeRobot 0.7.0 đặt khi kết nối (SOFollowerConfig: P 16, I 0, D 32; configure_motors: Acceleration 254;
# so_follower.configure(): kẹp Max_Torque_Limit 500 để không cháy động cơ, khớp khác giữ 1000)
LEROBOT_TUNING = {name: {"P_Coefficient": 16, "I_Coefficient": 0, "D_Coefficient": 32, "Acceleration": 254,
                         "Max_Torque_Limit": 500 if name == "gripper" else 1000,
                         "Maximum_Acceleration": 254, "Goal_Velocity": 0} for name in JOINTS}   # Goal_Velocity 0: không phải mặc định LeRobot mà là giá trị nên dùng
LEROBOT_TUNING["gripper"].update({"Protection_Current": 250, "Overload_Torque": 25})   # so_follower.configure(): chỉ kẹp. Khớp khác để mặc định nhà máy (chưa biết số, đọc từ tay)
from .. import paths   # noqa: E402  (đặt cạnh hằng số dùng nó)
MEASURE_DIR = paths.STUDIO_DATA   # nơi ghi số đo phát kịch bản: real_measure.jsonl + play_logs/*.csv
TUNING_DIR = paths.REAL_ARM      # real_arm/<id>/tuning.json: có commit, dùng chung mọi máy (README ở real_arm/)
LEGACY_TUNING_DIR = Path.home() / ".cache" / "sim_engine" / "real_tuning"   # chỗ cũ, chỉ đọc khi chưa có file mới
# Chip USB-serial của bo điều khiển servo bus (Waveshare / Feetech dùng CH340 / CH343 của QinHeng; vài bo dùng CP210x, FTDI)
USB_SERIAL_VIDS = {0x1A86: "QinHeng CH34x", 0x10C4: "Silicon Labs CP210x", 0x0403: "FTDI"}


def calibration_limits(calibration: dict) -> dict:
    """Giới hạn (đơn vị LeRobot) từ file hiệu chuẩn: khớp tay ±(nửa dải đã quét − LIMIT_MARGIN) độ, kẹp 0-100.
    `calibration`: {tên: obj có range_min, range_max} (MotorCalibration) hoặc dict cùng khoá."""
    out = {}
    for name in JOINTS[:5]:
        c = calibration[name]
        lo, hi = (c["range_min"], c["range_max"]) if isinstance(c, dict) else (c.range_min, c.range_max)
        half = (hi - lo) / 2 * 360 / (RESOLUTION - 1) - LIMIT_MARGIN
        out[name] = (-round(half, 1), round(half, 1))
    out["gripper"] = (0.0, 100.0)
    return out


def mjcf_limits(xml_path: str) -> dict:
    """Giới hạn cho tay giả: dải khớp trong MJCF của sim (cùng mô hình SO-101), đổi ra ±nửa dải độ như LeRobot."""
    ranges = {j.get("name"): [float(v) for v in j.get("range").split()]
              for j in ET.parse(xml_path).iter("joint") if j.get("name") in JOINTS and j.get("range")}
    out = {}
    for name in JOINTS[:5]:
        lo, hi = ranges[name]
        half = math.degrees(hi - lo) / 2 - LIMIT_MARGIN
        out[name] = (-round(half, 1), round(half, 1))
    out["gripper"] = (0.0, 100.0)
    return out


def clamp_joints(joints: dict, limits: dict) -> dict:
    """Chỉ giữ tên khớp hợp lệ, ép kiểu số, kẹp trong `limits`. Báo lỗi nếu có tên lạ hoặc số không hữu hạn."""
    out = {}
    for name, value in joints.items():
        if name not in limits:
            raise ValueError(f"Khớp lạ: {name}")
        v = float(value)
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError(f"Giá trị không hợp lệ cho {name}")
        lo, hi = limits[name]
        out[name] = min(hi, max(lo, v))
    return out


FOLLOWER_MIN_VOLT = float(os.environ.get("SIM_FOLLOWER_MIN_VOLT", "9.0"))   # follower 12 V nghỉ ~11,5-12,5 V; bản 7,4 V thì đặt biến này thấp hơn (vd 6)
LEADER_MAX_VOLT = 6.5                                                      # leader cấp 5 V đọc ~5 V


def arm_role(volts: float) -> str:
    """Nhận tay theo điện áp đọc được ở động cơ: leader (~5 V), follower (~12 V), còn lại 'unknown' (vd bản 7,4 V)."""
    if volts <= LEADER_MAX_VOLT:
        return "leader"
    return "follower" if volts >= FOLLOWER_MIN_VOLT else "unknown"


def check_follower_voltage(port: str, volts: list):
    """Từ chối kết nối khi điện áp thấp như leader: cầu nối sẽ áp hiệu chuẩn follower lên một tay khác loại (tỉ số động cơ khác) và bật lực."""
    if volts and max(volts) < FOLLOWER_MIN_VOLT:
        raise RuntimeError(f"Cổng {port} đọc {max(volts):.1f} V: giống tay leader (5 V), không phải follower (~12 V). "
                           f"Bấm 'Nhận tay' để chọn đúng cổng; bản follower 7,4 V thì đặt biến SIM_FOLLOWER_MIN_VOLT thấp hơn")


def read_port_volts(port: str) -> list:
    """Điện áp (V) từng động cơ ID 1-6 trên một cổng. Chỉ đọc, không bật lực. Cổng đang bị chương trình khác giữ thì ném lỗi."""
    from .check_real_arms import MOTORS, raw_bus

    bus = raw_bus(port)
    bus.connect(handshake=False)
    try:
        volts = []
        for m in MOTORS:
            try:
                volts.append(bus.read("Present_Voltage", m, normalize=False, num_retry=1) / 10)
            except Exception:       # thiếu một động cơ: vẫn đủ để nhận vai
                pass
        if not volts:
            raise RuntimeError("không có động cơ nào trả lời")
        return volts
    finally:
        bus.disconnect(disable_torque=False)


def probe_ports(skip=(), reader=None) -> list:
    """Quét cổng giống bo servo, đọc điện áp để nhận vai. Từng cổng lỗi thì ghi lỗi của cổng đó, không làm hỏng cả lần quét."""
    reader = reader or read_port_volts
    out = []
    for p in list_ports():
        if not p["likely"] or p["device"] in skip:
            continue
        item = {"device": p["device"], "chip": p["chip"]}
        try:
            volts = reader(p["device"])
            item.update(volts=round(max(volts), 1), role=arm_role(max(volts)))
        except Exception as exc:
            item.update(volts=None, role="unknown", error=str(exc)[:160])
        out.append(item)
    return out


def list_ports() -> list:
    """Cổng serial đang có. `likely` = chip USB-serial hay gặp ở bo servo SO-101 (không phải Bluetooth). Không mở cổng."""
    try:
        from serial.tools import list_ports as lp
    except ImportError:            # venv không có pyserial (chạy --fake trong venv sim-engine)
        return []
    out = []
    for p in sorted(lp.comports(), key=lambda p: p.device):
        chip = USB_SERIAL_VIDS.get(p.vid or -1)
        out.append({"device": p.device, "description": p.description or "", "chip": chip,
                    "likely": bool(chip) and "bluetooth" not in (p.description or "").lower()})
    return out


def clamp_tuning(motors: dict) -> dict:
    """Kiểm {tên khớp: {thanh ghi: số}}: chỉ nhận khớp / thanh ghi đã biết, số nguyên trong dải. Sai thì báo lỗi, không kẹp lặng lẽ."""
    out = {}
    for name, regs in motors.items():
        if name not in JOINTS or not isinstance(regs, dict):
            raise ValueError(f"Khớp lạ: {name}")
        for reg, value in regs.items():
            if reg not in TUNING_REGISTERS:
                raise ValueError(f"Thanh ghi không cho chỉnh: {reg}")
            lo, hi = TUNING_REGISTERS[reg]
            v = int(value)
            if v != value or not lo <= v <= hi:
                raise ValueError(f"{name}.{reg} phải là số nguyên {lo}-{hi}")
            out.setdefault(name, {})[reg] = v
    return out


def tuning_path(robot_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", robot_id) or robot_id.startswith("."):
        raise ValueError("id hiệu chuẩn chỉ gồm chữ, số, _ . -")
    return TUNING_DIR / robot_id / "tuning.json"


def load_tuning(robot_id: str) -> dict:
    """Tinh chỉnh đã lưu của tay `robot_id`: {"max_step"?: số, "motors": {...}}. Chưa có thì {}."""
    path = tuning_path(robot_id)
    if not path.exists():
        path = LEGACY_TUNING_DIR / f"{robot_id}.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"max_step": data.get("max_step"), "motors": clamp_tuning(data.get("motors", {}))}


def interpolate(points: list, index: float) -> dict:
    """Điểm ở vị trí `index` (số thực) trên danh sách điểm, nội suy tuyến tính giữa hai điểm kề."""
    i = min(int(index), len(points) - 2)
    f = min(1.0, max(0.0, index - i))
    a, b = points[i], points[i + 1]
    return {n: a[n] + (b[n] - a[n]) * f for n in a}


def step_toward(current: dict, target: dict, max_step: float) -> dict:
    """Mỗi khớp đi về đích tối đa max_step (độ hoặc % kẹp)."""
    return {n: current[n] + max(-max_step, min(max_step, target[n] - current[n])) for n in current}


class FakeArm:
    """Tay giả: động cơ đi về đích với tốc độ hữu hạn. Dùng để thử giao diện và test khi chưa cắm tay."""

    def __init__(self, port: str, robot_id: str):
        from .. import config, real_units

        self.port, self.id = port, robot_id
        self.limits = mjcf_limits(config.SCENE_XML)
        # Bắt đầu ở tư thế nghỉ của sim (gập gọn, kẹp khép), đổi sang đơn vị LeRobot bằng real_units như tay thật
        self.pos = real_units.sim_to_real(config.HOME_QPOS_RAD[:5], config.GRIPPER_REST_RAD)
        self.goal = dict(self.pos)
        self.torque = True
        self.tuning = {n: dict(v) for n, v in LEROBOT_TUNING.items()}

    def read_tuning(self) -> dict:
        return {n: dict(v) for n, v in self.tuning.items()}

    def write_tuning(self, motors: dict):
        for name, regs in motors.items():
            self.tuning[name].update(regs)

    def telemetry(self) -> dict:
        """Số đo giả: tải theo độ lệch tới đích, điện áp 12 V, nhiệt 31-35 °C. Chỉ để thử giao diện."""
        out = {}
        for i, n in enumerate(JOINTS):
            lag = abs(self.goal[n] - self.pos[n]) if self.torque else 0.0
            out[n] = {"load": round(min(100.0, 3 + lag * 6), 1) if self.torque else 0.0, "voltage": 12.1,
                      "temperature": 31 + i % 5, "status": 0}
        return out

    def read(self) -> dict:
        if self.torque:
            self.pos = step_toward(self.pos, self.goal, 6.0)   # giả lập servo đi tối đa 6 độ mỗi lần đọc
        return dict(self.pos)

    def write(self, goal: dict):
        self.goal = dict(goal)

    def set_torque(self, on: bool):
        self.torque = on
        self.goal = dict(self.pos)

    def close(self):
        self.torque = False


class LeRobotArm:
    """Tay thật qua SO101Follower. Tự làm từng bước kết nối để ghi Goal_Position = vị trí hiện tại TRƯỚC khi bật lực
    (connect() của LeRobot bật lực trong configure(); thanh ghi đích còn giá trị cũ thì tay có thể giật tới đó)."""

    def __init__(self, port: str, robot_id: str):
        from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

        self.port, self.id = port, robot_id
        self.robot = SO101Follower(SO101FollowerConfig(port=port, id=robot_id))
        if not self.robot.calibration:
            raise RuntimeError(f"Chưa có file hiệu chuẩn cho id '{robot_id}' ({self.robot.calibration_fpath}). "
                               f"Chạy lerobot-calibrate --robot.type=so101_follower --robot.port={port} --robot.id={robot_id}")
        self.limits = calibration_limits(self.robot.calibration)
        bus = self.robot.bus
        bus.connect()
        try:
            check_follower_voltage(port, [bus.read("Present_Voltage", n, normalize=False, num_retry=1) / 10 for n in JOINTS])
            bus.disable_torque()
            if not bus.is_calibrated:              # file có nhưng động cơ chưa nhận: ghi vào (giống _keep_calibration_file)
                bus.write_calibration(self.robot.calibration)
            present = bus.sync_read("Present_Position", num_retry=2)
            bus.sync_write("Goal_Position", present)
            self.robot.configure()                 # PID, chế độ vị trí; bật lại lực khi xong
            saved = load_tuning(robot_id).get("motors")
            if saved:
                # configure() vừa đặt lại PID mặc định: ghi lại tinh chỉnh đã lưu. Tắt lực vài mili giây; đích = vị trí hiện tại
                # nên bật lại không giật (vì vậy nên kết nối khi tay ở tư thế nghỉ)
                bus.disable_torque(num_retry=2)
                self.write_tuning(saved)
                bus.sync_write("Goal_Position", bus.sync_read("Present_Position", num_retry=2))
                bus.enable_torque(num_retry=2)
        except Exception:
            bus.disconnect(disable_torque=True)
            raise
        self.torque = True

    def read_tuning(self) -> dict:
        bus = self.robot.bus
        values = {reg: bus.sync_read(reg, normalize=False, num_retry=2) for reg in TUNING_REGISTERS}
        return {n: {reg: int(values[reg][n]) for reg in TUNING_REGISTERS} for n in JOINTS}

    def write_tuning(self, motors: dict):
        for name, regs in motors.items():
            for reg, value in regs.items():
                self.robot.bus.write(reg, name, value, normalize=False, num_retry=2)

    def telemetry(self) -> dict:
        """Present_Load đơn vị 0,1 % mô-men tối đa (dấu = chiều), Present_Voltage 0,1 V, Present_Temperature °C, Status bit lỗi."""
        bus = self.robot.bus
        load, volt, temp, stat = (bus.sync_read(r, normalize=False, num_retry=1)
                                  for r in ("Present_Load", "Present_Voltage", "Present_Temperature", "Status"))
        return {n: {"load": round(load[n] / 10, 1), "voltage": round(volt[n] / 10, 1), "temperature": int(temp[n]),
                    "status": int(stat[n])} for n in JOINTS}

    def read(self) -> dict:
        return dict(self.robot.bus.sync_read("Present_Position", num_retry=2))

    def write(self, goal: dict):
        self.robot.bus.sync_write("Goal_Position", goal)

    def set_torque(self, on: bool):
        bus = self.robot.bus
        if on:
            bus.sync_write("Goal_Position", bus.sync_read("Present_Position", num_retry=2))
            bus.enable_torque(num_retry=2)
        else:
            bus.disable_torque(num_retry=2)
        self.torque = on

    def close(self):
        self.robot.bus.disconnect(disable_torque=True)


class Bridge:
    """Giữ một tay và chạy vòng điều khiển CONTROL_HZ ở luồng riêng. Mọi truy cập tay đi qua self.lock."""

    def __init__(self, fake: bool, max_step: float = DEFAULT_MAX_STEP):
        self.fake, self.max_step = fake, max_step
        self.lock = threading.Lock()
        self.arm = None
        self.robot_id = None
        self.tuning = self.telemetry = None
        self.present = self.command = self.target = self.home = None
        self.error, self.estopped, self.hz = "", False, 0.0
        self.notice, self.bad_ticks = "", 0           # notice: lý do vừa tự ngắt (USB đứt...); bad_ticks: số nhịp đọc lỗi liên tiếp
        self._snapshot = {"connected": False}         # trạng thái gần nhất, trả khi vòng điều khiển đang giữ khoá lâu
        self.play_report = None                       # thống kê lần phát vừa xong (xem _finish_report)
        self.play_job, self.play_last = None, ""     # kịch bản đang phát / lý do kết thúc lần phát trước ("done", "stopped", ...)
        self.jog_want, self.jog_speed = {}, {}       # tốc độ phím yêu cầu / tốc độ đang chạy (sau khi tăng tốc dần)
        self.jog_until, self.jog_seq = 0.0, 0
        self.grip_anchor, self.grip_ticks, self.gripping = None, 0, False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # --- lệnh ---
    def connect(self, port: str, robot_id: str, reset: bool = False):
        """reset=True: bỏ kết nối cũ (đứt giữa chừng, hub lỏng) rồi kết nối lại. Kết nối chỉ có hiệu lực khi đọc được hết dữ liệu ban đầu:
        thất bại giữa chừng thì đóng cổng và để trạng thái 'chưa kết nối', không để lại nửa vời."""
        with self.lock:
            if self.arm is not None:
                if not reset:
                    raise ValueError("Cầu nối còn giữ một kết nối cũ (có thể đã đứt). Bấm 'Đặt lại kết nối' rồi kết nối lại")
                self._drop_locked("Đặt lại kết nối")
            saved = {} if self.fake else load_tuning(robot_id)     # cũng kiểm id hợp lệ trước khi mở cổng
            arm = (FakeArm if self.fake else LeRobotArm)(port, robot_id)
            try:
                if saved.get("max_step"):
                    self.max_step = min(MAX_STEP_RANGE[1], max(MAX_STEP_RANGE[0], float(saved["max_step"])))
                tuning, telemetry, present = arm.read_tuning(), arm.telemetry(), arm.read()
            except Exception:
                try:
                    arm.close()
                except Exception:
                    pass
                raise
            self.arm, self.robot_id = arm, robot_id
            self.tuning, self.telemetry, self.present = tuning, telemetry, present
            self.command = dict(self.present)
            self.target = dict(self.present)
            self.home = dict(self.present)
            self.error, self.estopped, self.notice, self.bad_ticks = "", False, "", 0

    def _cancel_play(self, reason: str):
        if self.play_job is not None:
            job = self.play_job
            self.play_job, self.play_last = None, reason
            self._finish_report(job, reason)

    def _finish_report(self, job: dict, reason: str):
        """Thống kê độ lệch tay thật so với quỹ đạo sim, ghi CSV + một dòng vào real_measure.jsonl (kèm thông số lúc đo)."""
        from . import play_stats
        log = job.get("log") or []
        if len(log) < 10:
            return
        try:
            stats = play_stats.play_report(log, JOINTS)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            report = {"id": stamp, "label": job["label"], "reason": reason, "speed": job["speed"], "clipped_points": job["clipped"],
                      "mode": "fake" if self.fake else "real", "max_step": self.max_step, "robot_id": self.robot_id,
                      "tuning": self.tuning, "meta": job.get("meta") or {}, **stats}
            MEASURE_DIR.mkdir(parents=True, exist_ok=True)
            (MEASURE_DIR / "play_logs").mkdir(exist_ok=True)
            path = MEASURE_DIR / "play_logs" / f"{stamp}.csv"
            with path.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t"] + [f"{k}_{j}" for j in JOINTS for k in ("target", "present")])
                for t, tgt, pres in log:
                    w.writerow([round(t, 3)] + [round(v, 3) for j in JOINTS for v in (tgt[j], pres[j])])
            report["csv"] = path.name
            with (MEASURE_DIR / "real_measure.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(report, ensure_ascii=False) + "\n")
            self.play_report = report
        except Exception as exc:   # ghi số đo hỏng không được làm hỏng vòng điều khiển
            self.play_report = {"error": f"{type(exc).__name__}: {exc}"}

    def play(self, points, dt, speed=0.25, label="", meta=None):
        """Phát một quỹ đạo (danh sách điểm 6 khớp, cách nhau dt giây gốc) với tốc độ `speed` x. Tay đi tới điểm đầu trước (qua max_step),
        tới sát rồi mới phát. Đích luôn bị kẹp giới hạn khớp của tay. Dừng khẩn / giữ nguyên / ngắt / kéo thanh trượt đều huỷ lần phát."""
        if not isinstance(points, list) or not 2 <= len(points) <= PLAY_MAX_POINTS:
            raise ValueError(f"Kịch bản cần 2-{PLAY_MAX_POINTS} điểm")
        dt, speed = float(dt), float(speed)
        if not PLAY_DT_RANGE[0] <= dt <= PLAY_DT_RANGE[1]:
            raise ValueError(f"dt phải trong {PLAY_DT_RANGE[0]}-{PLAY_DT_RANGE[1]} giây")
        if not PLAY_SPEED_RANGE[0] <= speed <= PLAY_SPEED_RANGE[1]:
            raise ValueError(f"Tốc độ phát phải trong {PLAY_SPEED_RANGE[0]:g}-{PLAY_SPEED_RANGE[1]:g} (x tốc độ gốc)")
        with self.lock:
            self._require(active=True)
            clean, clipped = [], 0
            for p in points:
                if not isinstance(p, dict) or any(n not in p for n in JOINTS):
                    raise ValueError("Mỗi điểm phải có đủ 6 khớp")
                raw = {n: float(p[n]) for n in JOINTS}
                if not all(math.isfinite(v) for v in raw.values()):
                    raise ValueError("Có góc không phải số hữu hạn")
                safe = clamp_joints(raw, self.arm.limits)
                clipped += any(abs(safe[n] - raw[n]) > 1e-6 for n in JOINTS)
                clean.append(safe)
            self.play_job = {"points": clean, "dt": dt, "speed": speed, "label": str(label)[:80], "phase": "approach",
                             "index": 0.0, "started": time.monotonic(), "clipped": clipped, "log": [],
                             "meta": meta if isinstance(meta, dict) and len(json.dumps(meta)) < 4000 else {}}
            self.play_last = ""
            self._clear_jog()
            self.target = dict(clean[0])

    def _advance_play(self, tick: float):
        """Gọi trong vòng điều khiển (đang giữ self.lock): đặt đích theo tiến độ phát."""
        job = self.play_job
        pts = job["points"]
        if job["phase"] == "approach":
            if all(abs(self.present[n] - pts[0][n]) <= PLAY_APPROACH_TOL for n in JOINTS):
                job["phase"], job["index"] = "run", 0.0
            elif time.monotonic() - job["started"] > PLAY_APPROACH_TIMEOUT:
                self._cancel_play(f"Tay không tới được điểm đầu sau {PLAY_APPROACH_TIMEOUT:.0f} giây (kiểm tra nguồn, vật cản, đồ đổi đơn vị)")
                self.target = dict(self.present)
                return
            else:
                self.target = dict(pts[0])
                return
        job["index"] += tick * job["speed"] / job["dt"]
        if job["index"] >= len(pts) - 1:
            self.target = dict(pts[-1])
            self._cancel_play("done")
        else:
            self.target = interpolate(pts, job["index"])

    def _drop_locked(self, reason: str):
        """Bỏ kết nối (đang giữ self.lock). Luôn đưa về trạng thái 'chưa kết nối', kể cả khi đóng cổng báo lỗi (USB đã rút)."""
        self._cancel_play("disconnected")
        self._clear_jog()
        self.grip_anchor, self.grip_ticks, self.gripping = None, 0, False
        arm, self.arm = self.arm, None
        # xoá cả góc / Home: để lại thì giao diện hiện số cũ như thể tay vẫn nối
        self.present = self.home = self.target = self.command = self.tuning = self.telemetry = None
        self.error, self.bad_ticks = "", 0
        if arm is not None:
            try:
                arm.close()
            except Exception:
                pass          # cổng đã mất: không còn gì để đóng
        self.notice = reason

    def disconnect(self):
        """Ngắt và dọn sạch. Gọi được cả khi chưa / không còn kết nối (dùng làm 'Đặt lại kết nối')."""
        with self.lock:
            self._drop_locked("")

    def set_target(self, joints: dict):
        with self.lock:
            self._require(active=True)
            self._cancel_play("manual")
            clean = clamp_joints(joints, self.arm.limits)
            for n in clean:                        # đích đặt thẳng thắng phím đang giữ ở cùng khớp
                self.jog_want.pop(n, None), self.jog_speed.pop(n, None)
            self.target = {**self.target, **clean}

    def jog(self, speeds: dict, seq: int = 0):
        """Đặt tốc độ từng khớp (độ/giây, kẹp %/giây) khi giữ phím; {} = dừng. `seq` tăng dần: gói cũ tới muộn sau lệnh dừng bị bỏ qua."""
        with self.lock:
            self._require(active=True)
            if self.play_job:
                if speeds:
                    raise ValueError("Đang phát kịch bản: dừng phát trước khi điều khiển bằng phím")
                return
            clean = clamp_joints(speeds, {n: (-JOG_MAX_SPEED, JOG_MAX_SPEED) for n in JOINTS})
            if seq and seq < self.jog_seq:
                return
            self.jog_seq = seq or self.jog_seq
            self.jog_want, self.jog_until = {n: v for n, v in clean.items() if v}, time.monotonic() + JOG_TTL

    def _clear_jog(self):
        self.jog_want, self.jog_speed = {}, {}

    def _advance_jog(self, dt: float):
        """Mỗi nhịp (đang giữ self.lock): cộng vận tốc vào lệnh của các khớp đang giữ phím; khớp vừa nhả thì dừng."""
        want = self.jog_want if time.monotonic() < self.jog_until else {}
        for n in {*want, *self.jog_speed}:
            now, v = self.present[n], self.jog_speed.get(n, 0.0)
            if n in want:
                v += max(-JOG_ACCEL * dt, min(JOG_ACCEL * dt, want[n] - v))
                self.jog_speed[n] = v
                lead, goal = JOG_LEAD[0] + JOG_LEAD[1] * abs(v), self.command[n] + v * dt
            else:
                del self.jog_speed[n]
                lead, goal = JOG_STOP_LEAD[0] + JOG_STOP_LEAD[1] * abs(v), self.command[n]
            lo, hi = self.arm.limits[n]
            self.command[n] = self.target[n] = min(hi, max(lo, min(now + lead, max(now - lead, goal))))

    def _guard_grip(self):
        """Kẹp đang khép mà đứng yên (chạm vật): giữ lực ép vừa phải thay vì ép tới quá tải. Vật tuột ra thì kẹp khép tiếp tới đích."""
        now = self.present["gripper"]
        if self.command["gripper"] >= now - GRIP_SQUEEZE:
            self.grip_anchor, self.grip_ticks, self.gripping = now, 0, False
            return
        if self.grip_anchor is None or abs(now - self.grip_anchor) > GRIP_STALL_MOVE:
            self.grip_anchor, self.grip_ticks = now, 0
        self.grip_ticks += 1
        self.gripping = self.grip_ticks >= GRIP_STALL_TICKS
        if self.gripping:
            self.command["gripper"] = now - GRIP_SQUEEZE

    def go_home(self):
        with self.lock:
            self._require(active=True)
            self._cancel_play("manual")
            self._clear_jog()
            self.target = dict(self.home)

    def hold(self):
        with self.lock:
            self._require(active=True)
            self._cancel_play("stopped")
            self._clear_jog()
            self.target = dict(self.present)
            self.command = dict(self.present)

    def estop(self):
        with self.lock:           # không _require: dừng khẩn luôn được bấm
            self._cancel_play("estop")
            self._clear_jog()
            self.estopped = True
            if self.arm is not None:
                self.arm.set_torque(False)
                if self.present is not None:
                    self.target = dict(self.present)
                    self.command = dict(self.present)

    def enable(self):
        with self.lock:
            self._require(active=False)
            self.arm.set_torque(True)
            self.present = self.arm.read()
            self.target = dict(self.present)
            self.command = dict(self.present)
            self.estopped = False

    def set_tuning(self, body: dict):
        """Đổi max_step (ngay, kể cả đang giữ lực) và / hoặc thanh ghi động cơ (chỉ khi đã tắt lực). reset = về mặc định LeRobot."""
        with self.lock:
            motors = LEROBOT_TUNING if body.get("reset") else clamp_tuning(body.get("motors") or {})
            if body.get("reset") or motors:
                if self.arm is None:
                    raise ValueError("Chưa kết nối tay")
                if self.arm.torque:
                    raise ValueError("Ghi PID / gia tốc / giới hạn mô-men cần TẮT LỰC trước (bấm Tắt lực khi tay ở tư thế nghỉ), "
                                     "vì đây là thanh ghi EEPROM, động cơ chỉ mở khoá khi tắt lực")
            if body.get("max_step") is not None:
                v = float(body["max_step"])
                if not MAX_STEP_RANGE[0] <= v <= MAX_STEP_RANGE[1]:
                    raise ValueError(f"max_step phải trong {MAX_STEP_RANGE[0]}-{MAX_STEP_RANGE[1]} độ/nhịp")
                self.max_step = v
            if motors:
                self.arm.write_tuning(motors)
                self.tuning = self.arm.read_tuning()
            if self.arm is not None and not self.fake:     # lưu theo id để lần kết nối sau ghi lại
                path = tuning_path(self.robot_id)
                if body.get("reset"):
                    path.unlink(missing_ok=True)
                else:
                    changed = {n: {r: v for r, v in regs.items() if v != LEROBOT_TUNING[n][r]}
                               for n, regs in self.tuning.items()}
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps({"max_step": self.max_step,
                                                "motors": {n: r for n, r in changed.items() if r}}, indent=1), encoding="utf-8")

    def state(self) -> dict:
        # Vòng điều khiển có thể giữ khoá lâu khi đọc động cơ bị treo (hub lỏng): trả trạng thái gần nhất thay vì chờ, để giao diện không tưởng là cầu nối chết
        if not self.lock.acquire(timeout=0.4):
            return {**self._snapshot, "busy": True,
                    "error": "Cầu nối đang chờ động cơ trả lời (USB / hub có thể đang lỏng). Nếu kéo dài, bấm Đặt lại kết nối"}
        try:
            snap = self._state_locked()
            self._snapshot = snap
            return snap
        finally:
            self.lock.release()

    def _state_locked(self) -> dict:
        play = None
        if self.play_job:
            job, n = self.play_job, len(self.play_job["points"])
            play = {"active": True, "phase": job["phase"], "label": job["label"], "speed": job["speed"], "total": n,
                    "clipped": job["clipped"], "progress": round(min(1.0, job["index"] / (n - 1)), 4),
                    "duration_s": round((n - 1) * job["dt"] / job["speed"], 1)}
        return {"play": play, "play_last": self.play_last,
                "mode": "fake" if self.fake else "real", "connected": self.arm is not None,
                "port": self.arm.port if self.arm else None,
                "torque": bool(self.arm and self.arm.torque), "estopped": self.estopped, "joints": self.present,
                "target": self.target, "home": self.home, "error": self.error, "hz": round(self.hz, 1),
                "max_step": self.max_step, "limits": self.arm.limits if self.arm else None, "id": self.robot_id,
                "tuning": self.tuning, "telemetry": self.telemetry, "tuning_defaults": LEROBOT_TUNING,
                "tuning_ranges": TUNING_REGISTERS, "max_step_range": MAX_STEP_RANGE,
                "play_report": self.play_report, "notice": self.notice, "gripping": self.gripping, "busy": False}

    def close(self):
        self._stop.set()
        self._thread.join(timeout=1)
        self.disconnect()

    def _require(self, active: bool):
        if self.arm is None:
            raise ValueError("Chưa kết nối tay")
        if active and (self.estopped or not self.arm.torque):
            raise ValueError("Đang dừng khẩn / tắt lực: bấm Bật lực trước")

    # --- vòng điều khiển ---
    def _loop(self):
        period, count, t0 = 1 / CONTROL_HZ, 0, time.perf_counter()
        while not self._stop.is_set():
            start = time.perf_counter()
            with self.lock:
                if self.arm is not None:
                    try:
                        self.present = self.arm.read()
                        if self.arm.torque and not self.estopped and self.target:
                            if self.play_job:
                                job = self.play_job
                                self._advance_play(period)
                                if job["phase"] == "run":      # ghi đích và góc đo được mỗi nhịp để đo độ lệch sim <-> thật
                                    job["log"].append((time.monotonic() - job["started"], dict(self.target), dict(self.present)))
                            self._advance_jog(period)
                            self.command = step_toward(self.command, self.target, self.max_step)
                            self._guard_grip()
                            self.arm.write(self.command)
                        if count % TELEMETRY_EVERY == 0:
                            self.telemetry = self.arm.telemetry()
                        self.error, self.bad_ticks = "", 0
                    except Exception as exc:   # mất kết nối / lỗi động cơ: báo lên giao diện, giữ nguyên đích
                        self.error = f"{type(exc).__name__}: {exc}"
                        self.bad_ticks += 1
                        if self.bad_ticks >= LINK_LOST_TICKS:      # đọc lỗi liên tục vài giây: USB / hub đứt. Nhả cổng để kết nối lại được
                            self._drop_locked(f"Mất liên lạc với tay (USB / hub lỏng hoặc mất nguồn): {self.error}. Đã tự ngắt, cắm lại rồi kết nối")
            count += 1
            if (now := time.perf_counter()) - t0 >= 1.0:
                self.hz, count, t0 = count / (now - t0), 0, now
            time.sleep(max(0.0, period - (time.perf_counter() - start)))


def make_handler(bridge: Bridge):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _json(self, payload, code=200):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/state":
                self._json(bridge.state())
            elif path == "/probe":
                held = bridge.arm.port if (bridge.arm is not None and not bridge.fake) else None
                self._json({"ports": [] if bridge.fake else probe_ports(skip=(held,) if held else ()), "mode": "fake" if bridge.fake else "real"})
            elif path == "/ports":
                self._json({"ports": list_ports(), "mode": "fake" if bridge.fake else "real"})
            else:
                self.send_error(404)

        def do_POST(self):
            origin = self.headers.get("Origin")
            if origin and not origin.startswith(ALLOWED_ORIGINS):
                self.send_error(403)
                return
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self.send_error(415)
                return
            try:
                path = urlparse(self.path).path
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= (PLAY_BODY_LIMIT if path == "/play" else 4096):
                    raise ValueError("Yêu cầu quá lớn")
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise ValueError("Nội dung phải là object")
                if path == "/play":
                    bridge.play(body.get("points"), body.get("dt", 1 / 30), body.get("speed", 0.25), body.get("label", ""), body.get("meta"))
                elif path == "/play_stop":
                    bridge.hold()
                elif path == "/connect":
                    bridge.connect(str(body.get("port", "FAKE")), str(body.get("id", "my_follower")), bool(body.get("reset")))
                elif path == "/disconnect":
                    bridge.disconnect()
                elif path == "/target":
                    if not isinstance(body.get("joints"), dict):
                        raise ValueError("Thiếu joints")
                    bridge.set_target(body["joints"])
                elif path == "/jog":
                    if not isinstance(body.get("speeds"), dict):
                        raise ValueError("Thiếu speeds")
                    bridge.jog(body["speeds"], int(body.get("seq", 0)))
                elif path == "/home":
                    bridge.go_home()
                elif path == "/hold":
                    bridge.hold()
                elif path == "/estop":
                    bridge.estop()
                elif path == "/enable":
                    bridge.enable()
                elif path == "/tuning":
                    bridge.set_tuning(body)
                else:
                    self.send_error(404)
                    return
                self._json(bridge.state())
            except Exception as exc:   # lỗi kết nối, thiếu hiệu chuẩn, giá trị sai: trả về cho giao diện hiện
                self._json({"error": f"{exc}"}, 400)

    return Handler


def serve(port: int, fake: bool, max_step: float = DEFAULT_MAX_STEP):
    """Tạo server (port 0 = cổng ngẫu nhiên, dùng cho test). Trả về (server, bridge); gọi server.serve_forever()."""
    bridge = Bridge(fake, max_step)
    class Server(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            # Trình duyệt / Studio đóng kết nối trước khi cầu nối trả lời xong (hỏi trạng thái hết hạn, tải lại trang): bình thường, bỏ qua
            if isinstance(sys.exc_info()[1], (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
                return
            super().handle_error(request, client_address)

    return Server(("127.0.0.1", port), make_handler(bridge)), bridge


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8781)
    parser.add_argument("--fake", action="store_true", help="tay giả, không cần phần cứng")
    parser.add_argument("--max-step", type=float, default=DEFAULT_MAX_STEP,
                        help=f"độ mỗi nhịp {CONTROL_HZ} Hz (mặc định {DEFAULT_MAX_STEP} = {DEFAULT_MAX_STEP * CONTROL_HZ:.0f} độ/giây)")
    args = parser.parse_args()
    server, bridge = serve(args.port, args.fake, args.max_step)
    print(f"Cầu nối tay {'GIẢ' if args.fake else 'THẬT'} ở http://127.0.0.1:{args.port} (Ctrl+C để dừng, tay sẽ tắt lực)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close()
        server.server_close()


if __name__ == "__main__":
    main()
