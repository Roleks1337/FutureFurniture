"use client";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Canvas, useThree, useFrame } from "@react-three/fiber";
import { OrbitControls, Environment, Grid } from "@react-three/drei";

interface MeshData {
  partIndex: number;
  vertices: number[];
  normals: number[];
  indices: number[];
  color: string;
}

interface ThreeViewerProps {
  meshes: MeshData[];
  selectedParts?: number[];
  highlightedParts?: number[];
  onPartClick?: (partIndex: number) => void;
}

function PartMesh({
  mesh,
  isSelected,
  isHighlighted,
  isContextPart,
  onPartClick,
}: {
  mesh: MeshData;
  isSelected: boolean;
  isHighlighted: boolean;
  isContextPart: boolean;
  onPartClick?: (partIndex: number) => void;
}) {
  const meshRef = useRef<THREE.Mesh>(null!);
  const [hovered, setHovered] = useState(false);

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(mesh.vertices, 3));
  geometry.setAttribute("normal", new THREE.Float32BufferAttribute(mesh.normals, 3));
  geometry.setIndex(mesh.indices);

  const baseColor = new THREE.Color(mesh.color);
  const color = isContextPart
    ? new THREE.Color(0x444444)
    : isSelected || isHighlighted
    ? new THREE.Color(0xd4a843)
    : hovered
    ? baseColor.clone().lerp(new THREE.Color(0xffffff), 0.3)
    : baseColor;

  const opacity = isContextPart ? 0.35 : 1.0;

  return (
    <mesh
      ref={meshRef}
      geometry={geometry}
      onClick={(e) => {
        e.stopPropagation();
        onPartClick?.(mesh.partIndex);
      }}
      onPointerOver={(e) => { e.stopPropagation(); setHovered(true); }}
      onPointerOut={() => setHovered(false)}
    >
      <meshStandardMaterial
        color={color}
        transparent={isContextPart}
        opacity={opacity}
        roughness={0.6}
        metalness={0.05}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function SceneContent({
  meshes,
  selectedParts,
  highlightedParts,
  contextParts,
  onPartClick,
}: ThreeViewerProps & { contextParts?: number[] }) {
  const { camera } = useThree();

  useEffect(() => {
    // IKEA-style isometric camera: Z-up, front-left view
    camera.up.set(0, 0, 1);
    if (meshes.length > 0) {
      // Compute overall bounding box
      let minX = Infinity, maxX = -Infinity;
      let minY = Infinity, maxY = -Infinity;
      let minZ = Infinity, maxZ = -Infinity;
      meshes.forEach((m) => {
        for (let i = 0; i < m.vertices.length; i += 3) {
          minX = Math.min(minX, m.vertices[i]);
          maxX = Math.max(maxX, m.vertices[i]);
          minY = Math.min(minY, m.vertices[i + 1]);
          maxY = Math.max(maxY, m.vertices[i + 1]);
          minZ = Math.min(minZ, m.vertices[i + 2]);
          maxZ = Math.max(maxZ, m.vertices[i + 2]);
        }
      });
      const cx = (minX + maxX) / 2;
      const cy = (minY + maxY) / 2;
      const cz = (minZ + maxZ) / 2;
      const size = Math.max(maxX - minX, maxY - minY, maxZ - minZ);
      const dist = size * 2.2;
      camera.position.set(cx - dist * 0.6, cy - dist * 0.9, cz + dist * 0.7);
      camera.lookAt(cx, cy, cz);
    }
  }, [meshes, camera]);

  return (
    <>
      <ambientLight intensity={0.6} />
      <directionalLight position={[10, 10, 15]} intensity={1.2} castShadow />
      <directionalLight position={[-5, -5, 5]} intensity={0.4} />
      <OrbitControls
        makeDefault
        enableDamping
        dampingFactor={0.08}
        zoomSpeed={0.8}
      />
      {meshes.map((mesh) => (
        <PartMesh
          key={mesh.partIndex}
          mesh={mesh}
          isSelected={selectedParts?.includes(mesh.partIndex) ?? false}
          isHighlighted={highlightedParts?.includes(mesh.partIndex) ?? false}
          isContextPart={contextParts?.includes(mesh.partIndex) ?? false}
          onPartClick={onPartClick}
        />
      ))}
      <Grid
        args={[1000, 1000]}
        cellSize={50}
        cellThickness={0.5}
        cellColor="#1E1E1C"
        sectionSize={200}
        sectionThickness={1}
        sectionColor="#2E2B28"
        fadeDistance={2000}
        fadeStrength={1}
        rotation={[Math.PI / 2, 0, 0]}
        position={[0, 0, -0.1]}
      />
    </>
  );
}

export default function ThreeViewer({
  meshes,
  selectedParts,
  highlightedParts,
  onPartClick,
}: ThreeViewerProps) {
  if (!meshes || meshes.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center" style={{ background: "#111110" }}>
        <p style={{ color: "var(--text-muted)" }}>Brak danych geometrii</p>
      </div>
    );
  }

  return (
    <Canvas
      style={{ background: "#111110" }}
      camera={{ fov: 45, near: 0.1, far: 100000 }}
      gl={{ antialias: true, alpha: false }}
    >
      <SceneContent
        meshes={meshes}
        selectedParts={selectedParts}
        highlightedParts={highlightedParts}
        onPartClick={onPartClick}
      />
    </Canvas>
  );
}
