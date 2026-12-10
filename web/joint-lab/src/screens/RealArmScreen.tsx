import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Code,
  Group,
  Kbd,
  Loader,
  NumberInput,
  Select,
  SimpleGrid,
  Slider,
  Stack,
  Table,
  Tabs,
  Text,
  TextInput,
} from "@mantine/core";
import { Hand, Home, Plug, PlugZap, Power, RotateCcw, Save, ShieldAlert, Usb } from "lucide-react";
import { api } from "../api";
import { Panel } from "../components/Panel";
import { SceneView } from "../components/LazySceneView";
import { useStudio } from "../studio/StudioContext";
import { CONTROL_HZ, REAL_JOINTS, TUNING_FIELDS, diffPorts, statusOf, statusText, telemetryLevel, throttle } from "../studio/realArm";
import type { RealJoints, RealState, SerialPort } from "../studio/realArm";

const POLL_MS = 100; // hỏi trạng thái 10 lần/giây
const SEND_MS = 100; // gửi đích tối đa 10 lần/giây khi kéo thanh trượt
const PORTS_MS = 2000; // quét cổng USB mỗi 2 giây: cắm / rút tay là thấy ngay
const STORAGE = "sim-studio-real-arm-v1";

function loadConn() {
  try {
    return { port: "COM5", id: "my_follower", ...JSON.parse(localStorage.getItem(STORAGE) || "{}") };
  } catch {
    return { port: "COM5", id: "my_follower" };
  }
}

