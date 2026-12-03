"""Measure the roof front, windscreen and A-pillar tops from the scan for the roof visor: writes source/roof.npy.

A height map seen from above (the highest scanned surface over each point), on a 5 mm grid, as one array:
    [0, 1:]     ys, along the truck, -1450 (ahead of the windscreen) to -750 mm (over the cab roof)
    [1:, 0]     xs, across the truck, 0 (middle) to 700 mm out (both sides averaged: the truck is symmetrical)
    [1:, 1:]    height (mm) for each (x, y), NaN where nothing was scanned
Run once (needs only numpy); the generator reads roof.npy.
"""
import os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'source')
T = np.load(os.path.join(SRC, 'body.npy')).astype(np.float64)
RES = 5.0
X0, X1, Y0, Y1, ZMIN = -700.0, 700.0, -1450.0, -750.0, 1150.0


def heightmap():
    xs = np.arange(X0, X1 + 1e-6, RES); ys = np.arange(Y0, Y1 + 1e-6, RES)
    H = np.full((len(xs), len(ys)), np.nan)
    m = ((T[:, :, 2].max(1) > ZMIN) & (T[:, :, 0].max(1) >= X0) & (T[:, :, 0].min(1) <= X1) &
         (T[:, :, 1].max(1) >= Y0) & (T[:, :, 1].min(1) <= Y1))
    for t in T[m]:
        a, b, c = t; v0 = b - a; v1 = c - a
        det = v0[0]*v1[1] - v1[0]*v0[1]
        if abs(det) < 1e-9: continue                      # seen edge-on from above
        ix = np.where((xs >= t[:, 0].min()) & (xs <= t[:, 0].max()))[0]
        iy = np.where((ys >= t[:, 1].min()) & (ys <= t[:, 1].max()))[0]
        if not len(ix) or not len(iy): continue
        X, Y = np.meshgrid(xs[ix], ys[iy], indexing='ij'); px = X - a[0]; py = Y - a[1]
        u = (px*v1[1] - v1[0]*py)/det; v = (v0[0]*py - px*v0[1])/det
        ok = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        z = np.where(ok, a[2] + u*v0[2] + v*v1[2], np.nan)
        H[np.ix_(ix, iy)] = np.fmax(H[np.ix_(ix, iy)], z)
    return xs, ys, H


xs, ys, H = heightmap()
mid = len(xs)//2                                          # xs[mid] == 0
R, L = H[mid:], H[mid::-1]                                # right half, and the left half mirrored onto it
Hs = np.where(np.isnan(R), L, np.where(np.isnan(L), R, 0.5*(R + L)))
out = np.full((Hs.shape[0] + 1, Hs.shape[1] + 1), np.nan, np.float32)
out[0, 1:], out[1:, 0], out[1:, 1:] = ys, xs[mid:], Hs
np.save(os.path.join(SRC, 'roof.npy'), out)
print('wrote roof.npy', Hs.shape)
