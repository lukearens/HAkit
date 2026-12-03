"""Measure the front bumper from the scan for the bumper lip: writes source/lip.npy.

Stations run along the bottom of the bumper from the middle of the front (x = 0), round the front corner
and back along the side to the door's front seam. Per station (mm, truck coords):
    px, py      plan position of the body face at the bottom edge (z = ze)
    nx, ny      outward horizontal normal of the face
    ze          height of the bottom edge
    k           (unused, 0) the profile stands upright
Run once (needs only numpy); the generator reads lip.npy.
"""
import os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'source')
B = np.load(os.path.join(SRC, 'body.npy')).astype(np.float64)
c = B.mean(1)
T = B[(c[:, 1] < -1250) & (c[:, 0] > -60) & (c[:, 2] > 200) & (c[:, 2] < 420)]
DOOR_FRONT_Y = -1432.0

def ray_hits(O, D):
    """Distance along each ray (O, D unit) to the nearest triangle hit (inf if none)."""
    v0, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    out = np.full(len(O), np.inf)
    for i in range(0, len(O), 64):
        o, d = O[i:i+64, None, :], D[i:i+64, None, :]
        p = np.cross(d, e2[None]); det = np.einsum('rtk,tk->rt', p, e1)
        ok = np.abs(det) > 1e-9; inv = np.where(ok, 1/np.where(ok, det, 1), 0)
        s = o - v0[None]; u = np.einsum('rtk,rtk->rt', s, p)*inv
        q = np.cross(s, e1[None]); v = np.einsum('rtk,rtk->rt', d, q)*inv
        t = np.einsum('rtk,tk->rt', q, e2)*inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
        out[i:i+64] = np.where(hit, t, np.inf).min(1)
    return out

# 1. plan outline of the face at z = 300: rays from inside the cab corner
ZREF = 300.0
C0 = np.array([380.0, -1330.0])
ang = np.radians(np.linspace(-180, -2, 900))
dirs = np.c_[np.cos(ang), np.sin(ang)]
far = 1200.0
O = np.c_[C0 + far*dirs, np.full(len(dirs), ZREF)]
D = np.c_[-dirs, np.zeros(len(dirs))]
t = ray_hits(O, D)
pts = O[:, :2] + D[:, :2]*t[:, None]
ok = np.isfinite(t)
pts = pts[ok]
# keep from the centre line round to the door seam
sel = (pts[:, 0] >= -1) & (pts[:, 1] <= DOOR_FRONT_Y + 5)
pts = pts[sel]
pts = pts[np.argsort(np.arctan2(pts[:, 1] - C0[1], pts[:, 0] - C0[0]))]   # from x=0 at the front, round to the side
# smooth and resample evenly
def smooth(P, k=9):
    pad = np.pad(P, ((k//2, k//2), (0, 0)), mode='edge')
    return np.c_[[np.convolve(pad[:, j], np.ones(k)/k, 'valid') for j in range(P.shape[1])]].T
pts = smooth(pts, 15)
seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
L = np.arange(0, seg[-1], 4.0)
P = np.c_[np.interp(L, seg, pts[:, 0]), np.interp(L, seg, pts[:, 1])]
P[0, 0] = 0.0
tg = np.gradient(P, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
N = np.c_[-tg[:, 1], tg[:, 0]]
N *= np.sign(((N*(P - C0)).sum(1)))[:, None]          # outward
N = smooth(N, 9); N /= np.linalg.norm(N, axis=1, keepdims=True)

# 2. per station: face distance along -N at several heights -> bottom edge and lean
zs = np.arange(255.0, 345.0, 1.0)
OUT = 80.0
Os = np.array([[p[0] + OUT*n[0], p[1] + OUT*n[1], z] for p, n in zip(P, N) for z in zs])
Ds = np.array([[-n[0], -n[1], 0.0] for p, n in zip(P, N) for z in zs])
hit = (OUT - ray_hits(Os, Ds)).reshape(len(P), len(zs))      # mm outwards of the z = 300 outline (+ = further out)
ze = np.zeros(len(P)); hf = np.zeros(len(P))
for i in range(len(P)):
    h = hit[i]
    j0 = np.searchsorted(zs, 300); ref = h[j0]
    j = j0
    while j > 0 and np.isfinite(h[j-1]) and h[j-1] > ref - 14: j -= 1      # down the face to the rolled-under edge
    ze[i] = zs[j]
    m = (zs >= ze[i] + 36) & (zs <= ze[i] + 56) & np.isfinite(h)       # where the mounting foot sits
    m &= np.abs(h - np.median(h[m])) < 8                               # ignore slots and other recesses
    hf[i] = np.median(h[m])
def sm(v, k):
    return np.convolve(np.pad(v, k//2, mode='edge'), np.ones(k)/k, 'valid')
ze_s = sm(sm(ze, 31), 31)
hf_s = sm(sm(hf, 25), 25)
Pz = P + N*hf_s[:, None]          # the face where the foot sits; the profile's base plane is upright there
res = np.c_[Pz, N, ze_s, np.zeros(len(P))]
np.save(os.path.join(SRC, 'lip.npy'), res.astype(np.float64))
print('stations', len(res), 'length', round(L[-1]), 'mm')
for i in range(0, len(res), max(1, len(res)//14)):
    print(np.round(res[i], 2))
print(np.round(res[-1], 2))
