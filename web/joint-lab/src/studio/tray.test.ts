import { describe, expect, it } from "vitest";
import { DEFAULT_TRAY, bowlFixHint, bowlFootprintRadius, bowlGeoms, bowlInnerHalf, fitsBowl, parseBowl } from "./scene";

describe("hộp chữ nhật xám", () => {
  it("mặc định 12 x 10 x 6 cm, lòng hộp trừ tường 3 mm", () => {
    const tray = parseBowl({ shape: "box" });
    expect([tray.length, tray.width, tray.height]).toEqual([0.12, 0.1, 0.06]);
    const [hx, hy] = bowlInnerHalf(tray);
    expect(hx).toBeCloseTo(0.057);
    expect(hy).toBeCloseTo(0.047);
    expect(bowlFootprintRadius(tray)).toBeCloseTo(Math.hypot(0.12, 0.1) / 2);
  });
  it("dựng đáy + 4 tường, kẹp kích thước về giới hạn", () => {
    expect(bowlGeoms(DEFAULT_TRAY)).toHaveLength(5);
    expect(parseBowl({ shape: "box", length: 9 }).length).toBe(0.2);
  });
  it("kiểm tra vật vừa lòng hộp", () => {
    expect(fitsBowl([{ size: 0.05, type: "box" }], DEFAULT_TRAY)).toBe(true);
    expect(fitsBowl([{ size: 0.05, type: "box" }], { ...DEFAULT_TRAY, width: 0.06 })).toBe(false);
  });
  it("xếp hàng 2x2 vật 4 cm vừa, 5 vật thì không; thông báo nhắc dài/rộng chứ không nhắc bán kính", () => {
    const four = Array.from({ length: 4 }, () => ({ size: 0.04, type: "box" as const }));
    expect(fitsBowl(four, DEFAULT_TRAY)).toBe(true);
    expect(fitsBowl([...four, four[0]], DEFAULT_TRAY)).toBe(false);
    expect(bowlFixHint(DEFAULT_TRAY)).toContain("dài/rộng");
  });
});
