import { Html, Line } from "@react-three/drei";
import { useMemo } from "react";
import { BufferGeometry, DoubleSide, Float32BufferAttribute } from "three";
import type { MjCamera } from "../types";

/** Tư thế camera rear (toạ độ MuJoCo world, mét / độ). Khớp `<camera name="rearcam">` trong assets/so101_real_scene.xml. */
export type CamPose = { x: number; y: number; z: number; yaw: number; tilt: number; fov: number };

// Giá trị hiện tại trong MJCF (từ 2026-12-04): pos="-0.14 -0.31 0.98", xoay Z -27°, nhìn xuống 68,6° (xyaxes "0.891 -0.454 0 0.4226 0.8295 0.3652"), fovy 56
// Bản trước: pos="0.05 -0.31 1.07", yaw 0, fovy 55 (mọi dataset / checkpoint rear trước ngày này dùng góc đó)
export const REAR_CAM_DEFAULT: CamPose = { x: -0.14, y: -0.31, z: 0.98, yaw: -27, tilt: 68.58, fov: 56 };   // 68,58° = acos(0,3652); yaw -27° = atan2(-0,454; 0,891)

const rad = (d: number) => (d * Math.PI) / 180;

/** Ba trục camera trong world: right (x cam), up (y cam), forward (hướng nhìn = -z cam). tilt = độ cúi xuống so với mặt ngang, yaw quay quanh Z (0 = nhìn về +Y). */
export function camAxes({ yaw, tilt }: CamPose) {
  const [sy, cy, st, ct] = [Math.sin(rad(yaw)), Math.cos(rad(yaw)), Math.sin(rad(tilt)), Math.cos(rad(tilt))];
  const right: [number, number, number] = [cy, sy, 0];
  const forward: [number, number, number] = [-sy * ct, cy * ct, -st];
  const up: [number, number, number] = [
    right[1] * forward[2] - right[2] * forward[1],
    right[2] * forward[0] - right[0] * forward[2],
    right[0] * forward[1] - right[1] * forward[0],
  ];
  return { right, up, forward };
}

/** Tư thế camera ở dạng SensorCamera (p + ma trận xoay hàng-trước như xmat của MuJoCo: cột = right, up, back) để vẽ ảnh nhìn từ camera. */
export function camSensor(p: CamPose) {
  const { right, up, forward } = camAxes(p);
  const back = forward.map((v) => -v);
  const R = [0, 1, 2].flatMap((i) => [right[i], up[i], back[i]]);
  return { p: [p.x, p.y, p.z] as [number, number, number], R, fovy: p.fov };
}

/** Dòng MJCF để dán lại vào so101_real_scene.xml. */
export function camMjcf(p: CamPose, name = "rearcam") {
  const { right, up } = camAxes(p);
  const f = (v: number[]) => v.map((n) => (Math.abs(n) < 5e-5 ? 0 : +n.toFixed(4))).join(" ");
  return `<camera name="${name}" pos="${f([p.x, p.y, p.z])}" xyaxes="${f(right)} ${f(up)}" fovy="${+p.fov.toFixed(1)}"/>`;
}

/** Camera MuJoCo (từ snapshot.cameras) -> khung trục world: R là xmat hàng-trước, cột 0 = right, cột 1 = up, cột 2 = back. */
export function mjFrame(c: MjCamera) {
  const col = (j: number): [number, number, number] => [c.R[j], c.R[3 + j], c.R[6 + j]];
  const back = col(2);
  return { eye: c.p, right: col(0), up: col(1), forward: back.map((v) => -v) as [number, number, number], fov: c.fovy };
}

/** Camera MJCF vẽ lên cảnh 3D, kèm nhãn tên. */
export function MjCameraMarker({ cam, color, label }: { cam: MjCamera; color: string; label?: string }) {
  return <Frustum frame={mjFrame(cam)} color={color} label={label ?? cam.name} />;
}

/** Camera đang chỉnh trong Lab (CamPose). */
export function CameraMarker({ pose, color = "#ffd35a", tableZ = 0.42, label }: { pose: CamPose; color?: string; tableZ?: number; label?: string }) {
  const { right, up, forward } = camAxes(pose);
  return <Frustum frame={{ eye: [pose.x, pose.y, pose.z], right, up, forward, fov: pose.fov }} color={color} tableZ={tableZ} label={label} />;
}

