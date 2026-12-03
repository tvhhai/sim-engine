// Số liệu màn "Thống kê train": đọc results/train_stats.json (mỗi thí nghiệm một dòng, điểm chấm 774 seed chính thức).

export type TrainExperiment = {
  id: string;
  label: string;
  group: string;
  episodes?: number; // số ván phục hồi đã thêm (chỉ nhánh phục hồi / mốc gốc)
  dose?: boolean; // thuộc đường cong "càng nhiều ván phục hồi"
  ball: number | null;
  ball_near: number | null;
  ball_far: number | null;
  box: number | null;
  box_near: number | null;
  box_far: number | null;
};

export type TrainStats = {
  updated: string;
  n_seeds: number;
  near_total: number;
  far_total: number;
  baseline_id: string;
  noise_band: number; // chênh dưới ngưỡng này là nhiễu (ván)
  real_threshold: number; // chênh từ ngưỡng này mới coi là khác thật (ván)
  source: string;
  experiments: TrainExperiment[];
  pending: { id: string; label: string; status: string }[];
};

export type Verdict = "real-up" | "trend-up" | "noise" | "trend-down" | "real-down";

export function parseTrainStats(raw: unknown): TrainStats {
  const d = raw as Partial<TrainStats> | null;
  if (!d || !Array.isArray(d.experiments) || !d.experiments.length || !d.n_seeds)
    throw new Error("train_stats.json không đúng định dạng");
  const base = d.experiments.find((e) => e.id === d.baseline_id);
  if (!base) throw new Error(`Không có mốc gốc "${d.baseline_id}" trong train_stats.json`);
  return { pending: [], noise_band: 14, real_threshold: 28, near_total: 0, far_total: 0, ...d } as TrainStats;
}

export const percent = (value: number | null, total: number) =>
  value === null ? null : (100 * value) / total;

// Chênh so với mốc gốc, theo ván.
export const delta = (value: number | null, base: number | null) =>
  value === null || base === null ? null : value - base;

// Chênh dưới noise_band là nhiễu, từ real_threshold mới khác thật, ở giữa là xu hướng.
export function verdict(change: number, noiseBand: number, realThreshold: number): Verdict {
  const size = Math.abs(change);
  const up = change > 0;
  if (size >= realThreshold) return up ? "real-up" : "real-down";
  if (size >= noiseBand) return up ? "trend-up" : "trend-down";
  return "noise";
}

export const VERDICT_TEXT: Record<Verdict, string> = {
  "real-up": "tốt hơn rõ",
  "trend-up": "có xu hướng tốt hơn",
  noise: "trong nhiễu",
  "trend-down": "có xu hướng kém hơn",
  "real-down": "kém hơn rõ",
};

export type Kind = "ball" | "box";

export function rows(stats: TrainStats, kind: Kind) {
  const base = stats.experiments.find((e) => e.id === stats.baseline_id)![kind];
  return stats.experiments
    .filter((e) => e[kind] !== null)
    .map((e) => {
      const value = e[kind] as number;
      const change = delta(value, base) as number;
      return { exp: e, value, change, verdict: verdict(change, stats.noise_band, stats.real_threshold) };
    });
}

// Điểm của đường cong dữ liệu phục hồi: số ván phục hồi -> tỉ lệ đạt (%), theo thứ tự tăng dần.
export function doseCurve(stats: TrainStats, kind: Kind) {
  return stats.experiments
    .filter((e) => e.dose && e[kind] !== null && e.episodes !== undefined)
    .sort((a, b) => a.episodes! - b.episodes!)
    .map((e) => ({ episodes: e.episodes!, value: e[kind] as number, pct: (100 * (e[kind] as number)) / stats.n_seeds, id: e.id }));
}

// Trung bình các lần train cùng số ván phục hồi (ví dụ am360 và am360r đều 360 ván): đường cong đi qua điểm trung bình, từng lần train vẫn vẽ riêng.
export function doseMeans(stats: TrainStats, kind: Kind) {
  const groups = new Map<number, number[]>();
  for (const p of doseCurve(stats, kind)) groups.set(p.episodes, [...(groups.get(p.episodes) ?? []), p.pct]);
  return [...groups.entries()].map(([episodes, v]) => ({ episodes, pct: v.reduce((a, b) => a + b, 0) / v.length }));
}
