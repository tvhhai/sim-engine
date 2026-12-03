import { useEffect, useMemo, useState } from "react";
import { Alert, Badge, Group, Loader, SimpleGrid, Table, Text } from "@mantine/core";
import { Panel } from "../components/Panel";
import {
  VERDICT_TEXT,
  doseCurve,
  doseMeans,
  parseTrainStats,
  percent,
  rows,
} from "../studio/trainStats";
import type { Kind, TrainStats, Verdict } from "../studio/trainStats";

const KIND_LABEL: Record<Kind, string> = { ball: "Bóng 4 cm", box: "Hộp" };
const KIND_COLOR: Record<Kind, string> = { ball: "var(--mantine-color-blue-5)", box: "var(--mantine-color-orange-5)" };
const VERDICT_COLOR: Record<Verdict, string> = {
  "real-up": "teal",
  "trend-up": "lime",
  noise: "gray",
  "trend-down": "yellow",
  "real-down": "red",
};
const signed = (n: number) => (n > 0 ? `+${n}` : String(n));
const fmtPct = (v: number | null) => (v === null ? "—" : `${v.toFixed(1).replace(".", ",")} %`);

// Biểu đồ chấm: mỗi thí nghiệm một hàng, vị trí ngang = số ván đạt trên 774 seed. Trục không bắt đầu từ 0 (chỉ để thấy chênh);
// vùng xám quanh mốc gốc là nhiễu (±noise_band ván), đường nét đứt là ngưỡng khác thật (±real_threshold).
function DotPlot({ stats, kind }: { stats: TrainStats; kind: Kind }) {
  const data = rows(stats, kind);
  const base = data.find((r) => r.exp.id === stats.baseline_id)!.value;
  const lo = Math.min(...data.map((r) => r.value), base - stats.real_threshold) - 12;
  const hi = Math.max(...data.map((r) => r.value), base + stats.real_threshold) + 12;
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const span = (a: number, b: number) => ({ left: at(a), width: `${((b - a) / (hi - lo)) * 100}%` });
  const ticks = [lo, (lo + hi) / 2, hi].map(Math.round);
  return (
    <div className="ts-plot" role="img" aria-label={`Điểm ${KIND_LABEL[kind]} trên ${stats.n_seeds} seed của từng thí nghiệm`}>
      {data.map((r) => (
        <div className="ts-row" key={r.exp.id}>
          <Text size="sm" className="ts-label" title={r.exp.label}>
            {r.exp.label}
          </Text>
          <div className="ts-track">
            <div className="ts-band" style={span(base - stats.noise_band, base + stats.noise_band)} />
            <div className="ts-line" style={{ left: at(base - stats.real_threshold) }} />
            <div className="ts-line" style={{ left: at(base + stats.real_threshold) }} />
            <div className="ts-base" style={{ left: at(base) }} />
            <div
              className="ts-stem"
              style={{ ...span(Math.min(base, r.value), Math.max(base, r.value)), background: KIND_COLOR[kind] }}
            />
            <div className="ts-dot" style={{ left: at(r.value), background: KIND_COLOR[kind] }} />
          </div>
          <div className="ts-value">
            <Text size="sm" fw={600}>
              {r.value}
              <Text span size="xs" c="dimmed">
                {" "}
                ({fmtPct(percent(r.value, stats.n_seeds))})
              </Text>
            </Text>
            {r.exp.id !== stats.baseline_id && (
              <Badge size="xs" variant="light" color={VERDICT_COLOR[r.verdict]} title={VERDICT_TEXT[r.verdict]}>
                {signed(r.change)} ván
              </Badge>
            )}
          </div>
        </div>
      ))}
      <div className="ts-row ts-axis">
        <span />
        <div className="ts-track ts-ticks">
          {ticks.map((t) => (
            <span key={t} style={{ left: at(t) }}>
              {t}
            </span>
          ))}
        </div>
        <span />
      </div>
    </div>
  );
}

