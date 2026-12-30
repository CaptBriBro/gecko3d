import * as THREE from 'three';

export interface ResizeFaceInfo {
  axis: 0 | 1 | 2;
  sign: 1 | -1;
  center: THREE.Vector3;
  sizeBeforeMm: number;
  faceWidth: number;
  faceHeight: number;
  faceQuat: THREE.Quaternion;
  normal: THREE.Vector3;
  planeMesh: THREE.Mesh;
  borderLine: THREE.Line;
  arrow: THREE.ArrowHelper;
  colorHex: number;
}

const AXIS_COLORS: readonly number[] = [0xf28b82, 0x81c995, 0x7ab8f5];
const AXIS_UNITS: readonly THREE.Vector3[] = [
  new THREE.Vector3(1, 0, 0),
  new THREE.Vector3(0, 1, 0),
  new THREE.Vector3(0, 0, 1)
];

function makeFaceBasis(axis: 0 | 1 | 2, sign: 1 | -1): { quat: THREE.Quaternion; normal: THREE.Vector3; uVec: THREE.Vector3; vVec: THREE.Vector3 } {
  const normal = AXIS_UNITS[axis].clone().multiplyScalar(sign);
  let uVec: THREE.Vector3;
  let vVec: THREE.Vector3;
  if (axis === 0) {
    // ±X faces: local plane spans Y and Z.
    uVec = new THREE.Vector3(0, sign, 0);
    vVec = new THREE.Vector3(0, 0, 1);
  } else if (axis === 1) {
    // ±Y faces: local plane spans X and Z.
    uVec = new THREE.Vector3(-sign, 0, 0);
    vVec = new THREE.Vector3(0, 0, 1);
  } else {
    // ±Z faces: local plane spans X and Y.
    uVec = new THREE.Vector3(sign, 0, 0);
    vVec = new THREE.Vector3(0, 1, 0);
  }
  const basis = new THREE.Matrix4().makeBasis(uVec, vVec, normal);
  const quat = new THREE.Quaternion().setFromRotationMatrix(basis);
  return { quat, normal, uVec, vVec };
}

export function clearResizeFaces(g: THREE.Group) {
  for (const child of [...g.children]) {
    g.remove(child);
    child.traverse((o) => {
      if (o instanceof THREE.Mesh || o instanceof THREE.Line) {
        o.geometry.dispose();
        if (Array.isArray(o.material)) o.material.forEach((m) => m.dispose());
        else (o.material as THREE.Material).dispose();
      }
    });
  }
}

/**
 * Build sleek CAD Push/Pull face zones (no floating cubes!).
 * Faces stay subtle with hairline borders until hovered or dragged.
 */
export function buildResizeFaceZones(
  resizeGroup: THREE.Group,
  selectedGroup: THREE.Group
): THREE.Mesh[] {
  clearResizeFaces(resizeGroup);
  selectedGroup.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(selectedGroup);
  if (b.isEmpty()) return [];

  const center = b.getCenter(new THREE.Vector3());
  const size = b.getSize(new THREE.Vector3());
  const arrowLen = Math.max(2.2, Math.min(9, size.length() * 0.14));
  const hitMeshes: THREE.Mesh[] = [];

  for (const axis of [0, 1, 2] as const) {
    const colorHex = AXIS_COLORS[axis];
    const sizeBeforeMm = size.getComponent(axis);

    for (const sign of [1, -1] as const) {
      const { quat, normal, uVec, vVec } = makeFaceBasis(axis, sign);
      const faceW = Math.abs(uVec.dot(size));
      const faceH = Math.abs(vVec.dot(size));
      const faceCenter = center.clone().addScaledVector(normal, sizeBeforeMm / 2 + 0.08);

      // Interactive face plane (nearly invisible until hovered).
      const planeMat = new THREE.MeshBasicMaterial({
        color: colorHex,
        transparent: true,
        opacity: 0.0,
        depthTest: false,
        side: THREE.DoubleSide
      });
      const planeMesh = new THREE.Mesh(
        new THREE.PlaneGeometry(Math.max(1, faceW), Math.max(1, faceH)),
        planeMat
      );
      planeMesh.position.copy(faceCenter);
      planeMesh.quaternion.copy(quat);
      planeMesh.renderOrder = 10;

      // Subtle hairline perimeter border shown on hover/resize mode.
      const hw = Math.max(0.5, faceW / 2);
      const hh = Math.max(0.5, faceH / 2);
      const borderPts = [
        new THREE.Vector3(-hw, -hh, 0.01),
        new THREE.Vector3(hw, -hh, 0.01),
        new THREE.Vector3(hw, hh, 0.01),
        new THREE.Vector3(-hw, hh, 0.01),
        new THREE.Vector3(-hw, -hh, 0.01)
      ];
      const borderMat = new THREE.LineBasicMaterial({
        color: colorHex,
        transparent: true,
        opacity: 0.32,
        depthTest: false
      });
      const borderLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(borderPts), borderMat);
      borderLine.position.copy(faceCenter);
      borderLine.quaternion.copy(quat);
      borderLine.renderOrder = 11;

      // Sleek push/pull arrow (hidden until hovered/dragged).
      const arrow = new THREE.ArrowHelper(
        normal,
        faceCenter,
        arrowLen,
        colorHex,
        arrowLen * 0.32,
        arrowLen * 0.2
      );
      arrow.visible = false;
      arrow.renderOrder = 14;
      arrow.traverse((o) => {
        if (o instanceof THREE.Mesh || o instanceof THREE.Line) {
          (o.material as THREE.Material).depthTest = false;
        }
      });

      const info: ResizeFaceInfo = {
        axis,
        sign,
        center: center.clone(),
        sizeBeforeMm,
        faceWidth: faceW,
        faceHeight: faceH,
        faceQuat: quat.clone(),
        normal: normal.clone(),
        planeMesh,
        borderLine,
        arrow,
        colorHex
      };
      planeMesh.userData.resizeFace = info;

      resizeGroup.add(planeMesh, borderLine, arrow);
      hitMeshes.push(planeMesh);
    }
  }
  return hitMeshes;
}

export function setResizeFaceHighlighted(info: ResizeFaceInfo | null, active: boolean) {
  if (!info) return;
  (info.planeMesh.material as THREE.MeshBasicMaterial).opacity = active ? 0.24 : 0.0;
  (info.borderLine.material as THREE.LineBasicMaterial).opacity = active ? 0.95 : 0.32;
  info.arrow.visible = active;
}

export function updateResizeFaceDuringDrag(
  info: ResizeFaceInfo,
  nextCenter: THREE.Vector3,
  nextSizeMm: number
) {
  const facePos = nextCenter.clone().addScaledVector(info.normal, nextSizeMm / 2 + 0.08);
  info.planeMesh.position.copy(facePos);
  info.borderLine.position.copy(facePos);
  info.arrow.position.copy(facePos);
}
