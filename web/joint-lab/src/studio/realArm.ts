import type { BodyPose, Vec3 } from "../types";

// Màn "Tay thật": logic thuần (không React) để test được. Đơn vị là đơn vị LeRobot: 5 khớp tay bằng độ, kẹp 0-100.
// Đổi sang sim KHÔNG làm ở đây: server (sim_engine/real_units.py) trả sẵn tư thế 3D trong `sim`.

export const REAL_JOINTS = [
  { name: "shoulder_pan", label: "Xoay đế", unit: "°" },
  { name: "shoulder_lift", label: "Nhấc vai", unit: "°" },
  { name: "elbow_flex", label: "Gập khuỷu", unit: "°" },
  { name: "wrist_flex", label: "Gập cổ tay", unit: "°" },
  { name: "wrist_roll", label: "Xoay cổ tay", unit: "°" },
  { name: "gripper", label: "Kẹp", unit: "%" },
] as const;

export type RealJoints = Record<string, number>;
export type Telemetry = { load: number; voltage: number; temperature: number; status: number };
export type Tuning = Record<string, Record<string, number>>;
export type SerialPort = { device: string; description: string; chip: string | null; likely: boolean };
export type PlayInfo = {
  active?: boolean;
  phase?: "approach" | "run";
  label?: string;
  speed?: number;
  total?: number;
  clipped?: number;
  progress?: number;
  duration_s?: number;
  reason?: string;
};
export type SeedPlan = {
  seed: number | null;
  name: string;
  success: boolean;
  points: number;
  duration_s: number;
  sim_duration_s: number;
  start: RealJoints;
  have_limits: boolean;
  joints: Record<string, { min: number; max: number; limit: [number, number] | null; clipped: number }>;
};
export type RealState = {
  play?: PlayInfo | null;
  play_last?: string; // lý do kết thúc lần phát trước: done, stopped, estop, manual, disconnected
  error?: string;
  bridge?: false;
  managed?: boolean; // cầu nối do Studio tự mở (Studio tắt được)
  can_start?: boolean; // có Python LeRobot để bật cầu nối từ Studio
  mode?: "fake" | "real";
  connected?: boolean;
  port?: string | null;
  torque?: boolean;
  estopped?: boolean;
  joints?: RealJoints | null;
  target?: RealJoints | null;
  home?: RealJoints | null;
  hz?: number;
  max_step?: number;
  limits?: Record<string, [number, number]>;
  id?: string | null;
  telemetry?: Record<string, Telemetry> | null;
  tuning?: Tuning | null;
  tuning_defaults?: Tuning;
  tuning_ranges?: Record<string, [number, number]>;
  max_step_range?: [number, number];
  sim?: { pose: Record<string, BodyPose>; ee: Vec3; sim_deg: number[]; sim_grip_rad: number };
};

export type Status = { label: string; color: string; canMove: boolean; canEnable: boolean };

// Trạng thái hiển thị và nút nào được bấm. Dừng khẩn thì luôn bấm được khi cầu nối còn sống.
export function statusOf(state: RealState | null): Status {
  if (!state) return { label: "Đang hỏi cầu nối…", color: "gray", canMove: false, canEnable: false };
  if (state.bridge === false) return { label: "Cầu nối chưa chạy", color: "gray", canMove: false, canEnable: false };
  if (!state.connected) return { label: "Chưa kết nối tay", color: "yellow", canMove: false, canEnable: false };
  if (state.estopped || !state.torque)
    return { label: "Đã tắt lực (dừng khẩn)", color: "red", canMove: false, canEnable: true };
  if (state.error) return { label: "Lỗi đọc động cơ", color: "orange", canMove: true, canEnable: false };
  return { label: "Đang giữ lực", color: "teal", canMove: true, canEnable: false };
}

// Gom các lần kéo thanh trượt: gửi ngay lần đầu, sau đó tối đa một lần mỗi `ms`, luôn gửi giá trị cuối cùng.
export function throttle<T>(send: (value: T) => void, ms: number) {
  let last = 0,
    timer: ReturnType<typeof setTimeout> | null = null,
    pending: T | null = null;
  const fire = () => {
    timer = null;
    last = Date.now();
    const v = pending as T;
    pending = null;
    send(v);
  };
  const call = (value: T) => {
    pending = value;
    const wait = ms - (Date.now() - last);
    if (wait <= 0 && !timer) fire();
    else if (!timer) timer = setTimeout(fire, Math.max(0, wait));
  };
  call.cancel = () => {
    if (timer) clearTimeout(timer);
    timer = null;
    pending = null;
  };
  return call;
}

// Thanh ghi tinh chỉnh (tên thanh ghi LeRobot / Feetech) và lời giải thích hiện cạnh ô nhập
export const TUNING_FIELDS = [
  { reg: "P_Coefficient", label: "P (độ cứng)", hint: "Cao: bám đích nhanh, dễ rung. Thấp: mềm, dễ lệch khi mang tải" },
  { reg: "D_Coefficient", label: "D (giảm rung)", hint: "Hãm vọt lố / rung quanh đích" },
  { reg: "I_Coefficient", label: "I (bù lệch)", hint: "Bù sai lệch tĩnh lâu dài; LeRobot để 0" },
  { reg: "Acceleration", label: "Gia tốc", hint: "Đơn vị 100 bước/s²; 0 = không giới hạn. Thấp: khởi động / dừng êm" },
  { reg: "Max_Torque_Limit", label: "Mô-men tối đa", hint: "Đơn vị 0,1 % (1000 = 100 %). Hạ để kẹp không bóp quá tay / không cháy" },
] as const;

export const CONTROL_HZ = 30;

// So danh sách cổng trước / sau: cổng mới cắm (ưu tiên cổng giống bo servo) và cổng vừa mất
export function diffPorts(before: SerialPort[] | null, after: SerialPort[]) {
  if (!before) return { added: [] as SerialPort[], removed: [] as string[] };
  const old = new Set(before.map((p) => p.device)),
    now = new Set(after.map((p) => p.device));
  return {
    added: after.filter((p) => !old.has(p.device)).sort((a, b) => Number(b.likely) - Number(a.likely)),
    removed: [...old].filter((d) => !now.has(d)),
  };
}

// Bit lỗi trong thanh ghi Status của STS3215 (bảng bộ nhớ Feetech): 0 điện áp, 1 cảm biến góc, 2 quá nhiệt, 3 quá dòng, 5 quá tải
const STATUS_BITS: [number, string][] = [
  [0, "điện áp"],
  [1, "cảm biến góc"],
  [2, "quá nhiệt"],
  [3, "quá dòng"],
  [5, "quá tải"],
];
export function statusText(status: number) {
  const errors = STATUS_BITS.filter(([bit]) => status & (1 << bit)).map(([, text]) => text);
  return errors.length ? errors.join(", ") : "";
}

// Mức cảnh báo số đo: tải > 70 % hay nhiệt > 55 °C (động cơ tự ngắt ở 70 °C) là "warn"; có bit lỗi là "danger"
export function telemetryLevel(t: Telemetry): "ok" | "warn" | "danger" {
  if (t.status) return "danger";
  if (Math.abs(t.load) > 70 || t.temperature > 55) return "warn";
  return "ok";
}
