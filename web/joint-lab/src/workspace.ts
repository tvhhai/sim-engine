import type { Region } from "./types";
const deg = Math.PI / 180;
export function reachable(x: number, y: number, r: Region) {
  const dx = x - r.pan[0],
    dy = y - r.pan[1],
    radius = Math.hypot(dx, dy),
    angle = Math.atan2(dx, dy) / deg;
  return (
    radius >= r.r_min - 1e-8 &&
    radius <= r.r_max + 1e-8 &&
    angle >= r.angle_min_deg - 1e-8 &&
    angle <= r.angle_max_deg + 1e-8
  );
}
export function constrainBowl(
  x: number,
  y: number,
  r: Region,
): [number, number] {
  const dx = x - r.pan[0],
    dy = y - r.pan[1];
  // Project to the nearest valid polar boundary; the same bounds gate Python runs.
  const angle =
    Math.max(
      r.angle_min_deg,
      Math.min(r.angle_max_deg, Math.atan2(dx, dy) / deg),
    ) * deg;
  const radius = Math.max(r.r_min, Math.min(r.r_max, Math.hypot(dx, dy)));
  return [
    r.pan[0] + Math.sin(angle) * radius,
    r.pan[1] + Math.cos(angle) * radius,
  ];
}
export function sector(r: Region) {
  const points: number[][] = [];
  for (let i = 0; i <= 100; i++) {
    const a =
      (r.angle_min_deg + ((r.angle_max_deg - r.angle_min_deg) * i) / 100) * deg;
    points.push([
      r.pan[0] + Math.sin(a) * r.r_max,
      r.pan[1] + Math.cos(a) * r.r_max,
    ]);
  }
  for (let i = 100; i >= 0; i--) {
    const a =
      (r.angle_min_deg + ((r.angle_max_deg - r.angle_min_deg) * i) / 100) * deg;
    points.push([
      r.pan[0] + Math.sin(a) * r.r_min,
      r.pan[1] + Math.cos(a) * r.r_min,
    ]);
  }
  return points;
}
// Vùng demo của chuỗi thí nghiệm zone_pilot (docs/nhat_ky_thi_nghiem.md, mục vùng giữa): r tính từ trục khớp 1 (region.pan), góc 0 = thẳng ra trước.
// "giữa" là vùng ưu tiên ghi demo; bốn vùng còn lại chỉ thêm khi vùng giữa chạy mượt. Khớp learning/colab/so101_zone_pilot_colab.ipynb (hàm zone()).
export const DEMO_MID = { r_min: 0.22, r_max: 0.37, angle: 60 };
// Vùng demo của SmolVLA (đã chốt): r 20-37 cm, |góc| <= 90°, rộng hơn vùng giữa của ACT (pilot chỉ 22-37 cm, ±60°).
export const DEMO_WIDE = { r_min: 0.2, r_max: 0.37, angle: 90 };
export function demoWideRegion(base: Region): Region {
  const { r_min, r_max, angle } = DEMO_WIDE;
  return { ...base, r_min, r_max, angle_min_deg: -angle, angle_max_deg: angle };
}
export const DEMO_ZONES = [
  { id: "giua", label: "Giữa", color: "#3fb950", opacity: 0.38 },
  { id: "gan", label: "Gần", color: "#f59e0b", opacity: 0.22 },
  { id: "xa", label: "Xa", color: "#a371f7", opacity: 0.22 },
  { id: "rialtrai", label: "Rìa trái", color: "#58a6ff", opacity: 0.22 },
  { id: "riaphai", label: "Rìa phải", color: "#f778ba", opacity: 0.22 },
] as const;
export function demoZoneRegion(id: (typeof DEMO_ZONES)[number]["id"], base: Region): Region {
  const { r_min: a, r_max: b, angle: g } = DEMO_MID;
  const lo = base.angle_min_deg, hi = base.angle_max_deg;
  const parts: Record<string, [number, number, number, number]> = {
    giua: [a, b, -g, g],
    gan: [base.r_min, a, lo, hi],
    xa: [b, base.r_max, lo, hi],
    rialtrai: [a, b, lo, -g],
    riaphai: [a, b, g, hi],
  };
  const [r0, r1, a0, a1] = parts[id];
  return { ...base, r_min: r0, r_max: r1, angle_min_deg: a0, angle_max_deg: a1 };
}
