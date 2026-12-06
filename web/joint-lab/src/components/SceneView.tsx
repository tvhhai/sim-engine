import { memo, useEffect, useMemo, useRef } from "react";
import { useLocalStorage } from "@mantine/hooks";
import { createPortal } from "react-dom";
import { Canvas } from "@react-three/fiber";
import {
  GizmoHelper,
  GizmoViewport,
  OrbitControls,
  TransformControls,
  Line,
} from "@react-three/drei";
import {
  BufferGeometry,
  Float32BufferAttribute,
  MeshStandardMaterial,
  Color,
  DoubleSide,
} from "three";
import type { Group } from "three";
import type {
  BodyPose,
  BowlGeom,
  Item,
  Model,
  Vec3,
  ReplayViewState,
  SensorCamera,
  ViewCamera,
  MjCamera,
  Region,
  PlaybackSample,
} from "../types";
import { BaseAxes, DemoZones3D, PickZones3D, RadiusRuler, ReachBoundary, SceneRig, SensorRig, TableGrid } from "./SceneRig";
import { tableBounds } from "../zones";
import type { PickZones } from "../zones";
import { SmoothPose } from "./SmoothPose";
import { BASE_ORIGIN } from "../studio/coordinates";
import { CameraMarker, MjCameraMarker } from "./CameraMarker";
import type { CamPose } from "./CameraMarker";

// Màu khung từng camera MJCF trong cảnh 3D (camera đang chỉnh là vàng)
const MJ_CAM_COLORS: Record<string, string> = { webcam: "#6cb6ff", topcam: "#56d364", rearcam: "#f778ba", rearcam_b: "#d2a8ff", arm_cam: "#ffa657" };

const Robot = memo(function Robot({
  model,
  poses,
  contacts,
  animate,
  sample,
}: {
  model: Model;
  poses: Record<string, BodyPose>;
  contacts?: ReplayViewState["contacts"];
  animate?: boolean;
  sample?: PlaybackSample;
}) {
  const parts = useMemo(
    () =>
      Object.entries(model.mesh).map(([name, data]) => {
        const geometry = new BufferGeometry();
        geometry.setAttribute(
          "position",
          new Float32BufferAttribute(data.v, 3),
        );
        geometry.setIndex(data.f);
        geometry.computeVertexNormals();
        let offset = 0;
        const materials = data.colors.map(([count, rgb], i) => {
          geometry.addGroup(offset, count * 3, i);
          offset += count * 3;
          return new MeshStandardMaterial({
            color: new Color(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255),
            roughness: 0.65,
            metalness: 0.12,
            side: DoubleSide,
          });
        }).map((material) => {
          material.userData.base = material.color.clone();   // màu gốc, để pha màu va chạm rồi trả lại
          return material;
        });
        return { name, geometry, materials };
      }),
    [model],
  );
  useEffect(
    () => () => {
      parts.forEach((p) => {
        p.geometry.dispose();
        p.materials.forEach((m) => m.dispose());
      });
    },
    [parts],
  );
  useEffect(() => {
    // Màu khâu đang va chạm: đỏ = chạm hộp, tím = chạm bàn, hồng = chạm bát, lục lam = chạm camera cổ tay (hoặc chính camera khi đang chạm).
    // Pha thẳng vào màu vật liệu (60%) cộng phát sáng, vì cánh tay màu vàng nên chỉ phát sáng thì rất nhạt.
    const cam = contacts?.cam ?? [];
    parts.forEach((part) =>
      part.materials.forEach((material) => {
        const tint = contacts?.box.includes(part.name)
          ? "#ff2d2d"
          : contacts?.table.includes(part.name)
            ? "#a855f7"
            : contacts?.bowl.includes(part.name)
              ? "#ec4899"
              : cam.includes(part.name) || (cam.length > 0 && part.name === "wrist_cam_arm")
                ? "#12d6e0"
                : null;
        const base = material.userData.base as Color;
        if (tint) {
          material.color.copy(base).lerp(new Color(tint), 0.6);
          material.emissive.set(tint);
          material.emissiveIntensity = 0.7;
        } else {
          material.color.copy(base);
          material.emissive.set("#000000");
          material.emissiveIntensity = 0;
        }
      }),
    );
  }, [parts, contacts]);
  return (
    <>
      {parts.map(({ name, geometry, materials }) => {
        const pose = poses[name];
        if (!pose) return null;
        return (
          <SmoothPose key={name} pose={pose} animate={animate} sample={sample}>
            <mesh
              geometry={geometry}
              material={materials}
              castShadow
              receiveShadow
              dispose={null}
            />
          </SmoothPose>
        );
      })}
    </>
  );
});

