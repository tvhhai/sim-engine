import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { diffPorts, statusOf, statusText, telemetryLevel, throttle } from "./realArm";

describe("statusOf", () => {
  it("tells when the bridge is not running", () => {
    expect(statusOf({ error: "x", bridge: false })).toMatchObject({ canMove: false, canEnable: false, color: "gray" });
  });
  it("blocks motion after an emergency stop but allows enabling torque", () => {
    const s = statusOf({ connected: true, torque: false, estopped: true });
    expect(s).toMatchObject({ canMove: false, canEnable: true, color: "red" });
  });
  it("allows motion while holding torque", () => {
    expect(statusOf({ connected: true, torque: true, estopped: false })).toMatchObject({ canMove: true, color: "teal" });
  });
  it("needs a connection before moving", () => {
    expect(statusOf({ connected: false }).canMove).toBe(false);
  });
});

describe("throttle", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  it("sends first value at once, then only the latest value per window", () => {
    const sent: number[] = [];
    const send = throttle((v: number) => sent.push(v), 100);
    send(1);
    send(2);
    send(3);
    expect(sent).toEqual([1]);
    vi.advanceTimersByTime(100);
    expect(sent).toEqual([1, 3]);
  });
  it("cancel drops a pending value", () => {
    const sent: number[] = [];
    const send = throttle((v: number) => sent.push(v), 100);
    send(1);
    send(2);
    send.cancel();
    vi.advanceTimersByTime(200);
    expect(sent).toEqual([1]);
  });
});

describe("diffPorts", () => {
  const bt = { device: "COM3", description: "Bluetooth", chip: null, likely: false };
  const arm = { device: "COM5", description: "USB Single Serial", chip: "QinHeng CH34x", likely: true };
  it("reports nothing on the first scan", () => {
    expect(diffPorts(null, [bt, arm])).toEqual({ added: [], removed: [] });
  });
  it("finds a newly plugged arm and an unplugged port", () => {
    expect(diffPorts([bt], [bt, arm]).added).toEqual([arm]);
    expect(diffPorts([bt, arm], [bt]).removed).toEqual(["COM5"]);
  });
});

describe("motor status", () => {
  it("decodes Feetech error bits", () => {
    expect(statusText(0)).toBe("");
    expect(statusText(0b100100)).toBe("quá nhiệt, quá tải");
  });
  it("warns on high load or temperature", () => {
    expect(telemetryLevel({ load: 20, voltage: 12, temperature: 35, status: 0 })).toBe("ok");
    expect(telemetryLevel({ load: -80, voltage: 12, temperature: 35, status: 0 })).toBe("warn");
    expect(telemetryLevel({ load: 0, voltage: 12, temperature: 35, status: 32 })).toBe("danger");
  });
});
