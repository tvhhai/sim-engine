import { expect, test } from "vitest";
import { GRIP_SPEED, JOG_KEYS, isJogCode, jogSpeeds, toggleGrip } from "./jog";
import { REAL_JOINTS } from "./realArm";

test("mỗi khớp có đúng một cặp phím ngược chiều, không trùng phím", () => {
  for (const j of REAL_JOINTS) expect(JOG_KEYS.filter((k) => k.joint === j.name).map((k) => k.dir).sort()).toEqual([-1, 1]);
  expect(new Set(JOG_KEYS.map((k) => k.code)).size).toBe(JOG_KEYS.length);
  expect(isJogCode("Escape")).toBe(false); // Esc luôn dành cho dừng khẩn
});

test("giữ nhiều phím thì chạy nhiều khớp, kẹp có tốc độ riêng", () => {
  expect(jogSpeeds(["KeyA", "KeyW", "KeyZ"], 80)).toEqual({ shoulder_pan: -80, shoulder_lift: 80, gripper: -GRIP_SPEED });
});

test("nhả phím hoặc giữ hai phím ngược chiều thì dừng", () => {
  expect(jogSpeeds([], 80)).toEqual({});
  expect(jogSpeeds(["KeyA", "KeyD"], 80)).toEqual({});
});

test("Space đảo kẹp", () => {
  expect(toggleGrip(0)).toBe(58);
  expect(toggleGrip(58)).toBe(0);
});
