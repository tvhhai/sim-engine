import { useEffect, useRef, useState } from "react";
import { Text } from "@mantine/core";
import type { Chart } from "@antv/g2";
import { xyRows } from "../studio/diagram";
import type { XYChart } from "../studio/diagram";

// Biểu đồ số vẽ bằng G2: rê chuột có đường gióng + tooltip mọi dãy cùng x; bấm chú giải để ẩn / hiện từng dãy.
export function XYChartView({ chart, dark }: { chart: XYChart; dark: boolean }) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true,
      instance: Chart | null = null;
    const el = host.current;
    if (!el) return;
    import("@antv/g2")
      .then(async ({ Chart }) => {
        if (!alive) return;
        const hasBar = chart.series.some((s) => s.kind === "bar");
        const rows = xyRows(chart).map((r) => ({ ...r, x: hasBar ? String(r.x) : Number(r.x) }));
        const ink = dark ? "#ced4da" : "#495057";
        instance = new Chart({ container: el, autoFit: true, height: 300, theme: dark ? "classicDark" : "classic" });
        const encode = { x: "x", y: "y", color: "series" };
        const children = [
          ...(hasBar ? [{ type: "interval", data: rows.filter((r) => r.kind === "bar"), encode, style: { radiusTopLeft: 3, radiusTopRight: 3 } }] : []),
          { type: "line", data: rows.filter((r) => r.kind === "line"), encode: { ...encode, shape: "smooth" }, style: { lineWidth: 2.5 } },
          { type: "point", data: rows.filter((r) => r.kind === "line"), encode: { ...encode, shape: "circle" }, style: { r: 3 }, tooltip: false },
        ];
        instance.options({
          type: "view",
          autoFit: true,
          title: { title: chart.title, titleFill: ink, titleFontSize: 14 },
          theme: { view: { viewFill: "transparent" } },
          scale: {
            ...(chart.yRange ? { y: { domain: chart.yRange, nice: true } } : {}),
            color: { range: dark ? ["#74c0fc", "#ffa94d", "#63e6be"] : ["#1c7ed6", "#e8590c", "#0ca678"] },
          },
          axis: {
            x: { title: chart.xLabel, titleFill: ink, labelFill: ink },
            y: { title: chart.yLabel, titleFill: ink, labelFill: ink, grid: true },
          },
          legend: { color: { position: "top", itemLabelFill: ink, layout: { justifyContent: "center" } } },
          interaction: { tooltip: { crosshairs: true, shared: true } },
          children,
        } as never);
        await instance.render();
      })
      .catch((e: Error) => alive && setError(e.message));
    return () => {
      alive = false;
      instance?.destroy();
    };
  }, [chart, dark]);
  if (error)
    return (
      <Text c="red" size="sm">
        Không vẽ được biểu đồ: {error}
      </Text>
    );
  return <div className="doc-chart" ref={host} role="img" aria-label={chart.title} />;
}
