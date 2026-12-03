// Outer face of the flare cross-section - the same maths as source/face_shape.py, so the profile editor can
// follow your mouse instantly while the full section is worked out by the generator.
// Coordinates: s = mm from the edge of the body opening (+ = onto the body), w = mm out from the body.

export const EDGE_T = 1.0;
export const lipRadius = (thk) => Math.max(4.0, thk + 1.5);

const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const mul = (a, k) => [a[0] * k, a[1] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
const len = (a) => Math.hypot(a[0], a[1]);
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);

function tangent(P, Cc, rr) {
  const v = sub(Cc, P);
  const dd = len(v);
  const al = Math.asin(Math.min(rr / dd, 0.999));
  let best = null;
  for (const sg of [1, -1]) {
    const c = Math.cos(sg * al), s = Math.sin(sg * al);
    const dirv = [(c * v[0] - s * v[1]) / dd, (s * v[0] + c * v[1]) / dd];
    const T = add(P, mul(dirv, dd * Math.cos(al)));
    const k = (T[0] - Cc[0]) + (T[1] - Cc[1]);
    if (!best || k > best[1]) best = [T, k];
  }
  return best[0];
}

export function outer(FO, RI, angleDeg, THK, u1 = 1 / 3, o1 = 0, u2 = 2 / 3, o2 = 0, n = 30) {
  const rr = lipRadius(THK);
  const a = angleDeg * Math.PI / 180;
  const Cc = [-RI + rr, FO - rr];
  const sB = Math.max(-RI + (FO - EDGE_T) / Math.tan(a), Cc[0] + rr + 2.0);
  const B = [sB, EDGE_T];
  const T0 = tangent(B, Cc, rr);
  const chord = sub(T0, B);
  const L = len(chord);
  let nrm = [chord[1] / L, -chord[0] / L];
  if (nrm[0] + nrm[1] < 0) nrm = [-nrm[0], -nrm[1]];
  u1 = clamp(u1, 0.02, 0.98); u2 = clamp(u2, 0.02, 0.98);
  let C1 = add(add(B, mul(chord, u1)), mul(nrm, o1));
  let C2 = add(add(B, mul(chord, u2)), mul(nrm, o2));
  let T = T0;
  for (let i = 0; i < 6; i++) {
    const d = sub(C2, Cc);
    if (len(d) < rr + 0.5) C2 = add(Cc, mul(d, (rr + 0.5) / Math.max(len(d), 1e-9)));
    T = tangent(C2, Cc, rr);
    C1 = [clamp(C1[0], T[0], B[0]), clamp(C1[1], B[1], T[1])];
    C2 = [clamp(C2[0], T[0], C1[0]), clamp(C2[1], C1[1], T[1])];
  }
  const face = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1), m = 1 - t;
    face.push([
      m * m * m * B[0] + 3 * m * m * t * C1[0] + 3 * m * t * t * C2[0] + t * t * t * T[0],
      m * m * m * B[1] + 3 * m * m * t * C1[1] + 3 * m * t * t * C2[1] + t * t * t * T[1],
    ]);
  }
  let a1 = Math.atan2(T[1] - Cc[1], T[0] - Cc[0]);
  if (a1 < 0) a1 += 2 * Math.PI;
  const arc = [];
  for (let i = 1; i < 9; i++) {
    const q = a1 + (Math.PI - a1) * i / 8;
    arc.push([Cc[0] + rr * Math.cos(q), Cc[1] + rr * Math.sin(q)]);
  }
  return {
    B, C1, C2, T, T0, Cc, rr, chord, nrm, L, lip: [-RI, FO], face, arc,
    u1: dot(sub(C1, B), chord) / (L * L), o1: dot(sub(C1, B), nrm),
    u2: dot(sub(C2, B), chord) / (L * L), o2: dot(sub(C2, B), nrm),
  };
}

export function outline(v) {
  const r = outer(v.FLARE_OUT, v.REACH_IN, v.FACE_ANGLE, v.THK, v.FACE_U1, v.FACE_C1, v.FACE_U2, v.FACE_C2);
  return { pts: [[r.B[0], 0], ...r.face, ...r.arc, [-v.REACH_IN, 0]], shape: r };
}
