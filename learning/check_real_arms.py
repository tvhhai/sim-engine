"""Chẩn đoán hai tay SO-101 thật (leader + follower) với LeRobot 0.7.0: python -m sim_engine.learning.check_real_arms <lệnh>

Năm lệnh:
  roles
      Nhận tay nào là follower / leader theo điện áp từng cổng (12 V / 5 V), in cổng và lệnh teleop sẵn dùng. Chỉ đọc, không bật lực.
      Cổng COM đổi theo lỗ USB (chip CH340 không có số serial) nên chạy lệnh này mỗi lần cắm lại.
  speed  --port COM5 [--set 0] [--joints shoulder_pan ...]
      Đọc giới hạn tốc độ Goal_Velocity của từng động cơ; có --set thì ghi (khi tắt lực) rồi đọc lại. 0 = không giới hạn.
  info   --port COM5
      Đọc thô từng động cơ (ID 1-6) trên một cổng: model, vị trí, giới hạn vị trí trong EEPROM, điện áp, nhiệt,
      tải, cờ lỗi, P/I/D, gia tốc. KHÔNG bật lực, không ghi gì. Dùng để biết đúng loại nguồn và động cơ có báo lỗi không.
  ranges --leader-id my_leader --follower-id my_follower
      So hai file hiệu chuẩn. Ở chế độ độ (mặc định), follower nhận góc = góc leader tính từ GIỮA dải của leader,
      cộng vào GIỮA dải của follower. Nếu leader đi xa hơn giới hạn đã ghi trong động cơ follower, follower dừng ở
      giới hạn ("còn một xíu nữa là hết"). Lệnh in chỗ nào lệch.
  probe  --leader-port COM5 --follower-port COM6 --leader-id my_leader --follower-id my_follower [--seconds 30]
      Teleop rút gọn (giống lerobot-teleoperate) nhưng in thêm mỗi khớp: sai số follower so với leader (độ),
      lệnh có vượt giới hạn follower không, điện áp, tải, cờ lỗi. Cờ lỗi quá tải (OVERLOAD) / sụt áp (VOLT) đúng lúc
      tay duỗi hết là dấu hiệu tay "bật về" do động cơ tự ngắt lực, không phải do phần mềm.

Cờ trạng thái STS3215 (thanh ghi Status): bit0 điện áp, bit1 cảm biến góc, bit2 nhiệt, bit3 dòng, bit5 quá tải.
Present_Voltage đơn vị 0,1 V. Present_Load đơn vị 0,1 % mô-men tối đa (dấu = chiều).
Cần môi trường LeRobot có driver Feetech: D:/vla/venv-lerobot (đã cài lerobot[feetech,hardware]==0.7.0).
"""
import argparse
import csv
import json
import time
from pathlib import Path

MOTORS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
STATUS_BITS = {0: "VOLT", 1: "SENSOR", 2: "TEMP", 3: "CURRENT", 5: "OVERLOAD"}
INFO_REGS = [
    "Model_Number", "Firmware_Major_Version", "Present_Position", "Min_Position_Limit", "Max_Position_Limit",
    "Homing_Offset", "Present_Voltage", "Present_Temperature", "Present_Load", "Status", "Torque_Enable",
    "Max_Torque_Limit", "Overload_Torque", "Protection_Current", "P_Coefficient", "I_Coefficient", "D_Coefficient",
    "Acceleration", "Goal_Velocity", "Return_Delay_Time", "Min_Voltage_Limit", "Max_Voltage_Limit",
]
RESOLUTION = 4096  # STS3215: 12 bit, 4096 bước mỗi vòng


def status_text(value: int) -> str:
    flags = [name for bit, name in STATUS_BITS.items() if int(value) & (1 << bit)]
    return ",".join(flags) if flags else "ok"


def raw_bus(port: str):
    """Bus không cần hiệu chuẩn: chỉ đọc số thô."""
    from lerobot.motors.motors_bus import Motor, MotorNormMode, SerialMotorsBus

    motors = {name: Motor(i + 1, "sts3215", MotorNormMode.DEGREES) for i, name in enumerate(MOTORS)}
    return SerialMotorsBus(port=port, motors=motors)


