// Sơ đồ / biểu đồ trong hướng dẫn. Markdown giữ khối ```mermaid (đọc được trên GitHub); Studio đổi sang dữ liệu rồi vẽ bằng
// G6 (sơ đồ luồng) và G2 (biểu đồ số). File này chỉ có phần thuần (không DOM) để test được.

export type FlowNode = { id: string; label: string; classes: string[]; group?: string; tip?: string };
export type FlowEdge = { source: string; target: string; label?: string };
export type FlowGroup = { id: string; title: string; nodes: string[]; dir?: string };
export type FlowData = { direction: "LR" | "RL" | "TB" | "BT"; nodes: FlowNode[]; edges: FlowEdge[]; groups: FlowGroup[] };

export function diagramKind(code: string): "flow" | "xy" | "other" {
  const first = code.trim().split("\n")[0].trim();
  if (/^(flowchart|graph)\b/.test(first)) return "flow";
  if (/^xychart(-beta)?\b/.test(first)) return "xy";
  return "other";
}

// Chữ trong nút mermaid: bỏ thẻ <br/>, <b>, ký tự HTML thường gặp
export function cleanLabel(text: string) {
  return text
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/?[a-z][^>]*>/gi, "")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&#39;/g, "'")
    .trim();
}

// Đổi "db" của parser flowchart mermaid (getVertices / getEdges / getSubGraphs / getDirection) sang FlowData.
type MermaidFlowDb = {
  getVertices(): Map<string, { id: string; text?: string; classes?: string[] }> | Record<string, { id: string; text?: string; classes?: string[] }>;
  getEdges(): { start: string; end: string; text?: string }[];
  getSubGraphs(): { id: string; title?: string; nodes: string[]; dir?: string }[];
  getDirection(): string | undefined;
  getTooltip?(id: string): string | undefined;
};

export function flowFromDb(db: MermaidFlowDb): FlowData {
  const raw = db.getVertices();
  const vertices = raw instanceof Map ? [...raw.values()] : Object.values(raw);
  const groups = db
    .getSubGraphs()
    .map((g) => ({ id: g.id, title: cleanLabel(g.title || g.id), nodes: [...g.nodes], dir: g.dir?.toUpperCase().replace("TD", "TB") }));
  const groupIds = new Set(groups.map((g) => g.id));
  const parent = new Map<string, string>();
  for (const g of groups) for (const n of g.nodes) if (!groupIds.has(n)) parent.set(n, g.id);
  // Studio ưu tiên vẽ ngang (đỡ phải cuộn trang); sơ đồ dọc đổi sang LR. Sơ đồ "đường rắn" (nhóm xếp ngang) giữ TB.
  const raw0 = (db.getDirection() || "TB").toUpperCase().replace("TD", "TB");
  const all = db.getEdges().map((e) => ({ source: e.start, target: e.end, label: e.text ? cleanLabel(e.text) : undefined }));
  const inner = all.filter((e) => !groupIds.has(e.source) && !groupIds.has(e.target));
  // Cạnh nối hai nhóm (r1 --> r2): nối ô cuối của nhóm trước với ô đầu của nhóm sau để luồng không bị đứt
  const ends = (g: string) => {
    const members = groups.find((x) => x.id === g)!.nodes.filter((n) => !groupIds.has(n));
    const local = inner.filter((e) => members.includes(e.source) && members.includes(e.target));
    return {
      head: members.find((n) => !local.some((e) => e.target === n)) ?? members[0],
      tail: members.find((n) => !local.some((e) => e.source === n)) ?? members[members.length - 1],
    };
  };
  const edges = all.flatMap((e) => {
    if (!groupIds.has(e.source) && !groupIds.has(e.target)) return [e];
    const source = groupIds.has(e.source) ? ends(e.source).tail : e.source;
    const target = groupIds.has(e.target) ? ends(e.target).head : e.target;
    return source && target ? [{ ...e, source, target }] : [];
  }).filter((e, i, list) => list.findIndex((o) => o.source === e.source && o.target === e.target) === i);
  const snakeRows = groups.length > 0 && groups.every((g) => g.dir === "LR" || g.dir === "RL");
  const dir = raw0 === "TB" || raw0 === "BT" ? (snakeRows ? "TB" : "LR") : raw0;
  return {
    direction: (["LR", "RL", "TB", "BT"].includes(dir) ? dir : "LR") as FlowData["direction"],
    nodes: vertices
      .filter((v) => !groupIds.has(v.id))
      .map((v) => {
        // Giải thích thêm khi rê chuột: cú pháp mermaid `click id call x() "giải thích"` (GitHub cũng hiện tooltip này)
        const tip = db.getTooltip?.(v.id);
        return { id: v.id, label: cleanLabel(v.text || v.id), classes: v.classes ?? [], group: parent.get(v.id), ...(tip ? { tip: cleanLabel(tip) } : {}) };
      }),
    edges,
    groups,
  };
}

