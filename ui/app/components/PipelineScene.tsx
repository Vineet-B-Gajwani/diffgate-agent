"use client";

import { Sparkles } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";

const COUNT = 6;
const NODE_COLORS = ["#8b9bff", "#8b9bff", "#8b9bff", "#8b9bff", "#8b9bff", "#ffc857"];

let glowTexture: THREE.CanvasTexture | null = null;
function getGlow() {
  if (!glowTexture) {
    const size = 128;
    const c = document.createElement("canvas");
    c.width = c.height = size;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    grad.addColorStop(0, "rgba(255,255,255,1)");
    grad.addColorStop(0.2, "rgba(255,255,255,0.45)");
    grad.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, size, size);
    glowTexture = new THREE.CanvasTexture(c);
  }
  return glowTexture;
}

function Glow({ color, size }: { color: string; size: number }) {
  return (
    <sprite scale={[size, size, 1]}>
      <spriteMaterial
        map={getGlow()}
        color={color}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </sprite>
  );
}

function Helix() {
  const group = useRef<THREE.Group>(null);
  const pulses = useRef<(THREE.Group | null)[]>([]);

  const curve = useMemo(() => {
    const pts = Array.from({ length: 90 }, (_, i) => {
      const t = i / 89;
      const a = t * Math.PI * 3.2 - 0.6;
      return new THREE.Vector3((t - 0.5) * 11.5, Math.sin(a) * 1.7, Math.cos(a) * 2.3);
    });
    return new THREE.CatmullRomCurve3(pts);
  }, []);

  const nodes = useMemo(
    () => Array.from({ length: COUNT }, (_, i) => curve.getPointAt(i / (COUNT - 1))),
    [curve]
  );

  useFrame((state, dt) => {
    const g = group.current!;
    const t = state.clock.elapsedTime;
    const k = Math.min(dt * 3, 1);
    g.rotation.x = t * 0.12; // slow spin around the long axis: this is what makes it feel 3D
    g.rotation.y += (state.pointer.x * 0.25 - g.rotation.y) * k;
    g.position.y += (state.pointer.y * 0.25 - g.position.y) * k;
    pulses.current.forEach((p, i) => p?.position.copy(curve.getPointAt((t * 0.07 + i / 3) % 1)));
  });

  return (
    <group ref={group}>
      <mesh>
        <tubeGeometry args={[curve, 240, 0.014, 8, false]} />
        <meshBasicMaterial color="#6f7fff" transparent opacity={0.6} />
      </mesh>
      <mesh>
        <tubeGeometry args={[curve, 240, 0.05, 8, false]} />
        <meshBasicMaterial color="#6f7fff" transparent opacity={0.08} depthWrite={false} />
      </mesh>

      {nodes.map((p, i) => (
        <group key={i} position={p}>
          <mesh>
            <sphereGeometry args={[0.085, 24, 24]} />
            <meshBasicMaterial color={NODE_COLORS[i]} />
          </mesh>
          <Glow color={NODE_COLORS[i]} size={i === COUNT - 1 ? 1.5 : 1.1} />
        </group>
      ))}

      {[0, 1, 2].map((i) => (
        <group
          key={`pulse${i}`}
          ref={(el) => {
            pulses.current[i] = el;
          }}
        >
          <mesh>
            <sphereGeometry args={[0.05, 16, 16]} />
            <meshBasicMaterial color="#4ade80" />
          </mesh>
          <Glow color="#4ade80" size={0.7} />
        </group>
      ))}
    </group>
  );
}

export default function PipelineScene() {
  return (
    <Canvas
      camera={{ position: [0, 0, 9], fov: 40 }}
      dpr={[1, 1.75]}
      eventSource={document.body}
      eventPrefix="client"
    >
      <Helix />
      <Sparkles count={80} scale={[13, 7, 6]} size={2.4} speed={0.25} opacity={0.5} color="#9aa7ff" />
    </Canvas>
  );
}