def cmd_info(args):
    bus = raw_bus(args.port)
    bus.connect()  # handshake: báo lỗi nếu thiếu ID nào trong 1..6
    try:
        print(f"Cổng {args.port}")
        print(f"{'thanh ghi':<22}" + "".join(f"{m[:12]:>13}" for m in MOTORS))
        for reg in INFO_REGS:
            row = []
            for m in MOTORS:
                try:
                    row.append(str(bus.read(reg, m, normalize=False, num_retry=2)))
                except Exception as e:  # thanh ghi không có ở firmware này
                    row.append("-" if "register" in str(e).lower() else "ERR")
            print(f"{reg:<22}" + "".join(f"{v:>13}" for v in row))
        volts = [bus.read("Present_Voltage", m, normalize=False) / 10 for m in MOTORS]
        status = [status_text(bus.read("Status", m, normalize=False)) for m in MOTORS]
        print(f"\nĐiện áp: {min(volts):.1f}-{max(volts):.1f} V | cờ lỗi: {status}")
        print("Gợi ý: bản 12 V nghỉ ~11,5-12,5 V; bản 7,4 V nghỉ ~6-8,4 V; leader cắm nguồn 5 V đọc ~5 V.")
    finally:
        bus.disconnect(disable_torque=False)


def cmd_roles(args):
    """In vai của từng cổng bo servo (đọc điện áp) và lệnh teleop với đúng cổng."""
    from .real_bridge import probe_ports

    found = probe_ports()
    if not found:
        print("Không thấy cổng bo servo nào (USB CH34x). Kiểm tra cáp và nguồn.")
        return
    for p in found:
        volt = "không đọc được" if p["volts"] is None else f"{p['volts']:.1f} V"
        print(f"{p['device']:<7}{volt:<16}{p['role']}" + (f"  ({p['error']})" if p.get("error") else ""))
    follower = [p["device"] for p in found if p["role"] == "follower"]
    leader = [p["device"] for p in found if p["role"] == "leader"]
    if len(follower) == 1 and len(leader) == 1:
        print(f"\nlerobot-teleoperate --robot.type=so101_follower --robot.port={follower[0]} --robot.id=my_follower "
              f"--teleop.type=so101_leader --teleop.port={leader[0]} --teleop.id=my_leader")
    else:
        print("\nChưa nhận đủ một follower và một leader: kiểm tra cáp, nguồn (follower 12 V, leader 5 V) rồi chạy lại.")


def cmd_speed(args):
    """Đọc (hoặc ghi) Goal_Velocity: giới hạn tốc độ tối đa của động cơ khi chạy theo vị trí.

    Goal_Velocity = 0 là KHÔNG giới hạn (tốc độ tối đa); số khác 0 là giới hạn cứng, đơn vị bước/giây (100 ≈ 8,8°/s).
    LeRobot không ghi thanh ghi này; một tay từng bị đặt 100 làm follower đi chậm đều ~9°/s dù P cao (xem sổ tay mục 6.1).
    Chỉ ghi khi tắt lực của khớp đó. Ghi xong luôn đọc lại để xác nhận.
    """
    names = args.joints or MOTORS
    unknown = [n for n in names if n not in MOTORS]
    if unknown:
        raise SystemExit(f"Khớp không có: {unknown}. Chọn trong {MOTORS}")
    bus = raw_bus(args.port)
    bus.connect()
    try:
        def read_all(reg):
            return {m: int(bus.read(reg, m, normalize=False, num_retry=2)) for m in MOTORS}

        before = read_all("Goal_Velocity")
        torque = read_all("Torque_Enable")
        if args.set is not None:
            if not 0 <= args.set <= 3000:
                raise SystemExit("--set nằm trong 0..3000 (bước/giây; 0 = không giới hạn)")
            for m in names:
                if torque[m]:
                    print(f"Bỏ qua {m}: đang bật lực, ghi khi tắt lực.")
                    continue
                bus.write("Goal_Velocity", m, args.set, normalize=False, num_retry=3)
        after = read_all("Goal_Velocity")
        print(f"Cổng {args.port}")
        print(f"{'':<14}" + "".join(f"{m[:12]:>13}" for m in MOTORS))
        print(f"{'trước':<14}" + "".join(f"{before[m]:>13}" for m in MOTORS))
        if args.set is not None:
            print(f"{'sau khi ghi':<14}" + "".join(f"{after[m]:>13}" for m in MOTORS))
            failed = [m for m in names if not torque[m] and after[m] != args.set]
            print("Ghi thất bại: " + ", ".join(failed) if failed else f"Đã đặt Goal_Velocity = {args.set} cho: {', '.join(m for m in names if not torque[m])}")
        for m in MOTORS:
            v = after[m]
            tag = "không giới hạn" if v == 0 else f"giới hạn ~{v * 360 / RESOLUTION:.1f} °/s"
            print(f"  {m:<14}{v:>6}  {tag}")
    finally:
        bus.disconnect(disable_torque=False)


