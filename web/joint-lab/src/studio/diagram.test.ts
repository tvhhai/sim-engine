import { describe, expect, it } from "vitest";
import { cleanLabel, diagramKind, flowFromDb, nodeColors, parseXYChart, snakeLayout, xyRows } from "./diagram";

describe("diagramKind", () => {
  it("detects flowcharts and xy charts", () => {
    expect(diagramKind("flowchart LR\n a-->b")).toBe("flow");
    expect(diagramKind("graph TD\n a-->b")).toBe("flow");
    expect(diagramKind("xychart-beta\n line [1]")).toBe("xy");
    expect(diagramKind("sequenceDiagram")).toBe("other");
  });
});

describe("flowFromDb", () => {
  const db = {
    getVertices: () =>
      new Map([
        ["p0", { id: "p0", text: "0  Nhấc lên", classes: ["sim"] }],
        ["p4", { id: "p4", text: "4  ĐÓNG kẹp<br/>(chờ 30 bước)", classes: ["data", "hl"] }],
        ["x", { id: "x", text: "ngoài nhóm", classes: [] }],
      ]),
    getEdges: () => [
      { start: "p0", end: "p4", text: "" },
      { start: "r1", end: "r2", text: "" },
      { start: "p4", end: "x", text: "xong" },
    ],
    getSubGraphs: () => [
      { id: "r1", title: "Tới và kẹp hộp", nodes: ["p0"] },
      { id: "r2", title: "Mang hộp", nodes: ["p4"] },
    ],
    getDirection: () => "TD",
    getTooltip: (id: string) => (id === "p4" ? "Chờ <b>30</b> bước" : undefined),
  };
  it("maps nodes, groups, labels and drops group-to-group edges", () => {
    const flow = flowFromDb(db);
    expect(flow.direction).toBe("LR");   // sơ đồ dọc vẽ ngang trong Studio
    expect(flow.nodes.find((n) => n.id === "p4")).toMatchObject({ label: "4  ĐÓNG kẹp\n(chờ 30 bước)", group: "r2" });
    expect(flow.nodes.find((n) => n.id === "x")?.group).toBeUndefined();
    expect(flow.nodes.find((n) => n.id === "p4")?.tip).toBe("Chờ 30 bước");
    expect(flow.nodes.find((n) => n.id === "p0")?.tip).toBeUndefined();
    expect(flow.edges).toEqual([
      { source: "p0", target: "p4", label: undefined },
      { source: "p4", target: "x", label: "xong" },
    ]);
  });
});

describe("snakeLayout", () => {
  it("puts each group on its own row, RL rows reversed", () => {
    const flow = {
      direction: "TB" as const,
      nodes: ["a", "b", "c", "d"].map((id, i) => ({ id, label: id, classes: [], group: i < 2 ? "r1" : "r2" })),
      edges: [
        { source: "a", target: "b" },
        { source: "b", target: "c" },
        { source: "c", target: "d" },
      ],
      groups: [
        { id: "r1", title: "", nodes: ["a", "b"], dir: "LR" },
        { id: "r2", title: "", nodes: ["c", "d"], dir: "RL" },
      ],
    };
    const pos = snakeLayout(flow, () => [100, 40])!;
    expect(pos.get("a")![0]).toBeLessThan(pos.get("b")![0]);
    expect(pos.get("c")![0]).toBeGreaterThan(pos.get("d")![0]);
    expect(pos.get("c")![1]).toBeGreaterThan(pos.get("a")![1]);
    expect(snakeLayout({ ...flow, groups: flow.groups.map((g) => ({ ...g, dir: undefined })) }, () => [1, 1])).toBeNull();
  });
});

describe("nodeColors", () => {
  it("uses theme colors and highlights", () => {
    const light = nodeColors(["data", "hl"], false);
    const dark = nodeColors(["data"], true);
    expect(light).toMatchObject({ key: "data", hl: true, lineWidth: 3 });
    expect(dark.fill).not.toBe(light.fill);
    expect(nodeColors(["unknown"], false).key).toBe("default");
  });
});

describe("parseXYChart", () => {
  const code = `xychart-beta
  title "Quãng đã đi"
  %% series: minimum-jerk | làm mượt hàm mũ
  x-axis "bước" [0, 1, 2]
  y-axis "quãng" 0 --> 1
  line [0, 0.5, 1]
  line [0, 0.75, 1]
  bar "vận tốc" [0, 1.8, 0]`;
  it("reads title, axes, ranges and named series", () => {
    const c = parseXYChart(code);
    expect(c).toMatchObject({ title: "Quãng đã đi", xLabel: "bước", yLabel: "quãng", yRange: [0, 1], x: [0, 1, 2] });
    expect(c.series.map((s) => [s.name, s.kind])).toEqual([
      ["minimum-jerk", "line"],
      ["làm mượt hàm mũ", "line"],
      ["vận tốc", "bar"],
    ]);
    expect(xyRows(c)).toHaveLength(9);
  });
  it("cleans html in labels", () => {
    expect(cleanLabel("a<br/>b &amp; <b>c</b>")).toBe("a\nb & c");
  });
});
