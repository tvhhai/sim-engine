import { useEffect, useRef, useState } from "react";
import { Button, Group, Kbd, SegmentedControl, Text } from "@mantine/core";
import { Keyboard } from "lucide-react";
import { api } from "../api";
import type { RealJoints, RealState } from "../studio/realArm";
import { GRIP_CODE, JOG_KEYS, JOG_SPEEDS, isJogCode, jogSpeeds, toggleGrip } from "../studio/jog";

const BEAT_MS = 100; // còn giữ phím thì nhắc lại; cầu nối không nghe thấy 0,35 giây là tự dừng
const TYPING = "input:not([type=checkbox]):not([type=radio]),textarea,select,[contenteditable],[role=dialog]";

// Điều khiển bằng phím ở thẻ Điều khiển khớp. Tắt sẵn mỗi lần mở màn.
// Giao diện chỉ gửi tốc độ mong muốn; cầu nối tự chạy và tự dừng khi mất tín hiệu (đóng tab, treo trang).
export function JogControls({ state, canMove, onTarget }: { state: RealState | null; canMove: boolean; onTarget: (joints: RealJoints) => void }) {
  const [on, setOn] = useState(false),
    [speed, setSpeed] = useState(JOG_SPEEDS[0]),
    [held, setHeld] = useState<string[]>([]),
    [error, setError] = useState("");
  const ready = canMove && !state?.play; // đang phát kịch bản thì khoá phím: bấm nhầm sẽ huỷ lần phát
  const live = useRef({ state, speed, onTarget });
  live.current = { state, speed, onTarget };

  useEffect(() => {
    if (!on || !ready) return;
    const keys = new Set<string>();
    let seq = Date.now(); // tăng dần cả khi tải lại trang: cầu nối bỏ gói cũ tới muộn sau lệnh dừng
    const send = () => {
      seq = Math.max(seq + 1, Date.now());
      const speeds = jogSpeeds(keys, live.current.speed);
      api<RealState>("/studio/real/jog", { speeds, seq })
        .then(() => setError(""))
        .catch((e: Error) => {
          if (Object.keys(speeds).length) setError(e.message.includes("404") ? "Studio hoặc cầu nối đang chạy bản cũ: tắt cả hai rồi mở lại để dùng phím" : e.message);
        });
    };
    const clear = () => {
      if (!keys.size) return;
      keys.clear();
      setHeld([]);
      send();
    };
    const down = (e: KeyboardEvent) => {
      if (!isJogCode(e.code) || e.ctrlKey || e.altKey || e.metaKey) return;
      if (e.target instanceof Element && e.target.closest(TYPING)) return;
      e.preventDefault(); // không cuộn trang, không bấm nút / kéo thanh trượt đang được chọn
      e.stopPropagation();
      if (e.repeat) return;
      if (e.code === GRIP_CODE) {
        const grip = live.current.state?.target?.gripper;
        if (grip !== undefined) live.current.onTarget({ gripper: toggleGrip(grip) });
        return;
      }
      keys.add(e.code);
      setHeld([...keys]);
      send();
    };
    const up = (e: KeyboardEvent) => {
      if (e.code === GRIP_CODE && !(e.target instanceof Element && e.target.closest(TYPING))) e.preventDefault(); // Space nhả ra cũng bấm nút
      if (!keys.delete(e.code)) return;
      setHeld([...keys]);
      send();
    };
    const timer = setInterval(() => keys.size && send(), BEAT_MS);
    window.addEventListener("keydown", down, true);
    window.addEventListener("keyup", up, true);
    window.addEventListener("blur", clear);
    document.addEventListener("visibilitychange", clear);
    document.addEventListener("focusin", clear);
    return () => {
      clearInterval(timer);
      window.removeEventListener("keydown", down, true);
      window.removeEventListener("keyup", up, true);
      window.removeEventListener("blur", clear);
      document.removeEventListener("visibilitychange", clear);
      document.removeEventListener("focusin", clear);
      clear();
    };
  }, [on, ready]);

  return (
    <div className="real-jog">
      <Group gap="xs" justify="space-between">
        <Button size="xs" variant={on ? "filled" : "default"} leftSection={<Keyboard size={14} />} aria-pressed={on} disabled={!on && !ready} onClick={() => setOn(!on)}>
          {on ? "Đang dùng phím" : "Điều khiển bằng phím"}
        </Button>
        {on && (
          <SegmentedControl
            size="xs"
            aria-label="Tốc độ khi giữ phím"
            value={String(speed)}
            onChange={(v) => setSpeed(Number(v))}
            data={JOG_SPEEDS.map((v) => ({ value: String(v), label: `${v}°/s` }))}
          />
        )}
      </Group>
      {on && (
        <>
          <div className="real-jog-keys">
            {JOG_KEYS.map((k) => (
              <span key={k.code} data-held={held.includes(k.code) || undefined}>
                <Kbd size="xs">{k.cap}</Kbd> {k.hint}
              </span>
            ))}
            <span>
              <Kbd size="xs">Space</Kbd> Đóng / mở hết kẹp
            </span>
            <span>
              <Kbd size="xs">Esc</Kbd> Dừng khẩn
            </span>
          </div>
          {error && (
            <Text size="xs" c="red" role="alert">
              {error}
            </Text>
          )}
          {state?.gripping && (
            <Text size="xs" c="teal">
              Kẹp đã chạm vật: đang giữ lực vừa phải.
            </Text>
          )}
          <Text size="xs" c={ready ? "dimmed" : "orange"}>
            {ready
              ? "Giữ phím để chạy, nhả để dừng. Trái / phải nhìn từ sau đế."
              : state?.play
                ? "Đang phát kịch bản: phím tạm khoá."
                : "Phím tạm khoá: tay chưa kết nối hoặc đã tắt lực."}
          </Text>
        </>
      )}
    </div>
  );
}
