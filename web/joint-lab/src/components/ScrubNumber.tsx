import { NumberInput } from "@mantine/core";
import { useRef } from "react";

/** Ô số có thể chỉnh nhanh: nhấn giữ nút ▲▼ để tăng liên tục, hoặc nhấn giữ nhãn rồi kéo ngang (Shift = mịn hơn). */
export function ScrubNumber({
  label,
  value,
  onChange,
  step = 1,
  min,
  max,
  decimalScale = 2,
  description,
  disabled = false,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  step?: number;
  min?: number;
  max?: number;
  decimalScale?: number;
  description?: string;
  disabled?: boolean;
}) {
  const drag = useRef<{ x: number; v: number } | null>(null);
  const clamp = (v: number) => Math.min(max ?? Infinity, Math.max(min ?? -Infinity, v));
  const grip = (
    <span
      title="Nhấn giữ rồi kéo ngang để chỉnh nhanh (giữ Shift = mịn)"
      style={{ cursor: "ew-resize", userSelect: "none", touchAction: "none" }}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId);
        drag.current = { x: e.clientX, v: value };
      }}
      onPointerMove={(e) => {
        if (!drag.current) return;
        const k = e.shiftKey ? 0.1 : 1;
        const raw = drag.current.v + ((e.clientX - drag.current.x) / 4) * step * k; // 4 px = 1 bước
        onChange(clamp(+raw.toFixed(decimalScale)));
      }}
      onPointerUp={() => (drag.current = null)}
      onPointerCancel={() => (drag.current = null)}
    >
      ↔ {label}
    </span>
  );
  return (
    <NumberInput
      size="xs"
      label={disabled ? label : grip}
      disabled={disabled}
      description={description}
      value={value}
      onChange={(v) => onChange(clamp(Number(v) || 0))}
      step={step}
      min={min}
      max={max}
      decimalScale={decimalScale}
      stepHoldDelay={300}
      stepHoldInterval={(t) => Math.max(30, 200 / t ** 2)}
    />
  );
}
