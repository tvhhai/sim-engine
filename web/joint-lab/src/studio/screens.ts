import { lazy } from "react";
import { BarChart3, BookOpen, Bot, FlaskConical, History, MonitorPlay, Settings2 } from "lucide-react";
// Register a new screen here; the shell builds navigation automatically.
export const SCREENS = [
  {
    id: "replay",
    title: "Replay",
    description: "Xem và phân tích mô phỏng từng bước",
    icon: MonitorPlay,
    component: lazy(() => import("../screens/ReplayScreen")),
  },
  {
    id: "lab",
    title: "Lab",
    description: "Đặt cảnh và thử nghiệm cánh tay",
    icon: FlaskConical,
    component: lazy(() => import("../screens/LabScreen")),
  },
  {
    id: "real",
    title: "Tay thật",
    description: "Điều khiển follower SO-101 thật qua cầu nối LeRobot, có dừng khẩn",
    icon: Bot,
    component: lazy(() => import("../screens/RealArmScreen")),
  },
  {
    id: "docs",
    title: "Hướng dẫn",
    description: "Tài liệu docs/*.md, mở thẳng Replay và Lab từ bài",
    icon: BookOpen,
    component: lazy(() => import("../screens/DocsScreen")),
  },
  {
    id: "runs",
    title: "Lịch sử chạy",
    description: "Kết quả, cấu hình và ghi chú thử nghiệm",
    icon: History,
    component: lazy(() => import("../screens/RunsScreen")),
  },
  {
    id: "train",
    title: "Thống kê train",
    description: "Điểm chấm 774 seed của các lần train ACT, so với mốc gốc và nhiễu",
    icon: BarChart3,
    component: lazy(() => import("../screens/TrainStatsScreen")),
  },
  {
    id: "settings",
    title: "Settings",
    description: "Cấu hình giao diện và thông tin hệ thống",
    icon: Settings2,
    component: lazy(() => import("../screens/SettingsScreen")),
  },
];
