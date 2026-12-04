"""Measure the A-pillar's front face from the scan for the roof visor's legs: writes source/pillar.npy.

The scan is sliced level every 10 mm from z 1250 to 1560 (right-hand side, +x; the truck is symmetrical bar the
antenna). In each slice the pillar's outer ridge is the outermost point just behind the windscreen, and its front
face runs from there forward to where it turns in to the glass. One row per slice:
    z, ridge x, ridge y, then the front face as 9 points (x, y) from the glass edge to the ridge
Run once (needs only numpy); the generator reads pillar.npy.
"""
import os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'source')
T = np.load(os.path.join(SRC, 'body.npy')).astype(np.float64)
T = T[(T[:, :, 0].max(1) > 450) & (T[:, :, 1].min(1) < -950) & (T[:, :, 1].max(1) > -1500)]


def slice_z(z):
    d = T[:, :, 2] - z
    m = (d.min(1) <= 0) & (d.max(1) >= 0)
    pts = []
    for t, dd in zip(T[m], d[m]):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (dd[a] > 0) != (dd[b] > 0):
                u = dd[a]/(dd[a] - dd[b]); pts.append(t[a] + u*(t[b] - t[a]))
    return np.array(pts)[:, :2] if pts else np.zeros((0, 2))


def windscreen_y(z):
    """The glass's leaning plane (see the app's window shader): y at height z."""
    return -1120.0 - (1575.0 - z)*0.747


rows = []
for z in np.arange(1250.0, 1561.0, 10.0):
    P = slice_z(z)
    yw = windscreen_y(z)
    P = P[(P[:, 0] > 500) & (P[:, 1] > yw - 10) & (P[:, 1] < yw + 80)]
    if len(P) < 5: continue
    r = P[np.argmax(P[:, 0])]                                   # the ridge
    F = P[(P[:, 1] <= r[1]) & (P[:, 0] > r[0] - 45)]            # its front face, out from the glass
    if len(F) < 3: continue
    ys = np.linspace(F[:, 1].min(), r[1], 9)
    face = []
    for y in ys:                                                # outermost surface at each y along the face
        k = np.abs(F[:, 1] - y) < 4
        face.append((F[k, 0].max() if k.any() else np.interp(y, F[:, 1], F[:, 0]), y))
    rows.append([z, r[0], r[1]] + [v for p in face for v in p])
A = np.array(rows)
np.save(os.path.join(SRC, 'pillar.npy'), A.astype(np.float32))
for row in A[::3]:
    print('z %4.0f ridge x %.0f y %.0f   face from (%.0f, %.0f)' % (row[0], row[1], row[2], row[3], row[4]))
