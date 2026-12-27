import type { RealJoints } from "./realArm";

// Điều khiển từng khớp bằng phím: giao diện chỉ báo tốc độ mong muốn, cầu nối (real_bridge.jog) tự chạy đều 30 nhịp/giây.
// Dùng event.code (vị trí phím) chứ không dùng event.key: bộ gõ tiếng Việt (Telex) đổi w, a, d thành chữ có dấu.
// Chiều: nhìn từ sau đế theo hướng tay vươn ra (đo trong sim: pan + là sang phải; vai / khuỷu / cổ tay + là chúc xuống).
export type JogKey = { code: string; cap: string; joint: string; dir: 1 | -1; hint: string };
export const JOG_KEYS: JogKey[] = [
  { code: "KeyA", cap: "A", joint: "shoulder_pan", dir: -1, hint: "Xoay đế trái" },
  { code: "KeyD", cap: "D", joint: "shoulder_pan", dir: 1, hint: "Xoay đế phải" },
  { code: "KeyW", cap: "W", joint: "shoulder_lift", dir: 1, hint: "Vai ra trước" },
  { code: "KeyS", cap: "S", joint: "shoulder_lift", dir: -1, hint: "Vai về sau" },
  { code: "ArrowUp", cap: "↑", joint: "elbow_flex", dir: -1, hint: "Khuỷu lên" },
  { code: "ArrowDown", cap: "↓", joint: "elbow_flex", dir: 1, hint: "Khuỷu xuống" },
  { code: "KeyR", cap: "R", joint: "wrist_flex", dir: -1, hint: "Cổ tay lên" },
  { code: "KeyF", cap: "F", joint: "wrist_flex", dir: 1, hint: "Cổ tay xuống" },
  { code: "KeyQ", cap: "Q", joint: "wrist_roll", dir: 1, hint: "Xoay cổ tay trái" },
  { code: "KeyE", cap: "E", joint: "wrist_roll", dir: -1, hint: "Xoay cổ tay phải" },
  { code: "KeyZ", cap: "Z", joint: "gripper", dir: -1, hint: "Khép kẹp dần" },
  { code: "KeyX", cap: "X", joint: "gripper", dir: 1, hint: "Mở kẹp dần" },
];
export const GRIP_CODE = "Space";
export const JOG_SPEEDS = [40, 80, 100]; // độ/giây (cầu nối nhận tối đa 120)
export const GRIP_SPEED = 40; // % kẹp/giây, không theo mức tốc độ của tay: cần chậm để chỉnh được từng chút
const GRIP_CLOSED = 0,
  GRIP_OPEN = 58; // % kẹp: 58 = độ mở của lệnh mở trong sim (đo 2026-12-11)

const KEY = new Map(JOG_KEYS.map((k) => [k.code, k]));
export const isJogCode = (code: string) => code === GRIP_CODE || KEY.has(code);

/** Tốc độ từng khớp theo các phím đang giữ. Hai phím ngược chiều thì triệt tiêu; {} = dừng. */
export function jogSpeeds(held: Iterable<string>, speed: number): RealJoints {
  const out: RealJoints = {};
  for (const code of held) {
    const k = KEY.get(code);
    if (k) out[k.joint] = (out[k.joint] ?? 0) + k.dir * (k.joint === "gripper" ? GRIP_SPEED : speed);
  }
  for (const joint of Object.keys(out)) if (!out[joint]) delete out[joint];
  return out;
}

/** Space: đích kẹp đang mở thì khép, đang khép thì mở. */
export const toggleGrip = (target: number) => (target > GRIP_OPEN / 2 ? GRIP_CLOSED : GRIP_OPEN);