def calib_file(kind: str, ident: str) -> Path:
    from lerobot.utils.constants import HF_LEROBOT_CALIBRATION

    sub = "robots/so_follower" if kind == "robot" else "teleoperators/so_leader"
    return HF_LEROBOT_CALIBRATION / sub / f"{ident}.json"


def load_calib(kind: str, ident: str) -> dict:
    path = calib_file(kind, ident)
    if not path.is_file():
        raise SystemExit(f"Không thấy file hiệu chuẩn {path}. Chạy lerobot-calibrate với id '{ident}' trước.")
    return json.loads(path.read_text(encoding="utf-8"))


def deg(steps: float) -> float:
    return steps * 360 / (RESOLUTION - 1)


def cmd_ranges(args):
    lead, foll = load_calib("teleop", args.leader_id), load_calib("robot", args.follower_id)
    print(f"leader  : {calib_file('teleop', args.leader_id)}")
    print(f"follower: {calib_file('robot', args.follower_id)}\n")
    print(f"{'khớp':<14}{'leader (độ)':>20}{'follower (độ)':>20}{'thiếu ở follower':>20}")
    for m in MOTORS:
        lmin, lmax = lead[m]["range_min"], lead[m]["range_max"]
        fmin, fmax = foll[m]["range_min"], foll[m]["range_max"]
        if m == "gripper":  # kẹp dùng thang 0-100 % của dải từng tay, không lệch kiểu độ
            print(f"{m:<14}{'0..100 %':>20}{'0..100 %':>20}{'(tỉ lệ, không lệch)':>20}")
            continue
        lmid, fmid = (lmin + lmax) / 2, (fmin + fmax) / 2
        l_lo, l_hi = deg(lmin - lmid), deg(lmax - lmid)
        f_lo, f_hi = deg(fmin - fmid), deg(fmax - fmid)
        short_lo, short_hi = max(0.0, f_lo - l_lo), max(0.0, l_hi - f_hi)
        flag = f"-{short_lo:.1f} / +{short_hi:.1f}" if short_lo > 2 or short_hi > 2 else "ok"
        print(f"{m:<14}{f'{l_lo:+.0f}..{l_hi:+.0f}':>20}{f'{f_lo:+.0f}..{f_hi:+.0f}':>20}{flag:>20}")
    print("\nĐộ = tính từ giữa dải đã quét lúc hiệu chuẩn. Lệch > 2 độ: follower bị kẹp ở giới hạn EEPROM khi leader"
          " ra tận cùng. Sửa: hiệu chuẩn lại hai tay, quét HẾT dải từng khớp, giữ tư thế giữa giống nhau.")


