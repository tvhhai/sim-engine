// Báo cáo / sổ tay viết tay bằng TSX, khoá theo tên file docs/<tên>.md (bản gốc cho agent).
import type { ReportDef } from "./ReportPage";
import { baoCao } from "./baoCao";
import { nhatKy } from "./nhatKy";
import { soTay } from "./soTay";

export const REPORTS: Record<string, ReportDef> = {
  "bao_cao_2026-12-10": baoCao,
  nhat_ky_thi_nghiem: nhatKy,
  so_tay_lerobot_tay_that: soTay,
};