// Đường cong: càng nhiều ván phục hồi thì tỉ lệ đạt thế nào. Điểm rỗng ở mốc đang chạy (chưa có số).
function DoseCurve({ stats }: { stats: TrainStats }) {
  const W = 420, H = 230, L = 44, R = 18, T = 16, B = 38;
  const curves = (["ball", "box"] as Kind[]).map((k) => ({ kind: k, points: doseCurve(stats, k), means: doseMeans(stats, k) }));
  const pendingEpisodes = stats.pending.map((p) => /(\d+) ván/.exec(p.label)?.[1]).filter(Boolean).map(Number);
  const maxX = Math.max(...curves.flatMap((c) => c.points.map((p) => p.episodes)), ...pendingEpisodes, 1);
  const ys = curves.flatMap((c) => c.points.map((p) => p.pct));
  const yLo = Math.floor((Math.min(...ys) - 4) / 5) * 5, yHi = Math.ceil((Math.max(...ys) + 4) / 5) * 5;
  const x = (v: number) => L + (v / maxX) * (W - L - R);
  const y = (v: number) => T + (1 - (v - yLo) / (yHi - yLo)) * (H - T - B);
  const yTicks = Array.from({ length: Math.floor((yHi - yLo) / 5) + 1 }, (_, i) => yLo + i * 5);
  return (
    <svg className="ts-curve" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Tỉ lệ đạt theo số ván phục hồi">
      {yTicks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="ts-grid" />
          <text x={L - 6} y={y(t) + 4} textAnchor="end" className="ts-tick">{t}%</text>
        </g>
      ))}
      {[...new Set([...curves.flatMap((c) => c.points.map((p) => p.episodes)), ...pendingEpisodes])].map((e) => (
        <text key={e} x={x(e)} y={H - 18} textAnchor="middle" className="ts-tick">{e}</text>
      ))}
      <text x={(L + W - R) / 2} y={H - 3} textAnchor="middle" className="ts-tick">số ván phục hồi đã thêm</text>
      {pendingEpisodes.map((e) => (
        <line key={e} x1={x(e)} x2={x(e)} y1={T} y2={H - B} className="ts-pending" />
      ))}
      {curves.map(({ kind, points, means }) => (
        <g key={kind} style={{ color: KIND_COLOR[kind] }}>
          <polyline fill="none" stroke="currentColor" strokeWidth={2} points={means.map((p) => `${x(p.episodes)},${y(p.pct)}`).join(" ")} />
          {points.map((p) => (
            <g key={p.id}>
              <circle cx={x(p.episodes)} cy={y(p.pct)} r={4} fill="currentColor" />
              <text x={x(p.episodes)} y={y(p.pct) - 9} textAnchor="middle" className="ts-pt">{p.pct.toFixed(1).replace(".", ",")}</text>
            </g>
          ))}
        </g>
      ))}
    </svg>
  );
}

