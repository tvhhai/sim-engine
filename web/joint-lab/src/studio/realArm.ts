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
export type ProbePort = { device: string; chip: string | null; volts: number | null; role: "follower" | "leader" | "unknown"; error?: string };
export type ProbeSummary = { follower: string | null; color: string; text: string };

const ROLE_VI = { follower: "follower", leader: "leader", unknown: "chưa rõ" };

/** Tóm tắt kết quả quét điện áp: chọn cổng follower khi chỉ có đúng một cổng ~12 V, còn lại thì báo để người dùng tự chọn. */
export function summarizeProbe(ports: ProbePort[]): ProbeSummary {
  if (!ports.length) return { follower: null, color: "gray", text: "Không thấy cổng bo servo nào (đã cắm USB và cấp nguồn chưa?)" };
  const label = (p: ProbePort) => `${p.device}: ${p.volts == null ? "không đọc được" : `${p.volts.toFixed(1).replace(".", ",")} V, ${ROLE_VI[p.role]}`}`;
  const all = ports.map(label).join(" · ");
  const followers = ports.filter((p) => p.role === "follower");
  if (followers.length === 1) return { follower: followers[0].device, color: "teal", text: `Chọn follower ${followers[0].device}. ${all}` };
  if (followers.length > 1) return { follower: null, color: "orange", text: `Có ${followers.length} cổng ~12 V, hãy tự chọn. ${all}` };
  if (ports.some((p) => p.role === "leader")) return { follower: null, color: "orange", text: `Chỉ thấy leader (5 V), chưa thấy follower ~12 V: kiểm tra cáp USB và nguồn 12 V. ${all}` };
  return { follower: null, color: "orange", text: `Chưa nhận ra follower. ${all}` };
}

/** Cổng được đưa vào ô chọn follower: bỏ Bluetooth và cổng đã nhận là leader; đã nhận ra follower thì chỉ còn follower.
 *  Chưa nhận được (chưa quét, chưa cấp nguồn, bản 7,4 V) thì giữ các cổng bo servo còn lại để vẫn chọn tay được. */
