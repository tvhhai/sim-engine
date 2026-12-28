// Camera của tay thật (learning/camera_server.py). deviceId là số camera của opencv, trùng `index_or_path` của lerobot trên cùng máy.
export type CameraSlot = "wrist" | "front";
export type CameraDevice = { deviceId: string; label: string };
export type CameraChoice = Record<CameraSlot, string>;

export const CAMERA_SLOTS: { slot: CameraSlot; label: string }[] = [
  { slot: "wrist", label: "Cổ tay" },
  { slot: "front", label: "Góc rộng" },
];

/** Chỉ giữ camera người dùng đã chọn và còn cắm, hai ô không trùng nhau. Không tự đoán: opencv chỉ cho số, không cho tên,
 * đoán sai thì camera laptop lọt vào ô "Cổ tay". */
export function pickCameras(devices: CameraDevice[], saved: Partial<CameraChoice>): CameraChoice {
  const choice: CameraChoice = { wrist: "", front: "" };
  for (const { slot } of CAMERA_SLOTS) {
    const id = saved[slot];
    if (id && devices.some((d) => d.deviceId === id) && !Object.values(choice).includes(id)) choice[slot] = id;
  }
  return choice;
}

export const CAMERA_STORAGE = "sim-studio-cameras-v1";

/** Lựa chọn camera đã lưu ở khung Camera (chạy model dùng đúng hai số này). */
export function savedCameras(): Partial<CameraChoice> & { on?: boolean } {
  try {
    return JSON.parse(localStorage.getItem(CAMERA_STORAGE) || "{}");
  } catch {
    return {};
  }
}
