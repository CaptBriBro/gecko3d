import * as THREE from 'three';
import type { CadObject } from '$lib/models/project';
import {
  computeFeatureFootprint,
  computeFeatureMargins,
  faceLocalToVec3,
  getFaceFrame,
  getFeatureFace,
  getFloorInsetAt,
  getSymmetricPositions,
  getTimelineBounds,
  type FaceFrame,
  type PlacedFeature
} from '$lib/editor/facePlacement';

export interface FeatureOverlayData {
  object: CadObject;
  feature: PlacedFeature;
  error?: boolean;
  jointPreview?: {
    style: string;
    role: 'a' | 'b';
    taper: number;
    collar?: number;
    angle?: number;
  };
  gridPreview?: {
    pattern: 'square' | 'hex' | 'round' | 'diamond' | 'triangle' | 'voronoi';
    pitch: number;
    web: number;
    border: number;
    angle: number;
    protectX?: number;
    protectY?: number;
    protectRadius?: number;
  };
  openingPreview?: {
    width: number;
    length: number;
    border: number;
    through: boolean;
  };
  hatchPreview?: {
    openingWidth: number;
    openingLength: number;
    overlap: number;
    railWall: number;
    magnet?: boolean;
    magnetDiameter?: number;
    isOpen?: boolean;
  };
}

export interface FeatureDragState {
  frame: FaceFrame;
  objectMatrix: THREE.Matrix4;
  objectMatrixInv: THREE.Matrix4;
  worldPlane: THREE.Plane;
  startLocalU: number;
  startLocalV: number;
  startFeatX: number;
  startFeatY: number;
  lastX: number;
  lastY: number;
  data: FeatureOverlayData;
}

function makeTextSprite(text: string, colorHex: string): THREE.Sprite {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.clearRect(0, 0, 256, 64);
    ctx.fillStyle = 'rgba(13, 20, 28, 0.88)';
    ctx.strokeStyle = colorHex;
    ctx.lineWidth = 3;
    const r = 14;
    ctx.beginPath();
    ctx.roundRect(8, 8, 240, 48, r);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#f2f7fc';
    ctx.font = 'bold 26px ui-monospace, SFMono-Regular, Menlo, monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, 128, 33);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.minFilter = THREE.LinearFilter;
  const mat = new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true });
  const sprite = new THREE.Sprite(mat);
  sprite.renderOrder = 22;
  sprite.userData.isOverlayLabel = true;
  return sprite;
}

export function clearOverlayGroup(g: THREE.Group) {
  for (const child of [...g.children]) {
    g.remove(child);
    child.traverse((o) => {
      if (o instanceof THREE.Mesh || o instanceof THREE.Line || o instanceof THREE.Sprite) {
        if (o instanceof THREE.Sprite) {
          const mat = o.material as THREE.SpriteMaterial;
          mat.map?.dispose();
          mat.dispose();
        } else {
          o.geometry.dispose();
          if (Array.isArray(o.material)) o.material.forEach((m) => m.dispose());
          else (o.material as THREE.Material).dispose();
        }
      }
    });
  }
}

export function objectToMatrix(obj: CadObject): THREE.Matrix4 {
  const pos = new THREE.Vector3(...obj.position);
  const euler = new THREE.Euler(obj.rotation[0], obj.rotation[1], obj.rotation[2], 'XYZ');
  const quat = new THREE.Quaternion().setFromEuler(euler);
  const scale = new THREE.Vector3(...obj.scale);
  return new THREE.Matrix4().compose(pos, quat, scale);
}

const fmt = (n: number) => `${Number(n.toFixed(1))} mm`;

