import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { diffPorts, fitMapping, followerPorts, statusOf, statusText, suggestSteps, summarizeProbe, telemetryLevel, throttle } from "./realArm";

describe("statusOf", () => {
  it("tells when the bridge is not running", () => {
    expect(statusOf({ error: "x", bridge: false })).toMatchObject({ canMove: false, canEnable: false, color: "gray" });
  });
  it("blocks motion after an emergency stop but allows enabling torque", () => {
    const s = statusOf({ connected: true, torque: false, estopped: true });
    expect(s).toMatchObject({ canMove: false, canEnable: true, color: "red" });
  });
  it("allows motion while holding torque", () => {
    expect(statusOf({ connected: true, torque: true, estopped: false })).toMatchObject({ canMove: true, color: "teal" });
  });
  it("needs a connection before moving", () => {
    expect(statusOf({ connected: false }).canMove).toBe(false);
  });
});

describe("throttle", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  it("sends first value at once, then only the latest value per window", () => {
    const sent: number[] = [];
    const send = throttle((v: number) => sent.push(v), 100);
    send(1);
    send(2);
    send(3);
    expect(sent).toEqual([1]);
    vi.advanceTimersByTime(100);
    expect(sent).toEqual([1, 3]);
  });
  it("cancel drops a pending value", () => {
    const sent: number[] = [];
    const send = throttle((v: number) => sent.push(v), 100);
    send(1);
    send(2);
    send.cancel();
    vi.advanceTimersByTime(200);
    expect(sent).toEqual([1]);
  });
});

describe("diffPorts", () => {
  const bt = { device: "COM3", description: "Bluetooth", chip: null, likely: false };
  const arm = { device: "COM5", description: "USB Single Serial", chip: "QinHeng CH34x", likely: true };
  it("reports nothing on the first scan", () => {
    expect(diffPorts(null, [bt, arm])).toEqual({ added: [], removed: [] });
  });
  it("finds a newly plugged arm and an unplugged port", () => {
    expect(diffPorts([bt], [bt, arm]).added).toEqual([arm]);
    expect(diffPorts([bt, arm], [bt]).removed).toEqual(["COM5"]);
  });
});

describe("motor status", () => {
  it("decodes Feetech error bits", () => {
    expect(statusText(0)).toBe("");
    expect(statusText(0b100100)).toBe("quá nhiệt, quá tải");
  });
  it("warns on high load or temperature", () => {
    expect(telemetryLevel({ load: 20, voltage: 12, temperature: 35, status: 0 })).toBe("ok");
    expect(telemetryLevel({ load: -80, voltage: 12, temperature: 35, status: 0 })).toBe("warn");
    expect(telemetryLevel({ load: 0, voltage: 12, temperature: 35, status: 32 })).toBe("danger");
  });
});

describe("đồng bộ sim <-> thật", () => {
  const base = { sign: [1, 1, 1, 1, 1], offset_deg: [0, 0, 0, 0, 0], gripper_closed: 0, gripper_open: 100 };
  const mk = (sim: number[], g: number, real: number[], grip: number) => ({
    i: 0,
    sim_deg: sim,
    sim_grip_rad: g,
    real: { shoulder_pan: real[0], shoulder_lift: real[1], elbow_flex: real[2], wrist_flex: real[3], wrist_roll: real[4], gripper: grip },
  });

  it("tìm đúng dấu và độ lệch từ nhiều điểm", () => {
    // thật: pan đảo dấu (sim = -thật + 5), lift lệch +10, còn lại giống nhau
    const anchors = [
      mk([5, -20, 30, 40, 0], -0.1, [0, -30, 30, 40, 0], 4),
      mk([-35, 20, 50, 10, 0], 0.55, [40, 10, 50, 10, 0], 52),
      mk([-15, 40, 10, 70, 0], 1.2, [20, 30, 10, 70, 0], 98),
    ];
    const fit = fitMapping(anchors, base, [-0.1, 1.2]);
    expect(fit.mapping.sign).toEqual([-1, 1, 1, 1, 1]);
    expect(fit.mapping.offset_deg.slice(0, 3)).toEqual([5, 10, 0]);
    expect(Math.max(...fit.resid)).toBeLessThan(0.2);
    expect(fit.gripFit).toBe(true);
    expect(fit.mapping.gripper_closed).toBeCloseTo(4.3, 0);
    expect(fit.mapping.gripper_open).toBeCloseTo(98, 0);
  });

  it("một điểm chỉ chỉnh độ lệch, giữ dấu và đầu kẹp", () => {
    const fit = fitMapping([mk([10, 0, 0, 0, 0], 0.3, [4, 0, 0, 0, 0], 20)], base, [-0.1, 1.2]);
    expect(fit.mapping.sign).toEqual(base.sign);
    expect(fit.mapping.offset_deg[0]).toBe(6);
    expect(fit.gripFit).toBe(false);
    expect(fit.mapping.gripper_open).toBe(100);
  });

  it("chọn bước rải đều", () => {
    const steps = [0, 1, 2, 3, 40, 41, 80].map((v, i) => ({ i, t: i, sim_deg: [v, 0, 0, 0, 0], sim_grip_rad: 0, real: {} }));
    const picked = suggestSteps(steps, 3);
    expect(picked[0]).toBe(0);
    expect(picked.sort((a, b) => a - b)).toEqual([0, 4, 6]);
  });
});

describe("summarizeProbe", () => {
  const port = (device: string, volts: number | null, role: "follower" | "leader" | "unknown") => ({ device, chip: "QinHeng CH34x", volts, role });
  it("chọn đúng cổng follower khi hai tay bị đổi chỗ", () => {
    const s = summarizeProbe([port("COM5", 5.5, "leader"), port("COM6", 12.2, "follower")]);
    expect(s.follower).toBe("COM6");
    expect(s.color).toBe("teal");
    expect(s.text).toContain("COM5: 5,5 V, leader");
  });
  it("không chọn khi chỉ thấy leader hoặc có hai cổng 12 V", () => {
    const leaderOnly = summarizeProbe([port("COM5", 5.4, "leader")]);
    expect(leaderOnly.follower).toBeNull();
    expect(leaderOnly.text).toContain("chưa thấy follower");
    expect(summarizeProbe([port("COM5", 12, "follower"), port("COM6", 12.1, "follower")]).follower).toBeNull();
  });
  it("báo khi không có cổng nào hoặc đọc lỗi", () => {
    expect(summarizeProbe([]).text).toContain("Không thấy cổng");
    expect(summarizeProbe([port("COM7", null, "unknown")]).text).toContain("không đọc được");
  });
});

describe("followerPorts", () => {
  const serial = (device: string, likely = true) => ({ device, description: device, chip: likely ? "QinHeng CH34x" : null, likely });
  const role = (device: string, r: "follower" | "leader" | "unknown") => ({ device, chip: null, volts: null, role: r });
  const all = [serial("COM3", false), serial("COM5"), serial("COM6")];
  const names = (list: { device: string }[]) => list.map((p) => p.device);
  it("chỉ còn follower khi đã nhận vai", () => {
    expect(names(followerPorts(all, [role("COM5", "leader"), role("COM6", "follower")]))).toEqual(["COM6"]);
  });
  it("chưa nhận được thì bỏ Bluetooth và leader, giữ phần còn lại", () => {
    expect(names(followerPorts(all, []))).toEqual(["COM5", "COM6"]);
    expect(names(followerPorts(all, [role("COM5", "leader"), role("COM6", "unknown")]))).toEqual(["COM6"]);
    expect(followerPorts(all, [role("COM5", "leader"), role("COM6", "leader")])).toEqual([]);
  });
});
