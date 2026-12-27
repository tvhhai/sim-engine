import { expect, test } from "vitest";
import { slowJoints, summarizeConfig, type ArmConfigItem } from "./armConfig";

const items = (follower: ArmConfigItem["code"], leader: ArmConfigItem["code"] = "match"): ArmConfigItem[] => [
  { name: "calibration.json", code: follower, state: "" },
  { name: "leader_calibration.json", code: leader, state: "" },
  { name: "mapping.json", code: "direct", state: "" },
  { name: "tuning.json", code: "default", state: "" },
];

test("chỉ hỏi người dùng khi hai bản khác nhau hoặc chưa lưu", () => {
  expect(summarizeConfig(items("match")).actions).toEqual([]);
  expect(summarizeConfig(items("repo_only")).actions).toEqual(["apply"]);
  expect(summarizeConfig(items("differ")).actions).toEqual(["apply", "export"]);
  expect(summarizeConfig(items("local_only")).actions).toEqual(["export"]);
});

test("thiếu follower là lỗi, thiếu leader thì không", () => {
  expect(summarizeConfig(items("missing")).color).toBe("red");
  expect(summarizeConfig(items("match", "missing")).color).toBe("teal");
});

test("báo khớp bị giới hạn tốc độ", () => {
  expect(slowJoints({ a: { Goal_Velocity: 0 }, b: { Goal_Velocity: 100 }, c: { Goal_Velocity: 1500 } })).toEqual(["b"]);
  expect(slowJoints(null)).toEqual([]);
});