export function rebuildFeatureOverlay(
  group: THREE.Group,
  data: FeatureOverlayData | null,
  overridePos?: { x: number; y: number }
): { frame: FaceFrame; objectMatrix: THREE.Matrix4 } | null {
  clearOverlayGroup(group);
  const timeline = data?.object.timeline;
  if (!data || !timeline) return null;
  const { object, feature } = data;
  const liveFeat: PlacedFeature = overridePos
    ? { ...feature, x: overridePos.x, y: overridePos.y }
    : feature;

  const face = getFeatureFace(liveFeat);
  const bounds = getTimelineBounds(timeline, liveFeat.id);
  const frame = getFaceFrame(bounds, face);
  const fp = computeFeatureFootprint(liveFeat, frame.depthSpan);
  const margins = computeFeatureMargins(frame, liveFeat);
  const mat = objectToMatrix(object);

  const jp = data.jointPreview;
  const isDovetail = jp?.style === 'dovetail';
  const isTrapezoid = jp?.style === 'trapezoid';
  const isSnap = jp?.style === 'snap';
  const isFemaleJoint = jp?.role === 'b';

  const colorHex = data.error
    ? '#ef6b73'
    : isFemaleJoint
      ? '#f29c5c'
      : margins.status === 'ok'
        ? '#4fd1b5'
        : margins.status === 'rim'
          ? '#f2be5c'
          : margins.status === 'cavity'
            ? '#f0944d'
            : '#ef6b73';
  const colorNum = new THREE.Color(colorHex).getHex();

  const inner = new THREE.Group();
  inner.applyMatrix4(mat);
  group.add(inner);

  const xAxis = new THREE.Vector3(...frame.xDir);
  const yAxis = new THREE.Vector3(...frame.yDir);
  const nAxis = new THREE.Vector3(...frame.normal);
  // Guarantee a right-handed pure rotation matrix (det = +1); mirror normals like -X would otherwise distort the quaternion.
  const zAxis = new THREE.Vector3().crossVectors(xAxis, yAxis).normalize();
  const basisMat = new THREE.Matrix4().makeBasis(xAxis, yAxis, zAxis);
  const basisQuat = new THREE.Quaternion().setFromRotationMatrix(basisMat);

  const floorInset = getFloorInsetAt(frame, bounds.shell, liveFeat.x, liveFeat.y);
  // Highlight the active selected face clearly in translucent blue right on the 3D solid.
  const activeFacePad = new THREE.Mesh(
    new THREE.PlaneGeometry(frame.width, frame.height),
    new THREE.MeshBasicMaterial({
      color: data.error ? 0xef6b73 : 0x3fa9f5,
      transparent: true,
      opacity: data.error ? 0.28 : floorInset > 0 ? 0.14 : 0.24,
      depthTest: false,
      side: THREE.DoubleSide
    })
  );
  activeFacePad.position.set(
    ...faceLocalToVec3(frame, (frame.uMin + frame.uMax) / 2, (frame.vMin + frame.vMax) / 2, 0.06 - floorInset)
  );
  activeFacePad.quaternion.copy(basisQuat);
  activeFacePad.renderOrder = 15;
  inner.add(activeFacePad);

  const fPts = [
    new THREE.Vector3(...faceLocalToVec3(frame, frame.uMin, frame.vMin, 0.09)),
    new THREE.Vector3(...faceLocalToVec3(frame, frame.uMax, frame.vMin, 0.09)),
    new THREE.Vector3(...faceLocalToVec3(frame, frame.uMax, frame.vMax, 0.09)),
    new THREE.Vector3(...faceLocalToVec3(frame, frame.uMin, frame.vMax, 0.09)),
    new THREE.Vector3(...faceLocalToVec3(frame, frame.uMin, frame.vMin, 0.09))
  ];
  const faceLine = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(fPts),
    new THREE.LineBasicMaterial({ color: 0x5eb8ff, depthTest: false, transparent: true, opacity: 0.95 })
  );
  faceLine.renderOrder = 16;
  inner.add(faceLine);

  const gp = data.gridPreview;
  if (gp) {
    // Draw live grid cell pattern directly on the active 3D face matching surface_grid.py.
    const pitch = Math.max(2, gp.pitch);
    const web = Math.max(0.5, gp.web);
    const border = Math.max(0.5, gp.border);
    const half = (pitch - web) / 2;
    const u0 = frame.uMin + border;
    const u1 = frame.uMax - border;
    const v0 = frame.vMin + border;
    const v1 = frame.vMax - border;
    const fcx = (frame.uMin + frame.uMax) / 2;
    const fcy = (frame.vMin + frame.vMax) / 2;
    const dy = pitch * (gp.pattern === 'hex' || gp.pattern === 'triangle' || gp.pattern === 'voronoi' ? Math.sqrt(3) / 2 : 1);
    const theta = (gp.angle * Math.PI) / 180;
    const ct = Math.cos(theta);
    const st = Math.sin(theta);
    const rot = (lx: number, ly: number): [number, number] => [fcx + ct * lx - st * ly, fcy + st * lx + ct * ly];
    const radius = Math.hypot(frame.width, frame.height) / 2;
    const nx = Math.min(18, Math.ceil(radius / pitch) + 1);
    const ny = Math.min(18, Math.ceil(radius / dy) + 1);

    // Inner safe border outline
    if (u1 > u0 && v1 > v0) {
      const bPts = [
        new THREE.Vector3(...faceLocalToVec3(frame, u0, v0, 0.14)),
        new THREE.Vector3(...faceLocalToVec3(frame, u1, v0, 0.14)),
        new THREE.Vector3(...faceLocalToVec3(frame, u1, v1, 0.14)),
        new THREE.Vector3(...faceLocalToVec3(frame, u0, v1, 0.14)),
        new THREE.Vector3(...faceLocalToVec3(frame, u0, v0, 0.14))
      ];
      const bLine = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(bPts),
        new THREE.LineBasicMaterial({ color: 0x6ecbff, transparent: true, opacity: 0.75, depthTest: false })
      );
      bLine.renderOrder = 17;
      inner.add(bLine);
    }

    if (half > 0.15 && u1 > u0 && v1 > v0) {
      let drawn = 0;
      const cellMat = new THREE.MeshBasicMaterial({
        color: colorNum,
        transparent: true,
        opacity: 0.58,
        depthTest: false,
        side: THREE.DoubleSide
      });
      const edgeMat = new THREE.LineBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.65,
        depthTest: false
      });
      for (let j = -ny; j <= ny && drawn < 180; j++) {
        for (let i = -nx; i <= nx && drawn < 180; i++) {
          const lx = i * pitch + (gp.pattern === 'hex' && Math.abs(j) % 2 === 1 ? pitch / 2 : 0);
          const ly = j * dy;
          let pts2: [number, number][];
          if (gp.pattern === 'round') {
            pts2 = Array.from({ length: 16 }, (_, k) => {
              const a = (k / 16) * Math.PI * 2;
              return rot(lx + Math.cos(a) * half, ly + Math.sin(a) * half);
            });
          } else if (gp.pattern === 'square') {
            pts2 = [[-half, -half], [half, -half], [half, half], [-half, half]].map(([u, v]) => rot(lx + u, ly + v));
          } else if (gp.pattern === 'diamond') {
            pts2 = [[0, -half], [half, 0], [0, half], [-half, 0]].map(([u, v]) => rot(lx + u, ly + v));
          } else if (gp.pattern === 'triangle') {
            const up = (i + j) % 2 === 0;
            const r = half * 1.15;
            pts2 = [0, 1, 2].map((k) => {
              const a = ((up ? 90 : -90) + k * 120) * (Math.PI / 180);
              return rot(lx + Math.cos(a) * r, ly + Math.sin(a) * r);
            });
          } else {
            const r = (2 * half) / Math.sqrt(3);
            pts2 = [0, 1, 2, 3, 4, 5].map((k) => {
              const a = ((30 + 60 * k) * Math.PI) / 180;
              return rot(lx + Math.cos(a) * r, ly + Math.sin(a) * r);
            });
          }
          if (pts2.some(([px, py]) => px < u0 - 1e-4 || px > u1 + 1e-4 || py < v0 - 1e-4 || py > v1 + 1e-4)) continue;
          if (gp.protectRadius && gp.protectRadius > 0) {
            const px = fcx + (gp.protectX ?? 0);
            const py = fcy + (gp.protectY ?? 0);
            if (pts2.some(([u, v]) => Math.hypot(u - px, v - py) < gp.protectRadius!)) continue;
          }
          const sh = new THREE.Shape();
          sh.moveTo(pts2[0][0], pts2[0][1]);
          for (let k = 1; k < pts2.length; k++) sh.lineTo(pts2[k][0], pts2[k][1]);
          sh.closePath();
          const cm = new THREE.Mesh(new THREE.ShapeGeometry(sh), cellMat);
          cm.position.set(...faceLocalToVec3(frame, 0, 0, 0.16));
          cm.quaternion.copy(basisQuat);
          cm.renderOrder = 18;
          inner.add(cm);

          const lp = [...pts2, pts2[0]].map(([u, v]) => new THREE.Vector3(...faceLocalToVec3(frame, u, v, 0.19)));
          const cl = new THREE.Line(new THREE.BufferGeometry().setFromPoints(lp), edgeMat);
          cl.renderOrder = 19;
          inner.add(cl);
          drawn++;
        }
      }
    }
    return { frame, objectMatrix: mat };
  }

  const op = data.openingPreview;
  if (op) {
    // Draw inner cutout opening (amber/coral) + required solid border collar (blue/teal).
    const ow = Math.max(0.5, op.width);
    const ol = Math.max(0.5, op.length);
    const b = Math.max(0.2, op.border);
    const cx0 = liveFeat.x;
    const cy0 = liveFeat.y;
    const d = Math.max(0.2, Math.min(fp.depth, frame.depthSpan));

    const cutGeom = new THREE.BoxGeometry(ow, ol, d);
    const cutMesh = new THREE.Mesh(
      cutGeom,
      new THREE.MeshBasicMaterial({
        color: data.error || margins.status === 'outside' ? 0xef6b73 : 0xf29c5c,
        transparent: true,
        opacity: data.error ? 0.58 : 0.45,
        depthTest: false,
        side: THREE.DoubleSide
      })
    );
    cutMesh.position.set(...faceLocalToVec3(frame, cx0, cy0, -d / 2 + 0.08 - floorInset));
    cutMesh.quaternion.copy(basisQuat);
    cutMesh.renderOrder = 18;
    cutMesh.userData.isFeatureHandle = true;
    inner.add(cutMesh);

    const cutEdges = new THREE.LineSegments(
      new THREE.EdgesGeometry(cutGeom),
      new THREE.LineBasicMaterial({ color: 0xffe2ca, transparent: true, opacity: 0.9, depthTest: false })
    );
    cutEdges.position.copy(cutMesh.position);
    cutEdges.quaternion.copy(basisQuat);
    cutEdges.renderOrder = 19;
    inner.add(cutEdges);

    // Outer required border margin ring on the face plane
    const rPts = [
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - ow / 2 - b, cy0 - ol / 2 - b, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 + ow / 2 + b, cy0 - ol / 2 - b, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 + ow / 2 + b, cy0 + ol / 2 + b, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - ow / 2 - b, cy0 + ol / 2 + b, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - ow / 2 - b, cy0 - ol / 2 - b, 0.18 - floorInset))
    ];
    const rLine = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(rPts),
      new THREE.LineBasicMaterial({ color: 0x4fd1b5, transparent: true, opacity: 0.95, depthTest: false })
    );
    rLine.renderOrder = 20;
    inner.add(rLine);

    return { frame, objectMatrix: mat };
  }

  const hp = data.hatchPreview;
  if (hp) {
    // Draw realistic sliding hatch / cartridge frame + cutout + side rails + optional magnets.
    const ow = Math.max(2, hp.openingWidth);
    const ol = Math.max(2, hp.openingLength);
    const ov = Math.max(1, hp.overlap);
    const rw = Math.max(1, hp.railWall);
    const tw = ow + 2 * ov;
    const th = ol + 2 * ov;
    const cx0 = liveFeat.x;
    const cy0 = liveFeat.y;
    const d = Math.max(0.5, Math.min(fp.depth, frame.depthSpan));

    // Outer frame footprint
    const frameRect = new THREE.Mesh(
      new THREE.PlaneGeometry(tw, th),
      new THREE.MeshBasicMaterial({
        color: data.error ? 0xef6b73 : 0x4fd1b5,
        transparent: true,
        opacity: data.error ? 0.36 : 0.28,
        depthTest: false,
        side: THREE.DoubleSide
      })
    );
    frameRect.position.set(...faceLocalToVec3(frame, cx0, cy0, 0.12 - floorInset));
    frameRect.quaternion.copy(basisQuat);
    frameRect.renderOrder = 17;
    frameRect.userData.isFeatureHandle = true;
    inner.add(frameRect);

    const frameBorder = [
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - tw / 2, cy0 - th / 2, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 + tw / 2, cy0 - th / 2, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 + tw / 2, cy0 + th / 2, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - tw / 2, cy0 + th / 2, 0.18 - floorInset)),
      new THREE.Vector3(...faceLocalToVec3(frame, cx0 - tw / 2, cy0 - th / 2, 0.18 - floorInset))
    ];
    const fbLine = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(frameBorder),
      new THREE.LineBasicMaterial({ color: 0x4fd1b5, transparent: true, opacity: 0.95, depthTest: false })
    );
    fbLine.renderOrder = 19;
    inner.add(fbLine);

    // Inner opening cavity
    const cutGeom = new THREE.BoxGeometry(ow, ol, d);
    const cutMesh = new THREE.Mesh(
      cutGeom,
      new THREE.MeshBasicMaterial({
        color: 0xf29c5c,
        transparent: true,
        opacity: hp.isOpen ? 0.6 : 0.4,
        depthTest: false,
        side: THREE.DoubleSide
      })
    );
    cutMesh.position.set(...faceLocalToVec3(frame, cx0, cy0, -d / 2 + 0.08 - floorInset));
    cutMesh.quaternion.copy(basisQuat);
    cutMesh.renderOrder = 18;
    inner.add(cutMesh);

    // Two side sliding rails
    const railMat = new THREE.MeshBasicMaterial({
      color: 0x72b6f5,
      transparent: true,
      opacity: 0.55,
      depthTest: false,
      side: THREE.DoubleSide
    });
    for (const sign of [-1, 1] as const) {
      const rail = new THREE.Mesh(new THREE.PlaneGeometry(rw, th), railMat);
      rail.position.set(...faceLocalToVec3(frame, cx0 + sign * (tw / 2 - rw / 2), cy0, 0.22 - floorInset));
      rail.quaternion.copy(basisQuat);
      rail.renderOrder = 20;
      inner.add(rail);
    }

    // Optional magnets at bottom corners
    if (hp.magnet && hp.magnetDiameter) {
      const magMat = new THREE.MeshBasicMaterial({
        color: 0xffe082,
        transparent: true,
        opacity: 0.85,
        depthTest: false,
        side: THREE.DoubleSide
      });
      const r = Math.max(0.8, hp.magnetDiameter / 2);
      for (const sign of [-1, 1] as const) {
        const mag = new THREE.Mesh(new THREE.CircleGeometry(r, 20), magMat);
        mag.position.set(...faceLocalToVec3(frame, cx0 + sign * (ow / 2 + ov / 2), cy0 - th / 2 + ov / 2, 0.24 - floorInset));
        mag.quaternion.copy(basisQuat);
        mag.renderOrder = 21;
        inner.add(mag);
      }
    }

    return { frame, objectMatrix: mat };
  }

  // Render primary + all symmetric mirrored cutter previews.
  const depth = Math.max(0.2, Math.min(fp.depth, frame.depthSpan + 0.1));
  const symPositions = getSymmetricPositions(liveFeat.x, liveFeat.y, Boolean(liveFeat.mirror_x), Boolean(liveFeat.mirror_y));

  for (let idx = 0; idx < symPositions.length; idx++) {
    const [sxPos, syPos] = symPositions[idx];
    const isPrimary = idx === 0;
    const isOutward = jp ? jp.role === 'a' : liveFeat.kind === 'boss';
    let cutterGeom: THREE.BufferGeometry;
    if (isSnap) {
      const halfL = fp.h / 2;
      const hook = Math.max(0.5, Math.min(depth * 0.5, jp?.collar ?? 1.2));
      const sh = new THREE.Shape();
      if (isOutward) {
        // Cantilever beam with hook protruding on +V
        sh.moveTo(-halfL, 0);
        sh.lineTo(halfL, 0);
        sh.lineTo(halfL, depth * 0.55);
        sh.lineTo(halfL + hook, depth * 0.55);
        sh.lineTo(halfL + hook, depth * 0.72);
        sh.lineTo(halfL, depth);
        sh.lineTo(-halfL, depth);
      } else {
        // Female cavity pocket matching the hook shoulder
        sh.moveTo(-halfL, 0);
        sh.lineTo(halfL + hook, 0);
        sh.lineTo(halfL + hook, -depth);
        sh.lineTo(-halfL - hook, -depth);
        sh.lineTo(-halfL - hook, -depth * 0.55);
        sh.lineTo(-halfL, -depth * 0.55);
      }
      sh.closePath();
      const eg = new THREE.ExtrudeGeometry(sh, { depth: fp.w, bevelEnabled: false });
      eg.translate(0, 0, -fp.w / 2);
      const m = new THREE.Matrix4().set(0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1);
      eg.applyMatrix4(m);
      if (jp?.angle) eg.rotateZ((jp.angle * Math.PI) / 180);
      cutterGeom = eg;
    } else if (isDovetail) {
      const taper = Math.max(0.25, Math.min(0.95, jp!.taper || 0.65));
      const halfL = fp.h / 2;
      const neck = halfL * taper;
      // Cross-section in (V, depth) extruded along U (width).
      const sh = new THREE.Shape();
      if (isOutward) {
        sh.moveTo(-neck, 0);
        sh.lineTo(neck, 0);
        sh.lineTo(halfL, depth);
        sh.lineTo(-halfL, depth);
      } else {
        sh.moveTo(-neck, 0);
        sh.lineTo(neck, 0);
        sh.lineTo(halfL, -depth);
        sh.lineTo(-halfL, -depth);
      }
      sh.closePath();
      const eg = new THREE.ExtrudeGeometry(sh, { depth: fp.w, bevelEnabled: false });
      // Map shape(X=V, Y=depth, Z=U) -> local(X=U, Y=V, Z=normal).
      eg.translate(0, 0, -fp.w / 2);
      const m = new THREE.Matrix4().set(
        0, 0, 1, 0,
        1, 0, 0, 0,
        0, 1, 0, 0,
        0, 0, 0, 1
      );
      eg.applyMatrix4(m);
      cutterGeom = eg;
    } else if (isTrapezoid) {
      const taper = Math.max(0.25, Math.min(1, jp!.taper || 0.65));
      const hw = fp.w / 2;
      const hh = fp.h / 2;
      const sh = new THREE.Shape();
      sh.moveTo(-hw, -hh);
      sh.lineTo(hw, -hh);
      sh.lineTo(hw * taper, hh);
      sh.lineTo(-hw * taper, hh);
      sh.closePath();
      const eg = new THREE.ExtrudeGeometry(sh, { depth, bevelEnabled: false });
      eg.translate(0, 0, isOutward ? 0.05 : -depth + 0.1);
      cutterGeom = eg;
    } else if (fp.shape === 'rect') {
      cutterGeom = new THREE.BoxGeometry(fp.w, fp.h, depth);
    } else {
      cutterGeom = new THREE.CylinderGeometry(fp.w / 2, fp.w / 2, depth, 28);
      cutterGeom.rotateX(Math.PI / 2);
    }

    const cutterMesh = new THREE.Mesh(
      cutterGeom,
      new THREE.MeshBasicMaterial({
        color: colorNum,
        transparent: true,
        opacity: isPrimary ? 0.42 : 0.24,
        depthTest: false,
        side: THREE.DoubleSide
      })
    );
    if (isSnap || isDovetail || isTrapezoid) {
      cutterMesh.position.set(...faceLocalToVec3(frame, sxPos, syPos, 0.05 - floorInset));
    } else {
      const nOff = (isOutward ? depth / 2 + 0.05 : -depth / 2 + 0.1) - floorInset;
      cutterMesh.position.set(...faceLocalToVec3(frame, sxPos, syPos, nOff));
    }
    cutterMesh.quaternion.copy(basisQuat);
    cutterMesh.renderOrder = isPrimary ? 18 : 17;
    if (isPrimary) cutterMesh.userData.isFeatureHandle = true;
    inner.add(cutterMesh);

    if (isSnap || isDovetail || isTrapezoid) {
      const wire = new THREE.LineSegments(
        new THREE.EdgesGeometry(cutterGeom),
        new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.72, depthTest: false })
      );
      wire.position.copy(cutterMesh.position);
      wire.quaternion.copy(basisQuat);
      wire.renderOrder = 20;
      inner.add(wire);
    }

    const capGeom =
      fp.shape === 'rect'
        ? new THREE.PlaneGeometry(fp.w, fp.h)
        : new THREE.CircleGeometry(fp.w / 2, 28);
    const capMesh = new THREE.Mesh(
      capGeom,
      new THREE.MeshBasicMaterial({
        color: colorNum,
        transparent: true,
        opacity: isSnap || isDovetail || isTrapezoid ? 0.18 : isPrimary ? 0.56 : 0.34,
        depthTest: false,
        side: THREE.DoubleSide
      })
    );
    capMesh.position.set(...faceLocalToVec3(frame, sxPos, syPos, 0.16 - floorInset));
    capMesh.quaternion.copy(basisQuat);
    capMesh.renderOrder = isPrimary ? 19 : 18;
    if (isPrimary) capMesh.userData.isFeatureHandle = true;
    inner.add(capMesh);

    if (!isSnap && !isDovetail && !isTrapezoid) {
      const edgePts =
        fp.shape === 'rect'
          ? [
              new THREE.Vector3(...faceLocalToVec3(frame, sxPos - fp.w / 2, syPos - fp.h / 2, 0.21)),
              new THREE.Vector3(...faceLocalToVec3(frame, sxPos + fp.w / 2, syPos - fp.h / 2, 0.21)),
              new THREE.Vector3(...faceLocalToVec3(frame, sxPos + fp.w / 2, syPos + fp.h / 2, 0.21)),
              new THREE.Vector3(...faceLocalToVec3(frame, sxPos - fp.w / 2, syPos + fp.h / 2, 0.21)),
              new THREE.Vector3(...faceLocalToVec3(frame, sxPos - fp.w / 2, syPos - fp.h / 2, 0.21))
            ]
          : Array.from({ length: 33 }, (_, i) => {
              const a = (i / 32) * Math.PI * 2;
              return new THREE.Vector3(
                ...faceLocalToVec3(frame, sxPos + Math.cos(a) * (fp.w / 2), syPos + Math.sin(a) * (fp.h / 2), 0.21)
              );
            });
      const outline = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(edgePts),
        new THREE.LineBasicMaterial({ color: colorNum, depthTest: false, transparent: true, opacity: isPrimary ? 1 : 0.72 })
      );
      outline.renderOrder = 20;
      inner.add(outline);
    }
  }

  // 4 live 3D edge distance measurement lines + mm sprite labels.
  const labelScale = Math.max(0.8, Math.min(2.6, Math.max(frame.width, frame.height) * 0.085));
  const dims: { p1: [number, number]; p2: [number, number]; val: number }[] = [
    { p1: [frame.uMin, liveFeat.y], p2: [margins.uMin, liveFeat.y], val: margins.left },
    { p1: [margins.uMax, liveFeat.y], p2: [frame.uMax, liveFeat.y], val: margins.right },
    { p1: [liveFeat.x, frame.vMin], p2: [liveFeat.x, margins.vMin], val: margins.bottom },
    { p1: [liveFeat.x, margins.vMax], p2: [liveFeat.x, frame.vMax], val: margins.top }
  ];
  for (const d of dims) {
    const a = new THREE.Vector3(...faceLocalToVec3(frame, d.p1[0], d.p1[1], 0.25 - floorInset));
    const b = new THREE.Vector3(...faceLocalToVec3(frame, d.p2[0], d.p2[1], 0.25 - floorInset));
    const lineMat =
      d.val < 0
        ? new THREE.LineBasicMaterial({ color: 0xef6b73, depthTest: false })
        : new THREE.LineBasicMaterial({ color: colorNum, depthTest: false });
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]), lineMat);
    line.renderOrder = 21;
    inner.add(line);

    const mid = a.clone().add(b).multiplyScalar(0.5);
    const sprite = makeTextSprite(fmt(d.val), d.val < 0 ? '#ef6b73' : colorHex);
    sprite.position.copy(mid).addScaledVector(nAxis, 0.35);
    sprite.scale.set(labelScale * 2.2, labelScale * 0.55, 1);
    inner.add(sprite);
  }

  return { frame, objectMatrix: mat };
}

