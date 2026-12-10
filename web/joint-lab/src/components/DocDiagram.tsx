import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { Code, Loader, Text } from "@mantine/core";
import { diagramKind, flowFromDb, parseXYChart } from "../studio/diagram";
import type { FlowData } from "../studio/diagram";
import { MermaidDiagram } from "./MermaidDiagram";

const FlowGraph = lazy(() => import("./FlowGraph").then((m) => ({ default: m.FlowGraph })));
const XYChartView = lazy(() => import("./XYChartView").then((m) => ({ default: m.XYChartView })));

// Khối ```mermaid trong hướng dẫn: sơ đồ luồng -> G6, xychart -> G2, loại khác giữ mermaid.
// Mermaid vẫn dùng để PHÂN TÍCH cú pháp sơ đồ luồng (không tự viết parser), chỉ phần vẽ đổi sang G6.
export function DocDiagram({ code, dark }: { code: string; dark: boolean }) {
  const kind = diagramKind(code);
  const xy = useMemo(() => (kind === "xy" ? parseXYChart(code) : null), [kind, code]);
  const [flow, setFlow] = useState<FlowData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (kind !== "flow") return;
    let alive = true;
    import("mermaid")
      .then(async ({ default: mermaid }) => {
        mermaid.initialize({ startOnLoad: false, securityLevel: "strict" });
        const diagram = await mermaid.mermaidAPI.getDiagramFromText(code);
        if (alive) setFlow(flowFromDb(diagram.db as never));
      })
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [kind, code]);

  if (kind === "other") return <MermaidDiagram code={code} dark={dark} />;
  if (error)
    return (
      <>
        <Text c="red" size="sm">
          Không đọc được sơ đồ: {error}
        </Text>
        <Code block>{code}</Code>
      </>
    );
  const loader = <Loader size="sm" />;
  if (xy && xy.series.length)
    return (
      <Suspense fallback={loader}>
        <XYChartView chart={xy} dark={dark} />
      </Suspense>
    );
  if (kind === "xy") return <MermaidDiagram code={code} dark={dark} />;
  if (!flow) return loader;
  return (
    <Suspense fallback={loader}>
      <FlowGraph flow={flow} dark={dark} />
    </Suspense>
  );
}
