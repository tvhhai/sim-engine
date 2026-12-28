import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  Badge,
  Button,
  Checkbox,
  Code,
  Group,
  Kbd,
  Loader,
  NumberInput,
  Progress,
  Select,
  SimpleGrid,
  Slider,
  Stack,
  Table,
  Tabs,
  Tooltip,
  Text,
  TextInput,
} from "@mantine/core";
import { CircleHelp, Hand, Home, Info, Plug, PlugZap, Power, RotateCcw, Save, ScanSearch, ShieldAlert, Usb } from "lucide-react";
import { api } from "../api";
import { Panel } from "../components/Panel";
import { SceneView } from "../components/LazySceneView";
import { CameraViews } from "../components/CameraViews";
import { ArmConfig } from "../components/ArmConfig";
import { JogControls } from "../components/JogControls";
import { ModelRun } from "../components/ModelRun";
import { useStudio } from "../studio/StudioContext";
import { CONTROL_HZ, REAL_JOINTS, TUNING_FIELDS, diffPorts, fitMapping, followerPorts, statusOf, suggestSteps, summarizeProbe, statusText, telemetryLevel, throttle } from "../studio/realArm";
import type { Anchor, Mapping, Measurement, ProbePort, RealJoints, RealState, SeedPlan, SeedSteps, SerialPort, Touch, TouchFit, TouchHistoryRow, TouchPose } from "../studio/realArm";