export default function TrainStatsScreen() {
  const [stats, setStats] = useState<TrainStats | null>(null),
    [failure, setFailure] = useState("");
  useEffect(() => {
    fetch("/studio/train-stats")
      .then((r) => {
        if (!r.ok) throw new Error(`Máy chủ trả lỗi ${r.status}`);
        return r.json();
      })
      .then((d) => setStats(parseTrainStats(d)))
      .catch((e: Error) => setFailure(e.message));
  }, []);
  const best = useMemo(() => {
    if (!stats) return null;
    return (["ball", "box"] as Kind[]).map((kind) => {
      const data = rows(stats, kind);
      const top = data.reduce((a, b) => (b.value > a.value ? b : a));
      return { kind, top, base: data.find((r) => r.exp.id === stats.baseline_id)! };
    });
  }, [stats]);

  if (failure)
    return (
      <div className="standard-screen">
        <Alert color="red" title="Không đọc được thống kê train">
          {failure}
        </Alert>
      </div>
    );
  if (!stats || !best)
    return (
      <div className="standard-screen screen-empty">
        <Loader size="sm" />
      </div>
    );
  return (
    <div className="standard-screen train-stats-screen">
      <div className="screen-toolbar">
        <div>
          <Text fw={600}>Thống kê train</Text>
          <Text size="sm" c="dimmed">
            Điểm chấm {stats.n_seeds} seed chính thức, cập nhật {stats.updated}. Nguồn: {stats.source}.
          </Text>
        </div>
      </div>

      <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md" className="ts-kpis">
        {best.map(({ kind, top, base }) => (
          <Panel key={kind} title={`${KIND_LABEL[kind]}: tốt nhất`} badge={top.exp.label}>
            <div className="ts-kpi">
              <Text className="ts-kpi-num">
                {top.value}
                <Text span size="sm" c="dimmed"> / {stats.n_seeds}</Text>
              </Text>
              <Group gap="xs">
                <Badge color={VERDICT_COLOR[top.verdict]} variant="light">
                  {signed(top.change)} ván so mốc gốc {base.value}
                </Badge>
                <Text size="sm" c="dimmed">{fmtPct(percent(top.value, stats.n_seeds))} · {VERDICT_TEXT[top.verdict]}</Text>
              </Group>
            </div>
          </Panel>
        ))}
      </SimpleGrid>

      <div className="ts-legend">
        <span><i className="ts-key ts-key-band" /> nhiễu (±{stats.noise_band} ván quanh mốc gốc)</span>
        <span><i className="ts-key ts-key-line" /> ngưỡng khác thật (±{stats.real_threshold} ván)</span>
        <span><i className="ts-key ts-key-base" /> mốc gốc</span>
      </div>
      <SimpleGrid cols={{ base: 1, lg: 2 }} spacing="md">
        {(["ball", "box"] as Kind[]).map((kind) => (
          <Panel key={kind} title={`${KIND_LABEL[kind]} theo thí nghiệm`} badge={`/${stats.n_seeds} seed`}>
            <div className="ts-body"><DotPlot stats={stats} kind={kind} /></div>
          </Panel>
        ))}
      </SimpleGrid>

      <SimpleGrid cols={{ base: 1, lg: 2 }} spacing="md" className="ts-second">
        <Panel title="Càng nhiều ván phục hồi, tỉ lệ đạt thế nào" badge="đường cong dữ liệu">
          <div className="ts-body">
            <DoseCurve stats={stats} />
            <Group gap="md" className="ts-curve-legend">
              {(["ball", "box"] as Kind[]).map((k) => (
                <Text key={k} size="xs"><i className="ts-key" style={{ background: KIND_COLOR[k] }} /> {KIND_LABEL[k]}</Text>
              ))}
            </Group>
            {stats.pending.length > 0 && (
              <Text size="xs" c="dimmed" className="ts-pending-note">
                Đang chạy: {stats.pending.map((p) => `${p.label} (${p.status})`).join("; ")}.
              </Text>
            )}
          </div>
        </Panel>
        <Panel title="Bảng số liệu" badge="gần r < 37 cm, xa r ≥ 37 cm">
          <div className="ts-body ts-table">
            <Table withRowBorders highlightOnHover verticalSpacing={6} fz="sm">
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>Thí nghiệm</Table.Th>
                  <Table.Th ta="right">Bóng</Table.Th>
                  <Table.Th ta="right">gần / xa</Table.Th>
                  <Table.Th ta="right">Hộp</Table.Th>
                  <Table.Th ta="right">gần / xa</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {stats.experiments.map((e) => (
                  <Table.Tr key={e.id}>
                    <Table.Td>{e.label}</Table.Td>
                    <Table.Td ta="right">{e.ball ?? "—"}</Table.Td>
                    <Table.Td ta="right">{fmtPct(percent(e.ball_near, stats.near_total))} / {fmtPct(percent(e.ball_far, stats.far_total))}</Table.Td>
                    <Table.Td ta="right">{e.box ?? "—"}</Table.Td>
                    <Table.Td ta="right">{fmtPct(percent(e.box_near, stats.near_total))} / {fmtPct(percent(e.box_far, stats.far_total))}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </div>
        </Panel>
      </SimpleGrid>
      <Text size="xs" c="dimmed" className="ts-foot">
        Mỗi nhánh mới train một lần và chấm một lượt: nhiễu giữa các lần train chưa đo (am360r đang chạy). Dấu "—" là chưa chấm đủ 774 hoặc chưa tách gần / xa.
        Thêm thí nghiệm mới bằng cách thêm một dòng vào results/train_stats.json.
      </Text>
    </div>
  );
}
