import { useEffect, useMemo, useRef, useState } from "react";
import { ActionIcon, Group, Text, Tooltip } from "@mantine/core";
import { Maximize, Minus, Plus, RotateCcw } from "lucide-react";
import type { Graph } from "@antv/g6";
import { HIGHLIGHT, nodeColors, snakeLayout } from "../studio/diagram";
import type { FlowData } from "../studio/diagram";

const FONT = 13;
const LINE = 18;
const MAX_H = 560;
const MIN_ZOOM = 0.8;

// Đo bề rộng chữ thật để nút vừa nhãn (thay vì đoán theo số ký tự)
let measureCtx: CanvasRenderingContext2D | null = null;
function textWidth(text: string) {
  measureCtx ??= document.createElement("canvas").getContext("2d");
  if (!measureCtx) return text.length * 7.5;
  measureCtx.font = `${FONT}px Inter, system-ui, sans-serif`;
  return measureCtx.measureText(text).width;
}
function nodeSize(label: string): [number, number] {
  const lines = label.split("\n");
  return [Math.ceil(Math.max(...lines.map(textWidth))) + 28, lines.length * LINE + 18];
}
const escapeHtml = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

// Sơ đồ luồng vẽ bằng G6: tự xếp (dagre), kéo để di chuyển, cuộn chuột để phóng to / thu nhỏ, rê chuột làm nổi ô và cạnh nối.
// Tooltip chỉ có ở ô tác giả viết giải thích (mermaid `click id call x() "..."`), không lặp lại chữ trên ô.
export function FlowGraph({ flow, dark }: { flow: FlowData; dark: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const graphRef = useRef<Graph | null>(null);
  const resetRef = useRef<(() => Promise<void>) | null>(null);
  const [error, setError] = useState("");
  const [height, setHeight] = useState(flow.direction === "LR" || flow.direction === "RL" ? 200 : 380);

  // Nghĩa từng màu khác nhau giữa các sơ đồ: dòng "Chú thích màu" trong docs ghi; ở đây chỉ chú thích viền đỏ
  const hasHighlight = useMemo(() => flow.nodes.some((n) => n.classes.includes("hl")), [flow]);
  const hasTipsUi = useMemo(() => flow.nodes.some((n) => n.tip), [flow]);

  useEffect(() => {
    let alive = true;
    const el = host.current;
    if (!el) return;
    const tipOf = new Map(flow.nodes.filter((n) => n.tip).map((n) => [n.id, n.tip!]));
    const hasTips = tipOf.size > 0;
    const labelOf = new Map(flow.nodes.map((n) => [n.id, n.label]));
    const snake = snakeLayout(flow, (id) => nodeSize((labelOf.get(id) ?? id) + (tipOf.has(id) ? "  ⓘ" : "")));
    import("@antv/g6")
      .then(async ({ Graph }) => {
        if (!alive) return;
        const graph = new Graph({
          container: el,
          autoFit: "view",
          padding: 16,
          theme: dark ? "dark" : "light",
          background: "transparent",
          animation: false,
          data: {
            nodes: flow.nodes.map((n) => {
              const p = snake?.get(n.id);
              return { id: n.id, combo: n.group, data: { label: n.label, classes: n.classes }, ...(p ? { style: { x: p[0], y: p[1] } } : {}) };
            }),
            edges: flow.edges.map((e, i) => ({ id: `e${i}`, source: e.source, target: e.target, data: { label: e.label } })),
            combos: flow.groups.map((g) => ({ id: g.id, data: { title: g.title } })),
          },
          node: {
            type: "rect",
            style: (d) => {
              const label = String(d.data?.label ?? d.id) + (tipOf.has(String(d.id)) ? "  ⓘ" : "");
              const c = nodeColors((d.data?.classes as string[]) ?? [], dark);
              return {
                size: nodeSize(label),
                radius: 8,
                fill: c.fill,
                stroke: c.stroke,
                lineWidth: c.lineWidth,
                labelText: label,
                labelPlacement: "center",
                labelFill: c.text,
                labelFontSize: FONT,
                labelLineHeight: LINE,
                labelFontWeight: c.hl ? 600 : 400,
                cursor: "default",
              };
            },
            // Không làm mờ các ô khác khi hover: trước đây ô không kề bị giảm còn 35% nên cả sơ đồ trông tối sầm
            state: { active: { lineWidth: 3, halo: false } },
          },
          edge: {
            type: "polyline",
            style: (d) => ({
              stroke: dark ? "#7d8e9a" : "#868e96",
              lineWidth: 1.5,
              endArrow: true,
              radius: 6,
              router: { type: "orth" },
              labelText: (d.data?.label as string) || undefined,
              labelFill: dark ? "#ced4da" : "#495057",
              labelBackground: true,
              labelBackgroundFill: dark ? "#182026" : "#ffffff",
              labelFontSize: 12,
            }),
            state: { active: { stroke: dark ? "#74c0fc" : "#1c7ed6", lineWidth: 2.5 } },
          },
          combo: {
            type: "rect",
            style: (d) => ({
              radius: 10,
              padding: 14,
              fill: dark ? "#1c252c" : "#f8f9fa",
              fillOpacity: 0.7,
              stroke: dark ? "#34424c" : "#ced4da",
              lineDash: [4, 4],
              labelText: String(d.data?.title ?? ""),
              labelPlacement: "top",
              labelFill: dark ? "#ced4da" : "#495057",
              labelFontSize: 12,
              labelFontWeight: 600,
            }),
          },
          layout: snake
            ? undefined
            : {
            type: "antv-dagre",
            rankdir: flow.direction,
            nodesep: 22,
            ranksep: 42,
            sortByCombo: true,
          },
          behaviors: [
            "drag-canvas",
            // Mỗi nấc cuộn đổi tỉ lệ ít (mặc định G6 đổi nhanh, cuộn nhẹ đã thu nhỏ xíu)
            { type: "zoom-canvas", sensitivity: 0.25, animation: false },
            { type: "hover-activate", degree: 1, state: "active" },
          ],
          plugins: hasTips
            ? [
                {
                  type: "tooltip",
                  trigger: "hover",
                  enable: (e: { targetType?: string; target?: { id?: string } }) =>
                    e.targetType === "node" && !!tipOf.get(String(e.target?.id)),
                  getContent: (_e: unknown, items: { id: string }[]) => {
                    const id = items[0]?.id;
                    return Promise.resolve(
                      `<div class="g6-tip"><b>${escapeHtml((labelOf.get(id) ?? "").replace(/\n/g, " "))}</b><div>${escapeHtml(tipOf.get(id) ?? "")}</div></div>`,
                    );
                  },
                },
              ]
            : [],
        });
        graphRef.current = graph;
        await graph.render();
        if (!alive) return;
        // Cỡ chữ không nhỏ hơn MIN_ZOOM cỡ gốc. Khung cao theo nội dung (tối đa MAX_H); sơ đồ rộng hơn khung thì kéo ngang để xem.
        const { min, max } = graph.getCanvas().getBounds();
        const contentW = max[0] - min[0] + 32,
          contentH = max[1] - min[1] + 32;
        const zoom = Math.max(MIN_ZOOM, Math.min(1, el.clientWidth / contentW, MAX_H / contentH));
        const want = Math.min(MAX_H, Math.max(120, Math.ceil(contentH * zoom)));
        setHeight(want);
        graph.resize(el.clientWidth, want);
        // Vị trí ban đầu: vừa khung nếu đọc được ở cỡ đủ lớn, không thì giữ cỡ chữ và canh mép trái (đọc từ đầu luồng).
        // Lưu lại để nút "Về vị trí ban đầu" dựng lại đúng khung nhìn này.
        const initial = async () => {
          if (contentW * zoom <= el.clientWidth) await graph.fitView({ when: "always", direction: "both" });
          else {
            await graph.zoomTo(zoom, false);
            await graph.fitCenter(false);
            const left = graph.getViewportByCanvas([min[0], 0])[0];
            await graph.translateBy([16 - left, 0], false);
          }
        };
        resetRef.current = initial;
        await initial();
      })
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
      graphRef.current?.destroy();
      graphRef.current = null;
    };
  }, [flow, dark]);

  const zoom = (k: number) => void graphRef.current?.zoomBy(k, { duration: 150 });
  const reset = () => void resetRef.current?.();
  if (error)
    return (
      <Text c="red" size="sm">
        Không vẽ được sơ đồ: {error}
      </Text>
    );
  return (
    <figure className="doc-graph">
      <div className="doc-graph-canvas" ref={host} style={{ height }} />
      <Group className="doc-graph-tools" gap={4}>
        <Tooltip label="Về vị trí ban đầu">
          <ActionIcon variant="default" size="sm" aria-label="Về vị trí ban đầu" onClick={reset}>
            <RotateCcw size={14} />
          </ActionIcon>
        </Tooltip>
        <Tooltip label="Vừa khung (thấy cả sơ đồ)">
          <ActionIcon variant="default" size="sm" aria-label="Vừa khung" onClick={() => void graphRef.current?.fitView()}>
            <Maximize size={14} />
          </ActionIcon>
        </Tooltip>
        <Tooltip label="Phóng to (hoặc cuộn chuột)">
          <ActionIcon variant="default" size="sm" aria-label="Phóng to" onClick={() => zoom(1.15)}>
            <Plus size={14} />
          </ActionIcon>
        </Tooltip>
        <Tooltip label="Thu nhỏ">
          <ActionIcon variant="default" size="sm" aria-label="Thu nhỏ" onClick={() => zoom(1 / 1.15)}>
            <Minus size={14} />
          </ActionIcon>
        </Tooltip>
      </Group>
      <figcaption className="doc-legend">
        {hasHighlight && (
          <span className="doc-legend-item">
            <i className="doc-legend-hl" style={{ borderColor: HIGHLIGHT[dark ? "dark" : "light"] }} />
            {HIGHLIGHT.label}
          </span>
        )}
        <span>
          Kéo để xem phần bị khuất · cuộn chuột để phóng to / thu nhỏ
          {hasTipsUi && " · ô có dấu ⓘ: rê chuột để xem giải thích"}
        </span>
      </figcaption>
    </figure>
  );
}