const POLL_MS = 100; // hỏi trạng thái 10 lần/giây
const SEND_MS = 50; // gửi đích tối đa 20 lần/giây khi kéo thanh trượt (100 ms làm tay đi giật từng nấc)
const PORTS_MS = 2000; // quét cổng USB mỗi 2 giây: cắm / rút tay là thấy ngay
const STORAGE = "sim-studio-real-arm-v1";
const PLAY_REASON: Record<string, string> = { done: "xong", stopped: "đã dừng", estop: "dừng khẩn", manual: "bạn kéo tay / về Home", disconnected: "ngắt kết nối", timeout: "không tới được điểm đầu" };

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
    [probed, setProbed] = useState<ProbePort[]>([]),
    [notice, setNotice] = useState<{ color: string; text: string } | null>(null),
    [tab, setTab] = useState<string | null>("angles");
  const status = statusOf(state);
  const stateRef = useRef(state);
  stateRef.current = state;
  const draggingUntil = useRef(0);
  const pending = useRef<RealJoints>({});

  // Nhận follower theo điện áp (~12 V; leader ~5 V): cổng COM đổi theo lỗ USB nên không dựa vào số cổng. Chỉ đọc, không bật lực.
  const detect = useCallback(async () => {
    setBusy("probe");
    try {
      const r = await api<{ ports?: ProbePort[]; error?: string }>("/studio/real/probe");
      if (r.error) return setNotice({ color: "red", text: r.error });
      setProbed(r.ports ?? []);
      const sum = summarizeProbe(r.ports ?? []);
      if (sum.follower) setConn((c: ReturnType<typeof loadConn>) => ({ ...c, port: sum.follower as string }));
      setNotice({ color: sum.color, text: sum.text });
    } catch (e) {
      setNotice({ color: "red", text: (e as Error).message });
    } finally {
      setBusy((b) => (b === "probe" ? "" : b));
    }
  }, []);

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

  // Tự quét vai mỗi khi danh sách cổng bo servo đổi (lúc mở màn, cắm / rút USB): chọn follower theo điện áp, không theo thứ tự cắm
  const servoKey = (ports ?? []).filter((p) => p.likely).map((p) => p.device).join(",");
  const canProbe = state?.mode === "real" && !state.connected && !state.rollout_running;
  useEffect(() => {
    if (canProbe && servoKey) void detect();
  }, [servoKey, canProbe, detect]);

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

  const modelRunning = !!state?.rollout_running;
  const estop = useCallback(() => {
    sendTarget.cancel();
    pending.current = {};
    // Model đang chạy thì cầu nối không giữ tay: dừng khẩn = giết tiến trình model, tay đứng yên tại chỗ
    if (stateRef.current?.rollout_running) void api("/studio/real/rollout/kill", {}).catch((e: Error) => setMessage(e.message));
    else void command("estop");
  }, [command, sendTarget]);

  // Phím Esc = dừng khẩn ở bất kỳ đâu trên màn này
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") estop();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [estop]);

  const moveTo = (joints: RealJoints) => {
    draggingUntil.current = Date.now() + 400;
    setDraft((d) => ({ ...d, ...joints }));
    Object.assign(pending.current, joints);
    sendTarget(null);
  };
  const move = (name: string, value: number) => moveTo({ [name]: value });

  const saveConn = (next: typeof conn) => {
    setConn(next);
    try {
      localStorage.setItem(STORAGE, JSON.stringify(next));
    } catch {}
  };

  const joints = state?.joints;
  const fake = state?.mode === "fake";
  const portOptions = followerPorts(ports ?? [], probed).map((p) => ({ value: p.device, label: `${p.device} · ${p.chip ?? p.description}` }));
  if (state?.connected && state.port && !portOptions.some((o) => o.value === state.port)) portOptions.push({ value: state.port, label: state.port });
  const picked = state?.connected && state.port ? state.port : portOptions.some((o) => o.value === conn.port) ? conn.port : null;
  const estopButton = (
    <Button
      fullWidth
      color="red"
      className="real-estop"
      leftSection={<ShieldAlert size={20} />}
      onClick={estop}
      disabled={!modelRunning && (state?.bridge === false || busy === "probe" || (!fake && !picked))}
      aria-keyshortcuts="Escape"
    >
      {modelRunning ? "Dừng ngay model" : "Dừng khẩn"} <Kbd ml="xs">Esc</Kbd>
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
                  <Text size="xs">
                    {state?.managed
                      ? "Cầu nối đang chạy với --fake. Muốn dùng tay thật: Tắt cầu nối, rồi Bật cầu nối (tay thật)."
                      : "Cầu nối đang chạy với --fake. Muốn dùng tay thật: Ctrl+C cầu nối, chạy lại không có --fake."}
                  </Text>
                </Alert>
              )}
              {notice && (
                <Alert color={notice.color} p="xs" icon={<Usb size={16} />} withCloseButton onClose={() => setNotice(null)}>
                  <Text size="xs">{notice.text}</Text>
                </Alert>
              )}
              {state?.bridge === false && (
                <Alert color="gray" p="xs" title={<>Cầu nối chưa chạy<InfoTip icon="help" text={BRIDGE_HELP} /></>}>
                  <Group gap="xs">
                    <Button
                      size="xs"
                      leftSection={<PlugZap size={14} />}
                      loading={busy === "bridge/start"}
                      disabled={busy !== "" || state.can_start === false}
                      onClick={() => command("bridge/start", { fake: false })}
                    >
                      Bật cầu nối (tay thật)
                    </Button>
                    <Button
                      size="xs"
                      variant="default"
                      disabled={busy !== "" || state.can_start === false}
                      onClick={() => command("bridge/start", { fake: true })}
                    >
                      Bật giả lập (thử, không cần tay)
                    </Button>
                  </Group>
                  {state.can_start === false && (
                    <>
                      <Text size="xs" c="red" mt={6}>
                        Không thấy Python LeRobot (D:/vla/venv-lerobot). Đặt biến SIM_REAL_PYTHON rồi mở lại Studio, hoặc chạy tay ở thư mục VLA:
                      </Text>
                      <Code block mt={4} fz={11}>
                        {"D:\\vla\\venv-lerobot\\Scripts\\python.exe -m sim_engine.learning.real_bridge"}
                      </Code>
                    </>
                  )}
                </Alert>
              )}
              {state?.managed && !state.connected && (
                <Group justify="space-between" gap="xs">
                  <Text size="xs" c="dimmed">
                    Cầu nối do Studio mở.
                  </Text>
                  <Button size="compact-xs" variant="subtle" color="gray" loading={busy === "bridge/stop"} disabled={busy !== ""} onClick={() => command("bridge/stop")}>
                    Tắt cầu nối
                  </Button>
                </Group>
              )}
              {message && (
                <Alert color="red" p="xs" title="Cầu nối báo lỗi" withCloseButton onClose={() => setMessage("")}>
                  <div className="real-alert-text" tabIndex={0}>{message}</div>
                </Alert>
              )}
              {state?.notice && !state.connected && (
                <Alert color="orange" p="xs" title="Đã ngắt kết nối">
                  <div className="real-alert-text" tabIndex={0}>{state.notice}</div>
                </Alert>
              )}
              {state?.connected && state.error && (
                <Alert color="orange" p="xs" title="Lỗi đọc / ghi động cơ">
                  <div className="real-alert-text" tabIndex={0}>{state.error}</div>
                </Alert>
              )}
              <Group grow gap="xs" align="end">
                <Select
                  size="xs"
                  label="Cổng follower"
                  data={portOptions}
                  value={fake ? null : picked}
                  placeholder={fake ? "không dùng" : "cắm USB…"}
                  onChange={(v) => v && saveConn({ ...conn, port: v })}
                  disabled={!!state?.connected || fake}
                  allowDeselect={false}
                  comboboxProps={{ withinPortal: true }}
                />
                <Button
                  size="xs"
                  variant="light"
                  style={{ flex: "0 0 auto" }}
                  leftSection={<ScanSearch size={14} />}
                  loading={busy === "probe"}
                  disabled={!!state?.connected || fake || state?.bridge === false || modelRunning}
                  onClick={() => void detect()}
                  title="Đọc điện áp từng cổng (chỉ đọc) để chọn đúng cổng follower"
                >
                  Nhận tay
                </Button>
                <TextInput
                  size="xs"
                  label="id hiệu chuẩn"
                  value={conn.id}
                  onChange={(e) => saveConn({ ...conn, id: e.currentTarget.value })}
                  disabled={!!state?.connected}
                />
              </Group>
              {!fake && <ArmConfig id={conn.id} connected={!!state?.connected} tuning={state?.connected ? state.tuning : null} />}
                {!state?.connected ? (
                  <Button
                    fullWidth
                    size="xs"
                    leftSection={<Plug size={14} />}
                    loading={busy === "connect"}
                    disabled={state?.bridge === false || modelRunning}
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
              {state?.bridge !== false && (state?.busy || (state?.connected && !!state.error) || /còn giữ|kết nối cũ/.test(message)) && (
                <Button
                  fullWidth
                  size="xs"
                  color="orange"
                  variant="light"
                  leftSection={<RotateCcw size={14} />}
                  loading={busy === "connect"}
                  onClick={() => command("connect", { port: fake ? "FAKE" : conn.port, id: conn.id, reset: true })}
                >
                  Đặt lại và kết nối lại
                </Button>
              )}
              {state?.bridge !== false && !state?.connected && (
                <Button size="compact-xs" variant="subtle" color="gray" loading={busy === "disconnect"} onClick={() => command("disconnect")}>
                  Dọn kết nối cũ (nếu cầu nối còn giữ cổng)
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
                <Button size="xs" leftSection={<Home size={14} />} variant="light" color="gray" disabled={!status.canMove} loading={busy === "rest"} onClick={() => command("rest")}>
                  Vị trí nghỉ (Lab)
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
                <Tooltip label={state?.safe_off?.reason ?? "Cần kết nối tay"} multiline w={260} withArrow>
                  <span>
                    <Button
                      size="xs"
                      leftSection={<Power size={14} />}
                      color="gray"
                      variant="light"
                      disabled={!status.canMove || !state?.safe_off?.ok}
                      loading={busy === "torque-off"}
                      onClick={() => command("torque-off")}
                    >
                      Tắt lực
                    </Button>
                  </span>
                </Tooltip>
              </Group>
              <JogControls state={state} canMove={status.canMove && busy !== "estop"} onTarget={moveTo} />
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

        <div className="real-mid">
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
        <CameraViews suspended={modelRunning && !fake} />
        </div>

        <Panel title="Số liệu" className="real-table-panel">
          <Tabs value={tab} onChange={setTab} keepMounted={false} className="real-tabs">
            <Tabs.List grow>
              <Tabs.Tab value="angles">Góc khớp</Tabs.Tab>
              <Tabs.Tab value="motors">Động cơ</Tabs.Tab>
              <Tabs.Tab value="tuning">Tinh chỉnh</Tabs.Tab>
              <Tabs.Tab value="play">Kịch bản</Tabs.Tab>
              <Tabs.Tab value="steps">Đối chiếu</Tabs.Tab>
              <Tabs.Tab value="touch">Chạm bàn</Tabs.Tab>
              <Tabs.Tab value="model">Model AI</Tabs.Tab>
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
            <Tabs.Panel value="play">
              <PlayPanel state={state} busy={busy} command={command} />
            </Tabs.Panel>
            <Tabs.Panel value="steps">
              <StepPanel state={state} busy={busy} command={command} />
            </Tabs.Panel>
            <Tabs.Panel value="touch">
              <TouchPanel state={state} busy={busy} command={command} />
            </Tabs.Panel>
            <Tabs.Panel value="model">
              <ModelRun state={state} port={picked} id={conn.id} />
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

const BRIDGE_HELP =
  "Cầu nối là tiến trình nối Studio với tay thật (chạy trong môi trường LeRobot). Bật trước khi kết nối. Tay thật cần nguồn và USB đã cắm; đừng chạy cùng lúc với lerobot-teleoperate (tranh cổng COM).";

// Biểu tượng (i) hoặc (?): rê chuột / bấm để đọc giải thích
function InfoTip({ text, icon = "info" }: { text: string; icon?: "info" | "help" }) {
  const Icon = icon === "help" ? CircleHelp : Info;
  return (
    <Tooltip label={text} multiline w={260} withArrow events={{ hover: true, focus: true, touch: true }}>
      <span tabIndex={0} aria-label="Giải thích" style={{ display: "inline-flex", verticalAlign: "middle", marginLeft: 4, cursor: "help" }}>
        <Icon size={13} />
      </span>
    </Tooltip>
  );
}

// Bảng số đo một lần phát: sai số tay thật so với quỹ đạo sim, kèm thông số lúc đo để so sánh các lần
const NUDGE_JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"] as const;
const NUDGE_STEPS = [-5, -1, -0.5, 0.5, 1, 5];
const TOUCH_HIDE_KEY = "sim-studio-touch-poses-hidden";

/** Đo độ lệch bằng mặt bàn: chỉnh từng khớp (hoặc đưa tới tư thế gợi ý) cho mũi kẹp chạm bàn thật, bấm đánh dấu. Độ cao sim tại góc đó là sai số. */
function TouchPanel({
  state,
  busy,
  command,
}: {
  state: RealState | null;
  busy: string;
  command: (name: string, body?: object) => Promise<void>;
}) {
  const [touches, setTouches] = useState<Touch[]>([]),
    [fit, setFit] = useState<TouchFit | null>(null),
    [poses, setPoses] = useState<TouchPose[]>([]),
    [note, setNote] = useState(""),
    [gap, setGap] = useState<number | string>(""),
    [history, setHistory] = useState<TouchHistoryRow[]>([]),
    [hidePoses, setHidePoses] = useState(() => localStorage.getItem(TOUCH_HIDE_KEY) === "1"),
    [err, setErr] = useState(""),
    [saving, setSaving] = useState(false);
  const status = statusOf(state);
  const target = state?.target ?? null;
  const reload = useCallback(async () => {
    try {
      const r = await api<{ touches: Touch[]; fit: TouchFit | null }>("/studio/real/touches");
      setTouches(r.touches);
      setFit(r.fit);
      const h = await api<{ history: TouchHistoryRow[] }>("/studio/real/touch-history");
      setHistory(h.history);
    } catch (e) {
      setErr((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void reload();
    api<{ poses: TouchPose[]; error?: string }>("/studio/real/touch-poses")
      .then((r) => setPoses(r.poses ?? []))
      .catch(() => setPoses([]));
  }, [reload]);

  const nudge = (name: string, d: number) => {
    if (!target) return;
    void command("target", { joints: { [name]: target[name] + d } });
  };
  const mark = async (kind: "table" | "link" = "table", target?: string) => {
    setErr("");
    try {
      await api("/studio/real/touch", { note, kind, target, gap_mm: gap === "" ? 0 : Number(gap) });
      setNote("");
      await reload();
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  const apply = async () => {
    if (!fit) return;
    setSaving(true);
    try {
      await api("/studio/real/mapping", { offset_deg: fit.offset_deg });
      setErr("");
      await reload();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  };
  const h = state?.sim?.ee_h_mm;

  return (
    <Stack gap="sm" p="sm">
      <Text size="sm">
        Chỉnh từng khớp cho mũi kẹp (kẹp khép) vừa chạm mặt bàn thật, rồi bấm <b>Đánh dấu chạm bàn</b>. Sim tính độ cao mũi kẹp từ góc thật lúc đó:
        sim chạm bàn khi mũi kẹp ở khoảng <b>6,5 mm</b>, nên nếu bảng quy đổi đúng thì ra ~6,5 mm; chênh bao nhiêu chính là sai số (cột Sai số). Mỗi lần đánh dấu ghi vào{" "}
        <Code>results/studio/touch_log.jsonl</Code>. Nên đánh dấu 3+ điểm ở các tầm với khác nhau.
      </Text>
      <Group gap="lg">
        <Text size="sm">
          Mũi kẹp theo sim:{" "}
          <b>{h === undefined ? "—" : `${h.toFixed(1)} mm`}</b> {h !== undefined && (h > 0 ? "trên mặt bàn" : "dưới mặt bàn")}
        </Text>
      </Group>
      {NUDGE_JOINTS.map((name) => (
        <Group key={name} gap={6} wrap="nowrap">
          <Text size="sm" w={110}>
            {REAL_JOINTS.find((j) => j.name === name)?.label}
          </Text>
          <Text size="sm" w={64} ta="right" className="num">
            {state?.joints?.[name]?.toFixed(1) ?? "—"}°
          </Text>
          {NUDGE_STEPS.map((d) => (
            <Button key={d} size="compact-xs" variant="default" disabled={!status.canMove || !target} onClick={() => nudge(name, d)}>
              {d > 0 ? `+${d}` : d}
            </Button>
          ))}
        </Group>
      ))}
      {poses.length > 0 && !hidePoses && (
        <Group gap={6}>
          <Text size="sm">Đi tới điểm đo rồi tinh chỉnh bằng các nút ± ở trên:</Text>
          {poses.map((p, k) => (
            <Button key={p.i} size="xs" variant="light" disabled={!status.canMove} onClick={() => command("target", { joints: p.real })}>
              Điểm {k + 1} · tầm {p.reach_cm.toFixed(0)} cm
            </Button>
          ))}
          <Button
            size="compact-xs"
            variant="subtle"
            color="gray"
            onClick={() => {
              localStorage.setItem(TOUCH_HIDE_KEY, "1");
              setHidePoses(true);
            }}
          >
            Ẩn điểm gợi ý
          </Button>
        </Group>
      )}
      <Group gap="xs">
        <TextInput size="xs" w={220} placeholder="Ghi chú (vd: chạm hơi nặng)" value={note} onChange={(e) => setNote(e.currentTarget.value)} />
        <Tooltip label="Chưa chạm hẳn thì đo khe bằng thước (mm) rồi nhập; để trống = vừa chạm. Sim phải ra đúng số này.">
          <NumberInput size="xs" w={120} min={-5} max={100} step={0.5} placeholder="Khe đo (mm)" value={gap} onChange={setGap} />
        </Tooltip>
        <Button size="xs" disabled={!status.canMove} onClick={() => void mark()}>
          Đánh dấu chạm bàn
        </Button>
        <Tooltip label="Kẹp vừa chạm thân khớp 2 (vai): ở sim khe hở giữa chúng phải bằng 0. Giúp tách lỗi cổ tay khỏi vai / khuỷu.">
          <Button size="xs" variant="light" disabled={!status.canMove} onClick={() => void mark("link", "shoulder")}>
            Kẹp chạm khớp 2
          </Button>
        </Tooltip>
        <Tooltip label="Kẹp vừa chạm thân tay trên (đoạn giữa khớp 2 và khuỷu).">
          <Button size="xs" variant="light" disabled={!status.canMove} onClick={() => void mark("link", "upper_arm")}>
            Kẹp chạm tay trên
          </Button>
        </Tooltip>
        <Button
          size="xs"
          variant="default"
          disabled={!touches.length}
          onClick={() => api("/studio/real/touch-clear", {}).then(reload).catch((e: Error) => setErr(e.message))}
        >
          Xoá hết
        </Button>
      </Group>
      {err && <Alert color="red">{err}</Alert>}
      {touches.length > 0 && (
        <Table striped fz="xs">
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Giờ</Table.Th>
              <Table.Th>Loại</Table.Th>
              <Table.Th>Xoay / Vai / Khuỷu / Cổ tay (°)</Table.Th>
              <Table.Th>Tải vai / khuỷu</Table.Th>
              <Table.Th>Độ cao mũi kẹp sim (mm)</Table.Th>
              <Table.Th>Sai số: bàn = độ cao − 6,5; thân = khe hở (mm)</Table.Th>
              <Table.Th>Khe đo</Table.Th>
              <Table.Th>Ghi chú</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {touches.map((t) => (
              <Table.Tr key={t.idx ?? t.ts + t.joints.shoulder_lift}>
                <Table.Td>{t.ts.slice(11)}</Table.Td>
                <Table.Td>{t.kind === "link" ? (t.target === "shoulder" ? "chạm khớp 2" : "chạm tay trên") : "chạm bàn"}</Table.Td>
                <Table.Td className="num">
                  {NUDGE_JOINTS.map((n) => t.joints[n].toFixed(1)).join(" / ")}
                </Table.Td>
                <Table.Td className="num">{`${t.load.shoulder_lift ?? "—"} / ${t.load.elbow_flex ?? "—"}`}</Table.Td>
                <Table.Td className="num">{t.ee_h_mm.toFixed(1)}</Table.Td>
                <Table.Td className="num">{t.err_mm.toFixed(1)}</Table.Td>
                <Table.Td className="num">{t.gap_mm ? `${t.gap_mm} mm` : "chạm"}</Table.Td>
                <Table.Td>{t.note}</Table.Td>
                <Table.Td>
                  <Button
                    size="compact-xs"
                    variant="subtle"
                    color="red"
                    onClick={() => api("/studio/real/touch-delete", { idx: [t.idx] }).then(reload).catch((e: Error) => setErr(e.message))}
                  >
                    Xoá
                  </Button>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}
      {history.length > 0 && (
        <Stack gap={4}>
          <Text size="sm" fw={600}>
            Qua từng lần chỉnh bảng quy đổi: sai số của cùng các điểm đang có
          </Text>
          <Table fz="xs">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>#</Table.Th>
                <Table.Th>Lúc lưu</Table.Th>
                <Table.Th>Lệch vai / khuỷu / cổ tay (°)</Table.Th>
                <Table.Th>Kẹp mở</Table.Th>
                <Table.Th>RMS (mm)</Table.Th>
                <Table.Th>Lớn nhất (mm)</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {history.map((h, k) => {
                const prev = k > 0 ? history[k - 1].rms_mm : null;
                const trend = prev === null || h.rms_mm === null ? "" : h.rms_mm < prev - 0.05 ? " ↓" : h.rms_mm > prev + 0.05 ? " ↑" : " =";
                return (
                  <Table.Tr key={h.ts + k}>
                    <Table.Td>{k + 1}</Table.Td>
                    <Table.Td>{h.ts.slice(5)}</Table.Td>
                    <Table.Td className="num">{h.mapping.offset_deg.slice(1, 4).join(" / ")}</Table.Td>
                    <Table.Td className="num">{h.mapping.gripper_open}</Table.Td>
                    <Table.Td className="num">{h.rms_mm ?? "—"}{trend}</Table.Td>
                    <Table.Td className="num">{h.max_mm}</Table.Td>
                    <Table.Td>
                      <Button
                        size="compact-xs"
                        variant="subtle"
                        onClick={() => api("/studio/real/mapping", h.mapping).then(reload).catch((e: Error) => setErr(e.message))}
                      >
                        Dùng lại
                      </Button>
                    </Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
        </Stack>
      )}
      {fit && (
        <Alert color="blue" title={`Gợi ý từ ${fit.n} điểm`}>
          <Text size="sm">
            Sai số trung bình {fit.mean_err_mm} mm (độ lệch chuẩn {fit.std_err_mm} mm). Cộng vào độ lệch (vai, khuỷu, cổ tay):{" "}
            <b>{fit.delta_deg.map((d) => `${d > 0 ? "+" : ""}${d}°`).join(" / ")}</b>, sai số còn lại {fit.resid_mm.join(", ")} mm.
          </Text>
          <Text size="xs" c="dimmed">
            {fit.note}
          </Text>
          <Button mt="xs" size="xs" loading={saving} onClick={() => void apply()}>
            Áp dụng vào bảng quy đổi
          </Button>
        </Alert>
      )}
    </Stack>
  );
}

function MeasureTable({ m, title, compact }: { m: Measurement; title: string; compact?: boolean }) {
  const t = m.tuning?.shoulder_pan;
  const param = [
    `tốc độ phát ${Math.round(m.speed * 100)}%`,
    `max_step ${Math.round(m.max_step * CONTROL_HZ)}°/s`,
    t ? `P${t.P_Coefficient} I${t.I_Coefficient} D${t.D_Coefficient} Acc${t.Acceleration} Vel${t.Goal_Velocity ?? "?"}` : null,
    m.mode === "fake" ? "TAY GIẢ" : null,
    m.clipped_points ? `${m.clipped_points} điểm bị kẹp` : null,
  ].filter(Boolean);
  return (
    <div style={{ border: "1px solid var(--c-border, #8883)", borderRadius: 6, padding: 6 }}>
      <Text size="xs" fw={600}>{title}</Text>
      <Text size="xs" c="dimmed">{param.join(" · ")}{m.meta?.note ? ` · "${m.meta.note}"` : ""}</Text>
      <Table fz="xs" className="real-joint-table">
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Khớp</Table.Th>
            <Table.Th>Lệch RMS</Table.Th>
            <Table.Th>Lệch lớn nhất</Table.Th>
            <Table.Th>Lệch hệ thống</Table.Th>
            <Table.Th>Trễ</Table.Th>
            {!compact && <Table.Th>RMS sau bù trễ</Table.Th>}
            {!compact && <Table.Th>Rung</Table.Th>}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {REAL_JOINTS.map((j) => {
            const x = m.joints[j.name];
            if (!x) return null;
            return (
              <Table.Tr key={j.name}>
                <Table.Td>{j.label}</Table.Td>
                <Table.Td c={x.rms > 5 ? "red" : undefined}>{x.rms}</Table.Td>
                <Table.Td>{x.max}</Table.Td>
                <Table.Td c={Math.abs(x.mean) > 3 ? "yellow" : undefined}>{x.mean}</Table.Td>
                <Table.Td>{Math.round(x.lag_s * 1000)} ms</Table.Td>
                {!compact && <Table.Td>{x.rms_lag}</Table.Td>}
                {!compact && <Table.Td c={x.jitter > 2 * Math.max(x.jitter_target, 0.05) ? "red" : undefined}>{x.jitter} (đích {x.jitter_target})</Table.Td>}
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
      {!compact && (
        <Text size="xs" c="dimmed">
          Lệch hệ thống lớn ở một khớp = sai độ lệch / dấu trong bảng đối chiếu (hoặc võng do trọng lực). Trễ lớn mà RMS sau bù trễ nhỏ = tay chỉ chậm, chưa sai
          hình học (tăng P, giảm tốc phát, kiểm Goal_Velocity). Rung cao hơn đích nhiều = P quá cao hoặc D thấp.{m.csv ? ` Dữ liệu thô: results/studio/play_logs/${m.csv}` : ""}
        </Text>
      )}
    </div>
  );
}

// Kịch bản: nạp quỹ đạo của một ván trong sim (theo seed) để tay thật làm theo. Cầu nối kẹp giới hạn hiệu chuẩn + tốc độ,
// tay đi tới điểm đầu trước rồi mới chạy. Chiều / độ lệch sim→thật (config.REAL_*) CHƯA đo nên phải xem kế hoạch và canh tay.
function PlayPanel({
  state,
  busy,
  command,
}: {
  state: RealState | null;
  busy: string;
  command: (name: string, body?: object) => Promise<void>;
}) {
  const { catalog } = useStudio();
  const [source, setSource] = useState<string | null>(null),
    [episode, setEpisode] = useState<string | null>(null),
    [speed, setSpeed] = useState(25),
    [plan, setPlan] = useState<SeedPlan | null>(null),
    [err, setErr] = useState(""),
    [ready, setReady] = useState(false),
    [note, setNote] = useState(""),
    [history, setHistory] = useState<Measurement[]>([]),
    [loading, setLoading] = useState(false);
  const sources = catalog.sources.filter((s) => s.episodes.length);
  const src = sources.find((s) => s.id === source) ?? null;
  useEffect(() => {
    if (!source && sources.length) setSource(sources[0].id);
  }, [sources, source]);
  // Đổi lựa chọn thì bỏ kế hoạch cũ và bỏ xác nhận: phải xem lại rồi mới chạy
  useEffect(() => {
    setPlan(null);
    setReady(false);
    setErr("");
  }, [source, episode, speed]);

  const play = state?.play,
    last = state?.play_last;
  const reportId = state?.play_report?.id;
  useEffect(() => {
    api<{ measurements?: Measurement[] }>("/studio/real/measurements")
      .then((r) => setHistory(r.measurements ?? []))
      .catch(() => {});
  }, [reportId]);
  const running = !!play?.active;
  const torqueOn = !!state?.connected && !!state.torque && !state.estopped;
  const preview = async () => {
    if (!source || episode === null) return;
    setLoading(true);
    setErr("");
    try {
      const r = await api<SeedPlan & { error?: string }>(
        `/studio/real/seed-plan?source=${encodeURIComponent(source)}&episode=${episode}&speed=${speed / 100}`,
      );
      if (r.error) setErr(r.error);
      else setPlan(r);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setLoading(false);
    }
  };
  const worst = plan ? Math.max(...Object.values(plan.joints).map((j) => j.clipped)) : 0;

  return (
    <Stack p="sm" gap="sm">
      <Alert color="yellow" variant="light" icon={<ShieldAlert size={16} />} p="xs">
        <Text size="xs">
          Chiều và độ lệch sim→thật (<Code>config.REAL_JOINT_SIGN</Code>, <Code>REAL_JOINT_OFFSET_DEG</Code>) chưa đo. Thử lần đầu với tốc
          độ 10-25%, tay đặt xa vật cản, tay kia sẵn sàng bấm <Kbd>Esc</Kbd>.
        </Text>
      </Alert>
      <Select
        size="xs"
        label="Nguồn replay"
        data={sources.map((s) => ({ value: s.id, label: `${s.title} (${s.episodes.length})` }))}
        value={source}
        onChange={(v) => {
          setSource(v);
          setEpisode(null);
        }}
        allowDeselect={false}
        comboboxProps={{ withinPortal: true }}
      />
      <Select
        size="xs"
        label="Seed"
        placeholder="Chọn seed"
        searchable
        data={(src?.episodes ?? []).map((e) => ({
          value: String(e.index),
          label: `${e.seed ?? e.name} · ${e.success ? "thành công" : "hỏng"} · ${e.steps} bước`,
        }))}
        value={episode}
        onChange={setEpisode}
        comboboxProps={{ withinPortal: true }}
      />
      <div>
        <Text size="xs" mb={4}>
          Tốc độ phát: {speed}% thời gian thật của sim
        </Text>
        <Slider min={10} max={100} step={5} value={speed} onChange={setSpeed} />
      </div>
      <Button size="xs" variant="light" disabled={episode === null} loading={loading} onClick={preview}>
        Xem kế hoạch
      </Button>
      {err && <Text size="xs" c="red">{err}</Text>}
      {plan && (
        <>
          <Text size="xs" c="dimmed">
            {plan.name}: {plan.points} điểm, {plan.duration_s}s trên tay (sim {plan.sim_duration_s}s).
            {!plan.have_limits && " Chưa kết nối tay nên chưa so được với giới hạn."}
          </Text>
          <Table fz="xs" className="real-joint-table">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Khớp</Table.Th>
                <Table.Th>Kịch bản</Table.Th>
                <Table.Th>Giới hạn tay</Table.Th>
                <Table.Th>Bị kẹp</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {REAL_JOINTS.map((j) => {
                const p = plan.joints[j.name];
                if (!p) return null;
                return (
                  <Table.Tr key={j.name}>
                    <Table.Td>{j.label}</Table.Td>
                    <Table.Td>{p.min.toFixed(0)} … {p.max.toFixed(0)}</Table.Td>
                    <Table.Td>{p.limit ? `${p.limit[0].toFixed(0)} … ${p.limit[1].toFixed(0)}` : "—"}</Table.Td>
                    <Table.Td c={p.clipped > 0.05 ? "red" : undefined}>{Math.round(p.clipped * 100)}%</Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
          {worst > 0.05 && (
            <Text size="xs" c="red">
              Có khớp bị kẹp hơn 5% thời gian: kịch bản vượt giới hạn hiệu chuẩn, nhiều khả năng do chiều / độ lệch sim→thật chưa đúng.
            </Text>
          )}
        </>
      )}
      <TextInput size="xs" label="Ghi chú lần đo" placeholder="vd: P=16, D=48, sau khi chỉnh offset khuỷu" value={note} onChange={(e) => setNote(e.currentTarget.value)} maxLength={300} />
      <Checkbox
        size="xs"
        checked={ready}
        disabled={!plan || !torqueOn || running}
        onChange={(e) => setReady(e.currentTarget.checked)}
        label="Đã dọn vùng làm việc, tay kia sẵn sàng dừng khẩn"
      />
      {!torqueOn && <Text size="xs" c="dimmed">Cần kết nối tay và bật lực mới chạy được.</Text>}
      <Group gap="xs">
        <Button
          size="xs"
          color="teal"
          disabled={!plan || !ready || !torqueOn || running}
          loading={busy === "play-seed"}
          onClick={() => command("play-seed", { source, episode: Number(episode), speed: speed / 100, note })}
        >
          Chạy trên tay
        </Button>
        <Button size="xs" color="red" variant="light" disabled={!running} onClick={() => command("play_stop")}>
          Dừng
        </Button>
      </Group>
      {running && play && (
        <div>
          <Text size="xs">
            {play.label}: {play.phase === "approach" ? "đang đưa tay về điểm đầu" : "đang chạy"} ({Math.round((play.progress ?? 0) * 100)}%)
          </Text>
          <Progress value={(play.progress ?? 0) * 100} size="sm" mt={4} />
        </div>
      )}
      {!running && !!last && (
        <Text size="xs" c="dimmed">
          Lần phát trước kết thúc: {PLAY_REASON[last] ?? last}
        </Text>
      )}
      {!running && state?.play_report && !state.play_report.error && <MeasureTable m={state.play_report} title="Số đo lần vừa phát" />}
      {state?.play_report?.error && <Text size="xs" c="red">Không ghi được số đo: {state.play_report.error}</Text>}
      {history.length > 0 && (
        <details>
          <summary style={{ cursor: "pointer", fontSize: 12 }}>Nhật ký đo ({history.length} lần gần nhất)</summary>
          <Stack gap={6} mt={6}>
            {history.map((m) => (
              <MeasureTable key={m.id} m={m} title={`${m.id} · ${m.label}`} compact />
            ))}
          </Stack>
        </details>
      )}
    </Stack>
  );
}

// Đối chiếu từng bước: duyệt các bước của một seed, xem góc sim, giá trị tay thật tương ứng và góc đo được; đưa tay tới bước đó;
// rồi chỉnh bảng đối chiếu sim<->thật (dấu, độ lệch, độ mở kẹp) cho khớp với cảnh trong sim. Lưu ở real_arm/<id>/mapping.json.
function StepPanel({
  state,
  busy,
  command,
}: {
  state: RealState | null;
  busy: string;
  command: (name: string, body?: object) => Promise<void>;
}) {
  const { catalog } = useStudio();
  const [source, setSource] = useState<string | null>(null),
    [episode, setEpisode] = useState<string | null>(null),
    [data, setData] = useState<SeedSteps | null>(null),
    [at, setAt] = useState(0),
    [map, setMap] = useState<Mapping | null>(null),
    [anchors, setAnchors] = useState<Anchor[]>([]),
    [fit, setFit] = useState<{ resid: number[]; gripFit: boolean } | null>(null),
    [err, setErr] = useState(""),
    [saving, setSaving] = useState(false);
  const sources = catalog.sources.filter((s) => s.episodes.length);
  const src = sources.find((s) => s.id === source) ?? null;
  useEffect(() => {
    if (!source && sources.length) setSource(sources[0].id);
  }, [sources, source]);
  const load = async (keepAt = false) => {
    if (!source || episode === null) return;
    setErr("");
    try {
      const r = await api<SeedSteps & { error?: string }>(`/studio/real/seed-steps?source=${encodeURIComponent(source)}&episode=${episode}`);
      if (r.error) throw new Error(r.error);
      setData(r);
      setMap((m) => (keepAt && m ? m : r.mapping));
      setAt((a) => (keepAt ? Math.min(a, r.steps.length - 1) : 0));
    } catch (e) {
      setErr((e as Error).message);
    }
  };
  useEffect(() => {
    setData(null);
    setAnchors([]);
    setFit(null);
    if (episode !== null) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source, episode]);

  const step = data?.steps[at];
  const joints = state?.joints;
  const canMove = !!state?.connected && !!state.torque && !state.estopped;
  const saved = data?.mapping;
  const dirty = !!map && !!saved && JSON.stringify(map) !== JSON.stringify(saved);
  const setSign = (i: number, v: string | null) => v && setMap((m) => m && { ...m, sign: m.sign.map((x, k) => (k === i ? Number(v) : x)) });
  const setOff = (i: number, v: number) => setMap((m) => m && { ...m, offset_deg: m.offset_deg.map((x, k) => (k === i ? v : x)) });
  // Tay đang ở đúng tư thế cần có tại bước này: offset = góc sim - dấu x góc thật
  const matchOffset = (i: number) => {
    const name = REAL_JOINTS[i].name;
    if (!step || !map || joints?.[name] == null) return;
    setOff(i, Math.round((step.sim_deg[i] - map.sign[i] * joints[name]) * 10) / 10);
  };
  const save = async () => {
    if (!map) return;
    setSaving(true);
    setErr("");
    try {
      const r = await api<Mapping & { error?: string }>("/studio/real/mapping", map);
      if (r.error) throw new Error(r.error);
      await load(true);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Stack p="sm" gap="sm">
      <Group grow gap="xs" align="end">
        <Select
          size="xs"
          label="Nguồn"
          data={sources.map((s) => ({ value: s.id, label: s.title }))}
          value={source}
          onChange={(v) => {
            setSource(v);
            setEpisode(null);
          }}
          allowDeselect={false}
          comboboxProps={{ withinPortal: true }}
        />
        <Select
          size="xs"
          label="Seed"
          placeholder="Chọn seed"
          searchable
          data={(src?.episodes ?? []).map((e) => ({ value: String(e.index), label: `${e.seed ?? e.name} · ${e.success ? "ok" : "hỏng"}` }))}
          value={episode}
          onChange={setEpisode}
          comboboxProps={{ withinPortal: true }}
        />
      </Group>
      {err && <Text size="xs" c="red">{err}</Text>}
      {data && step && map && (
        <>
          <div>
            <Text size="xs" mb={4}>
              Bước {step.i}/{data.frames - 1} · {step.t}s{data.stride > 1 ? ` (lấy thưa 1/${data.stride})` : ""}
            </Text>
            <Slider min={0} max={data.steps.length - 1} value={at} onChange={setAt} label={(v) => data.steps[v]?.i} />
            <Group gap="xs" mt={6}>
              <Button size="compact-xs" variant="default" disabled={at <= 0} onClick={() => setAt(at - 1)}>
                ◀
              </Button>
              <Button size="compact-xs" variant="default" disabled={at >= data.steps.length - 1} onClick={() => setAt(at + 1)}>
                ▶
              </Button>
              <Button
                size="compact-xs"
                color="teal"
                disabled={!canMove}
                loading={busy === "target"}
                onClick={() => command("target", { joints: step.real })}
              >
                Đưa tay tới bước này
              </Button>
            </Group>
          </div>
          <Table fz="xs" className="real-joint-table">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Khớp</Table.Th>
                <Table.Th>Sim</Table.Th>
                <Table.Th>Quy đổi</Table.Th>
                <Table.Th>Đo được</Table.Th>
                <Table.Th>Lệch</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {REAL_JOINTS.map((j, i) => {
                const want = step.real[j.name],
                  now = joints?.[j.name];
                const diff = now == null ? null : now - want;
                return (
                  <Table.Tr key={j.name}>
                    <Table.Td>{j.label}</Table.Td>
                    <Table.Td>{i < 5 ? `${step.sim_deg[i].toFixed(1)}°` : `${step.sim_grip_rad.toFixed(2)} rad`}</Table.Td>
                    <Table.Td>{want.toFixed(1)}</Table.Td>
                    <Table.Td>{now?.toFixed(1) ?? "—"}</Table.Td>
                    <Table.Td c={diff != null && Math.abs(diff) > (i < 5 ? 3 : 5) ? "red" : undefined}>{diff == null ? "—" : diff.toFixed(1)}</Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
          <Text size="xs" c="dimmed">
            Sim = góc khớp của ván tại bước này (độ; kẹp là độ mở hàm, rad). Quy đổi = giá trị gửi cho tay thật theo bảng bên dưới. Đo được = tay thật hiện tại.
          </Text>
          {step.ee_h_mm != null && (
            <Text size="xs">
              Sim: đầu kẹp cách mặt bàn <b>{step.ee_h_mm} mm</b>. Dùng thước đo trên tay thật: lệch nhiều thì bảng đối chiếu chưa đúng.
            </Text>
          )}

          <Text size="sm" fw={600} mt={4}>
            Đồng bộ bằng nhiều điểm
            <InfoTip text="Càng nhiều điểm rải rộng càng tốt (4-6). Với mỗi điểm: đưa tay tới bước, rồi tự chỉnh các thanh trượt cho tay thật GIỐNG hệt tư thế sim (đầu kẹp cách bàn đúng số mm ở trên, hàm mở đúng độ), bấm Ghi điểm. Sau đó Tính bảng: hệ thống tìm dấu và độ lệch từng khớp sao cho sai số dư nhỏ nhất. Sai số dư mỗi khớp cho biết độ tin cậy; trên 3° nghĩa là các điểm mâu thuẫn nhau (đặt tay chưa chuẩn hoặc sim và tay khác hình học)." />
          </Text>
          <Group gap={4}>
            <Text size="xs" c="dimmed">Bước gợi ý:</Text>
            {suggestSteps(data.steps, 5).map((k) => (
              <Button key={k} size="compact-xs" variant={k === at ? "filled" : "light"} onClick={() => setAt(k)}>
                {data.steps[k].i}
              </Button>
            ))}
          </Group>
          <Group gap="xs">
            <Button
              size="compact-xs"
              variant="light"
              disabled={!joints || joints.gripper == null}
              onClick={() => {
                if (!joints) return;
                setAnchors((a) => [...a, { i: step.i, sim_deg: step.sim_deg, sim_grip_rad: step.sim_grip_rad, ee_h_mm: step.ee_h_mm, real: { ...joints } }]);
                setFit(null);
              }}
            >
              Ghi điểm này ({anchors.length})
            </Button>
            <Button
              size="compact-xs"
              disabled={!anchors.length}
              onClick={() => {
                const r = fitMapping(anchors, map, data.grip_rad);
                setMap(r.mapping);
                setFit({ resid: r.resid, gripFit: r.gripFit });
              }}
            >
              Tính bảng từ {anchors.length} điểm
            </Button>
            <Button size="compact-xs" variant="default" disabled={!anchors.length} onClick={() => (setAnchors([]), setFit(null))}>
              Xoá điểm
            </Button>
          </Group>
          {anchors.length > 0 && (
            <Text size="xs" c="dimmed">
              Điểm đã ghi: {anchors.map((a) => `#${a.i}`).join(", ")}
              {anchors.length < 3 ? ". Nên ghi tối thiểu 3 điểm khác nhau nhiều." : ""}
            </Text>
          )}
          {fit && (
            <Text size="xs" c={Math.max(...fit.resid) > 3 ? "red" : "teal"}>
              Sai số dư (°): {REAL_JOINTS.slice(0, 5).map((j, i) => `${j.label} ${fit.resid[i]}`).join(" · ")}.{" "}
              {fit.gripFit ? "Đã khớp cả hai đầu kẹp." : "Chưa đủ điểm có độ mở kẹp khác nhau nên giữ đầu kẹp cũ."} Bảng bên dưới đã cập nhật, chưa lưu.
            </Text>
          )}

          <Text size="sm" fw={600} mt={4}>
            Bảng đối chiếu sim → thật
            <InfoTip text="Góc sim = dấu x góc thật + độ lệch. Cách khớp: chọn bước mà sim có tư thế dễ nhận (vd kẹp chạm bàn), bấm Đưa tay tới bước này, kéo thanh trượt khớp cho tay thật trông giống hệt cảnh sim, rồi bấm 'Lấy độ lệch' ở từng khớp, cuối cùng Lưu." />
          </Text>
          <Table fz="xs" className="real-joint-table">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Khớp</Table.Th>
                <Table.Th>Dấu</Table.Th>
                <Table.Th>Độ lệch (°)</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {REAL_JOINTS.slice(0, 5).map((j, i) => (
                <Table.Tr key={j.name}>
                  <Table.Td>{j.label}</Table.Td>
                  <Table.Td>
                    <Select
                      size="xs"
                      w={64}
                      data={[
                        { value: "1", label: "+1" },
                        { value: "-1", label: "−1" },
                      ]}
                      value={String(map.sign[i])}
                      onChange={(v) => setSign(i, v)}
                      allowDeselect={false}
                      comboboxProps={{ withinPortal: true }}
                    />
                  </Table.Td>
                  <Table.Td>
                    <NumberInput size="xs" w={86} step={0.5} decimalScale={1} value={map.offset_deg[i]} onChange={(v) => typeof v === "number" && setOff(i, v)} />
                  </Table.Td>
                  <Table.Td>
                    <Button size="compact-xs" variant="light" disabled={joints?.[j.name] == null} onClick={() => matchOffset(i)}>
                      Lấy độ lệch
                    </Button>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          <Group gap="xs" align="end">
            <NumberInput
              size="xs"
              label="Kẹp khi KHÉP (0-100)"
              style={{ flex: 1 }}
              value={map.gripper_closed}
              onChange={(v) => typeof v === "number" && setMap({ ...map, gripper_closed: v })}
            />
            <Button size="compact-xs" variant="light" disabled={joints?.gripper == null} onClick={() => setMap({ ...map, gripper_closed: Math.round(joints!.gripper * 10) / 10 })}>
              Lấy giá trị đo
            </Button>
          </Group>
          <Group gap="xs" align="end">
            <NumberInput
              size="xs"
              label={
                <>
                  Kẹp khi MỞ HẾT
                  <InfoTip text="Giá trị kẹp thật ứng với hàm mở hết cỡ trong sim (1,2 rad). Nếu kẹp thật mở rộng hơn sim thì hạ số này xuống. Cách đo: Đưa tay tới bước có hàm mở, chỉnh kẹp cho bằng độ mở trong sim, rồi Lấy giá trị đo." />
                </>
              }
              style={{ flex: 1 }}
              value={map.gripper_open}
              onChange={(v) => typeof v === "number" && setMap({ ...map, gripper_open: v })}
            />
            <Button size="compact-xs" variant="light" disabled={joints?.gripper == null} onClick={() => setMap({ ...map, gripper_open: Math.round(joints!.gripper * 10) / 10 })}>
              Lấy giá trị đo
            </Button>
          </Group>
          <Group gap="xs">
            <Button size="xs" disabled={!dirty} loading={saving} onClick={save}>
              Lưu bảng
            </Button>
            <Button size="xs" variant="default" disabled={!dirty} onClick={() => setMap(data.mapping)}>
              Hoàn tác
            </Button>
            {dirty && <Text size="xs" c="yellow">Chưa lưu: bảng Quy đổi phía trên vẫn theo bảng cũ.</Text>}
          </Group>
        </>
      )}
    </Stack>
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
            label={
              <>
                Tốc độ tối đa mỗi khớp
                <InfoTip text={`Giới hạn tốc độ của cầu nối (độ mỗi giây, mỗi khớp): cầu nối chỉ dịch đích tối đa chừng này mỗi nhịp 30 Hz. Phạm vi ${Math.round(sLo * CONTROL_HZ)}-${Math.round(sHi * CONTROL_HZ)} °/s. Khác với Goal_Velocity trong động cơ (không chỉnh ở đây).`} />
              </>
            }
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
          const known = def.filter((v) => v !== undefined);
          const common = known.slice().sort((a, b) => known.filter((v) => v === b).length - known.filter((v) => v === a).length)[0];
          const odd = names.filter((_, i) => def[i] !== undefined && def[i] !== common).map((n) => `${REAL_JOINTS.find((j) => j.name === n)?.label} ${defaults?.[n]?.[f.reg]}`);
          const defText = known.length ? [common, ...odd].join(", ") : "không đặt (xem số đọc từ tay)";
          return (
            <NumberInput
              key={f.reg}
              size="xs"
              label={
                <>
                  {f.label}
                  <InfoTip text={`${f.hint}. Phạm vi ${lo}-${hi}. LeRobot mặc định: ${defText}.`} />
                </>
              }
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
      {torqueOn && (
        <Alert color="yellow" p="xs">
          <Text size="xs">
            Đang giữ lực. PID, gia tốc, mô-men là thanh ghi EEPROM: động cơ chỉ cho ghi khi tắt lực. Đưa tay về vị trí nghỉ, bấm Tắt lực (chỉ sáng khi tay ở tư thế nghỉ hoặc Home), ghi, rồi Bật lực.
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
          : `Lưu theo id "${state.id}" ở real_arm/<id>/tuning.json (có commit); lần kết nối sau cầu nối tự ghi lại (LeRobot luôn đặt lại PID mặc định khi kết nối).`}
      </Text>
    </Stack>
  );
}