export function createFeatureDragState(
  hitPoint: THREE.Vector3,
  frame: FaceFrame,
  objectMatrix: THREE.Matrix4,
  data: FeatureOverlayData
): FeatureDragState {
  const objectMatrixInv = objectMatrix.clone().invert();
  const localOrigin = new THREE.Vector3(...frame.origin);
  const worldOrigin = localOrigin.clone().applyMatrix4(objectMatrix);
  const normalMat = new THREE.Matrix3().getNormalMatrix(objectMatrix);
  const worldNormal = new THREE.Vector3(...frame.normal).applyMatrix3(normalMat).normalize();
  const worldPlane = new THREE.Plane().setFromNormalAndCoplanarPoint(worldNormal, worldOrigin);

  const localHit = hitPoint.clone().applyMatrix4(objectMatrixInv);
  const rel = localHit.sub(localOrigin);
  const startLocalU = rel.dot(new THREE.Vector3(...frame.xDir));
  const startLocalV = rel.dot(new THREE.Vector3(...frame.yDir));

  return {
    frame,
    objectMatrix,
    objectMatrixInv,
    worldPlane,
    startLocalU,
    startLocalV,
    startFeatX: data.feature.x,
    startFeatY: data.feature.y,
    lastX: data.feature.x,
    lastY: data.feature.y,
    data
  };
}

export function computeFeatureDragCoords(
  ray: THREE.Ray,
  drag: FeatureDragState,
  step: number
): { x: number; y: number } | null {
  const worldHit = new THREE.Vector3();
  if (!ray.intersectPlane(drag.worldPlane, worldHit)) return null;
  const localHit = worldHit.applyMatrix4(drag.objectMatrixInv);
  const rel = localHit.sub(new THREE.Vector3(...drag.frame.origin));
  const u = rel.dot(new THREE.Vector3(...drag.frame.xDir));
  const v = rel.dot(new THREE.Vector3(...drag.frame.yDir));

  let nextX = Math.round((drag.startFeatX + (u - drag.startLocalU)) / step) * step;
  let nextY = Math.round((drag.startFeatY + (v - drag.startLocalV)) / step) * step;
  if (Math.abs(nextX) < 0.35) nextX = 0;
  if (Math.abs(nextY) < 0.35) nextY = 0;
  drag.lastX = Number(nextX.toFixed(2));
  drag.lastY = Number(nextY.toFixed(2));
  return { x: drag.lastX, y: drag.lastY };
}
