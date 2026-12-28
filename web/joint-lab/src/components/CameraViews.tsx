// Khung xem trực tiếp hai camera của tay thật (cổ tay, góc rộng). Ảnh lấy từ learning/camera_server.py trên máy này, không ghi xuống đĩa.
import { useCallback, useEffect, useRef, useState } from "react";
import { Alert, Button, Group, Select, Text } from "@mantine/core";
import { ArrowLeftRight, Video, VideoOff } from "lucide-react";
import { api } from "../api";
import { Panel } from "./Panel";
import { CAMERA_SLOTS, CAMERA_STORAGE, pickCameras, savedCameras as load, type CameraChoice, type CameraDevice } from "../studio/cameras";

const CAMERA_URL = "http://127.0.0.1:8782"; // config.REAL_CAMERA_PORT

function CameraFrame({ index, label, attempt }: { index: string; label: string; attempt: number }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [index, attempt]);
  // Chromium không tự đóng luồng MJPEG khi <img> bị gỡ khỏi trang: phải xoá src thì camera mới được nhả
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const img = image.current;
    if (!img) return;
    img.src = `${CAMERA_URL}/stream?index=${index}&n=${attempt}`;
    return () => {
      img.src = "";
    };
  }, [index, attempt, failed]);
  return (
    <div className="real-cam-frame">
      {failed ? (
        <Text size="xs" c="red" className="real-cam-note">Không lấy được ảnh: camera bị rút hoặc chương trình khác đang giữ. Tắt rồi bật lại.</Text>
      ) : (
        <img key={`${index}-${attempt}`} ref={image} alt={`Camera ${label}`} onError={() => setFailed(true)} />
      )}
    </div>
  );
}

/** Dò camera; máy chủ camera chưa chạy thì nhờ Studio mở rồi chờ. */
async function listCameras(): Promise<CameraDevice[]> {
  const ask = () => api<{ cameras?: { index: number; width: number; height: number }[]; error?: string }>(`${CAMERA_URL}/cameras`);
  let result = await ask().catch(() => null);
  if (!result) {
    const started = await api<{ error?: string }>("/studio/real/cameras/start", {}).catch(() => null);
    for (let i = 0; i < 20 && !result; i++) {
      await new Promise((r) => setTimeout(r, 500));
      result = await ask().catch(() => null);
    }
    if (!result) throw new Error(started?.error ?? "Máy chủ camera chưa chạy. Mở: python -m sim_engine.learning.camera_server (venv LeRobot)");
  }
  if (result.error) throw new Error(result.error);
  return (result.cameras ?? []).map((c) => ({ deviceId: String(c.index), label: `Camera ${c.index} · ${c.width}×${c.height}` }));
}

/** `suspended`: model đang giữ camera, ngừng xem rồi tự quét lại khi nó xong. */
export function CameraViews({ suspended = false }: { suspended?: boolean }) {
  const [on, setOn] = useState(() => !!load().on),
    [devices, setDevices] = useState<CameraDevice[]>([]),
    [choice, setChoice] = useState<CameraChoice>({ wrist: "", front: "" }),
    [error, setError] = useState("");

  const save = (next: CameraChoice, isOn: boolean) => {
    setChoice(next);
    try {
      localStorage.setItem(CAMERA_STORAGE, JSON.stringify({ ...next, on: isOn }));
    } catch {}
  };

  const [attempt, setAttempt] = useState(0),
    [scanning, setScanning] = useState(false);
  const scan = useCallback(async () => {
    setScanning(true);
    try {
      const found = await listCameras();
      setDevices(found);
      setChoice(pickCameras(found, load()));
      setAttempt((n) => n + 1);
      setError(found.length ? "" : "Không thấy camera nào");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setScanning(false);
    }
  }, []);

  useEffect(() => {
    if (on && !suspended) void scan();
  }, [on, suspended, scan]);

  const toggle = () => {
    setOn(!on);
    try {
      localStorage.setItem(CAMERA_STORAGE, JSON.stringify({ ...load(), on: !on }));
    } catch {}
  };

  return (
    <Panel
      title="Camera"
      className="real-cam-panel"
      tools={
        <Group gap="xs">
          {on && (
            <Button size="compact-xs" variant="subtle" color="gray" leftSection={<ArrowLeftRight size={12} />} onClick={() => save({ wrist: choice.front, front: choice.wrist }, on)}>
              Đổi chỗ
            </Button>
          )}
          {on && (
            <Button size="compact-xs" variant="subtle" color="gray" loading={scanning} disabled={suspended} onClick={() => void scan()}>
              Quét lại
            </Button>
          )}
          <Button size="compact-xs" variant={on ? "default" : "light"} leftSection={on ? <VideoOff size={12} /> : <Video size={12} />} onClick={toggle}>
            {on ? "Tắt camera" : "Bật camera"}
          </Button>
        </Group>
      }
    >
      {on && suspended && <Text size="xs" c="dimmed" p="xs">Model đang dùng camera.</Text>}
      {on && !suspended && error && <Alert color="orange" p="xs" m="xs">{error}</Alert>}
      {on && !suspended && (
        <div className="real-cam-grid">
          {CAMERA_SLOTS.map(({ slot, label }) => (
            <div key={slot}>
              <Select
                size="xs"
                aria-label={`Camera ${label}`}
                leftSection={<Text size="xs" fw={600}>{label}</Text>}
                leftSectionWidth={72}
                data={devices.map((d) => ({ value: d.deviceId, label: d.label }))}
                value={choice[slot] || null}
                placeholder="chọn camera"
                onChange={(v) => {
                  if (!v) return save({ ...choice, [slot]: "" }, on);
                  const other = slot === "wrist" ? "front" : "wrist";
                  save({ ...choice, [slot]: v, [other]: choice[other] === v ? choice[slot] : choice[other] }, on);
                }}
                clearable
                comboboxProps={{ withinPortal: true }}
              />
              {choice[slot] && !scanning ? <CameraFrame index={choice[slot]} label={label} attempt={attempt} /> : <div className="real-cam-frame" />}
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}