def cmd_probe(args):
    from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
    from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

    follower = SO101Follower(SO101FollowerConfig(
        port=args.follower_port, id=args.follower_id, position_p_coefficient=args.p,
        position_d_coefficient=args.d, max_relative_target=args.max_rel))
    leader = SO101Leader(SO101LeaderConfig(port=args.leader_port, id=args.leader_id))
    leader.connect()
    follower.connect()
    bus = follower.bus
    limits = {m: (bus.calibration[m].range_min, bus.calibration[m].range_max) for m in MOTORS}
    out = Path(args.log) if args.log else None
    writer = None
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        fh = open(out, "w", newline="", encoding="utf-8")
        writer = csv.writer(fh)
        writer.writerow(["t", "joint", "leader", "follower", "err", "goal_raw", "clamped", "volt", "load", "temp", "status"])
    worst = {m: 0.0 for m in MOTORS}
    flags_seen: dict[str, set] = {m: set() for m in MOTORS}
    period, t0, n, last_print = 1 / args.fps, time.perf_counter(), 0, 0.0
    print(f"Chạy {args.seconds}s, {args.fps} Hz, P={args.p} D={args.d}. Ctrl+C để dừng sớm. Duỗi leader hết cỡ vài lần.")
    try:
        while (now := time.perf_counter()) - t0 < args.seconds:
            action = leader.get_action()
            goal = {k.removesuffix(".pos"): v for k, v in action.items()}
            goal_raw = bus._unnormalize({bus.motors[m].id: goal[m] for m in MOTORS})
            follower.send_action(action)
            obs = bus.sync_read("Present_Position", num_retry=2)
            n += 1
            if n % args.diag_every == 0:  # đọc điện áp/tải/cờ thưa hơn để không làm chậm vòng lặp
                volt = bus.sync_read("Present_Voltage", normalize=False, num_retry=2)
                load = bus.sync_read("Present_Load", normalize=False, num_retry=2)
                temp = bus.sync_read("Present_Temperature", normalize=False, num_retry=2)
                stat = bus.sync_read("Status", normalize=False, num_retry=2)
                rows = []
                for m in MOTORS:
                    raw = goal_raw[bus.motors[m].id]
                    clamped = raw < limits[m][0] or raw > limits[m][1]
                    err = goal[m] - obs[m]
                    worst[m] = max(worst[m], abs(err))
                    st = status_text(stat[m])
                    if st != "ok":
                        flags_seen[m].add(st)
                    if clamped:
                        flags_seen[m].add("LIMIT")
                    rows.append((m, err, volt[m] / 10, load[m], temp[m], st, clamped))
                    if writer:
                        writer.writerow([f"{now - t0:.3f}", m, f"{goal[m]:.2f}", f"{obs[m]:.2f}", f"{err:.2f}", raw,
                                         int(clamped), volt[m] / 10, load[m], temp[m], st])
                if now - last_print > 0.5:
                    last_print = now
                    print(" | ".join(f"{m[:5]} {e:+5.1f}° {v:4.1f}V L{l:+5d} {s}{' LIM' if c else ''}"
                                     for m, e, v, l, _, s, c in rows))
            time.sleep(max(0.0, period - (time.perf_counter() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        hz = n / max(1e-6, time.perf_counter() - t0)
        follower.disconnect()
        leader.disconnect()
        if writer:
            fh.close()
    print(f"\nNhịp thực: {hz:.1f} Hz (mục tiêu {args.fps}).")
    print(f"{'khớp':<14}{'sai số lớn nhất':>16}  cờ đã gặp")
    for m in MOTORS:
        print(f"{m:<14}{worst[m]:>14.1f}°  {','.join(sorted(flags_seen[m])) or '-'}")
    print("Đọc kết quả: LIMIT = leader vượt giới hạn follower (hiệu chuẩn); OVERLOAD/VOLT/CURRENT = nguồn yếu hoặc"
          " khớp gánh quá nặng (động cơ tự ngắt lực rồi rơi về). Sai số lớn mà không có cờ: tăng --p (16 -> 24/32).")
    if out:
        print(f"Log CSV: {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("roles", help="nhận follower / leader theo điện áp, in cổng và lệnh teleop")
    p = sub.add_parser("info", help="đọc thô một tay, không bật lực")
    p.add_argument("--port", required=True)
    p = sub.add_parser("speed", help="đọc / ghi giới hạn tốc độ Goal_Velocity (0 = không giới hạn)")
    p.add_argument("--port", required=True)
    p.add_argument("--set", type=int, default=None, help="giá trị ghi (bước/giây); bỏ qua thì chỉ đọc")
    p.add_argument("--joints", nargs="+", default=None, help="chỉ ghi các khớp này (mặc định cả 6)")
    p = sub.add_parser("ranges", help="so hai file hiệu chuẩn")
    p.add_argument("--leader-id", required=True)
    p.add_argument("--follower-id", required=True)
    p = sub.add_parser("probe", help="teleop có đo sai số, điện áp, tải, cờ lỗi")
    p.add_argument("--leader-port", required=True)
    p.add_argument("--follower-port", required=True)
    p.add_argument("--leader-id", required=True)
    p.add_argument("--follower-id", required=True)
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--fps", type=int, default=60)
    p.add_argument("--p", type=int, default=16, help="P_Coefficient follower (mặc định LeRobot 16)")
    p.add_argument("--d", type=int, default=32, help="D_Coefficient follower (mặc định LeRobot 32)")
    p.add_argument("--max-rel", type=float, default=None, help="giới hạn bước mỗi lệnh (độ), mặc định không giới hạn")
    p.add_argument("--diag-every", type=int, default=6, help="đọc điện áp/tải/cờ mỗi N vòng")
    p.add_argument("--log", default=None, help="ghi CSV, ví dụ D:/vla/real_arm/probe.csv")
    args = parser.parse_args()
    {"roles": cmd_roles, "info": cmd_info, "speed": cmd_speed, "ranges": cmd_ranges, "probe": cmd_probe}[args.cmd](args)


if __name__ == "__main__":
    main()
