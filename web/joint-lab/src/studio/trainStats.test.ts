import { describe, expect, it } from "vitest";
import { delta, doseCurve, doseMeans, parseTrainStats, percent, rows, verdict } from "./trainStats";

const exp = (id: string, ball: number | null, box: number | null, extra = {}) => ({
  id,
  label: id,
  group: "g",
  ball,
  ball_near: null,
  ball_far: null,
  box,
  box_near: null,
  box_far: null,
  ...extra,
});
const stats = parseTrainStats({
  updated: "2026-12-03",
  n_seeds: 774,
  baseline_id: "base",
  source: "x",
  experiments: [
    exp("base", 434, 652, { episodes: 0, dose: true }),
    exp("a17a", 448, null),
    exp("rec", 492, 658, { episodes: 180, dose: true }),
    exp("am360", 515, 678, { episodes: 360, dose: true }),
  ],
});

describe("train stats helpers", () => {
  it("classifies a change against the noise band and the real threshold", () => {
    expect(verdict(5, 14, 28)).toBe("noise");
    expect(verdict(-13, 14, 28)).toBe("noise");
    expect(verdict(23, 14, 28)).toBe("trend-up");
    expect(verdict(-20, 14, 28)).toBe("trend-down");
    expect(verdict(81, 14, 28)).toBe("real-up");
    expect(verdict(-30, 14, 28)).toBe("real-down");
  });

  it("computes percentages and deltas, tolerating missing values", () => {
    expect(percent(515, 774)).toBeCloseTo(66.5, 1);
    expect(percent(null, 774)).toBeNull();
    expect(delta(515, 434)).toBe(81);
    expect(delta(null, 434)).toBeNull();
  });

  it("lists only experiments that have the chosen kind, with delta to baseline", () => {
    expect(rows(stats, "box").map((r) => r.exp.id)).toEqual(["base", "rec", "am360"]);
    const ball = rows(stats, "ball");
    expect(ball.find((r) => r.exp.id === "a17a")).toMatchObject({ change: 14, verdict: "trend-up" });
    expect(ball.find((r) => r.exp.id === "am360")).toMatchObject({ change: 81, verdict: "real-up" });
  });

  it("builds the recovery-episodes curve in increasing order", () => {
    expect(doseCurve(stats, "ball").map((p) => [p.episodes, p.value])).toEqual([[0, 434], [180, 492], [360, 515]]);
  });

  it("averages repeated trainings at the same number of recovery episodes", () => {
    const s2 = parseTrainStats({
      n_seeds: 100,
      baseline_id: "base",
      experiments: [
        exp("base", 50, 80, { episodes: 0, dose: true }),
        exp("a", 60, null, { episodes: 360, dose: true }),
        exp("b", 40, null, { episodes: 360, dose: true }),
      ],
    });
    expect(doseMeans(s2, "ball")).toEqual([{ episodes: 0, pct: 50 }, { episodes: 360, pct: 50 }]);
  });

  it("rejects data without the baseline experiment", () => {
    expect(() => parseTrainStats({ n_seeds: 774, baseline_id: "nope", experiments: [exp("a", 1, 1)] })).toThrow();
    expect(() => parseTrainStats(null)).toThrow();
  });
});