// Nghĩa và màu của các lớp (classDef) dùng trong docs. Màu nền / viền riêng cho theme sáng và tối để chữ luôn đủ tương phản.
export const CLASS_META: Record<string, { label: string; light: [string, string]; dark: [string, string] }> = {
  sim: { label: "Giả lập / code", light: ["#e7f0ff", "#4c6ef5"], dark: ["#1c2a4d", "#748ffc"] },
  data: { label: "Dữ liệu", light: ["#fff4e6", "#f08c00"], dark: ["#3d2a12", "#ffa94d"] },
  cloud: { label: "Train trên Colab", light: ["#f3f0ff", "#7950f2"], dark: ["#2b2350", "#9775fa"] },
  ok: { label: "Kết quả / mốc kiểm tra", light: ["#ebfbee", "#2f9e44"], dark: ["#173823", "#51cf66"] },
  real: { label: "Robot thật", light: ["#fff0f6", "#d6336c"], dark: ["#40192b", "#f06595"] },
  tool: { label: "Công cụ", light: ["#e3fafc", "#1098ad"], dark: ["#0f3338", "#3bc9db"] },
  default: { label: "Khác", light: ["#f1f3f5", "#868e96"], dark: ["#2c2e33", "#909296"] },
};
export const HIGHLIGHT = { label: "File / bước chính", light: "#e03131", dark: "#ff6b6b" };

export function nodeColors(classes: string[], dark: boolean) {
  const key = classes.find((c) => c in CLASS_META) ?? "default";
  const [fill, stroke] = CLASS_META[key][dark ? "dark" : "light"];
  const hl = classes.includes("hl");
  return { fill, stroke: hl ? HIGHLIGHT[dark ? "dark" : "light"] : stroke, lineWidth: hl ? 3 : 1.5, text: dark ? "#e9ecef" : "#212529", key, hl };
}

// Bố cục "đường rắn": sơ đồ TB mà mọi nhóm đều xếp ngang (direction LR / RL) — mỗi nhóm một hàng, đúng hướng tác giả
// ghi. Dagre không hỗ trợ hướng riêng từng nhóm nên tự đặt toạ độ. Trả về null nếu sơ đồ không thuộc dạng này.
export function snakeLayout(flow: FlowData, size: (id: string) => [number, number], gapX = 36, gapY = 64) {
  if (flow.direction !== "TB" || !flow.groups.length) return null;
  if (!flow.groups.every((g) => g.dir === "LR" || g.dir === "RL")) return null;
  if (flow.nodes.some((n) => !n.group)) return null;
  const colW = Math.max(...flow.nodes.map((n) => size(n.id)[0])) + gapX;
  const pos = new Map<string, [number, number]>();
  let y = 0;
  for (const g of flow.groups) {
    // thứ tự trong hàng theo chuỗi cạnh nội bộ
    const members = flow.nodes.filter((n) => n.group === g.id).map((n) => n.id);
    const next = new Map(flow.edges.filter((e) => members.includes(e.source) && members.includes(e.target)).map((e) => [e.source, e.target]));
    let cur = members.find((m) => ![...next.values()].includes(m)) ?? members[0];
    const order: string[] = [];
    while (cur && !order.includes(cur)) {
      order.push(cur);
      cur = next.get(cur)!;
    }
    for (const m of members) if (!order.includes(m)) order.push(m);
    const rowH = Math.max(...order.map((id) => size(id)[1]));
    order.forEach((id, i) => pos.set(id, [(g.dir === "RL" ? order.length - 1 - i : i) * colW, y + rowH / 2]));
    y += rowH + gapY;
  }
  return pos;
}

export type XYSeries = { name: string; kind: "line" | "bar"; values: number[] };
export type XYChart = { title: string; xLabel: string; x: (string | number)[]; yLabel: string; yRange?: [number, number]; series: XYSeries[] };

// Phân tích xychart-beta của mermaid. Tên đường (mermaid không có) đọc từ dòng chú thích "%% series: tên 1 | tên 2".
export function parseXYChart(code: string): XYChart {
  const out: XYChart = { title: "", xLabel: "", x: [], yLabel: "", series: [] };
  let names: string[] = [];
  const list = (s: string) =>
    s
      .split(",")
      .map((v) => v.trim().replace(/^"|"$/g, ""))
      .filter(Boolean);
  for (const raw of code.split("\n")) {
    const line = raw.trim();
    let m: RegExpExecArray | null;
    if ((m = /^%%\s*series:\s*(.+)$/.exec(line))) names = m[1].split("|").map((s) => s.trim());
    else if ((m = /^title\s+"(.*)"$/.exec(line))) out.title = m[1];
    else if ((m = /^x-axis\s+(?:"([^"]*)"\s*)?\[(.*)\]$/.exec(line))) {
      out.xLabel = m[1] ?? "";
      out.x = list(m[2]).map((v) => (Number.isFinite(Number(v)) ? Number(v) : v));
    } else if ((m = /^y-axis\s+(?:"([^"]*)"\s*)?(?:(-?[\d.]+)\s*-->\s*(-?[\d.]+))?$/.exec(line))) {
      out.yLabel = m[1] ?? "";
      if (m[2] !== undefined) out.yRange = [Number(m[2]), Number(m[3])];
    } else if ((m = /^(line|bar)\s+(?:"([^"]*)"\s*)?\[(.*)\]$/.exec(line))) {
      const i = out.series.length;
      out.series.push({ kind: m[1] as "line" | "bar", name: m[2] ?? names[i] ?? `Dãy ${i + 1}`, values: list(m[3]).map(Number) });
    }
  }
  return out;
}

// Dữ liệu dạng dài cho G2: một dòng mỗi điểm
export function xyRows(chart: XYChart) {
  return chart.series.flatMap((s) => s.values.map((y, i) => ({ x: chart.x[i] ?? i, y, series: s.name, kind: s.kind })));
}
