// Báo cáo / sổ tay viết tay bằng TSX, khoá theo tên file docs/<tên>.md (bản gốc cho agent).
import type { ReportDef } from "./ReportPage";
import { nhatKy } from "./nhatKy";
import { soTay } from "./soTay";

export const REPORTS: Record<string, ReportDef> = {
  nhat_ky_thi_nghiem: nhatKy,
  so_tay_lerobot_tay_that: soTay,
};