export default function RealArmScreen() {
  const { model, meta } = useStudio();
  const [state, setState] = useState<RealState | null>(null),
    [draft, setDraft] = useState<RealJoints>({}),
    [conn, setConn] = useState(loadConn),
    [busy, setBusy] = useState(""),
    [message, setMessage] = useState(""),
    [ports, setPorts] = useState<SerialPort[] | null>(null),
    [notice, setNotice] = useState<{ color: string; text: string } | null>(null),
    [tab, setTab] = useState<string | null>("angles");
  const status = statusOf(state);
  const stateRef = useRef(state);
  stateRef.current = state;
  const draggingUntil = useRef(0);
  const pending = useRef<RealJoints>({});

  // Hỏi trạng thái đều đặn, không chồng yêu cầu
  useEffect(() => {
    let alive = true,
      inflight = false;
    const tick = () => {
      if (inflight) return;
      inflight = true;
      api<RealState>("/studio/real/state")
        .then((s) => alive && setState(s))
        .catch((e: Error) => alive && setState({ error: e.message, bridge: false }))
        .finally(() => (inflight = false));
    };
    tick();
    const timer = setInterval(tick, POLL_MS);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  // Quét cổng USB qua cầu nối. Cổng mới cắm thì báo và tự chọn (nếu chưa kết nối); cổng đang dùng biến mất thì báo rút USB.
  // Chỉ liệt kê, không mở cổng: mở cổng để hỏi động cơ sẽ tranh với lerobot-teleoperate nếu nó đang chạy.
  useEffect(() => {
    let alive = true,
      prev: SerialPort[] | null = null;
    const scan = () =>
      api<{ ports?: SerialPort[]; error?: string }>("/studio/real/ports")
        .then((r) => {
          if (!alive || !r.ports) return;
          const { added, removed } = diffPorts(prev, r.ports);
          const s = stateRef.current;
          if (added.length) {
            const p = added[0];
            setNotice({ color: p.likely ? "teal" : "gray", text: `Vừa cắm ${p.device}${p.chip ? ` (${p.chip})` : ""}${p.likely ? "" : ": không giống bo servo"}` });
            if (p.likely && !s?.connected) setConn((c: ReturnType<typeof loadConn>) => ({ ...c, port: p.device }));
          }
          if (s?.connected && s.port && removed.includes(s.port)) setNotice({ color: "red", text: `Mất cổng ${s.port}: USB bị rút hoặc mất nguồn` });
          prev = r.ports;
          setPorts(r.ports);
        })
        .catch(() => {});
    scan();
    const timer = setInterval(scan, PORTS_MS);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  // Thanh trượt theo đích của cầu nối, trừ lúc người dùng đang kéo
  useEffect(() => {
    if (state?.target && Date.now() > draggingUntil.current) setDraft(state.target);
  }, [state?.target]);

  const command = useCallback(async (name: string, body: object = {}) => {
    setBusy(name);
    try {
      const result = await api<RealState>(`/studio/real/${name}`, body);
      if (result.error) setMessage(result.error);
      else {
        setMessage("");
        setState((s) => ({ ...s, ...result }));
      }
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy("");
    }
  }, []);

  const sendTarget = useMemo(
    () =>
      throttle(() => {
        const joints = pending.current;
        pending.current = {};
        if (Object.keys(joints).length) void api<RealState>("/studio/real/target", { joints }).then((r) => r.error && setMessage(r.error));
      }, SEND_MS),
    [],
  );
  useEffect(() => () => sendTarget.cancel(), [sendTarget]);

  const estop = useCallback(() => {
    sendTarget.cancel();
    pending.current = {};
    void command("estop");
  }, [command, sendTarget]);

  // Phím Esc = dừng khẩn ở bất kỳ đâu trên màn này
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") estop();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [estop]);

  const move = (name: string, value: number) => {
    draggingUntil.current = Date.now() + 400;
    setDraft((d) => ({ ...d, [name]: value }));
    pending.current[name] = value;
    sendTarget(null);
  };

  const saveConn = (next: typeof conn) => {
    setConn(next);
    try {
      localStorage.setItem(STORAGE, JSON.stringify(next));
    } catch {}
  };

  const joints = state?.joints;
  const fake = state?.mode === "fake";
  const portOptions = (ports ?? []).map((p) => ({ value: p.device, label: `${p.device} · ${p.chip ?? p.description}` }));
  if (conn.port && !portOptions.some((o) => o.value === conn.port)) portOptions.push({ value: conn.port, label: `${conn.port} (không thấy)` });
  const estopButton = (
    <Button
      fullWidth
      color="red"
      className="real-estop"
      leftSection={<ShieldAlert size={20} />}
      onClick={estop}
      disabled={state?.bridge === false}
      aria-keyshortcuts="Escape"
    >
      Dừng khẩn <Kbd ml="xs">Esc</Kbd>
    </Button>
  );
  // Một khung nhìn, không cuộn trang: cột trái điều khiển, giữa 3D, phải bảng góc khớp. Cột nào dài thì tự cuộn bên trong.
  return (
    <div className="real-arm-screen">
      <div className="real-arm-grid">
        <div className="real-col">
          {estopButton}
          <Panel
            title="Kết nối"
            tools={
              <Group gap={6}>
                <Badge color={status.color} variant="light">
                  {status.label}
                </Badge>
                {state?.mode && (
                  <Badge color={state.mode === "fake" ? "grape" : "blue"} variant="outline">
                    {state.mode === "fake" ? "giả lập" : "tay thật"}
                  </Badge>
                )}
              </Group>
            }
          >
            <Stack p="sm" gap="xs">
              {fake && (
                <Alert color="grape" p="xs" title="Giả lập: không điều khiển động cơ nào">
                  <Text size="xs">Cầu nối đang chạy với --fake. Muốn dùng tay thật: Ctrl+C cầu nối, chạy lại không có --fake.</Text>
                </Alert>
              )}
              {notice && (
                <Alert color={notice.color} p="xs" icon={<Usb size={16} />} withCloseButton onClose={() => setNotice(null)}>
                  <Text size="xs">{notice.text}</Text>
                </Alert>
              )}
              {state?.bridge === false && (
                <Alert color="gray" p="xs" title="Cầu nối chưa chạy">
                  <Text size="xs">Chạy ở thư mục VLA (thêm --fake để thử không cần tay):</Text>
                  <Code block mt={4} fz={11}>
                    {"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.real_bridge"}
                  </Code>
                </Alert>
              )}
              {message && (
                <Alert color="red" p="xs" title="Cầu nối báo lỗi" withCloseButton onClose={() => setMessage("")}>
                  {message}
                </Alert>
              )}
              {state?.connected && state.error && (
                <Alert color="orange" p="xs" title="Lỗi đọc / ghi động cơ">
                  {state.error}
                </Alert>
              )}
              <Group grow gap="xs" align="end">
                <Select
                  size="xs"
                  label="Cổng follower"
                  data={portOptions}
                  value={fake ? null : conn.port}
                  placeholder={fake ? "không dùng" : "cắm USB…"}
                  onChange={(v) => v && saveConn({ ...conn, port: v })}
                  disabled={!!state?.connected || fake}
                  allowDeselect={false}
                  comboboxProps={{ withinPortal: true }}
                />
                <TextInput
                  size="xs"
                  label="id hiệu chuẩn"
                  value={conn.id}
                  onChange={(e) => saveConn({ ...conn, id: e.currentTarget.value })}
                  disabled={!!state?.connected}
                />
              </Group>
                {!state?.connected ? (
                  <Button
                    fullWidth
                    size="xs"
                    leftSection={<Plug size={14} />}
                    loading={busy === "connect"}
                    disabled={state?.bridge === false}
                    color={fake ? "grape" : undefined}
                    onClick={() => command("connect", { port: fake ? "FAKE" : conn.port, id: conn.id })}
                  >
                    {fake ? "Kết nối tay giả" : "Kết nối tay thật"}
                  </Button>
                ) : (
                  <Button fullWidth size="xs" variant="default" leftSection={<PlugZap size={14} />} loading={busy === "disconnect"} onClick={() => command("disconnect")}>
                    Ngắt
                  </Button>
                )}
              <Text size="xs" c="dimmed">
                {state?.connected
                  ? `${state.port} · ${state.hz ?? 0} Hz · tối đa ${state.max_step}°/nhịp. Dừng khẩn và Ngắt đều tắt lực: tay sẽ rơi.`
                  : fake
                    ? "Tay giả bắt đầu ở tư thế nghỉ của sim."
                    : `Đặt tay ở tư thế nghỉ rồi kết nối: tư thế lúc kết nối là Home. Lần đầu: hạ tốc độ ở thẻ Tinh chỉnh (${(state?.max_step ?? 2) * CONTROL_HZ}°/s hiện tại).`}
              </Text>
            </Stack>
          </Panel>

          <Panel title="Điều khiển khớp" className="real-joints-panel">
            <Stack p="sm" gap={6}>
              <Group gap="xs">
                <Button size="xs" leftSection={<Home size={14} />} variant="light" disabled={!status.canMove} loading={busy === "home"} onClick={() => command("home")}>
                  Về Home
                </Button>
                <Button size="xs" leftSection={<Hand size={14} />} variant="default" disabled={!status.canMove} loading={busy === "hold"} onClick={() => command("hold")}>
                  Giữ nguyên
                </Button>
                <Button
                  size="xs"
                  leftSection={<Power size={14} />}
                  color="teal"
                  disabled={!status.canEnable}
                  loading={busy === "enable"}
                  onClick={() => command("enable")}
                >
                  Bật lực
                </Button>
              </Group>
              {REAL_JOINTS.map((j) => {
                // Giới hạn do bridge gửi (file hiệu chuẩn của tay thật, chế độ giả lấy từ MJCF). Chưa có thì khoá thanh,
                // không tự đoán dải (trước đây ±170° cho phép kéo khớp quay ra sau lưng).
                const limit = state?.limits?.[j.name];
                const [lo, hi] = limit ?? [0, 1];
                const value = draft[j.name] ?? joints?.[j.name] ?? 0;
                return (
                  <div key={j.name} className="real-joint">
                    <Group justify="space-between" gap="xs">
                      <Text size="sm">{j.label}</Text>
                      <Text size="xs" c="dimmed" ff="monospace">
                        {limit ? `${lo.toFixed(0)}…${hi.toFixed(0)}${j.unit}` : "chưa có giới hạn"}
                      </Text>
                    </Group>
                    <Slider
                      size="sm"
                      min={lo}
                      max={hi}
                      step={0.5}
                      value={value}
                      onChange={(v) => move(j.name, v)}
                      disabled={!status.canMove || !limit}
                      label={(v) => `${v.toFixed(1)}${j.unit}`}
                      marks={state?.home ? [{ value: state.home[j.name] }] : undefined}
                      thumbLabel={j.label}
                    />
                  </div>
                );
              })}
              <Text size="xs" c="dimmed">
                Vạch trên thanh = Home. Đơn vị LeRobot: độ tính từ giữa dải hiệu chuẩn, kẹp 0-100.
              </Text>
            </Stack>
          </Panel>
        </div>

        <Panel title="Không gian 3D" badge="mô hình sim theo góc tay thật" className="real-scene-panel">
          {model && meta && state?.sim ? (
            <SceneView
              origin={[...meta.pick_region.pan, 0.42]}
              model={model}
              poses={state.sim.pose}
              objects={[]}
              bowl={meta.bowl_origin}
              bowlGeoms={[]}
              bowlOrigin={[0, 0, 0]}
              ee={state.sim.ee}
              showRegion={false}
              animate
            />
          ) : (
            <div className="scene-canvas scene-loading">
              {state?.connected ? <Loader color="teal" /> : <Text c="dimmed">Kết nối tay để xem tư thế</Text>}
            </div>
          )}
        </Panel>

        <Panel title="Số liệu" className="real-table-panel">
          <Tabs value={tab} onChange={setTab} keepMounted={false} className="real-tabs">
            <Tabs.List grow>
              <Tabs.Tab value="angles">Góc khớp</Tabs.Tab>
              <Tabs.Tab value="motors">Động cơ</Tabs.Tab>
              <Tabs.Tab value="tuning">Tinh chỉnh</Tabs.Tab>
            </Tabs.List>
            <Tabs.Panel value="angles">
          <Table striped fz="sm" className="real-joint-table">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Khớp</Table.Th>
                <Table.Th>Thật</Table.Th>
                <Table.Th>Đích</Table.Th>
                <Table.Th>Home</Table.Th>
                <Table.Th>Sim</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {REAL_JOINTS.map((j, i) => (
                <Table.Tr key={j.name}>
                  <Table.Td>{j.label}</Table.Td>
                  <Table.Td>{joints?.[j.name]?.toFixed(1) ?? "—"}</Table.Td>
                  <Table.Td>{state?.target?.[j.name]?.toFixed(1) ?? "—"}</Table.Td>
                  <Table.Td>{state?.home?.[j.name]?.toFixed(1) ?? "—"}</Table.Td>
                  <Table.Td>
                    {i < 5
                      ? state?.sim
                        ? `${state.sim.sim_deg[i].toFixed(1)}°`
                        : "—"
                      : state?.sim
                        ? `${state.sim.sim_grip_rad.toFixed(2)} rad`
                        : "—"}
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          <Text size="xs" c="dimmed" p="sm">
            Thật / Đích / Home: độ LeRobot (kẹp 0-100). Cột Sim đổi qua <Code>real_units.py</Code> với chiều và độ lệch tạm trong{" "}
            <Code>config.REAL_*</Code>, chưa đo: đặt tay vài tư thế, so với hình 3D rồi sửa.
          </Text>
            </Tabs.Panel>
            <Tabs.Panel value="motors">
              <MotorTable state={state} />
            </Tabs.Panel>
            <Tabs.Panel value="tuning">
              <TuningPanel state={state} busy={busy} command={command} />
            </Tabs.Panel>
          </Tabs>
        </Panel>
      </div>
    </div>
  );
}

// Số đo từng động cơ, cầu nối đọc 2 lần/giây. Dòng vàng: tải / nhiệt cao; đỏ: động cơ báo lỗi.
function MotorTable({ state }: { state: RealState | null }) {
  const t = state?.telemetry;
  return (
    <>
      <Table fz="sm" className="real-joint-table">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Khớp</Table.Th>
            <Table.Th>Tải</Table.Th>
            <Table.Th>Nhiệt</Table.Th>
            <Table.Th>Điện áp</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {REAL_JOINTS.map((j) => {
            const m = t?.[j.name];
            const err = m ? statusText(m.status) : "";
            return (
              <Table.Tr key={j.name} className={m ? `tele-${telemetryLevel(m)}` : undefined} title={err ? `Lỗi: ${err}` : undefined}>
                <Table.Td>
                  {j.label}
                  {err && (
                    <Text span size="xs" c="red" display="block">
                      {err}
                    </Text>
                  )}
                </Table.Td>
                <Table.Td>{m ? `${m.load.toFixed(1)} %` : "—"}</Table.Td>
                <Table.Td>{m ? `${m.temperature} °C` : "—"}</Table.Td>
                <Table.Td>{m ? `${m.voltage.toFixed(1)} V` : "—"}</Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
      <Text size="xs" c="dimmed" p="sm">
        Tải: % mô-men tối đa, dấu là chiều. Vàng khi tải trên 70 % hoặc nóng trên 55 °C; đỏ khi động cơ báo lỗi (điện áp, cảm biến góc,
        quá nhiệt, quá dòng, quá tải). Động cơ tự nhả lực khi quá tải hoặc quá nhiệt (mặc định 70 °C).
        {state?.mode === "fake" && " Giả lập: số đo là số giả."}
      </Text>
    </>
  );
}

// Tinh chỉnh: tốc độ đổi được ngay; PID / gia tốc / mô-men là thanh ghi EEPROM, động cơ chỉ cho ghi khi đã tắt lực.
function TuningPanel({
  state,
  busy,
  command,
}: {
  state: RealState | null;
  busy: string;
  command: (name: string, body?: object) => Promise<void>;
}) {
  const [joint, setJoint] = useState("all");
  const [draft, setDraft] = useState<Record<string, number | "">>({});
  const [speed, setSpeed] = useState<number | "">("");
  const tuning = state?.tuning,
    defaults = state?.tuning_defaults,
    ranges = state?.tuning_ranges;
  const names = joint === "all" ? REAL_JOINTS.map((j) => j.name) : [joint];
  // Giá trị hiện trong động cơ cho lựa chọn: "tất cả khớp" chỉ hiện số khi 6 khớp bằng nhau
  const current = (reg: string): number | "" => {
    const vals = names.map((n) => tuning?.[n]?.[reg]);
    return vals.every((v) => v !== undefined && v === vals[0]) ? (vals[0] as number) : "";
  };
  const key = JSON.stringify([tuning, joint]);
  useEffect(() => {
    setDraft(Object.fromEntries(TUNING_FIELDS.map((f) => [f.reg, current(f.reg)])));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => setSpeed(state?.max_step != null ? Math.round(state.max_step * CONTROL_HZ) : ""), [state?.max_step]);

  if (!state?.connected || !tuning) return <Text size="sm" c="dimmed" p="sm">Kết nối tay để xem và chỉnh thông số động cơ.</Text>;
  const torqueOn = !!state.torque && !state.estopped;
  const changed = TUNING_FIELDS.filter((f) => draft[f.reg] !== "" && draft[f.reg] !== current(f.reg));
  const [sLo, sHi] = state.max_step_range ?? [0.2, 6];
  const write = () =>
    command("tuning", {
      motors: Object.fromEntries(names.map((n) => [n, Object.fromEntries(changed.map((f) => [f.reg, draft[f.reg]]))])),
    });
  return (
    <Stack p="sm" gap="sm">
      <div>
        <Group gap="xs" align="end">
          <NumberInput
            size="xs"
            label="Tốc độ tối đa mỗi khớp"
            suffix=" °/s"
            min={Math.round(sLo * CONTROL_HZ)}
            max={sHi * CONTROL_HZ}
            step={6}
            value={speed}
            onChange={(v) => setSpeed(typeof v === "number" ? v : "")}
            style={{ flex: 1 }}
          />
          <Button
            size="xs"
            variant="light"
            disabled={speed === "" || speed === Math.round((state.max_step ?? 0) * CONTROL_HZ)}
            loading={busy === "tuning"}
            onClick={() => command("tuning", { max_step: Number(speed) / CONTROL_HZ })}
          >
            Áp dụng
          </Button>
        </Group>
        <Text size="xs" c="dimmed" mt={4}>
          Đổi ngay, kể cả đang giữ lực. Lần đầu nên 30 °/s.
        </Text>
      </div>
      <Select
        size="xs"
        label="Động cơ"
        data={[{ value: "all", label: "Cả 6 khớp" }, ...REAL_JOINTS.map((j) => ({ value: j.name, label: j.label }))]}
        value={joint}
        onChange={(v) => v && setJoint(v)}
        allowDeselect={false}
        comboboxProps={{ withinPortal: true }}
      />
      <SimpleGrid cols={2} spacing="xs" verticalSpacing={6}>
        {TUNING_FIELDS.map((f) => {
          const [lo, hi] = ranges?.[f.reg] ?? [0, 254];
          // Mặc định LeRobot: khớp nào khác số đông thì ghi riêng tên (vd mô-men: "1000, Kẹp 500")
          const def = names.map((n) => defaults?.[n]?.[f.reg]);
          const common = def.slice().sort((a, b) => def.filter((v) => v === b).length - def.filter((v) => v === a).length)[0];
          const odd = names.filter((_, i) => def[i] !== common).map((n) => `${REAL_JOINTS.find((j) => j.name === n)?.label} ${defaults?.[n]?.[f.reg]}`);
          const defText = [common, ...odd].join(", ");
          return (
            <NumberInput
              key={f.reg}
              size="xs"
              label={f.label}
              description={`LeRobot: ${defText}`}
              min={lo}
              max={hi}
              allowDecimal={false}
              placeholder="khác nhau"
              value={draft[f.reg] ?? ""}
              onChange={(v) => setDraft((d) => ({ ...d, [f.reg]: typeof v === "number" ? v : "" }))}
            />
          );
        })}
      </SimpleGrid>
      <Text size="xs" c="dimmed">
        {TUNING_FIELDS.map((f) => `${f.label}: ${f.hint}.`).join(" ")}
      </Text>
      {torqueOn && (
        <Alert color="yellow" p="xs">
          <Text size="xs">
            Đang giữ lực. PID, gia tốc, mô-men là thanh ghi EEPROM: động cơ chỉ cho ghi khi tắt lực. Hạ tay xuống thấp, bấm Dừng khẩn, ghi, rồi
            Bật lực.
          </Text>
        </Alert>
      )}
      <Group gap="xs">
        <Button size="xs" leftSection={<Save size={14} />} disabled={torqueOn || !changed.length} loading={busy === "tuning"} onClick={write}>
          Ghi vào động cơ{changed.length ? ` (${changed.length})` : ""}
        </Button>
        <Button size="xs" variant="default" leftSection={<RotateCcw size={14} />} disabled={torqueOn} onClick={() => command("tuning", { reset: true })}>
          Về mặc định LeRobot
        </Button>
      </Group>
      <Text size="xs" c="dimmed">
        {state.mode === "fake"
          ? "Giả lập: chỉ đổi trong bộ nhớ, không lưu."
          : `Lưu theo id "${state.id}" ở ~/.cache/sim_engine/real_tuning; lần kết nối sau cầu nối tự ghi lại (LeRobot luôn đặt lại PID mặc định khi kết nối).`}
      </Text>
    </Stack>
  );
}