type Frame = { eye: [number, number, number]; right: number[]; up: number[]; forward: number[]; fov: number };

/** Thân hộp nhỏ + hình chóp tầm nhìn (tỉ lệ 4:3 như ảnh 320x240) kéo tới mặt bàn. */
function Frustum({ frame, color, tableZ = 0.42, label }: { frame: Frame; color: string; tableZ?: number; label?: string }) {
  const geo = useMemo(() => {
    const { right, up, forward, eye } = frame;
    const pose = { z: eye[2], fov: frame.fov };
    // độ dài tia tới mặt bàn (nếu nhìn lên thì dùng 0,6 m)
    const L = forward[2] < -0.05 ? Math.min(1.6, (pose.z - tableZ) / -forward[2]) : 0.6;
    const hh = Math.tan(rad(pose.fov) / 2) * L, hw = hh * (4 / 3);
    const at = (sx: number, sy: number): [number, number, number] =>
      [0, 1, 2].map((i) => eye[i] + forward[i] * L + right[i] * sx * hw + up[i] * sy * hh) as [number, number, number];
    // Vùng bàn camera nhìn thấy: bắn 4 tia góc ảnh xuống mặt phẳng bàn (z = tableZ). Tia không chạm bàn (hướng lên / ngang) thì cắt ở 1,2 m.
    const th = Math.tan(rad(frame.fov) / 2);
    let allHit = true;
    const foot = ([[-1, 1], [1, 1], [1, -1], [-1, -1]] as const).map(([sx, sy]) => {
      const dir = [0, 1, 2].map((i) => forward[i] + right[i] * sx * th * (4 / 3) + up[i] * sy * th);
      let t = dir[2] < -1e-6 ? (tableZ - eye[2]) / dir[2] : Infinity;
      if (!(t <= 1.2)) { t = 1.2; allHit = false; }
      return [0, 1, 2].map((i) => eye[i] + dir[i] * t) as [number, number, number];
    });
    const c = allHit ? foot : [at(-1, 1), at(1, 1), at(1, -1), at(-1, -1)];
    const fp = foot.map((p) => [p[0], p[1], tableZ + 0.002] as [number, number, number]);
    return { eye, c, fp, allHit, ray: [eye, at(0, 0)] as [number, number, number][] };
  }, [JSON.stringify(frame), tableZ]);
  const fill = useMemo(() => {
    const g = new BufferGeometry();
    g.setAttribute("position", new Float32BufferAttribute(geo.fp.flat(), 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    return g;
  }, [geo]);
  return (
    <group>
      {label && (
        <Html position={[geo.eye[0], geo.eye[1], geo.eye[2] + 0.05]} center style={{ pointerEvents: "none" }}>
          <span style={{ color, fontSize: 11, fontWeight: 600, whiteSpace: "nowrap", textShadow: "0 0 3px #000" }}>{label}</span>
        </Html>
      )}
      <mesh position={geo.eye} renderOrder={20}>
        <boxGeometry args={[0.03, 0.03, 0.03]} />
        <meshBasicMaterial color={color} depthTest={false} />
      </mesh>
      {geo.c.map((p, i) => (
        <Line key={i} points={[geo.eye, p]} color={color} lineWidth={1.5} transparent opacity={0.75} depthTest={false} />
      ))}
      <Line points={[...geo.c, geo.c[0]]} color={color} lineWidth={2} depthTest={false} />
      {/* Khung vùng bàn camera nhìn thấy: viền đậm + tô mờ; nét đứt nếu có góc ảnh không chạm bàn (camera nhìn lên / ngang) */}
      <Line points={[...geo.fp, geo.fp[0]]} color={color} lineWidth={3} dashed={!geo.allHit} dashSize={0.03} gapSize={0.02} depthTest={false} renderOrder={15} />
      <mesh geometry={fill} renderOrder={14}>
        <meshBasicMaterial color={color} transparent opacity={geo.allHit ? 0.18 : 0.08} side={DoubleSide} depthWrite={false} />
      </mesh>
      <Line points={geo.ray} color={color} lineWidth={1} dashed dashSize={0.02} gapSize={0.012} depthTest={false} />
    </group>
  );
}