function Movable({
  id,
  position,
  selected,
  onSelect,
  onMove,
  children,
  vertical = false,
  animate = false,
  sample,
  orientation,
}: {
  id: string;
  position: Vec3;
  selected: string;
  onSelect?: (id: string) => void;
  onMove?: (id: string, p: Vec3) => void;
  children: React.ReactNode;
  vertical?: boolean;
  animate?: boolean;
  sample?: PlaybackSample;
  orientation?: [number, number, number, number];
}) {
  const group = useRef<Group>(null);
  const body = (
    <group
      ref={group}
      position={position}
      onClick={
        onSelect
          ? (e) => {
              e.stopPropagation();
              onSelect(id);
            }
          : undefined
      }
    >
      {children}
    </group>
  );
  if (!onMove)
    return (
      <SmoothPose
        position={position}
        orientation={orientation}
        animate={animate}
        sample={sample}
      >
        {children}
      </SmoothPose>
    );
  return (
    <>
      {body}
      {selected === id && onMove && (
        <TransformControls
          object={group as React.RefObject<Group>}
          mode="translate"
          showZ={vertical}
          size={0.65}
          onMouseUp={() => {
            if (group.current)
              onMove(id, group.current.position.toArray() as Vec3);
          }}
        />
      )}
    </>
  );
}
export function SceneView({
  model,
  poses,
  objects,
  bowl,
  bowlGeoms,
  bowlOrigin,
  bowlColor = "#729df0",
  ee,
  selected = "",
  onSelect,
  onMove,
  origin = BASE_ORIGIN,
  view,
  sensor,
  onOrbit,
  camMarker,
  mjCameras,
  zoomHost,
  sensorLabel = "Camera cổ tay",
  lines,
  target,
  markers,
  contacts,
  region,
  zones,
  showRegion = true,
  showDemoZones = false,
  animate = false,
  sample,
}: {
  model: Model;
  poses: Record<string, BodyPose>;
  objects: Item[];
  bowl: Vec3;
  bowlGeoms: BowlGeom[];
  bowlOrigin: Vec3;
  bowlColor?: string;
  ee: Vec3;
  selected?: string;
  onSelect?: (id: string) => void;
  onMove?: (id: string, p: Vec3) => void;
  origin?: Vec3;
  view?: ViewCamera;
  sensor?: SensorCamera;
  onOrbit?: (view: ViewCamera) => void;
  camMarker?: CamPose;
  mjCameras?: MjCamera[];
  zoomHost?: HTMLElement | null;
  sensorLabel?: string;
  lines?: ReplayViewState["lines"];
  target?: Vec3 | null;
  markers?: ReplayViewState["markers"];
  contacts?: ReplayViewState["contacts"];
  region?: Region;
  zones?: PickZones | null;
  showRegion?: boolean;
  showDemoZones?: boolean;
  animate?: boolean;
  sample?: PlaybackSample;
}) {
  // Bàn vẽ đủ phủ vùng gắp và vùng hỗn hợp (tới giới hạn dừng của policy), chỉ cắt phần bàn trống xa phía sau cánh tay
  const [zoomAnchor, setZoomAnchor] = useLocalStorage({
    key: "sim-studio-3d-zoom-anchor",
    defaultValue: "center",
  });
  const controls = useRef<React.ComponentRef<typeof OrbitControls>>(null);
  const initialTarget = useRef<Vec3>(view ? [...view.t] : [origin[0], origin[1], 0.48]);
  function restoreCenter() {
    const orbit = controls.current;
    if (!orbit) return;
    // Dịch cả camera và đích cùng một đoạn để giữ góc nhìn và khoảng cách.
    orbit.object.position.sub(orbit.target);
    orbit.target.fromArray(initialTarget.current);
    orbit.object.position.add(orbit.target);
    orbit.update();
  }
  const stop = zones?.stop;
  const behind = (stop?.radius_m ?? region?.r_max ?? 0.44) * Math.cos(((stop?.angle_deg ?? 115) * Math.PI) / 180);
  const table = tableBounds(Math.max(-0.4, origin[1] + behind - 0.015));
  const zoomTabs = (
    <div role="group" aria-label="Điểm zoom 3D" style={{
      position: zoomHost ? "static" : "absolute", bottom: 34, left: 10, display: "flex", alignItems: "center",
      gap: 2, padding: 3, borderRadius: 6, background: "#172129ed", color: "#e7edf4",
      font: "12px system-ui",
    }}>
      <span style={{ padding: "0 4px" }}>Zoom</span>
      {(["center", "cursor"] as const).map(mode => (
        <button
          key={mode}
          type="button"
          aria-pressed={zoomAnchor === mode}
          title={mode === "center" ? "Zoom theo tâm ban đầu" : "Giữ Shift và lăn chuột để dùng tạm"}
          onClick={() => {
            if (mode === "center") restoreCenter();
            setZoomAnchor(mode);
          }}
          style={{
            padding: "4px 8px", border: 0, borderRadius: 4, cursor: "pointer",
            background: zoomAnchor === mode ? "#31675d" : "transparent", color: "inherit", font: "inherit",
          }}
        >
          {mode === "center" ? "Tâm" : "Con trỏ"}
        </button>
      ))}
      <small title="Shift + lăn chuột: zoom theo con trỏ" style={{ padding: "0 4px" }}>⇧ Shift</small>
    </div>
  );
  return (
    <div
      className="scene-canvas"
      aria-label={
        sensor ? "Góc nhìn camera cổ tay" : "Cảnh 3D của mô hình MuJoCo"
      }
    >
      <Canvas
        onWheelCapture={(event) => {
          const orbit = controls.current;
          if (!orbit) return;
          const cursor = event.shiftKey || zoomAnchor === "cursor";
          if (!cursor) restoreCenter();
          orbit.zoomToCursor = cursor;
        }}
        shadows
        onPointerDownCapture={() => {
          if (controls.current) controls.current.zoomToCursor = zoomAnchor === "cursor";
        }}
        onCreated={({ gl }) => {
          gl.domElement.dataset.renderer = "three-webgl";
        }}
        dpr={[1, 1.5]}
        camera={{
          position: [0.68, -0.9, 1.0],
          up: [0, 0, 1],
          fov: 38,
          near: 0.01,
          far: 20,
        }}
        frameloop="demand"
        fallback={
          <p>
            Trình duyệt cần WebGL để hiển thị 3D. Bạn vẫn có thể chỉnh cảnh bằng
            tọa độ XY.
          </p>
        }
      >
        <color attach="background" args={["#151b20"]} />
        <ambientLight intensity={1.4} />
        <directionalLight
          position={[1, -0.5, 2]}
          intensity={2}
          castShadow
          shadow-mapSize={[1024, 1024]}
          shadow-camera-left={-1}
          shadow-camera-right={1}
          shadow-camera-top={1}
          shadow-camera-bottom={-1}
          shadow-bias={-0.0001}
        />
        <directionalLight position={[-1, 1, 1]} intensity={1} />
        {/* Chỉ giữ phần bàn từ ngay sau đế trở ra (không vẽ 25 cm bàn trống phía sau cánh tay) */}
        <mesh position={[0, (table.y0 + table.y1) / 2, 0.4]} receiveShadow>
          <boxGeometry args={[table.x1 - table.x0, table.y1 - table.y0, 0.04]} />
          <meshStandardMaterial color="#354149" roughness={0.9} />
        </mesh>
        {!sensor && <TableGrid origin={origin} bounds={table} />}
        {!sensor && <RadiusRuler origin={origin} bounds={table} />}
        {!sensor && <BaseAxes origin={origin} />}
        {!sensor && camMarker && <CameraMarker pose={camMarker} label="rear (đang chỉnh)" />}
        {!sensor && mjCameras?.map((c) => <MjCameraMarker key={c.name} cam={c} color={MJ_CAM_COLORS[c.name] ?? "#9aa7b0"} />)}
        {/* Vùng gắp vẽ cả trong ảnh camera (sensor) khi Lab truyền zones: xem vùng gắp nằm đâu trong ảnh model thấy */}
        {showRegion && zones && <PickZones3D zones={zones} bounds={table} />}
        {region && showRegion && <ReachBoundary region={region} />}
        {region && showDemoZones && <DemoZones3D region={region} />}
        {!sensor &&
          lines
            ?.filter((line) => line.points.length > 1)
            .map((line, k) => (
              <Line
                key={k}
                points={line.points}
                color={line.color}
                opacity={line.opacity}
                transparent
                lineWidth={line.width}
                dashed={line.dashed}
                dashSize={0.012}
                gapSize={0.006}
                depthWrite={false}
              />
            ))}
        {!sensor && target && markers?.link && (
          <Line points={[ee, target]} color="#ffd35a" lineWidth={3} depthTest={false} depthWrite={false} renderOrder={10} />
        )}
        {!sensor && markers?.hand && (
          <mesh position={ee} renderOrder={11}>
            <sphereGeometry args={[0.008, 16, 16]} />
            <meshBasicMaterial color="#e879f9" depthTest={false} depthWrite={false} />
          </mesh>
        )}
        {!sensor && target && markers?.target && (
          <mesh position={target} renderOrder={12}>
            <sphereGeometry args={[0.009, 16, 16]} />
            <meshBasicMaterial color="#4ade80" depthTest={false} depthWrite={false} wireframe />
          </mesh>
        )}
        {!sensor &&
          (contacts?.tablePts ?? []).map((p, k) => (
            <mesh key={k} position={[p[0], p[1], p[2] + 0.001]}>
              <sphereGeometry args={[0.007, 12, 12]} />
              <meshBasicMaterial color="#a855f7" />
            </mesh>
          ))}
        <Robot
          model={model}
          poses={poses}
          contacts={sensor ? undefined : contacts}
          animate={animate}
          sample={sample}
        />
        {objects.map((obj) => (
          <Movable
            key={obj.id}
            id={obj.id}
            orientation={
              obj.quat || [
                Math.cos((obj.yaw * Math.PI) / 360),
                0,
                0,
                Math.sin((obj.yaw * Math.PI) / 360),
              ]
            }
            animate={animate}
            sample={sample}
            position={obj.pos || [obj.x, obj.y, 0.42 + (obj.size ?? 0.03) / 2]}
            selected={selected}
            onSelect={onSelect}
            onMove={onMove}
          >
            <mesh
              castShadow
              quaternion={
                onMove && obj.quat
                  ? [obj.quat[1], obj.quat[2], obj.quat[3], obj.quat[0]]
                  : undefined
              }
              rotation={
                onMove && !obj.quat
                  ? [0, 0, (obj.yaw * Math.PI) / 180]
                  : undefined
              }
            >
              {obj.type === "sphere" ? (
                <sphereGeometry args={[(obj.size ?? 0.03) / 2, 32, 24]} />
              ) : (
                <boxGeometry args={[obj.size ?? 0.03, obj.size ?? 0.03, obj.size ?? 0.03]} />
              )}
              <meshStandardMaterial color={obj.color} roughness={0.45} />
            </mesh>
          </Movable>
        ))}
        <Movable
          id="bowl"
          position={bowl}
          selected={selected}
          onSelect={onSelect}
          onMove={onMove}
        >
          {bowlGeoms.map((g, i) => (
            <mesh
              key={i}
              position={[
                g.pos[0] - bowlOrigin[0],
                g.pos[1] - bowlOrigin[1],
                g.pos[2] - bowlOrigin[2],
              ]}
              rotation={
                g.type === "cylinder" ? [Math.PI / 2, 0, 0] : [0, 0, g.yaw]
              }
              castShadow
              receiveShadow
            >
              {g.type === "cylinder" ? (
                <cylinderGeometry
                  args={[g.size[0], g.size[0], g.size[1] * 2, 64]}
                />
              ) : (
                <boxGeometry
                  args={[g.size[0] * 2, g.size[1] * 2, g.size[2] * 2]}
                />
              )}
              <meshStandardMaterial color={bowlColor} roughness={0.4} />
            </mesh>
          ))}
        </Movable>
        {onMove && (
          <Movable
            id="arm"
            position={ee}
            selected={selected}
            onSelect={onSelect}
            onMove={onMove}
            vertical
          >
            <mesh>
              <sphereGeometry args={[0.007, 16, 16]} />
              <meshBasicMaterial color="#cf9dff" />
            </mesh>
          </Movable>
        )}
        {!sensor && (
          <OrbitControls
            ref={controls}
            makeDefault
            zoomToCursor={zoomAnchor === "cursor"}
            target={view ? undefined : [origin[0], origin[1], 0.48]}
            minDistance={0.25}
            maxDistance={2.5}
            maxPolarAngle={Math.PI * 0.49}
          />
        )}
        {sensor ? (
          <SensorRig sensor={sensor} animate={animate} sample={sample} />
        ) : (
          <SceneRig view={view} ee={ee} onOrbit={onOrbit} />
        )}
        {!sensor && (
          <GizmoHelper alignment="bottom-right" margin={[65, 65]}>
            <GizmoViewport
              axisColors={["#ed8f87", "#75d7b4", "#8daff7"]}
              labelColor="#10171b"
            />
          </GizmoHelper>
        )}
      </Canvas>
      {!sensor && (zoomHost ? createPortal(zoomTabs, zoomHost) : zoomTabs)}
      <div className="canvas-caption">
        {sensor ? (
          sensorLabel
        ) : (
          <>
            SO-101 <span>·</span>{" "}
            {onMove
              ? "Chọn vật để kéo trục · chuột phải dịch · lăn để zoom"
              : "Phát lại trạng thái đã ghi từ MuJoCo"}
          </>
        )}
      </div>
    </div>
  );
}
