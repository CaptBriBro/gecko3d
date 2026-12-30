// Compact preview meshes of POST /api/cad/mesh with encoding 'b64':
// `vertices_b64` = little-endian float32 xyz, `triangles_b64` = little-endian uint32 abc.
// Decoded back to the usual number[][] fields so every consumer stays unchanged.

export interface EncodedMeshFields {
  vertices?: number[][];
  triangles?: number[][];
  vertices_b64?: string;
  triangles_b64?: string;
}

function bytesOf(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function triples(view: DataView, n: number, read: (offset: number) => number): number[][] {
  const out: number[][] = new Array(n);
  for (let i = 0, o = 0; i < n; i++, o += 12) out[i] = [read(o), read(o + 4), read(o + 8)];
  return out;
}

/** float32 xyz triples (little-endian, base64) -> [[x, y, z], …] */
export function decodeVertices(b64: string): number[][] {
  const bytes = bytesOf(b64);
  if (bytes.length % 12) throw Error('Mesh compatta non valida (vertici)');
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  return triples(view, bytes.length / 12, (o) => view.getFloat32(o, true));
}

/** uint32 index triples (little-endian, base64) -> [[a, b, c], …] */
export function decodeTriangles(b64: string): number[][] {
  const bytes = bytesOf(b64);
  if (bytes.length % 12) throw Error('Mesh compatta non valida (triangoli)');
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  return triples(view, bytes.length / 12, (o) => view.getUint32(o, true));
}

/** Replaces the base64 fields of a mesh with number arrays (other meshes are returned as is). */
export function decodeMesh<T extends EncodedMeshFields>(m: T): T {
  if (m.vertices_b64 === undefined && m.triangles_b64 === undefined) return m;
  const { vertices_b64, triangles_b64, ...rest } = m;
  return {
    ...(rest as T),
    ...(vertices_b64 !== undefined ? { vertices: decodeVertices(vertices_b64) } : {}),
    ...(triangles_b64 !== undefined ? { triangles: decodeTriangles(triangles_b64) } : {})
  };
}
