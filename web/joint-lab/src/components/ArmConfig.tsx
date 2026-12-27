import { useCallback, useEffect, useState } from "react";
import { Alert, Button, Group, Stack, Text, Tooltip } from "@mantine/core";
import { CircleCheck, CircleHelp, Download, Info, Save, TriangleAlert } from "lucide-react";
import { api } from "../api";
import { REAL_JOINTS, type Tuning } from "../studio/realArm";
import { CODE_LABEL, ITEM_LABEL, slowJoints, summarizeConfig, type ArmConfigData } from "../studio/armConfig";

const CONFIRM = {
  apply: "Thay hiệu chuẩn trên máy này bằng bản trong repo? Bản cũ được lưu thành file .bak.",
  export: "Ghi đè hiệu chuẩn trong repo bằng bản trên máy này? Mốc góc đổi thì phải đo lại bảng quy đổi (thẻ Chạm bàn).",
};

// Cấu hình tay ở thẻ Kết nối, thay cho lệnh real_arm_config status / apply / export.
export function ArmConfig({ id, connected, tuning }: { id: string; connected: boolean; tuning?: Tuning | null }) {
  const [data, setData] = useState<ArmConfigData | null>(null),
    [error, setError] = useState(""),
    [ask, setAsk] = useState<"apply" | "export" | null>(null),
    [busy, setBusy] = useState(false);

  const load = useCallback(
    (signal?: AbortSignal) =>
      api<ArmConfigData>(`/studio/real/config?id=${encodeURIComponent(id)}`, undefined, signal)
        .then((r) => {
          setData(r);
          setError("");
        })
        .catch((e: Error) => {
          if (signal?.aborted) return;
          setData(null);
          setError(e.message.includes("404") ? "Studio đang chạy bản cũ: mở lại Studio để xem cấu hình tay" : e.message);
        }),
    [id],
  );
  // Đọc lại khi đổi id (chờ gõ xong) và sau khi kết nối (lúc đó file thiếu vừa được tự nạp)
  useEffect(() => {
    const abort = new AbortController();
    setAsk(null);
    const timer = setTimeout(() => void load(abort.signal), 300);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [load, connected]);

  const run = async (action: "apply" | "export") => {
    setBusy(true);
    try {
      setData(await api<ArmConfigData>("/studio/real/config", { action, id }));
      setError("");
      setAsk(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const slow = slowJoints(tuning);
  const sum = data && summarizeConfig(data.items);
  const click = (action: "apply" | "export") => (sum && sum.actions.length === 1 ? void run(action) : setAsk(action)); // khác nhau = có ghi đè: hỏi lại
  return (
    <Stack gap={6}>
      {error && (
        <Text size="xs" c="orange" role="alert">
          {error}
        </Text>
      )}
      {data && sum && (
        <Group gap={6} wrap="nowrap">
          <Text component="span" c={sum.color} style={{ display: "inline-flex" }}>
            {sum.color === "teal" ? <CircleCheck size={14} aria-hidden /> : sum.color === "blue" ? <Info size={14} aria-hidden /> : <TriangleAlert size={14} aria-hidden />}
          </Text>
          <Text size="xs">{sum.text}</Text>
          <Tooltip
            multiline
            w={300}
            withArrow
            events={{ hover: true, focus: true, touch: true }}
            label={data.items.map((i) => (
              <div key={i.name}>
                {ITEM_LABEL[i.name] ?? i.name}: {CODE_LABEL[i.code]}
              </div>
            ))}
          >
            <span tabIndex={0} aria-label="Chi tiết cấu hình tay" style={{ display: "inline-flex", cursor: "help" }}>
              <CircleHelp size={13} />
            </span>
          </Tooltip>
        </Group>
      )}
      {sum && sum.actions.length > 0 && !connected && !ask && (
        <Group gap="xs">
          {sum.actions.includes("apply") && (
            <Button size="compact-xs" variant="light" leftSection={<Download size={12} />} loading={busy} onClick={() => click("apply")}>
              {sum.actions.length > 1 ? "Dùng bản trong repo" : "Nạp ngay"}
            </Button>
          )}
          {sum.actions.includes("export") && (
            <Button size="compact-xs" variant="default" leftSection={<Save size={12} />} loading={busy} onClick={() => click("export")}>
              {sum.actions.length > 1 ? "Giữ bản máy này" : "Lưu vào repo"}
            </Button>
          )}
        </Group>
      )}
      {ask && (
        <Alert color="orange" p="xs">
          <Text size="xs">{CONFIRM[ask]}</Text>
          <Group gap="xs" mt={6}>
            <Button size="compact-xs" color="orange" loading={busy} onClick={() => void run(ask)}>
              Đồng ý
            </Button>
            <Button size="compact-xs" variant="default" disabled={busy} onClick={() => setAsk(null)}>
              Huỷ
            </Button>
          </Group>
        </Alert>
      )}
      {slow.length > 0 && (
        <Text size="xs" c="orange">
          Động cơ đang bị giới hạn tốc độ thấp: {slow.map((n) => REAL_JOINTS.find((j) => j.name === n)?.label ?? n).join(", ")}. Đặt lại ở thẻ Tinh chỉnh.
        </Text>
      )}
    </Stack>
  );
}
