import * as THREE from "three";

export const connectionRoles = ["student", "enterprise", "school"] as const;
export type ConnectionRole = (typeof connectionRoles)[number];

class ConnectionCurve extends THREE.Curve<THREE.Vector3> {
  constructor() { super(); }
  getPoint(t: number, target = new THREE.Vector3()) {
    const a = t * Math.PI * 2;
    const radius = 1.13 + 0.38 * Math.cos(3 * a);
    return target.set(radius * Math.cos(2 * a), radius * Math.sin(2 * a), 0.57 * Math.sin(3 * a));
  }
}

/** One continuous trefoil divided into three matching, independently explorable pieces. */
export function createConnectionModel() {
  const curve = new ConnectionCurve();
  const segments = 360, sides = 32, perPart = segments / 3;
  const frames = curve.computeFrenetFrames(segments, true);
  const object = new THREE.Group();
  const materials = [0xb8c8e8, 0x829fe3, 0xb8abd4].map(color => new THREE.MeshPhysicalMaterial({
    color, metalness: 0.94, roughness: 0.2, clearcoat: 0.45,
    clearcoatRoughness: 0.23, iridescence: 0.18,
    iridescenceThicknessRange: [180, 300],
  }));
  const pieces: THREE.Mesh[] = [];
  const spread: THREE.Vector3[] = [];
  for (let part = 0; part < 3; part++) {
    const positions: number[] = [], indices: number[] = [];
    const center = new THREE.Vector3();
    for (let i = 0; i <= perPart; i++) {
      const globalIndex = part * perPart + i;
      const point = curve.getPoint(globalIndex / segments);
      center.add(point);
      for (let j = 0; j <= sides; j++) {
        const a = j / sides * Math.PI * 2;
        const c = Math.cos(a), s = Math.sin(a);
        const width = Math.sign(c) * Math.pow(Math.abs(c), 0.78) * 0.275;
        const depth = Math.sign(s) * Math.pow(Math.abs(s), 0.78) * 0.235;
        const vertex = point.clone()
          .addScaledVector(frames.normals[globalIndex], width)
          .addScaledVector(frames.binormals[globalIndex], depth);
        positions.push(vertex.x, vertex.y, vertex.z);
        if (i < perPart && j < sides) {
          const a0 = i * (sides + 1) + j, b = a0 + sides + 1;
          indices.push(a0, a0 + 1, b, b, a0 + 1, b + 1);
        }
      }
    }
    // Close the cut faces; they become visible when the connections are opened.
    for (const [row, reverse] of [[0, true], [perPart, false]] as const) {
      const point = curve.getPoint((part * perPart + row) / segments);
      const vertex = positions.length / 3;
      positions.push(point.x, point.y, point.z);
      for (let j = 0; j < sides; j++) {
        const a = row * (sides + 1) + j;
        indices.push(vertex, reverse ? a + 1 : a, reverse ? a : a + 1);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geometry.setIndex(indices);
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
    const piece = new THREE.Mesh(geometry, materials[part]);
    piece.name = connectionRoles[part];
    piece.userData.role = connectionRoles[part];
    pieces.push(piece);
    spread.push(center.divideScalar(perPart + 1).normalize().multiplyScalar(0.58));
    object.add(piece);
  }
  return { object, pieces, materials, spread, dispose() {
    pieces.forEach(piece => piece.geometry.dispose());
    materials.forEach(material => material.dispose());
  }};
}
