// Chạy checkpoint ACT đã tải về trên tay follower thật. Studio mở lerobot-rollout (studio/rollout.py); màn này chỉ chọn và bấm.
import { useCallback, useEffect, useState } from "react";
import { Alert, Button, Checkbox, Code, Group, NumberInput, Progress, Select, Stack, Text } from "@mantine/core";
import { Play, ShieldAlert, Square, Undo2 } from "lucide-react";
import { api } from "../api";
import { savedCameras } from "../studio/cameras";
import type { RealState, RolloutStatus } from "../studio/realArm";

const POLL_MS = 1000;

export function ModelRun({ state, port, id }: { state: RealState | null; port: string | null; id: string }) {
  const [status, setStatus] = useState<RolloutStatus | null>(null),
    [checkpoint, setCheckpoint] = useState<string | null>(null),
    [duration, setDuration] = useState<number | string>(30),
    [ready, setReady] = useState(false),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setStatus(await api<RolloutStatus>("/studio/real/rollout"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void refresh();
    const timer = setInterval(refresh, POLL_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  const names = status?.checkpoints ?? [];
  useEffect(() => {
    if (!checkpoint && names.length) setCheckpoint(names[names.length - 1]);
  }, [names, checkpoint]);

  const running = !!status?.running;
  const fake = state?.mode === "fake";
  const cameras = savedCameras();
  // Lý do chưa chạy được, theo đúng thứ tự người dùng cần xử lý
  const blocked =
    state?.connected && state.torque && !state.safe_off?.ok
      ? "Đưa tay về vị trí nghỉ trước: chạy model sẽ ngắt kết nối (tắt lực)."
      : !fake && !port
        ? "Chọn cổng follower ở khung Kết nối."
        : !fake && (!cameras.wrist || !cameras.front)
          ? "Bật camera và chọn đủ cổ tay, góc rộng."
          : "";

  const send = async (name: "start" | "stop" | "kill", body: object = {}) => {
    setBusy(name);
    setError("");
    try {
      const r = await api<RolloutStatus & { error?: string }>(`/studio/real/rollout/${name}`, body);
      if (r.error) setError(r.error);
      else setStatus(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
      if (name === "start") setReady(false); // mỗi lần chạy phải xác nhận lại
    }
  };
  const start = () => send("start", { checkpoint, duration: Number(duration), confirm: ready, port, id, cameras });

  return (
    <Stack p="sm" gap="sm">
      <Alert color="yellow" variant="light" icon={<ShieldAlert size={16} />} p="xs">
        <Text size="xs">
          Tay tự chuyển động ngay khi model nạp xong. Đặt hộp và camera như lúc ghi demo, đưa tay về tư thế nghỉ, để sẵn tay ở công tắc
          nguồn.
        </Text>
      </Alert>
      <Select
        size="xs"
        label="Checkpoint"
        data={names}
        value={checkpoint}
        onChange={setCheckpoint}
        placeholder={names.length ? "chọn checkpoint" : "chưa có checkpoint"}
        disabled={running || !names.length}
        allowDeselect={false}
        comboboxProps={{ withinPortal: true }}
      />
      {status && !names.length && (
        <Text size="xs" c="dimmed">
          Tải thư mục <Code>pretrained_model</Code> từ Drive vào <Code>{status.checkpoint_dir}/&lt;tên&gt;/</Code>.
        </Text>
      )}
      <NumberInput size="xs" label="Thời lượng (giây)" min={5} max={120} step={5} value={duration} onChange={setDuration} disabled={running} />
      <Text size="xs" c="dimmed">
        {fake
          ? "Giả lập: không nạp model, không đụng phần cứng."
          : `Follower ${port ?? "—"} · id ${id} · camera cổ tay ${cameras.wrist || "—"} · góc rộng ${cameras.front || "—"}`}
      </Text>
      <Checkbox
        size="xs"
        checked={ready}
        disabled={running || !!blocked}
        onChange={(e) => setReady(e.currentTarget.checked)}
        label="Đã dọn vùng làm việc, tay được phép tự chuyển động"
      />
      {blocked && !running && (
        <Text size="xs" c="dimmed">
          {blocked}
        </Text>
      )}
      {!running ? (
        <Button
          size="xs"
          color="teal"
          leftSection={<Play size={14} />}
          loading={busy === "start"}
          disabled={!ready || !!blocked || !checkpoint || !Number(duration)}
          onClick={() => void start()}
        >
          Chạy model
        </Button>
      ) : (
        <Group gap="xs" grow>
          <Button size="xs" variant="default" leftSection={<Undo2 size={14} />} loading={status?.stopping} onClick={() => void send("stop")}>
            Dừng, về chỗ cũ
          </Button>
          <Button size="xs" color="red" leftSection={<Square size={14} />} loading={busy === "kill"} onClick={() => void send("kill")}>
            Dừng ngay
          </Button>
        </Group>
      )}
      <Text size="xs" c="dimmed">
        "Về chỗ cũ": tay quay lại tư thế lúc bắt đầu rồi tắt lực. "Dừng ngay" (Esc): tay đứng yên tại chỗ, vẫn giữ lực; kết nối lại để đưa
        về nghỉ.
      </Text>
      {error && (
        <Alert color="red" p="xs" title="Không chạy được">
          <div className="real-alert-text" tabIndex={0}>{error}</div>
        </Alert>
      )}
      {running && status && (
        <div>
          <Text size="xs">
            {status.stopping ? "Đang dừng" : "Đang chạy"} {status.name} · {status.elapsed.toFixed(0)} giây
          </Text>
          <Progress value={Math.min(100, (status.elapsed / status.duration) * 100)} size="sm" mt={4} aria-label="Thời gian chạy model" />
          <Text size="xs" c="dimmed">
            Tính cả lúc nạp model.
          </Text>
        </div>
      )}
      {!running && status?.exit_code != null && (
        <Text size="xs" c={status.exit_code === 0 || status.killed ? "dimmed" : "red"}>
          Lần trước: {status.killed ? "dừng ngay" : status.exit_code === 0 ? "xong" : `lỗi (mã ${status.exit_code}), xem nhật ký`}
        </Text>
      )}
      {!!status?.log.length && (
        <Code block fz={11} tabIndex={0} aria-label="Nhật ký chạy model" style={{ maxHeight: 220, overflow: "auto" }}>
          {status.log.join("\n")}
        </Code>
      )}
    </Stack>
  );
}
