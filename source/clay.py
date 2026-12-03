"""Small clay-style renderer for the Flare Designer's 3/4 view (numpy + PIL, no 3D library needed).
Uses a per-pixel depth buffer, so the nearest surface always wins from any angle."""
import numpy as np
from PIL import Image

UP = np.array([0.0, 0.0, 1.0])
CHUNK = 3_000_000        # candidate pixels handled at once (keeps memory modest)


def camera(az_deg, el_deg):
    """az = degrees round from the side (+ towards the front of the truck), el = degrees up."""
    az, el = np.radians(az_deg), np.radians(el_deg)
    e = np.array([np.cos(el) * np.cos(az), -np.cos(el) * np.sin(az), np.sin(el)])   # towards the viewer
    r = np.cross(UP, e); r /= np.linalg.norm(r)
    u = np.cross(e, r)
    return e, r, u


def render(parts, az, el, W, H, target, span, ss=1, bg=(236, 238, 241)):
    """parts: list of (triangles (N,3,3) in mm, base colour (r,g,b), cull_backfaces[, depth bias mm]).
    span = half the height of the view in mm. ss = supersampling (2 = smoother edges, slower)."""
    e, r, u = camera(az, el)
    Wp, Hp = int(W * ss), int(H * ss)
    sc = Hp / (2.0 * span)
    L1 = 0.80 * e + 0.50 * u - 0.30 * r; L1 /= np.linalg.norm(L1)      # key light, above left of the camera
    L2 = 0.6 * e - 0.3 * u + 0.6 * r; L2 /= np.linalg.norm(L2)          # soft fill from the right
    tgt = np.asarray(target, float)
    XS, YS, DS, CS = [], [], [], []
    for part in parts:
        T, col, cull = part[:3]
        bias = part[3] if len(part) > 3 else 0.0
        if T is None or len(T) == 0:
            continue
        T = np.asarray(T, np.float64)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        f = n @ e
        if cull:
            keep = f > 0
            T, n, f = T[keep], n[keep], f[keep]
        n = n * np.where(f < 0, -1.0, 1.0)[:, None]                        # two-sided for the scan
        V = T - tgt
        X = (V @ r) * sc + Wp / 2
        Y = Hp / 2 - (V @ u) * sc
        D = V @ e + bias
        vis = (X.max(1) > 0) & (X.min(1) < Wp) & (Y.max(1) > 0) & (Y.min(1) < Hp)
        X, Y, D, n = X[vis], Y[vis], D[vis], n[vis]
        lam = 0.42 + 0.55 * np.clip(n @ L1, 0, 1) + 0.18 * np.clip(n @ L2, 0, 1)
        rim = 0.10 * (1 - np.clip(n @ e, 0, 1)) ** 2
        shade = np.clip(lam + rim, 0, 1.15)
        XS.append(X); YS.append(Y); DS.append(D)
        CS.append(np.clip(np.outer(shade, col), 0, 255).astype(np.uint8))
    zbuf = np.full(Wp * Hp, -np.inf, np.float32)
    cbuf = np.empty((Wp * Hp, 3), np.uint8); cbuf[:] = bg
    if XS:
        X = np.vstack(XS); Y = np.vstack(YS); D = np.vstack(DS); C = np.vstack(CS)
        x0 = np.clip(np.floor(X.min(1) - 0.5), 0, Wp - 1).astype(np.int64)
        x1 = np.clip(np.ceil(X.max(1) - 0.5), 0, Wp - 1).astype(np.int64)
        y0 = np.clip(np.floor(Y.min(1) - 0.5), 0, Hp - 1).astype(np.int64)
        y1 = np.clip(np.ceil(Y.max(1) - 0.5), 0, Hp - 1).astype(np.int64)
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        cnt = bw * bh
        den = (Y[:, 1] - Y[:, 2]) * (X[:, 0] - X[:, 2]) + (X[:, 2] - X[:, 1]) * (Y[:, 0] - Y[:, 2])
        idx_all = np.where(np.abs(den) > 1e-9)[0]
        csum = np.cumsum(cnt[idx_all])
        start = 0
        while start < len(idx_all):
            base = csum[start - 1] if start else 0
            stop = max(int(np.searchsorted(csum, base + CHUNK, side='right')), start + 1)
            ids = idx_all[start:stop]
            k = cnt[ids]
            t = np.repeat(ids, k)
            off = np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k)
            px = x0[t] + off % bw[t]
            py = y0[t] + off // bw[t]
            fx, fy = px + 0.5, py + 0.5
            dd = den[t]
            w0 = ((Y[t, 1] - Y[t, 2]) * (fx - X[t, 2]) + (X[t, 2] - X[t, 1]) * (fy - Y[t, 2])) / dd
            w1 = ((Y[t, 2] - Y[t, 0]) * (fx - X[t, 2]) + (X[t, 0] - X[t, 2]) * (fy - Y[t, 2])) / dd
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            t, px, py = t[inside], px[inside], py[inside]
            z = (w0[inside] * D[t, 0] + w1[inside] * D[t, 1] + w2[inside] * D[t, 2]).astype(np.float32)
            pix = py * Wp + px
            np.maximum.at(zbuf, pix, z)                     # nearest depth per pixel
            win = z >= zbuf[pix]
            cbuf[pix[win]] = C[t[win]]
            start = stop
    img = Image.fromarray(cbuf.reshape(Hp, Wp, 3))
    if ss > 1:
        img = img.resize((W, H), Image.LANCZOS)
    return img
