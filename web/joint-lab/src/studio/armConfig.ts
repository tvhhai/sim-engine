// Tóm tắt cấu hình tay (real_arm/<id>/ trong repo so với máy này) cho thẻ Kết nối. Logic thuần để test được.
export type ArmConfigItem = { name: string; code: "match" | "differ" | "repo_only" | "local_only" | "missing" | "direct" | "default"; state: string };
export type ArmConfigData = { id: string; items: ArmConfigItem[]; lines?: string[] };
export type ArmConfigSummary = { color: string; text: string; actions: ("apply" | "export")[] };

export const ITEM_LABEL: Record<string, string> = {
  "calibration.json": "Hiệu chuẩn follower",
  "leader_calibration.json": "Hiệu chuẩn leader",
  "mapping.json": "Bảng quy đổi sim ↔ thật",
  "tuning.json": "Tinh chỉnh động cơ",
};

export const CODE_LABEL: Record<ArmConfigItem["code"], string> = {
  match: "đã nạp",
  differ: "máy này khác repo",
  repo_only: "chưa nạp, tự nạp khi kết nối",
  local_only: "chỉ có trên máy này, chưa lưu vào repo",
  missing: "chưa có",
  direct: "tự nạp từ repo",
  default: "chưa chỉnh, dùng mặc định",
};

export function summarizeConfig(items: ArmConfigItem[]): ArmConfigSummary {
  const has = (code: ArmConfigItem["code"]) => items.some((i) => i.code === code);
  if (items.find((i) => i.name === "calibration.json")?.code === "missing")
    return { color: "red", text: "Tay này chưa hiệu chuẩn: chạy lerobot-calibrate một lần", actions: [] };
  if (has("differ")) return { color: "orange", text: "Hiệu chuẩn trên máy khác bản trong repo: chọn bản đúng", actions: ["apply", "export"] };
  if (has("local_only")) return { color: "orange", text: "Có hiệu chuẩn chưa lưu vào repo", actions: ["export"] };
  if (has("repo_only")) return { color: "blue", text: "Cấu hình tay sẽ tự nạp khi kết nối", actions: ["apply"] };
  return { color: "teal", text: "Cấu hình tay đã nạp đủ", actions: [] };
}

/** Khớp nào đang bị giới hạn tốc độ thấp (Goal_Velocity nằm trong RAM động cơ, có thể đổi sau khi tắt nguồn; 0 = không giới hạn). */
export function slowJoints(tuning: Record<string, Record<string, number>> | null | undefined): string[] {
  return Object.entries(tuning ?? {}).filter(([, r]) => r.Goal_Velocity > 0 && r.Goal_Velocity < 700).map(([name]) => name);
}