export function followerPorts(ports: SerialPort[], probed: ProbePort[]): SerialPort[] {
  const role = new Map(probed.map((p) => [p.device, p.role]));
  const servo = ports.filter((p) => p.likely && role.get(p.device) !== "leader");
  const found = servo.filter((p) => role.get(p.device) === "follower");
  return found.length ? found : servo;
}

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
export type Mapping = { sign: number[]; offset_deg: number[]; gripper_closed: number; gripper_open: number };
export type SeedStep = { i: number; t: number; sim_deg: number[]; sim_grip_rad: number; real: RealJoints; ee_h_mm?: number };
export type SeedSteps = {
  seed: number | null;
  name: string;
  frames: number;
  stride: number;
  step_dt: number;
  steps: SeedStep[];
  mapping: Mapping;
  grip_rad: [number, number]; // góc kẹp sim khi khép / mở hết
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
/** GET /studio/real/rollout: model ACT đang chạy trên tay (studio/rollout.py). */
export type RolloutStatus = {
  running: boolean;
  stopping: boolean;
  killed: boolean;
  exit_code: number | null;
  name: string;
  fake: boolean;
  elapsed: number;
  duration: number;
  log: string[];
  checkpoints: string[];
  checkpoint_dir: string;
};

export type RealState = {
  rollout_running?: boolean; // model đang giữ cổng tay
  notice?: string; // lý do cầu nối vừa tự ngắt (USB đứt...)
  busy?: boolean; // cầu nối đang chờ động cơ, trả trạng thái cũ
  play_report?: (Measurement & { error?: string }) | null;
  safe_off?: { ok: boolean; reason: string }; // tắt lực chỉ được khi tay ở tư thế nghỉ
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
  gripping?: boolean; // kẹp đang khép vào vật, cầu nối giữ lực vừa phải
  sim?: { pose: Record<string, BodyPose>; ee: Vec3; ee_h_mm?: number; sim_deg: number[]; sim_grip_rad: number };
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
  { reg: "CW_Dead_Zone", label: "Vùng chết (+)", hint: "Bước 0,088°. Sai lệch nhỏ hơn số này thì động cơ không chỉnh nữa: tăng để bớt rung / hunting quanh đích, nhưng tay kém chính xác hơn" },
  { reg: "CCW_Dead_Zone", label: "Vùng chết (−)", hint: "Như vùng chết (+), cho chiều ngược lại" },
  { reg: "Protection_Current", label: "Dòng bảo vệ", hint: "Đơn vị ~6,5 mA. Vượt ngưỡng lâu thì động cơ nhả lực. LeRobot chỉ đặt 250 cho kẹp (khi kẹp vật cứng)" },
  { reg: "Overload_Torque", label: "Mô-men khi quá tải", hint: "% mô-men giữ lại khi động cơ báo quá tải. LeRobot đặt 25 cho kẹp" },
  { reg: "Return_Delay_Time", label: "Trễ phản hồi", hint: "Đơn vị 2 µs. 0 = động cơ trả lời ngay: đọc góc nhanh nhất, ít trễ vòng điều khiển" },
  { reg: "Maximum_Acceleration", label: "Gia tốc tối đa", hint: "Trần gia tốc của động cơ, LeRobot đặt 254" },
  { reg: "Goal_Velocity", label: "Trần tốc độ", hint: "Bước/giây, 100 ~ 8,8 °/s; 0 = không giới hạn. LeRobot không đặt; nếu tay chậm hơn leader thì kiểm tra số này" },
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

// --- Đo / đồng bộ sim <-> thật ---
export type JointStat = { rms: number; max: number; mean: number; lag_s: number; rms_lag: number; jitter: number; jitter_target: number };
export type Measurement = {
  id: string;
  label: string;
  reason: string;
  speed: number;
  mode: string;
  max_step: number;
  clipped_points: number;
  duration_s: number;
  samples: number;
  csv?: string;
  error?: string;
  joints: Record<string, JointStat>;
  tuning?: Tuning | null;
  meta?: { note?: string; mapping?: Mapping; seed?: number | null };
};

export type Anchor = { i: number; sim_deg: number[]; sim_grip_rad: number; real: RealJoints; ee_h_mm?: number };

// Chọn k bước khác nhau nhất trong không gian khớp sim (lấy xa nhất lần lượt), bắt đầu từ bước đầu: các điểm đối chiếu rải đều thì bảng khớp tốt hơn
export function suggestSteps(steps: SeedStep[], k: number): number[] {
  if (!steps.length) return [];
  const vec = (st: SeedStep) => [...st.sim_deg, st.sim_grip_rad * 60];
  const dist = (a: number[], b: number[]) => Math.hypot(...a.map((x, i) => x - b[i]));
  const chosen = [0];
  while (chosen.length < Math.min(k, steps.length)) {
    let best = -1,
      bestD = -1;
    steps.forEach((st, i) => {
      const d = Math.min(...chosen.map((c) => dist(vec(st), vec(steps[c]))));
      if (d > bestD) (bestD = d), (best = i);
    });
    chosen.push(best);
  }
  return chosen;
}

const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;
const rmsOf = (a: number[]) => Math.sqrt(a.reduce((x, y) => x + y * y, 0) / a.length);

// Khớp bảng đối chiếu từ các điểm đã ghi (góc sim, góc thật đo được lúc tay giống cảnh sim).
// Mỗi khớp: góc sim = dấu x góc thật + độ lệch. Có >= 2 điểm mà góc thật đổi hơn 10° thì chọn dấu có sai số nhỏ hơn, không thì giữ dấu cũ.
// Kẹp: thật = a + b x phần trăm mở của sim (cần >= 2 điểm với độ mở khác nhau > 0,2); khép = a, mở = a + b.
// Trả bảng mới + sai số dư RMS từng khớp (độ): số này là sai số thấp nhất đạt được với các điểm đó.
export function fitMapping(anchors: Anchor[], cur: Mapping, gripRad: [number, number]) {
  const names = REAL_JOINTS.map((j) => j.name);
  const sign = [...cur.sign],
    offset = [...cur.offset_deg],
    resid: number[] = [];
  for (let j = 0; j < 5; j++) {
    const q = anchors.map((a) => a.sim_deg[j]),
      r = anchors.map((a) => a.real[names[j]]);
    const err = (s: number) => {
      const off = mean(q.map((v, i) => v - s * r[i]));
      return { off, rms: rmsOf(q.map((v, i) => v - s * r[i] - off)) };
    };
    const span = Math.max(...r) - Math.min(...r);
    let s = cur.sign[j];
    if (anchors.length >= 2 && span > 10) s = err(1).rms <= err(-1).rms ? 1 : -1;
    const f = err(s);
    sign[j] = s;
    offset[j] = Math.round(f.off * 10) / 10;
    resid.push(Math.round(f.rms * 10) / 10);
  }
  let closed = cur.gripper_closed,
    open = cur.gripper_open,
    gripFit = false;
  const frac = anchors.map((a) => (a.sim_grip_rad - gripRad[0]) / (gripRad[1] - gripRad[0]));
  const g = anchors.map((a) => a.real.gripper);
  if (anchors.length >= 2 && Math.max(...frac) - Math.min(...frac) > 0.2) {
    const mf = mean(frac),
      mg = mean(g);
    const b = frac.reduce((x, f, i) => x + (f - mf) * (g[i] - mg), 0) / frac.reduce((x, f) => x + (f - mf) ** 2, 0);
    const a = mg - b * mf;
    closed = Math.round(a * 10) / 10;
    open = Math.round((a + b) * 10) / 10;
    gripFit = true;
  }
  return { mapping: { sign, offset_deg: offset, gripper_closed: closed, gripper_open: open }, resid, gripFit };
}

export type Touch = {
  ts: string;
  kind?: "table" | "link"; // table: mũi kẹp chạm bàn; link: cụm kẹp chạm thân `target`
  target?: string | null;
  gap_mm?: number; // khe (hoặc độ cao mũi kẹp trên bàn) thực đo; 0 = chạm
  idx?: number; // số dòng trong touch_log.jsonl (để xoá)
  note: string;
  joints: RealJoints;
  load: Record<string, number | null>;
  sim_deg: number[];
  ee_h_mm: number; // độ cao mũi kẹp theo sim tại góc tay thật lúc đánh dấu (mm)
  err_mm: number; // bàn: ee_h_mm trừ mức chạm của sim (6,5 mm); thân: khe hở sim tới thân đó (mm). Dương = sim còn hở dù tay thật đã chạm
};
export type TouchFit = { n: number; mean_err_mm: number; std_err_mm: number; delta_deg: number[]; offset_deg: number[]; resid_mm: number[]; note: string };
export type TouchPose = { i: number; reach_cm: number; ee_h_mm: number; sim_deg: number[]; real: RealJoints };
export type TouchHistoryRow = { ts: string; mapping: Mapping; n: number; rms_mm: number | null; max_mm: number };
