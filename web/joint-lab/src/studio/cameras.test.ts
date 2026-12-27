import { describe, expect, it } from "vitest";
import { pickCameras } from "./cameras";

const devices = [{ deviceId: "0", label: "Camera 0" }, { deviceId: "1", label: "Camera 1" }];

describe("pickCameras", () => {
  it("chưa chọn thì để trống, không tự đoán", () => {
    expect(pickCameras(devices, {})).toEqual({ wrist: "", front: "" });
  });
  it("giữ lựa chọn đã lưu, không để hai ô trùng camera", () => {
    expect(pickCameras(devices, { wrist: "1", front: "0" })).toEqual({ wrist: "1", front: "0" });
    expect(pickCameras(devices, { wrist: "1", front: "1" })).toEqual({ wrist: "1", front: "" });
  });
  it("camera đã chọn mà mất thì để trống, không lấy camera khác thay", () => {
    expect(pickCameras(devices, { wrist: "2", front: "1" })).toEqual({ wrist: "", front: "1" });
  });
});
