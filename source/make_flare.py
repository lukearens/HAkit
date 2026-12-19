"""Fender flare generator for Honda Acty HA3/HA4 (front and rear), fitted to actyHA3.stl.
Output STLs are in millimetres. Truck coords: x = lateral (+ = right side), y = length (- = front), z = up.

usage: make_flare.py [OUTPUT_FOLDER] [--set NAME=VALUE ...] [--profile-only]
"""
import numpy as np, struct, os, sys, json, glob
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_shape
_args = sys.argv[1:]
PROFILE_ONLY = '--profile-only' in _args
_sets = [_args[i+1] for i, a in enumerate(_args) if a == '--set']
MESH_OUT = _args[_args.index('--mesh') + 1] if '--mesh' in _args else None   # 3/4 view: write the shapes, nothing else
_pos = [a for i, a in enumerate(_args) if not a.startswith('--') and (i == 0 or _args[i-1] not in ('--set', '--mesh'))]
OUT = os.path.abspath(_pos[0]) if _pos else os.path.dirname(HERE)

# ======================= settings (mm unless noted) =======================
# --- shared ---
FLARE_OUT     = 45.0   # how far both front and rear flares stand out from the body side
END_ROUND     = 100.0  # the square-cut ends (rear legs, the front flare's back end) taper in over this length: the
                       #     lip comes in towards the body in a straight line to the end (mm; 0 = square corner)
LEAN_IN       = 5.0    # seen from the front, the flares' outer edge leans in towards the body lower down, by this
                       #     angle from vertical (degrees; 0 = straight up and down). They stand out FLARE_OUT at the top
THK           = 3.0    # wall thickness
SOLID         = 1      # 1 = the inside under the face is filled down to the body line (printed as sparse infill), so
                       #     the pieces print flat on their backs with next to no supports; 0 = an open shell, as before
INNER_ANGLE   = 50.0   # filled pieces: the slot under the lip, and the clip pockets' roofs, rise at this angle (degrees)
CLIP_POCKET   = 28.0   # filled pieces: each clip gets a pocket this long in the fill for its head (peaked roof)
HOLE_D        = 6.5    # fixing hole size (6.5 = M6 / 1/4in, 5.0 = M5 / 3/16in rivet)
TAPER_LEN     = 0.0    # no longer used: the front flare's ends now narrow like the rear legs and end square
# --- front flares ---
# outer profile (front and rear use exactly the same shape)
FACE_ANGLE    = 35.0   # slope of the outer face, degrees out from the body side
FACE_C1       = 0.0    # curve handle near the body: mm out (+, fuller) or in (-, dished) from a straight face
FACE_C2       = 0.0    # curve handle near the lip
FACE_U1       = 0.333  # where the handles sit along the face (0 = body, 1 = lip); set by dragging in the window
FACE_U2       = 0.667
REACH_IN      = 10.0   # how far the lip hangs into the wheel opening (min 5)
CLIP_SPACING  = 70.0   # push-in clips spread evenly along each mounted piece (front: the cab part and the door part;
                       #     the rear flare; the lip) about this far apart (mm; 0 = tape only)
HOLES_PER_SEG = 2      # no longer used (was: clips per printed piece)
MOUNT_TAB     = 40.0   # width of the hidden mounting tab (foot) under each flare, from the face's edge on the body
                       #     in towards the opening (never past the body's edge); the clips go through it
JOINT_LEN     = 20.0   # print joints: one piece has a sleeve this long that slides inside the next one's shell, with
                       #     two bumps that click into dimples so they hold still while the glue sets; filled pieces
                       #     (SOLID) get a dovetail tongue this long on the back instead (0 = plain butt joints)
JOINT_GAP     = 0.25   # clearance between the sleeve and the shell it slides into
# --- front flares ---
FRONT         = 1      # 1 = make the front flares
SEGMENTS      = 1      # minimum printed pieces per front flare (more are added automatically to fit the printer)
# --- rear flares ---
REAR          = 1      # 1 = also make rear flares
R_LEG_ANGLE   = 25.0   # lean of the front/back legs from vertical (25 = follows the metal strips beside the rear wheel)
END_CAP       = 10.0   # the flares' level-cut bottom ends (rear legs, front flare ends) round off over this height:
                       #     a smooth dome, flat on the body, instead of a flat end face
R_CORNER      = 60.0   # corner radius between top and legs
R_FOLD_CLEAR  = 8.0    # clearance under a bed side folded out flat
R_TOP_DROP    = 40.0   # how far the top run hangs below the top edge of the opening (mm; at most until its band is
                       #     as tall as the front's profile). Less = more room over tyres that sit out past the flare
R_SEGMENTS    = 1      # minimum printed pieces per rear flare
# --- front bumper lip ---
FRONT_LIP     = 1      # 1 = an under-lip below the front bumper (same profile, on a tab under the bumper). It runs on
                       #     level under the door to the wheel arch, where it turns up into the front flare
SEAM_GAP      = 3.0    # level gap between the flare on the door and the lip under it
LIP_TAB       = 30.0   # how far the lip's mounting tab reaches in under the bumper
SILL_TAB      = 40.0   # how far the level tab on the lip under the door reaches in under the cab (clips up into it)
F_CORNER      = 60.0   # corner radius where the front of the arch turns forward into the lip
# --- roof visor ---
VISOR         = 1      # 1 = a roof visor: a thin shelf along the roof's front edge, out over the top of the windscreen,
                       #     with a leg at each end down onto the A-pillar
VISOR_OUT     = 130.0  # how far it reaches forward past the roof's front edge
VISOR_DEPTH   = 300.0  # front to back
VISOR_SLOPE   = 12.0   # how much it slopes down towards the front (degrees; it sits on the roof where the roof has this slope)
VISOR_KICK    = 16.0   # how much the front edge turns up (degrees, over its last 90 mm)
VISOR_THK     = 14.0   # thickness (hollow inside)
VISOR_NOSE_T  = 34.0   # thickness at the front edge: the shelf deepens (its underside drops) from the roof's edge to a
                       #     thick, rounded front edge - the band you see from the front
VISOR_END_ANG = 30.0   # seen from above, the ends angle back and inwards from the front corners by this much
                       #     (degrees; 0 = square ends): the back edge is shorter than the front
VISOR_CORNER  = 80.0   # radius of the front corners, seen from above
VISOR_POINT   = 10.0   # how much further forward the middle of the front edge reaches than its ends (a shallow
                       # point, seen from above; the front edge stays level seen from the front)
VISOR_FLUTES  = 1      # the roof's ribs carried on over the top of the visor, fading out to the front (Hello Special)
VISOR_ANTENNA = 1      # a slot round the antenna on the driver's (right-hand) A-pillar, through that end of the visor
# --- wheels and tyres (stock HA3/HA4: 145R12 = 145/80R12 on 12 x 3.5 ET40, 4 x 100) ---
TYRE_W        = 145.0  # tyre section width, mm (the 145 in 145/80R12)
TYRE_AR       = 80.0   # aspect ratio, % (the 80 in 145/80R12)
RIM_D         = 12.0   # wheel diameter, inches
RIM_W         = 3.5    # wheel width, inches
RIM_ET        = 40.0   # wheel offset ET, mm (+ = mounting face towards the outside of the wheel)
SPACER        = 0.0    # wheel spacer thickness, mm (pushes the wheel out by this much)
LIFT_F        = 0.0    # front ride height vs the scan, mm: + = the body sits higher on the front wheels (more room above)
LIFT_R        = 0.0    # rear ride height vs the scan, mm (the scan's truck sits low at the back; 4WD trucks sit higher)
# --- printing ---
PRINTER       = 0      # 0 = Bambu Lab P2S, 1 = H2C, 2 = H3C
MATERIAL      = 0      # 0 = PETG HF (change filament in Bambu Studio if you want another)
WHEEL_FL, WHEEL_FR, WHEEL_RL, WHEEL_RR = 1, 1, 1, 1   # which wheels to make 3MFs for
WHEEL_LIP     = 1      # make the 3MF for the bumper lip (both halves)
WHEEL_VISOR   = 1      # make the 3MF for the roof visor
SHOW_SEAMS    = 0      # the app only: draw where the printed pieces join (no effect on the parts)
# older names still accepted from saved settings
FLANGE_W, LIP_DROP, ANG0, ANG1, R_FLARE_OUT, R_LEG_BOTTOM, R_GAP, R_LEG_KICK = 30.0, 14.0, 8.0, 176.0, 45.0, 300.0, 40.0, 0.0
FACE_CURVE, R_LIP_DROP, R_LEG_LIP, TAB_DEPTH = 0.0, 8.0, 25.0, 22.0
LIP_DOOR_GAP, SEAM_OUT, SEAM_BLEND = 35.0, 45.0, 90.0
TAPER_SMOOTH, END_ABOVE_EDGE = 50.0, 0.0   # no longer used: one simple taper; the ends sit on the body's bottom edge
MOUNT = 1          # was: 0 = bolt pockets (removed); every part now mounts on clips + tape

for _kv in _sets:   # overrides from the UI / command line, e.g. --set FLARE_OUT=60
    _k, _v = _kv.split('=', 1)
    if _k not in globals() or not _k.isupper(): sys.exit(f'Unknown setting "{_k}"')
    globals()[_k] = type(globals()[_k])(float(_v)) if isinstance(globals()[_k], int) else float(_v)
R_FLARE_OUT = FLARE_OUT        # front and rear always stand out the same
# keep settings that depend on each other in range (the window does this too)
REACH_IN = max(REACH_IN, 5.0)
FACE_ANGLE = float(np.clip(FACE_ANGLE, 15, 70))

# ======================= measured from the scan (mm) =======================
FRONT_WHEEL = np.array([-804.98, 256.95])
REAR_WHEEL, REAR_R = np.array([1100.0, 258.0]), 249.0
SILL_X      = 692.7     # outer face of the bed rail under the drop side
FLAT_SIDE_Z = 568.0     # underside of a bed side folded out flat (hinge axis ~x700 z570)
HINGE_Z_BOT = 563.6     # bottom of the bed-side hinge knuckles
HINGE_Y     = [(675, 740), (1417, 1487)]
NOTCH_Z     = 543.0     # bed rail cut-out over the rear wheel (tyre bump room)
DOOR_FRONT_Y = -1432.0  # the door's front seam (the door is hinged here)
DOOR_BOTTOM_EDGE_Z = 269.0   # bottom edge of the body along the door and the bumper
DOOR_SIDE_X = 685.0     # body side along the bottom of the door, where the mounting foot sits
h = THK / 2

# ======================= wheels and tyres =======================
# The scan has stock 145R12 tyres on 12 x 3.5 ET40 wheels; their outer sidewall is at x = 685 (both axles).
# Moving the wheel's centreline: offset (lower ET = further out) and spacers; the tyre's width also grows
# ~0.4 in per inch of extra rim width (tyre makers' rule of thumb).
STOCK = dict(w=145.0, ar=80.0, d=12.0, rw=3.5, et=40.0)
_meas0 = max(round(STOCK['w']*0.7/25.4*2)/2, 3.0)
_sw0 = STOCK['w'] + 10.16*(STOCK['rw'] - _meas0)
HUB_X = 685.0 - _sw0/2 + STOCK['et']                    # wheel mounting face (hub) x, from the stock wheel
R0 = STOCK['d']*25.4/2 + STOCK['w']*STOCK['ar']/100     # stock tyre radius
def fitment():
    meas = max(round(TYRE_W*0.7/25.4*2)/2, 3.0)
    sw = TYRE_W + 10.16*(RIM_W - meas)
    xc = HUB_X - RIM_ET + SPACER                         # centreline of the wheel
    R = RIM_D*25.4/2 + TYRE_W*TYRE_AR/100
    return dict(section=sw, centre_x=xc, outer_x=xc + sw/2, inner_x=xc - sw/2, radius=R, dia=2*R,
                rim_outer_x=xc + RIM_W*25.4/2 + 9.0, rim_r=RIM_D*25.4/2 + 12.0, dr=R - R0,
                speedo=100*(R/R0 - 1), stock_outer_x=685.0, hub_x=HUB_X, face_x=HUB_X + SPACER, rim_w=RIM_W*25.4)
FIT = fitment()

# ======================= small geometry helpers =======================
def smoothstep(t): t = np.clip(t, 0, 1); return t*t*(3 - 2*t)
PATH_SMOOTH = 8.0    # the measured paths are smoothed over about this length (mm): scan noise would print as bands
def smooth_path(P, n, sigma=PATH_SMOOTH):
    """Smooth a sweep path (P, n) along its length: at each station a straight line is fitted to the stations around
    it (Gaussian weights, sigma mm), so straight runs and the ends stay where they are and only the noise goes."""
    if sigma <= 0: return P, n
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    def fit(A):
        out = np.empty_like(A)
        for i in range(len(A)):
            d = arc - arc[i]; k = np.abs(d) < 3*sigma; w = np.exp(-0.5*(d[k]/sigma)**2)
            X = np.c_[np.ones(k.sum()), d[k]]; W = X*w[:, None]
            out[i] = np.linalg.lstsq(W.T @ X, W.T @ A[k], rcond=None)[0][0]
        return out
    Ps, ns = fit(np.asarray(P, float)), fit(np.asarray(n, float))
    return Ps, ns/np.linalg.norm(ns, axis=1, keepdims=True)
def smootherstep(t): t = np.clip(t, 0, 1); return t*t*t*(t*(6*t - 15) + 10)
def taper_curve(t):
    """How the end fades in (0 at the tip, 1 at full size): one gentle curve, rising steadily from the tip and
    easing into full size, with no S-bend."""
    t = np.clip(t, 0, 1); return t*(2 - t)
def polyarea(p): return 0.5*np.sum(p[:,0]*np.roll(p[:,1],-1) - np.roll(p[:,0],-1)*p[:,1])
def offset_loop(ctr):
    d = np.gradient(ctr, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
    nn = np.c_[-d[:,1], d[:,0]]
    return np.vstack([ctr + h*nn, (ctr - h*nn)[::-1]])
def earclip(p):
    idx = list(range(len(p))); tris = []
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    while len(idx) > 3:
        for k in range(len(idx)):
            i0,i1,i2 = idx[k-1], idx[k], idx[(k+1)%len(idx)]
            if cross(p[i0],p[i1],p[i2]) <= 1e-9: continue
            if any(cross(p[i0],p[i1],p[j])>1e-9 and cross(p[i1],p[i2],p[j])>1e-9 and cross(p[i2],p[i0],p[j])>1e-9
                   for j in idx if j not in (i0,i1,i2)): continue
            tris.append((i0,i1,i2)); idx.pop(k); break
        else:   # only slivers left: clip the most convex corner
            k = max(range(len(idx)), key=lambda k: cross(p[idx[k-1]], p[idx[k]], p[idx[(k+1)%len(idx)]]))
            tris.append((idx[k-1], idx[k], idx[(k+1)%len(idx)])); idx.pop(k)
    tris.append(tuple(idx)); return tris
def oriented(t, want):
    nrm = np.cross(t[1]-t[0], t[2]-t[0])
    return t if (nrm*want).sum() >= 0 else (t[0], t[2], t[1])

def plate_with_hole(O, et, ew, es, t0, t1, w0, w1, sa, sb, hw, r, nseg=40):
    """Rectangular plate (t0..t1 along et, w0..w1 along ew, sa..sb along es) with a round hole
    of radius r at (t=0, w=hw) running along es. Returns outward-oriented triangles."""
    P3 = lambda t, w, s: O + t*et + w*ew + s*es
    corners = [(t1, w1), (t0, w1), (t0, w0), (t1, w0)]
    angs = sorted(set(list(np.linspace(0, 2*np.pi, nseg, endpoint=False)) +
                      [np.arctan2(w - hw, t) % (2*np.pi) for t, w in corners]))
    B, Cc = [], []
    for a in angs:
        dt, dw = np.cos(a), np.sin(a)
        k = min([(t1/dt) if dt > 1e-12 else np.inf, (t0/dt) if dt < -1e-12 else np.inf,
                 ((w1-hw)/dw) if dw > 1e-12 else np.inf, ((w0-hw)/dw) if dw < -1e-12 else np.inf])
        B.append((k*dt, hw + k*dw)); Cc.append((r*dt, hw + r*dw))
    out = []; N = len(angs)
    for k in range(N):
        k2 = (k+1) % N
        for s, sgn in ((sa, -1), (sb, 1)):
            b1, b2 = P3(*B[k], s), P3(*B[k2], s); c1, c2 = P3(*Cc[k], s), P3(*Cc[k2], s)
            out += [oriented((b1, b2, c2), sgn*es), oriented((b1, c2, c1), sgn*es)]
        ba, bb = P3(*B[k], sa), P3(*B[k2], sa); bc, bd = P3(*B[k2], sb), P3(*B[k], sb)
        mid = (ba + bc)/2 - P3(0, hw, (sa+sb)/2)
        out += [oriented((ba, bb, bc), mid), oriented((ba, bc, bd), mid)]
        ca, cb = P3(*Cc[k], sa), P3(*Cc[k2], sa); cc_, cd = P3(*Cc[k2], sb), P3(*Cc[k], sb)
        inward = P3(0, hw, (sa+sb)/2) - (ca + cc_)/2
        out += [oriented((ca, cb, cc_), inward), oriented((ca, cc_, cd), inward)]
    return out

class Sweep:
    """A profile (s, w) swept along stations in the body side: point = (xbase + w, P + s*n)."""
    taper_ends = (True, True)
    def __init__(self, P, n, xbase, profs, taper_ends=(True, True)):
        self.P, self.n, self.xb, self.profs = P, n, xbase, profs
        self.taper_ends = taper_ends
        self.arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    wstretch = None     # per station: mm added at the outer lip (scaled to 0 at the body), for a flat outer line
    def ring(self, i):
        p = self.profs[i]; yz = self.P[i] + p[:,0:1]*self.n[i]
        w = p[:, 1]
        if self.wstretch is not None and self.wstretch[i]:
            w = w + self.wstretch[i]*np.clip(w / max(w.max(), 1e-6), 0, 1)
        return np.c_[self.xb[i] + w, yz]
    def part(self, i0, i1, profs):
        """The same path from station i0 to i1, with other profiles (and the same stretch)."""
        sw = Sweep(self.P[i0:i1 + 1], self.n[i0:i1 + 1], self.xb[i0:i1 + 1], profs)
        if self.wstretch is not None: sw.wstretch = self.wstretch[i0:i1 + 1]
        return sw
    def frame(self, i):
        """(base point at s = w = 0, unit vector along s onto the body, unit vector along w out from the body)"""
        return np.r_[self.xb[i], self.P[i]], np.r_[0.0, self.n[i]], np.array([1.0, 0.0, 0.0])
    def tangent(self, i):
        d = self.frame(min(i + 1, len(self.P) - 1))[0] - self.frame(max(i - 1, 0))[0]
        return d / np.linalg.norm(d)
    def with_profs(self, profs):
        sw = Sweep(self.P, self.n, self.xb, profs, self.taper_ends); sw.wstretch = self.wstretch
        return sw
    def build(self, i0, i1, holes=(), extras=()):
        rings = [self.ring(i) for i in range(i0, i1+1)]
        M = len(self.profs[0]); holes = [hh for hh in holes if hh[0] > i0 and hh[1] < i1]
        skip = set()
        for ia, ib, _ in holes:
            for R_ in (TOP, BOT):
                for i in range(ia, ib):
                    for a_, b_ in zip(R_[:-1], R_[1:]): skip.add((i, min(a_, b_)))
        Rg = np.array(rings)                                  # (stations, M, 3)
        j = np.arange(M); k = (j + 1) % M
        keep = np.ones((len(rings)-1, M), bool)
        for (i, jj) in skip:
            if i0 <= i < i1 and jj + 1 < M: keep[i - i0, jj] = False
        A_, B_, C_, D_ = Rg[:-1][:, j], Rg[1:][:, j], Rg[1:][:, k], Rg[:-1][:, k]
        t1 = np.stack([A_, B_, C_], 2)[keep]; t2 = np.stack([A_, C_, D_], 2)[keep]
        tris = list(t1) + list(t2)
        for (p,q,r_) in earclip(self.profs[i0]): tris.append((rings[0][p], rings[0][q], rings[0][r_]))
        for (p,q,r_) in earclip(self.profs[i1]): tris.append((rings[-1][p], rings[-1][r_], rings[-1][q]))
        T = np.array(tris)
        if np.einsum('ij,ij->i', T[:,0], np.cross(T[:,1], T[:,2])).sum() < 0: T = T[:, [0,2,1]]
        parts = [T] + [np.array(hole_patch(self, hh, rings, i0)) for hh in holes]
        parts += [np.array(e) for (ei, e) in extras if i0 <= ei <= i1]
        return np.vstack(parts)
    def taper(self):
        a0, a1 = self.taper_ends
        d = np.minimum(self.arc if a0 else np.full_like(self.arc, np.inf), (self.arc[-1] - self.arc) if a1 else np.inf)
        t = np.ones_like(d) if TAPER_LEN <= 0 else taper_curve(d / TAPER_LEN)
        return t

class Sweep3(Sweep):
    """A profile swept along a 3D path with its own frame at every station (the bumper lip wraps round a corner)."""
    def __init__(self, P3, S3, W3, profs, taper_ends=(True, True)):
        self.P, self.S3, self.W3, self.profs = P3, S3, W3, profs
        self.taper_ends = taper_ends
        self.arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P3, axis=0), axis=1))]
    wstretch = None     # per station: mm added at the outer lip (scaled to 0 at the body) so two parts line up
    def ring(self, i):
        p = self.profs[i]
        w = p[:, 1:2]
        if self.wstretch is not None and self.wstretch[i]:
            w = w + self.wstretch[i]*np.clip(w / max(p[:, 1].max(), 1e-6), 0, 1)
        return self.P[i] + p[:, 0:1]*self.S3[i] + w*self.W3[i]
    def frame(self, i):
        return self.P[i], self.S3[i], self.W3[i]
    def with_profs(self, profs):
        sw = Sweep3(self.P, self.S3, self.W3, profs, self.taper_ends); sw.wstretch = self.wstretch
        return sw
    def part(self, i0, i1, profs):
        sw = Sweep3(self.P[i0:i1 + 1], self.S3[i0:i1 + 1], self.W3[i0:i1 + 1], profs)
        if self.wstretch is not None: sw.wstretch = self.wstretch[i0:i1 + 1]
        return sw

# ======================= FRONT FLARE =======================
A = np.load(os.path.join(HERE, 'arch.npy'))   # ang, r, y, z, x@5, x@30, x@60 (metres)
ang = A[:,0]; r = A[:,1]
xb = np.where(np.isnan(A[:,5]), A[:,4], A[:,5])
# Where the flare ends is measured from the body, not the ground (suspension moves): the bottom edge of
# the body panel is ~305 mm up behind the arch (sill/step) and ~269 mm in front of it (bumper corner).
EDGE_Z_REAR, EDGE_Z_FRONT = 304.7, 268.9
def _arch_z(t): return FRONT_WHEEL[1] + 1000*np.interp(t, ang, r)*np.sin(np.radians(t))
_tt = np.arange(0.0, 177.01, 0.25)
_zz = _arch_z(_tt)
ANG0 = float(_tt[np.argmax(_zz >= EDGE_Z_REAR)])
_fr = np.where((_tt > 90) & (_zz >= EDGE_Z_FRONT))[0]
ANG1 = float(_tt[_fr[-1]]) if len(_fr) else 177.0
FRONT_END_Z = EDGE_Z_REAR      # height of the back end of the front flare on the body
keep = (ang >= ANG0-6) & (ang <= ANG1+6)
ang, r, xb = ang[keep], r[keep], xb[keep]
def smooth(v, k=7):
    p = np.pad(v, k//2, mode='edge'); return np.convolve(p, np.ones(k)/k, 'valid')
th = np.arange(ANG0, ANG1+0.01, 0.5)
rs = np.interp(th, ang, smooth(r)); xsF = np.interp(th, ang, smooth(xb, 5))*1000
CF = FRONT_WHEEL + 1000*np.c_[rs*np.cos(np.radians(th)), rs*np.sin(np.radians(th))]
tg = np.gradient(CF, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True)
nF = np.c_[tg[:,1], -tg[:,0]]
nF *= np.sign((nF*(CF - FRONT_WHEEL)).sum(1))[:,None]

EDGE_T = face_shape.EDGE_T
FOOT_MIN = 14.0     # narrowest mounting foot (tape strip) under the face, on the body side
CLIP_HEAD = 6.0    # room needed above the foot for a push-in clip head
NFACE = 30
def front_profile(f=1.0, sb=None, sm=0.0):
    """Cross-section. s = mm from arch edge (+ = onto body), w = mm out from the body.
    Outer face: a curved slope (cubic, two handles) from the body out to a rounded lip edge, then a return
    wall that runs all the way back to the body line. Printed body-side down; the inside under the face is
    filled to a steep slope (INNER_ANGLE) so nothing needs support. f < 1 shrinks it for the tapered ends (same point count)."""
    # Tapered ends: the flare sinks down towards the body and gets narrower on it, keeping its lip line.
    # FO_MIN is the lowest the hollow lip can go.
    rr_ = face_shape.lip_radius(THK)
    FO_MIN = 2*rr_ + 1.5
    FO = min(FLARE_OUT, FO_MIN + f*(FLARE_OUT - FO_MIN))
    RI = REACH_IN
    # sb = how far onto the body the face reaches (default: as set by the face angle). A smaller sb gives a
    # steeper face - used along the rear top run, which has little room under a folded-flat bed side.
    ang = FACE_ANGLE
    # sm = how far onto the body the metal starts (the rear top run hangs below the opening's edge): the foot
    # starts there, so the hidden tab is never over thin air
    main = f >= 1 and sb is None and not sm   # the standard full-size profile (the one the window shows)
    if not main:
        sB_t = sb if sb is not None else -RI + (FLARE_OUT - face_shape.EDGE_T) / np.tan(np.radians(FACE_ANGLE))
        if sb is None and f < 1:
            # the tapered end shrinks both ways: it stands out less AND gets narrower on the body, towards the
            # narrowest footprint the rounded lip still fits on
            sB_min = max(-RI + 2*rr_ + 6.0, 8.0)
            sB_t = sB_min + f*(sB_t - sB_min)
        ang = float(np.degrees(np.arctan2(FO - face_shape.EDGE_T, sB_t + RI)))
    F_ = face_shape.outer(FO, RI, ang, THK, FACE_U1, FACE_C1*f, FACE_U2, FACE_C2*f, n=NFACE, dense=True)
    s_B, face, arc, nrm = F_['B'][0], F_['face'].copy(), F_['arc'], F_['nrm']
    face[1:-1] += 0.01*np.outer((-1.0)**np.arange(1, NFACE-1), nrm)   # avoid exactly straight runs (end caps)
    if main: front_profile.shape = F_
    out = [(s_B, 0.0)] + [tuple(p) for p in face] + [tuple(p) for p in arc] + [(-RI, 0.0)]
    front_profile.nout = len(out); front_profile.last_out = np.array(out)
    if main: front_profile.outer = np.array(out); front_profile.sR = -RI + THK
    dense = F_['dense']
    # inner surface: everything at least THK below the outer surface (exact offset, no normals needed)
    def w_in(sv):
        sv = np.atleast_1d(np.asarray(sv, float))
        dsx = sv[:, None] - dense[None, :, 0]
        ok = np.abs(dsx) < THK
        cand = np.where(ok, dense[None, :, 1] - np.sqrt(np.clip(THK**2 - dsx**2, 0, None)), np.inf)
        res = cand.min(1); res[np.isinf(res)] = -1.0
        return res
    # An open shell: an even skin from the body out to the lip, the lip curls down a little, and the underside
    # (towards the wheel well) is open. It mounts on a flat foot against the body side, under the face.
    s_i0 = -RI + THK
    rr = F_['rr']
    w_lb = max(FO - 2*rr, 1.0)                       # the lip curls down by its own radius
    grid = np.linspace(s_i0, s_B, 800)
    wg = w_in(grid)
    low = np.where((grid > F_['Cc'][0]) & (wg <= THK + 0.05))[0]
    s_f = float(grid[low[0]]) if len(low) else s_B - 1.0      # where the inside of the skin comes down to the foot
    # clip hole: far enough in under the face that a clip head fits above the foot
    need = THK + CLIP_HEAD
    room = np.where((grid > F_['Cc'][0]) & (grid < s_f) & (w_in(grid + HOLE_D/2 + 2) >= need))[0]
    clip_s = float(grid[room[-1]]) if len(room) else s_f - HOLE_D
    s_ft0 = min(s_B - FOOT_MIN, clip_s - HOLE_D/2 - 3.0, s_f - 0.5)  # the least foot: round the clip hole
    s_ft = min(s_ft0, s_B - MOUNT_TAB)                                # inner end of the foot (the tab length)
    s_ft = max(s_ft, min(2.0, s_ft0), s_i0 + 2.0)                    # stays on the body, short of its edge
    if sm: s_ft = min(max(s_ft, sm + 2.0), s_B - 6.0)                # ... and on the metal
    if SOLID:
        # Printed body side down, the inside of an open shell leans out over the body at the face angle (~35-40 deg)
        # and needs support. So it is filled instead (the slicer prints it as sparse infill), down to the body line:
        # the back lies flat on the plate. Only the slot under the curled lip stays open (the clips are reached
        # through it). The fill's back stays on the body side of the opening's edge (s >= 0), clear of the wheels;
        # from there its side rises at INNER_ANGLE to under the lip.
        s_bk = max(0.0, s_i0 + 1.0)
        front_profile.last_back = s_bk
        ss = np.linspace(s_i0, s_bk, 41)
        wv = np.minimum(np.maximum(w_in(ss), 0.0), (s_bk - ss)*np.tan(np.radians(INNER_ANGLE)))
        wv = np.minimum(wv, w_lb)
    else:
        ss = np.r_[np.linspace(s_i0, s_f, 40), s_ft]
        wv = np.r_[np.maximum(w_in(ss[:-1]), THK), THK]
        s_end = s_ft
    wv[1:-2] += 0.01*(-1.0)**np.arange(1, len(wv)-2)
    front_profile.last_clip = (clip_s, float(s_ft), float(s_B))   # this shape's clip hole and foot
    front_profile.last_clip_ok = bool(len(room))                   # ... and whether a clip head fits under the face
    if main:
        front_profile.foot = (float(s_ft), float(s_B)); front_profile.clip_s = clip_s
        front_profile.lip_bottom = w_lb
    prof = out[:-1] + [(-RI, w_lb), (s_i0, w_lb)] + [(sv, c) for sv, c in zip(ss, wv)] + ([] if SOLID else [(s_end, 0.0)])
    return np.array(prof)
base = front_profile(1.0)
_filled_cache = {}
def filled_outline(t):
    """The flare's outside shape with the inside filled in (positive winding)."""
    key = round(float(t), 4)
    if key not in _filled_cache:
        front_profile(key); q = front_profile.last_out
        _filled_cache[key] = q if polyarea(q) > 0 else q[::-1]
    return _filled_cache[key]
FLIP = polyarea(base) < 0
_fp_cache = {}
def fp(f, sb=None, sm=0.0):
    key = (round(float(f), 4), None if sb is None else round(float(sb), 2), round(float(sm), 2))   # fine steps: coarser
                                                      # ones print as bands
    if key not in _fp_cache:
        p = front_profile(*key); _fp_cache[key] = p[::-1] if FLIP else p
        q = front_profile.last_out; FILLED[id(_fp_cache[key])] = q if polyarea(q) > 0 else q[::-1]
        FACE[id(_fp_cache[key])] = q[1:NFACE + 1].copy()     # the outer face, from the body out to the lip
        CLIPS[id(_fp_cache[key])] = (front_profile.last_clip[0], front_profile.last_clip_ok)
    return _fp_cache[key]
CLIPS = {}            # id(profile) -> (where its clip hole goes across the foot, whether a clip head fits there)
R_LEVEL_LEN = 40.0   # the rear legs' cross-sections turn level over this much above their feet
END_TIP_R = 15.0     # the taper ends in a rounded tip of this radius (seen side-on: the lip curves in to the body)
_ER = {}
def _end_shape():
    """(c0, m, r, d_t): the straight taper's line (stand-out c0 at the cut, slope m), and the round at its foot: a
    circle of radius r tangent to the line and meeting the body (the least stand-out) square at the cut; d_t: where
    the round meets the line."""
    key = (END_ROUND, FLARE_OUT, _FO_MIN)
    if key not in _ER:
        lo = _FO_MIN + 4.0
        bl = 0.4; k = 1.0/(1.0 - bl/2)
        r = min(END_TIP_R, 0.45*END_ROUND, 0.9*(FLARE_OUT - lo))
        c0 = lo
        for _ in range(30):                              # the line sits so the round's bottom is right at the least
            m = (FLARE_OUT - c0)*k/END_ROUND
            c0 = lo - m*r + r*np.sqrt(1 + m*m)
        m = (FLARE_OUT - c0)*k/END_ROUND
        _ER[key] = (c0, m, r, r - r*m/np.sqrt(1 + m*m))
    return _ER[key]
def end_round(d):
    """How far the flare may stand out at d mm (along the flare) from a square-cut end: over END_ROUND mm it tapers in a
    straight line (softly blended at the top) from the full stand-out, ending in a rounded tip (END_TIP_R) that comes
    down to the least the lip allows right at the cut."""
    if END_ROUND <= 0 or d >= END_ROUND: return np.inf
    lo = _FO_MIN + 4.0
    c0, m, r, d_t = _end_shape()
    d = max(d, 0.0)
    if d < d_t:                                          # the rounded tip
        return lo + np.sqrt(max(r*r - (d - r)**2, 0.0))
    t = d/END_ROUND; bl = 0.4
    k = 1.0/(1.0 - bl/2)
    f = k*t if t <= 1.0 - bl else 1.0 - k*(1.0 - t)**2/(2*bl)
    return c0 + (FLARE_OUT - c0)*f
def end_sb(sb, d):
    """Footprint on the body at d mm from a square-cut end: it shrinks with the rounded-off stand-out (END_ROUND), so
    the tip closes in to a small rounded nose instead of ending as a low, wide wedge on the body."""
    c = end_round(d)
    if not np.isfinite(c): return sb
    sb_min = max(-REACH_IN + 2*face_shape.lip_radius(THK) + 6.0, 8.0)
    lo = _FO_MIN + 4.0
    return min(sb, sb_min + max(c - lo, 0.0)/(FLARE_OUT - lo)*(sb - sb_min))
def end_dist(arc, z, zc, from_start):
    """Distance along the flare from where it is cut off level at zc (negative past the cut), from one end."""
    up = np.where(z >= zc)[0]
    if not len(up): return np.full(len(arc), np.inf)
    return arc - arc[up[0]] if from_start else arc[up[-1]] - arc
def lean_in(z, z_top, ws0, cap=np.inf):
    """Lean the outer edge in lower down (LEAN_IN): for a station whose edge is at height z (the flare's top edge at
    z_top), with ws0 mm of stretch it would otherwise get, return (f for fp: how far the profile stands out, as a
    share between its least and FLARE_OUT; the stretch it keeps). Stretch goes first, then the profile shrinks.
    cap: the most it may stand out there (the rounded-off ends)."""
    total = FLARE_OUT + ws0 - np.tan(np.radians(max(LEAN_IN, 0.0)))*max(z_top - z, 0.0)
    total = min(total, cap)
    if total >= FLARE_OUT - 1e-6: return 1.0, total - FLARE_OUT
    fo = max(total, _FO_MIN + 4.0)                         # not rounded: 0.5 mm steps printed as bands
    return min((fo - _FO_MIN)/(FLARE_OUT - _FO_MIN), 1.0), 0.0
FACE = {}
FILLED = {}           # id(profile) -> its outside shape, filled in (for the closed ends of each piece)
fprof = fp(1.0)
_FO_MIN = 2*face_shape.lip_radius(THK) + 1.5
SEAM_ALIGN = 90.0     # length (mm) over which the lip's end is eased (~1 mm) to line up exactly with the flare's end
M = len(fprof)
# The body side varies by up to ~1.5 mm along the middle of the arch. Use one flat plane there so the long
# pieces lie perfectly flat on the plate (the tape fills the small gap); only the curved ends follow the body.
xsF_body = xsF.copy()
_top = xsF.max(); _flat = np.where(np.abs(xsF - _top) < 1.5)[0]
xsF = xsF.copy(); _a, _b = _flat[0], _flat[-1]
xsF[_a:_b+1] = _top
xsF[:_a] += _top - xsF_body[_a]; xsF[_b+1:] += _top - xsF_body[_b]
I_RUN = None          # first station of the corner where the front flare turns forward into the lip (bumper lip on)
if FRONT_LIP:
    # The flare comes straight on down the front of the arch and turns forward round a rounded corner at the lip's
    # height, so its bottom edge carries on as the bottom of the lip, level under the door. The level plane at the
    # bottom of the door splits the corner: above is the flare's piece on the door, below (SEAM_GAP lower) the
    # lip's, which is fixed. Everything on the door is above everything fixed, so the door swings clear.
    Zb, Rc = DOOR_BOTTOM_EDGE_Z, F_CORNER
    S_B_FULL = float(front_profile.outer[0, 0])
    DROP_FULL = S_B_FULL + SEAM_GAP                   # the lip's top is SEAM_GAP below the door
    Z_LIP = Zb - DROP_FULL                            # the lip's bottom edge, level under the door
    # the scan's arch edge stops ~35 mm above the bottom of the door: carry it on straight down to the lip
    _t = CF[-1] - CF[-2]; _t /= np.linalg.norm(_t)
    _k = np.arange(1, int((CF[-1, 1] - Z_LIP + 10)/(2.5*max(-_t[1], 0.2))) + 1)
    CF = np.vstack([CF, CF[-1] + 2.5*_k[:, None]*_t]); nF = np.vstack([nF, np.tile(nF[-1], (len(_k), 1))])
    xsF = np.r_[xsF, np.full(len(_k), xsF[-1])]; xsF_body = np.r_[xsF_body, np.full(len(_k), xsF_body[-1])]
    _cz = (CF + Rc*nF)[:, 1] - (Z_LIP + Rc)
    _j = [i for i in range(len(CF) - 1, 0, -1) if CF[i, 0] < FRONT_WHEEL[0] and _cz[i] * _cz[i-1] <= 0]
    if not _j: sys.exit('The front flare cannot turn forward into the lip - make "Lip corner radius" smaller.')
    ic_ = _j[0]
    C_ = CF[ic_] + Rc*nF[ic_]; C_[1] = Z_LIP + Rc
    a0_ = np.arctan2(*(CF[ic_] - C_)[::-1]); a1_ = -np.pi/2
    if a1_ > a0_: a1_ -= 2*np.pi
    narc = max(8, int(Rc*abs(a1_ - a0_)/2.5))
    arcp = np.array([C_ + Rc*np.array([np.cos(q), np.sin(q)]) for q in np.linspace(a0_, a1_, narc)[1:]])
    RUN_Y0 = float(arcp[-1, 0])                       # the front of the corner: the lip is level from the door to here
    if RUN_Y0 - DOOR_FRONT_Y < 60:
        sys.exit('The lip corner reaches the front of the door - make "Lip corner radius" smaller.')
    n_arc = (C_ - arcp); n_arc /= np.linalg.norm(n_arc, axis=1, keepdims=True)
    # body plane: from the arch's value round the corner to the flat door side
    u_ = smoothstep(np.linspace(0, 1, narc - 1))
    xs_arc = xsF[ic_] + u_*(DOOR_SIDE_X - xsF[ic_]); xb_arc = xsF_body[ic_] + u_*(DOOR_SIDE_X - xsF_body[ic_])
    # the lip's share of the arch: from the corner back up the straight while any of it is under the door
    _up = [i for i in range(ic_, 0, -1) if CF[i + 1, 1] < Zb - SEAM_GAP]
    LIP_UP = (CF[_up], nF[_up], xsF[_up])
    _cr = [i for i in range(ic_, 0, -1) if (CF[i, 1] - Zb)*(CF[i - 1, 1] - Zb) <= 0]
    _i = _cr[0] if _cr else ic_
    Y_ARCH_EDGE = float(np.interp(Zb, sorted([CF[_i, 1], CF[_i - 1, 1]]),
                                  [CF[_i, 0], CF[_i - 1, 0]] if CF[_i, 1] < CF[_i - 1, 1] else [CF[_i - 1, 0], CF[_i, 0]]))
                                                      # the body's edge at the wheel opening, at the bottom of the door
    CF = np.vstack([CF[:ic_ + 1], arcp]); nF = np.vstack([nF[:ic_ + 1], n_arc])
    xsF = np.r_[xsF[:ic_ + 1], xs_arc]
    xsF_body = np.r_[xsF_body[:ic_ + 1], xb_arc]
    LIP_CORNER = (arcp[::-1], n_arc[::-1], xs_arc[::-1])
    I_RUN = ic_ - len(_up)                            # the door piece is cut level from here on
CF, nF = smooth_path(CF, nF)
front = Sweep(CF, nF, xsF, None, taper_ends=(True, not FRONT_LIP))
tapF = front.taper()
front.profs = [fp(t) for t in tapF]
# Seen from the front, the outer edge is flat: one vertical plane all the way down the arch, round the corner and
# along the lip under the door. The body leans in lower down (tumblehome), so lower stations stand out a little more.
X_FLAT = float(xsF.max()) + FLARE_OUT
front.wstretch = (X_FLAT - FLARE_OUT - xsF)*tapF
SOLID_END = 20.0      # the last this-many mm of each tapered end are solid (closed), not an open shell
def solid_end(sw, tap, at_start):
    """A solid plug filling the flare's outside shape over the last SOLID_END mm of an end."""
    d = sw.arc if at_start else sw.arc[-1] - sw.arc
    idx = np.where(d <= SOLID_END + 1e-6)[0]
    i0, i1 = int(idx.min()), int(idx.max())
    plug = sw.part(i0, i1, [filled_outline(t) for t in tap[i0:i1 + 1]])
    return plug.build(0, i1 - i0)

HS, HP = 20.0, 8.0
TOP, BOT = [], []
arcH = np.r_[0, np.cumsum(np.linalg.norm(np.diff(CF + HS*nF, axis=0), axis=1))]
def hole_patch(sw, hole, rings, i0):
    ia, ib, ic = hole
    ctr2 = sw.P[ic] + HS*sw.n[ic]; R = HOLE_D/2
    out = []; circ = {}
    for name, R_, sgn in (('t', TOP, 1.0), ('b', BOT, -1.0)):
        loop = [(ia, j) for j in R_] + [(i, R_[-1]) for i in range(ia+1, ib+1)] + \
               [(ib, j) for j in R_[-2::-1]] + [(i, R_[0]) for i in range(ib-1, ia, -1)]
        B = [rings[i-i0][j] for i, j in loop]
        Cc = []
        for v in B:
            dv = v[1:] - ctr2; dv /= np.linalg.norm(dv)
            Cc.append(np.r_[v[0], ctr2 + R*dv])
        circ[name] = Cc
        want = np.array([sgn, 0, 0])
        for k in range(len(B)):
            k2 = (k+1) % len(B)
            out.append(oriented((B[k], B[k2], Cc[k2]), want))
            out.append(oriented((B[k], Cc[k2], Cc[k]), want))
    Ct, Cb = circ['t'], circ['b']
    for k in range(len(Ct)):
        k2 = (k+1) % len(Ct)
        mid = (Ct[k] + Cb[k2]) / 2
        want = np.r_[0, ctr2 - mid[1:]]
        out.append(oriented((Ct[k], Ct[k2], Cb[k2]), want))
        out.append(oriented((Ct[k], Cb[k2], Cb[k]), want))
    return out


NSF = len(CF)
def spots(cuts, sw, margin, ok, lead=0.0):
    """Fixing positions spread evenly along the whole mounted piece (cuts[0] .. cuts[-1]), not per printed piece: only on
    stations allowed by ok (full size, room for a clip head), kept margin mm from every cut and the piece's ends, and
    clear of the joint sleeve that comes in after each cut (lead)."""
    if CLIP_SPACING <= 0: return []
    a0, a1 = cuts[0], cuts[-1]
    arc = sw.arc
    allow = np.zeros(len(arc), bool)
    for i in range(a0, a1 + 1):
        if not ok[i] or arc[i] - arc[a0] < margin or arc[a1] - arc[i] < margin: continue
        if any(-margin < arc[i] - arc[c] < margin + lead for c in cuts[1:-1]): continue
        allow[i] = True
    idx = np.where(allow)[0]
    if not len(idx): return []
    # length along the piece where a clip may go, counted only over allowed stretches
    seg = np.r_[0.0, np.where(allow[idx[1:]] & (np.diff(idx) == 1), np.diff(arc[idx]), 0.0)]
    u = np.cumsum(seg); L = float(u[-1])
    n = max(1, int(round(L/CLIP_SPACING)))
    res = []
    for q in range(n):
        ic = int(idx[int(np.argmin(np.abs(u - (q + 0.5)*L/n)))])
        if res and arc[ic] - arc[res[-1]] < 2*margin: continue
        res.append(ic)
    return res
POCKETS = {}      # sweep name -> stations with a clip hole in the foot
def pocket_choice(name, sw, ok):
    """Where the fixings go for these cuts; they are cut in after each piece is built."""
    def fn(cuts):
        POCKETS[name] = []
        POCKETS[name] = spots(cuts, sw, HOLE_D/2 + 10, ok, lead=max(JOINT_LEN - 6.0, 0.0))
        return []
    return fn

# ---- solid modelling ----
import manifold3d as mf
def _to_manifold(V, F):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(F, np.uint32)))
def _tris_to_manifold(T):
    Vv = T.reshape(-1, 3); uniq, inv = np.unique(Vv.round(4), axis=0, return_inverse=True)
    return _to_manifold(uniq, inv.reshape(-1, 3))
def _from_manifold(m):
    out = m.to_mesh()
    V = np.asarray(out.vert_properties)[:, :3].astype(float); Fi = np.asarray(out.tri_verts)
    return V[Fi]
# Hidden mounting: holes in the mounting foot for push-in plastic trim clips (like OEM flares).
# Push the clips into the flare's foot, then press the flare onto matching holes drilled in the body side.
TAB_W = 24.0                     # keep cuts this far from fixings
CLIP_S = front_profile.clip_s    # clip hole position across the foot (full-size profile)
def axis_frame(w):
    """Rotation (columns a, b, w) that turns the z axis into direction w."""
    a = np.cross(w, [0, 0, 1.0]) if abs(w[2]) < 0.9 else np.cross(w, [1.0, 0, 0])
    a /= np.linalg.norm(a); b = np.cross(w, a)
    return np.c_[a, b, w]
def apply_clip_holes(T, ics, sw):
    if not ics: return T
    m = _tris_to_manifold(T)
    for ic in ics:
        if SOLID and hasattr(sw, 'profs'):
            # a pocket in the fill round the clip for its head, reached from the slot under the lip. Its roof is
            # peaked along the flare at INNER_ANGLE, so it prints without support.
            cs_ = CLIP_S if getattr(sw, 'clip_s', None) is None else sw.clip_s[ic]
            half = CLIP_POCKET/2; kt = np.tan(np.radians(INNER_ANGLE))
            i0 = max(int(np.searchsorted(sw.arc, sw.arc[ic] - half)) - 1, 0)
            i1 = min(int(np.searchsorted(sw.arc, sw.arc[ic] + half)) + 1, len(sw.arc) - 1)
            def psec(i):
                hh = min((half - abs(sw.arc[i] - sw.arc[ic]))*kt, 3*CLIP_HEAD)
                if hh <= 0.2: return None
                r = mf.CrossSection.square([REACH_IN + 5.0 + cs_ + HOLE_D/2 + 8.0, hh]).translate([-REACH_IN - 5.0, THK])
                q = r ^ _section(sw, i, FILLED[id(sw.profs[i])])[0].offset(-THK, mf.JoinType.Miter)
                return None if q.is_empty() else q
            pts = []                                       # one solid (the run is near straight over its length)
            for i in range(i0, i1 + 1):
                sec = psec(i)
                if sec is None: continue
                f_ = sw.frame(i)
                for poly in sec.to_polygons():
                    P2 = np.asarray(poly, float); pts.append(f_[0] + P2[:, :1]*f_[1] + P2[:, 1:2]*f_[2])
            if pts and sum(len(p_) for p_ in pts) >= 4:
                m = m - mf.Manifold.hull_points(np.vstack(pts))
        base, sd, wd = sw.frame(ic)
        cs = getattr(sw, 'clip_s', None)
        O = base + (CLIP_S if cs is None else cs[ic])*sd - 5.0*wd     # cylinder runs out from the body through the foot
        m = m - mf.Manifold.cylinder(THK + 10.0, HOLE_D/2, HOLE_D/2, 40).transform(np.c_[axis_frame(wd), O])
    return _from_manifold(m)
def apply_fixings(T, ics, sw):
    return apply_clip_holes(T, ics, sw)

# ======================= REAR FLARE =======================
# The rear uses the same cross-section as the front, following the metal edge of the opening over the rear
# wheel. Its foot stays on the metal: beside the wheel the metal is a narrow leaning strip on each side, so the
# legs are as wide as those strips at every height and end square, level with the strips' bottoms. Along the
# top run there is little room under a bed side folded out flat, so the face is steeper there. The tyre's outer
# sidewall is ~8 mm inboard of the body line the flare sits on, so it moves up and down past it, never into it.
R_TOP = min(FLAT_SIDE_Z - R_FOLD_CLEAR, HINGE_Z_BOT) - 2.0   # highest point of the rear flare
XB_R = SILL_X + 0.8
TYRE_X_R = FIT['outer_x']                # outer sidewall of the rear tyre (stock 685, scan)
S_B = float(front_profile.outer[0, 0])   # how far the profile reaches onto the body at full size
R_EDGE_Z = 544.0                         # top edge of the metal opening over the rear wheel (scan)
S_B_MIN = max(-REACH_IN + 2*face_shape.lip_radius(THK) + 6.0, 8.0)   # least the steepest face can reach onto the body
ZU = min(R_EDGE_Z, max(R_TOP - S_B, R_EDGE_Z - max(R_TOP_DROP, 0.0)))
                                         # the profile's edge line along the top run: it hangs below the opening's
                                         # edge (R_TOP_DROP), at most until the band looks as tall as the front's
S_B_TOP = min(S_B, R_TOP - ZU)           # how far onto the body the face reaches along the top run
# The metal beside the rear wheel, side view, measured from the scan (tools: a depth map of body.npy):
R_PANEL_BOTTOM_Z = 359.5                 # bottom of both strips; below it there is no metal
R_LEG_BOTTOM = R_PANEL_BOTTOM_Z                  # the legs end here, cut level
EDGE_F = (853.0, 500.0)                  # inner edges of the strips (the opening's sides); both lean ~25 deg
EDGE_B = (1329.5, 500.0)
STRIP_F_OUT = ((768.5, 365.0), (793.0, 500.0))     # front edge of the strip ahead of the wheel
STRIP_B_OUT = ((1419.0, 365.0), (1389.5, 500.0))   # back edge of the strip behind it
STRIP_F_TOP = 508.0                      # top of the front strip (above it, ahead of the bed side, is a gap)
BED_SIDE_Y0, BED_SIDE_Z0, BED_SIDE_Z1 = 855.0, 505.0, 580.0   # the bed side round the top of the opening
def _leg_y(edge, side, z):            # side -1 = front leg, +1 = back leg
    k = np.tan(np.radians(R_LEG_ANGLE))
    return edge[0] + (-side)*k*(z - edge[1])
def _line_y(L_, z):
    (y0_, z0_), (y1_, z1_) = L_
    return y0_ + (z - z0_)*(y1_ - y0_)/(z1_ - z0_)
def on_metal(y, z):
    """Is this point of the side view on the body's metal round the rear wheel? (never asked inside the opening)"""
    if z < R_PANEL_BOTTOM_Z or z > BED_SIDE_Z1: return False
    if y >= BED_SIDE_Y0 and z >= BED_SIDE_Z0: return True
    if z <= STRIP_F_TOP and _line_y(STRIP_F_OUT, z) <= y <= _leg_y(EDGE_F, -1, z) + 1.0: return True
    if z > STRIP_F_TOP and y >= _line_y(STRIP_F_OUT, STRIP_F_TOP): return True   # bridge the gap above the strip
    if z <= BED_SIDE_Z0 + 5 and _leg_y(EDGE_B, 1, z) - 1.0 <= y <= _line_y(STRIP_B_OUT, z): return True
    return False
yF, yR = _leg_y(EDGE_F, -1, ZU), _leg_y(EDGE_B, 1, ZU)   # where the legs meet the top line
R_EXT = 30.0                             # the legs run on this far below their end, then are cut off level
def rear_path(step=2.5):
    """Front leg (bottom up) -> rounded corner -> top -> rounded corner -> back leg (top down)."""
    zb_ = R_LEG_BOTTOM - R_EXT
    K = [np.array([_leg_y(EDGE_F, -1, zb_), zb_]), np.array([yF, ZU]),
         np.array([yR, ZU]), np.array([_leg_y(EDGE_B, 1, zb_), zb_])]
    pts = [K[0]]
    for i in (1, 2):
        a = K[i] - K[i-1]; a /= np.linalg.norm(a); bvec = K[i+1] - K[i]; bvec /= np.linalg.norm(bvec)
        th = np.arccos(np.clip(a @ bvec, -1, 1))
        L = R_CORNER*np.tan(th/2)
        T1, T2 = K[i] - a*L, K[i] + bvec*L
        n_in = np.array([a[1], -a[0]])                         # right-hand side = towards the tyre
        C = T1 + n_in*R_CORNER
        a0 = np.arctan2(*(T1 - C)[::-1]); a1 = np.arctan2(*(T2 - C)[::-1])
        if a1 > a0: a1 -= 2*np.pi
        seg = np.linalg.norm(T1 - pts[-1]); n_ = max(2, int(seg/step))
        pts += [pts[-1] + (T1 - pts[-1])*t for t in np.linspace(0, 1, n_, endpoint=False)[1:]]
        n_ = max(4, int(R_CORNER*abs(a1 - a0)/step))
        pts += [C + R_CORNER*np.array([np.cos(q), np.sin(q)]) for q in np.linspace(a0, a1, n_)]
    seg = np.linalg.norm(K[3] - pts[-1]); n_ = max(2, int(seg/step))
    pts += [pts[-1] + (K[3] - pts[-1])*t for t in np.linspace(0, 1, n_ + 1)[1:]]
    P_ = np.array(pts, float)
    keep_ = np.r_[True, np.linalg.norm(np.diff(P_, axis=0), axis=1) > 1e-6]; P_ = P_[keep_]
    tg_ = np.gradient(P_, axis=0); tg_ /= np.linalg.norm(tg_, axis=1, keepdims=True)
    N_ = np.c_[-tg_[:, 1], tg_[:, 0]]                         # left-hand normal = away from the tyre
    return P_, N_
R_SB_MAX = 90.0                          # widest the flare may get on the body (top of the legs)
def rear_outline(step=2.5):
    """The flare's outer edge in the side view (user's sketch, 2026-12-03): three straight lines with rounded corners
    (radius R_CORNER). Each leg runs down the outer edge of its metal strip, and the top is level at the highest the
    flare may go (under a bed side folded out flat). The inner edge is the opening, so each leg widens steadily
    from its foot to the top."""
    z0 = R_LEG_BOTTOM - R_EXT - 40.0
    K = [np.array(k, float) for k in ((_line_y(STRIP_F_OUT, z0), z0), (_line_y(STRIP_F_OUT, R_TOP), R_TOP),
                                      (_line_y(STRIP_B_OUT, R_TOP), R_TOP), (_line_y(STRIP_B_OUT, z0), z0))]
    pts = [K[0]]
    for i in (1, 2):
        a_ = K[i] - K[i-1]; a_ /= np.linalg.norm(a_); b_ = K[i+1] - K[i]; b_ /= np.linalg.norm(b_)
        th = np.arccos(np.clip(a_ @ b_, -1, 1)); L = R_CORNER*np.tan(th/2)
        T1, T2 = K[i] - a_*L, K[i] + b_*L
        C = T1 + np.array([a_[1], -a_[0]])*R_CORNER
        q0, q1 = np.arctan2(*(T1 - C)[::-1]), np.arctan2(*(T2 - C)[::-1])
        if q1 > q0: q1 -= 2*np.pi
        pts.append(T1)
        pts += [C + R_CORNER*np.array([np.cos(q), np.sin(q)]) for q in np.linspace(q0, q1, max(4, int(R_CORNER*abs(q1 - q0)/step)))]
    pts.append(K[3])
    return np.array(pts)
def rear_metal_start(P_, N_):
    """How far onto the body (along each station's normal) the metal starts: 0 on the legs, where the profile's
    edge is the metal's edge; more along the top run, which hangs below the top of the opening."""
    out = np.zeros(len(P_))
    for i, (p, n) in enumerate(zip(P_, N_)):
        s_ = 0.0
        while s_ < 80:
            y, z = p + s_*n
            if z >= R_EDGE_Z or y <= _leg_y(EDGE_F, -1, z) + 1.0 or y >= _leg_y(EDGE_B, 1, z) - 1.0: break
            s_ += 0.5
        out[i] = s_
    return out
def rear_reach(P_, N_):
    """How far onto the body the face reaches at each station: out along the normal to the straight outer edge."""
    Q = rear_outline()
    lim = np.full(len(P_), np.inf)
    for q0, q1 in zip(Q[:-1], Q[1:]):
        e = q1 - q0
        for i, (p, n) in enumerate(zip(P_, N_)):
            M_ = np.array([[n[0], -e[0]], [n[1], -e[1]]])
            if abs(np.linalg.det(M_)) < 1e-9: continue
            t, u = np.linalg.solve(M_, q0 - p)
            if t > 0 and -1e-6 <= u <= 1 + 1e-6: lim[i] = min(lim[i], t)
    up = np.where(P_[:, 1] >= R_LEG_BOTTOM + 1.0)[0]          # below the end the legs keep their end width
    lim[:up[0]], lim[up[-1] + 1:] = lim[up[0]], lim[up[-1]]
    return np.clip(lim, S_B_MIN, R_SB_MAX)
_clip_cache = {}
def clip_at(sb):
    """Where the clip hole goes across the foot of the profile that reaches sb onto the body."""
    key = round(float(sb)*2)/2
    if key not in _clip_cache:
        if abs(key - S_B) < 0.25: _clip_cache[key] = CLIP_S
        else: front_profile(1.0, key); _clip_cache[key] = front_profile.last_clip[0]
    return _clip_cache[key]
if REAR and ZU < R_LEG_BOTTOM + 0.6*R_CORNER + 40:
    sys.exit('The rear flare has no room under a folded-flat bed side - reduce the fold clearance.')
if REAR:
    PR, nR = rear_path()
    _arcR = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PR, axis=0), axis=1))]
    _dR = np.minimum(end_dist(_arcR, PR[:, 1], R_LEG_BOTTOM, True), end_dist(_arcR, PR[:, 1], R_LEG_BOTTOM, False))
    # Towards the feet the cross-sections turn level (over R_LEVEL_LEN), so each one sits at a single height: the
    # taper and its rounded tip reach the cut-off (level, at the strip bottoms) all across the leg at once, with no
    # sliver of the end's low shape left standing past it, and the reach onto the body is the strip's own width there.
    _wl = smoothstep((R_LEVEL_LEN - _dR)/R_LEVEL_LEN)[:, None]
    _nl = np.c_[np.sign(nR[:, 0]), np.zeros(len(nR))]
    nR = (1.0 - _wl)*nR + _wl*_nl
    nR = nR/np.linalg.norm(nR, axis=1, keepdims=True)
    _k = _dR >= -3.0                                       # level now, so one station below the cut-off is enough
    PR, nR, _dR = PR[_k], nR[_k], _dR[_k]
    _arcR = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PR, axis=0), axis=1))]
    PR, nR = smooth_path(PR, nR)
    rear = Sweep(PR, nR, np.full(len(PR), XB_R), None, taper_ends=(False, False))
    tapR = rear.taper()
    sbR = rear_reach(PR, nR)
    smR = rear_metal_start(PR, nR)
    _lnR = [lean_in(z, PR[:, 1].max(), 0.0, end_round(d))[0] for z, d in zip(PR[:, 1], _dR)]   # lean in, round the feet
    # the footprint always follows the metal (rear_reach), right to the feet: the ends taper only in how far they
    # stand out from the body, never in how far they reach onto it
    rear.profs = [fp(1.0) if abs(sb - S_B) < 0.25 and not sm and f >= 1 else fp(f, sb, sm)
                  for sb, sm, f in zip(sbR, smR, _lnR)]
    NSR = len(PR)
    rear.clip_s = np.array([CLIPS[id(p)][0] for p in rear.profs])
    # fixings where the clip hole is all on the metal, a clip head fits under the face, and clear of the cut-off ends
    _zc = PR[:, 1] + rear.clip_s*nR[:, 1]
    legs_ok = ((rear.clip_s - HOLE_D/2 >= smR + 2.0) & (_zc >= R_LEG_BOTTOM + HOLE_D/2 + 8)
               & np.array([CLIPS[id(p)][1] for p in rear.profs]))

# ---- the front flare's back end (behind the wheel, down to the sill) ends like the rear flare's legs: standing out
#      full height, narrowing on the body as the rear legs narrow towards their feet, and cut off level and closed ----
def _leg_widths():
    """How wide the rear flare's legs are on the body, by distance up from their feet (both legs averaged)."""
    P_, N_ = rear_path(); sb_ = rear_reach(P_, N_)
    arc_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P_, axis=0), axis=1))]
    out = []
    for P2, s2, a2 in ((P_, sb_, arc_), (P_[::-1], sb_[::-1], arc_[-1] - arc_[::-1])):
        i0 = int(np.argmax(P2[:, 1] >= R_LEG_BOTTOM)); d = a2[i0:] - a2[i0]; w = np.minimum(s2[i0:], S_B)
        k = int(np.argmax(w >= S_B - 0.5)) if (w >= S_B - 0.5).any() else len(w) - 1
        out.append((d[:k + 1], w[:k + 1]))
    grid = np.arange(0.0, max(o[0][-1] for o in out) + 2.5, 2.5)
    return grid, np.mean([np.interp(grid, d, w, right=S_B) for d, w in out], axis=0)
_lg_d, _lg_w = _leg_widths()
F_END_Z = EDGE_Z_REAR                                    # the back end is cut off level here (the sill's bottom edge)
F_FRONT_END_Z = EDGE_Z_FRONT                             # without the lip, the front end too (the bumper corner's edge)
_back = front.arc < 0.5*front.arc[-1]
sbF = np.where(_back, np.interp(front.arc, _lg_d, _lg_w, right=S_B), S_B)
if not FRONT_LIP:                                        # no lip: the front end ends the same way
    sbF = np.where(~_back, np.interp(front.arc[-1] - front.arc, _lg_d, _lg_w, right=S_B), sbF)
tapF = np.ones_like(tapF)
# lower down the outer edge leans in (LEAN_IN), from the flat outer line at the top of the arch
Z_TOP_F = float(front.P[:, 1].max())
_dF = end_dist(front.arc, front.P[:, 1], F_END_Z, True)                  # the back end, cut off at the sill
if not FRONT_LIP: _dF = np.minimum(_dF, end_dist(front.arc, front.P[:, 1], F_FRONT_END_Z, False))
_lnF = [lean_in(z, Z_TOP_F, w, end_round(d)) for z, w, d in zip(front.P[:, 1], X_FLAT - FLARE_OUT - xsF, _dF)]
front.profs = [(fp(1.0) if sb >= S_B - 0.25 else fp(1.0, sb)) if f >= 1 else fp(f, min(end_sb(sb, d), S_B))
               for (f, _), sb, d in zip(_lnF, sbF, _dF)]
front.wstretch = np.array([w for _, w in _lnF])
front.clip_s = np.array([CLIPS[id(p)][0] for p in front.profs])
_clip_fits_F = np.array([CLIPS[id(p)][1] for p in front.profs])

# ======================= DOOR LINE (front) =======================
# The front wheel arch is cut into the door: over the top of the arch the door's bottom edge IS the arch
# edge, and behind it the door's bottom shut line runs level at ~546.8 mm. The front flare is split the same
# way: level along the shut line behind the arch, then straight down through the lip where the shut line
# meets the arch - with the same gap as the door. The door hinges at the front, so its piece swings out
# and slightly forward, away from the piece on the cab, never into it.
DOOR_Z, DOOR_GAP = 546.8, 3.0
DOOR_REAR_Y, DOOR_FRONT_Y, DOOR_BOTTOM_Z = -387.0, -1432.0, 278.0
EASE = [(0.5, 0.9), (1.0, 0.3)]          # rounded-over outer edges at the joint: (distance from the cut face, depth)
G2 = DOOR_GAP / 2
_k = int(np.argmax((CF[:, 1] >= DOOR_Z) & (np.arange(NSF) > 0)))
Y_SHUT = float(np.interp(DOOR_Z, [CF[_k-1, 1], CF[_k, 1]], [CF[_k-1, 0], CF[_k, 0]]))   # where the shut line meets the arch
_rings = [front.P[i] + front.profs[i][:, :1]*front.n[i] for i in range(NSF)]
_cab = np.array([np.any((r[:, 0] > Y_SHUT + G2 - 2) & (r[:, 1] < DOOR_Z - G2 + 2)) for r in _rings])
_door = np.array([np.any((r[:, 0] < Y_SHUT - G2 + 2) | (r[:, 1] > DOOR_Z + G2 - 2)) for r in _rings])
if not _cab.any() or not _door.any() or np.argmax(_door) < 1:
    sys.exit('The front flare ends too high to split at the door line.')
I_LO = int(np.argmax(_door)) - 1                       # door run: I_LO..end
I_HI = min(int(np.where(_cab)[0][-1]) + 1, NSF - 1)    # cab run: 0..I_HI
if tapF[max(I_LO - 8, 0)] < 1 - 1e-9:
    sys.exit('The end taper reaches the door line - shorten "End taper length".')
_door_clear = 25.0
ok_front = (tapF >= 1 - 1e-9) & (sbF >= S_B - 0.25) & _clip_fits_F & ((front.arc < front.arc[I_LO] - _door_clear) | (front.arc > front.arc[I_HI] + _door_clear))
if FRONT_LIP:   # only where the clip hole stays on the door's piece (above the bottom of the door)
    ok_front &= front.P[:, 1] + front.clip_s*front.n[:, 1] - HOLE_D/2 - 3 >= Zb
_ease_sweeps = {}
def _inset_sweep(c):
    """The flare's outer shape shrunk by c mm, around the door line (for rounding over the joint edges)."""
    if c not in _ease_sweeps:
        o = front_profile.outer
        o = o if polyarea(o) > 0 else o[::-1]
        cs = mf.CrossSection([o], mf.FillRule.Positive).offset(-c, mf.JoinType.Round, 2.0, 64)
        poly = max((np.asarray(q) for q in cs.to_polygons()), key=lambda q: abs(polyarea(q)))
        poly = poly if polyarea(poly) > 0 else poly[::-1]
        poly = poly[::-1] if FLIP else poly
        i0, i1 = max(I_LO - 8, 0), min(I_HI + 8, NSF - 1)
        sw = front.part(i0, i1, [poly]*(i1 - i0 + 1))
        _ease_sweeps[c] = _tris_to_manifold(sw.build(0, i1 - i0))
    return _ease_sweeps[c]
def _box(y0, y1, z0, z1):
    return mf.Manifold.cube([4000.0, y1 - y0, z1 - z0]).translate([-2000.0, y0, z0])
def door_trim(T, side, a, b):
    """side 'body' keeps the piece on the cab (behind and below the door line), 'door' the rest;
    the outer edges at the joint are rounded over, and the cut faces are closed."""
    Y, Z, LO, HI = Y_SHUT, DOOR_Z, -1000.0, 3000.0
    if side == 'body':
        band = _box(Y + G2, HI, LO, Z - G2) - _box(Y + G2 + THK, HI, LO, Z - G2 - THK)
    else:
        band = _box(Y - G2 - THK, HI, LO, Z + G2 + THK) - _box(Y - G2, HI, LO, Z + G2)
    m = _tris_to_manifold(close_cut(T, front, a, b, band))
    if side == 'body':
        m = m ^ _box(Y + G2, HI, LO, Z - G2)
        slab = lambda t: _box(Y + G2 - 1, Y + G2 + t, LO, Z - G2 + 1) + _box(Y + G2 - 1, HI, Z - G2 - t, Z - G2 + 1)
    else:
        m = m - _box(Y - G2, HI, LO, Z + G2)
        slab = lambda t: _box(Y - G2 - t, Y - G2 + 1, LO, Z + G2 + t) + _box(Y - G2 - t, HI, Z + G2 - 1, Z + G2 + t)
    for t, c in EASE:
        m = m - (slab(t) - _inset_sweep(c))
    return _from_manifold(m)
def door_cut_line():
    """The split in the side view: up from the lip at the shut point, then back along the shut line to the outer edge."""
    lip = front.P - REACH_IN*front.n
    k = [i for i in range(NSF - 1) if (lip[i, 0] - Y_SHUT)*(lip[i+1, 0] - Y_SHUT) <= 0 and lip[i, 1] > 400]
    z_lip = float(lip[k[0], 1]) if k else DOOR_Z - REACH_IN
    out = front.P + S_B*front.n
    k = [i for i in range(I_LO, I_HI) if (out[i, 1] - DOOR_Z)*(out[i+1, 1] - DOOR_Z) <= 0]
    y_out = float(out[k[0], 0]) if k else Y_SHUT + 40
    return [[Y_SHUT, z_lip], [Y_SHUT, DOOR_Z], [y_out, DOOR_Z]]

# ======================= FRONT BUMPER LIP =======================
# The same profile along the bottom edge of the front bumper: from the middle of the front, round the front corner
# and back along the side, fading out just in front of the door's front seam (the door swings open past it).
# tools/measure_lip.py measured it from the scan: per station the face at the bottom edge, its outward normal,
# the height of the edge and the lean of the face over the mounting zone.
lip, NSL = None, 0
LIP_FLUSH_AT = 30.0     # the lip's top is flush with the bumper's bottom edge from this far in front of the door
if FRONT_LIP:
    # An under-lip: the profile hangs below the bumper's bottom edge (its top flush with the edge, its face carrying
    # the bumper face on down and out), held by a tab under the bumper. Round the corner and along the side it
    # steps down SEAM_GAP to pass under the door, runs on level under the door and turns up into the flare.
    LP = np.load(os.path.join(HERE, 'lip.npy'))           # px, py, nx, ny, edge z, lean
    _y_end = DOOR_FRONT_Y
    _past = np.where(LP[:, 1] > _y_end)[0]
    L2 = LP[:_past[0]] if len(_past) else LP.copy()
    if len(_past):
        _a, _b = LP[_past[0] - 1], LP[_past[0]]
        L2 = np.vstack([L2, _a + (_y_end - _a[1])/(_b[1] - _a[1])*(_b - _a)])
    L2 = L2.copy()
    L2[0, 0], L2[0, 2:4] = 0.0, (0.0, -1.0)               # the two halves meet in the plane x = 0
    _n = L2[:, 2:4] / np.linalg.norm(L2[:, 2:4], axis=1, keepdims=True)
    _k = L2[:, 5]
    P3L = np.c_[L2[:, 0], L2[:, 1], L2[:, 4]]
    S3L = np.c_[_k[:, None]*_n, np.ones(len(L2))]; S3L /= np.linalg.norm(S3L, axis=1, keepdims=True)
    W3L = np.c_[_n, -_k]; W3L /= np.linalg.norm(W3L, axis=1, keepdims=True)
    _arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P3L[:, :2], axis=0), axis=1))]
    _d = _arc[-1] - _arc                                  # distance in front of the door
    # towards the door: line the lip up with the flare's run (the bumper face is ~1 mm inside the door skin),
    # stand the profile upright, and drop its top from the bumper edge to SEAM_GAP under the door
    _u = smoothstep(np.clip(1 - (_d - LIP_FLUSH_AT) / SEAM_ALIGN, 0, 1))
    _top = (1 - _u)*P3L[:, 2] + _u*(Zb - SEAM_GAP)
    P3L[:, 2] = _top - S_B_FULL
    _S0 = np.array([0.0, 0.0, 1.0]); _W0 = np.array([np.sign(_n[-1, 0]) or 1.0, 0.0, 0.0])
    S3L = (1 - _u)[:, None]*S3L + _u[:, None]*_S0; S3L /= np.linalg.norm(S3L, axis=1, keepdims=True)
    W3L = (1 - _u)[:, None]*W3L + _u[:, None]*_W0; W3L /= np.linalg.norm(W3L, axis=1, keepdims=True)
    _ws = _u*max(DOOR_SIDE_X - P3L[-1, 0], 0.0)
    NSL_B = len(P3L)                                       # stations under the bumper
    # on back under the door, level, to the front of the flare's corner (the inside edge eases onto the door side,
    # the outside stays put), then up round the corner and the front of the arch, exactly on the flare's path
    _ey = np.arange(DOOR_FRONT_Y + 2.5, RUN_Y0 - 1.0, 2.5)
    _ue = np.linspace(0, 1, len(_ey) + 2)[1:-1]
    _xe = P3L[-1, 0] + _ue*(DOOR_SIDE_X - P3L[-1, 0])
    _cp = np.vstack([LIP_CORNER[0], LIP_UP[0]]); _cn = np.vstack([LIP_CORNER[1], LIP_UP[1]])
    _cx = np.r_[LIP_CORNER[2], LIP_UP[2]]
    P3L = np.vstack([P3L, np.c_[_xe, _ey, np.full(len(_ey), Z_LIP)], np.c_[_cx, _cp]])
    S3L = np.vstack([S3L, np.tile(_S0, (len(_ey), 1)), np.c_[np.zeros(len(_cp)), _cn]])
    W3L = np.vstack([W3L, np.tile(_W0, (len(_ey) + len(_cp), 1))])
    _dflat = X_FLAT - FLARE_OUT - DOOR_SIDE_X                # out to the flare's flat outer line
    _ws = np.r_[_ws + _u*_dflat, (1 - _ue)*_ws[-1] + _dflat, X_FLAT - FLARE_OUT - _cx]
    lip = Sweep3(P3L, S3L, W3L, None, taper_ends=(False, False))
    tapL = lip.taper()
    _lnL = [lean_in(z, Z_TOP_F, w) for z, w in zip(P3L[:, 2], _ws)]   # leans in like the front flare it joins
    lip.wstretch = np.array([w for _, w in _lnL])
    lip.profs = [fp(t) if f >= 1 else fp(f, S_B) for t, (f, _) in zip(tapL, _lnL)]
    NSL = len(P3L)
    lip_ok = np.zeros(NSL, bool)                           # no clips in the foot: it mounts on the tab
    # The tab: a plate from the top of the lip in under the bumper, sloping with the underside (the scan: ~1 in 5
    # down, going in, from ~10 mm behind the face). Clip holes go up through it into the bumper.
    _tt, _ts = THK + 1.0, 0.25
    _st = S_B_FULL                                  # flush with the lip's top: the piece prints on it, so the tab lies on the plate too
    TAB_PROF = np.array([(_st, 2.0), (_st, -10.0), (_st - _ts*(LIP_TAB - 10), -LIP_TAB),
                         (_st - _ts*(LIP_TAB - 10) - _tt, -LIP_TAB), (_st - _tt, -10.0), (_st - _tt, 2.0)])
    if FLIP: TAB_PROF = TAB_PROF[::-1]
    I_TAB = int(np.searchsorted(-_d, -(LIP_FLUSH_AT + 10)))   # the tab stops where the lip steps down for the door
    I_TAB = min(I_TAB, NSL_B - 1)
    lip_tab = Sweep3(P3L, S3L, W3L, [TAB_PROF]*NSL, taper_ends=(False, False))
    TAB_HOLE_W = -(LIP_TAB + 10)/2
    _ha = np.arange(60.0, lip.arc[I_TAB] - 30, 130.0)
    TAB_HOLES = [int(np.searchsorted(lip.arc, a_)) for a_ in _ha]
    # Under the door the lip has no bumper above it, so the clip tab carries on: level, from the top of the lip in
    # under the cab (below the door, so the door still swings clear over it), with clips up into the underside of the
    # cab sill. It runs on unbroken from the bumper's tab, under the door, to the end of the bodywork at the front
    # edge of the wheel opening (straight on past where the lip itself rounds up into the arch).
    SILL_PROF = np.array([(_st, 2.0), (_st, -10.0), (_st, -SILL_TAB), (_st - _tt, -SILL_TAB), (_st - _tt, -10.0),
                          (_st - _tt, 2.0)])
    if FLIP: SILL_PROF = SILL_PROF[::-1]
    I_SILL0 = I_TAB - 2                                     # overlaps the bumper's tab: one continuous tab
    I_LEND = NSL_B + len(_ey) - 1                           # last level station of the lip under the door
    _yx = np.arange(P3L[I_LEND, 1] + 2.5, Y_ARCH_EDGE - 1.0, 2.5)   # straight on to the edge of the body
    _PS = np.vstack([P3L[:I_LEND + 1], np.c_[np.full(len(_yx), P3L[I_LEND, 0]), _yx, np.full(len(_yx), Z_LIP)]])
    _SS = np.vstack([S3L[:I_LEND + 1], np.tile(_S0, (len(_yx), 1))])
    _WS = np.vstack([W3L[:I_LEND + 1], np.tile(_W0, (len(_yx), 1))])
    sill_tab = Sweep3(_PS, _SS, _WS, [SILL_PROF]*len(_PS), taper_ends=(False, False))
    I_SILL1 = len(_PS) - 1
    SILL_HOLE_W = -(SILL_TAB + 10)/2
    _s0, _s1 = sill_tab.arc[NSL_B] + 25.0, sill_tab.arc[I_SILL1] - 20.0
    _ns = max(2, int(np.ceil((_s1 - _s0)/110.0)) + 1)      # clips no more than ~110 mm apart
    SILL_HOLES = [int(np.searchsorted(sill_tab.arc, a_)) for a_ in np.linspace(_s0, _s1, _ns)]
def lip_post(T, a, b):
    m = _tris_to_manifold(T)
    def holes(sw, ics, w, a_, b_):
        nonlocal m
        for ic in ics:
            if a_ + 4 < ic < b_ - 4 and sw.arc[ic] - sw.arc[a_] > 12 and sw.arc[b_] - sw.arc[ic] > 12:
                O = sw.P[ic] + (S_B_FULL - 12.0)*sw.S3[ic] + w*sw.W3[ic]
                m = m - mf.Manifold.cylinder(20.0, HOLE_D/2, HOLE_D/2, 40).transform(np.c_[axis_frame(sw.S3[ic]), O])
    if a < I_TAB:
        m = m + _tris_to_manifold(lip_tab.build(a, min(b, I_TAB)))
        holes(lip, TAB_HOLES, TAB_HOLE_W, a, b)
    # the under-door tab: this piece's share of it (the piece that reaches the end of the level run takes the
    # straight bit on to the edge of the body too)
    a2, b2 = max(a, I_SILL0), (I_SILL1 if a < I_LEND <= b else min(b, I_LEND))
    if b2 - a2 >= 2:
        m = m + _tris_to_manifold(sill_tab.build(a2, b2))
        holes(sill_tab, SILL_HOLES, SILL_HOLE_W, a2, b2)
    T = _from_manifold(m)
    if b > NSL_B - 20:
        T = level_cut(T, keep='below', sw=lip, a=a, b=b)
    return T

# ======================= ROOF VISOR =======================
# A thin shelf along the roof's front edge, out over the top of the windscreen: it sits on the roof where the roof
# slopes down at VISOR_SLOPE, runs on forward at that slope and turns up a little at its front edge (VISOR_KICK).
# Seen from above the front edge comes to a shallow point in the middle (VISOR_POINT), with rounded corners; seen from
# the front it is level, and out at the ends the whole shelf rolls down with the roof's rounded side edges. Hollow
# inside (THK skins). At each end the underside sags down into a leg onto the top of the A-pillar.
# The visor prints in pieces standing on end (no supports), joined by keyed sleeves; the end pieces curve down into
# the legs.
# The roof was measured from the scan into roof.npy (tools/measure_roof.py).
_RF = np.load(os.path.join(HERE, 'roof.npy')).astype(float)
RXS, RYS, RH = _RF[1:, 0], _RF[0, 1:], _RF[1:, 1:]
def roof_z(x, y):
    """Height of the roof / windscreen / A-pillar top at (x, y) (the scan, seen from above)."""
    x = float(np.clip(abs(x), RXS[0], RXS[-1])); i = int(np.clip(np.searchsorted(RXS, x) - 1, 0, len(RXS) - 2))
    u = (x - RXS[i])/(RXS[i + 1] - RXS[i])
    return np.interp(y, RYS, (1 - u)*RH[i] + u*RH[i + 1])
V_XREF = 300.0                     # the roof is measured for the shelf's shape here (it is flat across, bar a little camber)
V_XEND = 570.0                     # the shelf's ends (over the A-pillars)
V_FIN_T = 14.0                     # the roll down at the ends is held level over this last bit
# The ends: the shelf's underside sags down into a leg onto the top of the A-pillar, all one smooth piece with the shelf
# (no separate end plate). Seen from the front the leg grows out of the underside at V_LEG_K (<= 1: 45 degrees, so the
# end piece still prints standing on its inner end without supports) and reaches the roof V_LEG_FOOT mm from the end.
V_LEG_K = 0.6
V_END_R = 6.0                      # the end face's edges are rounded over this much
V_ANT = (560.0, 8.0, 9.0)          # the antenna on the driver's (right, -x) A-pillar: |x|, s of its top, slot radius
# The antenna's mast runs up the driver's A-pillar's front face, in the scan from z ~1135 to its top at ~1556 (just
# under the visor's end): x and y as straight lines in z (fitted to the scan's driver-only points).
V_MAST = ((0.2323, -923.7), (0.6913, -2201.1), 1130.0, 1556.0)
V_MAST_R = 6.0                     # channel radius round the mast in the driver's leg
V_HOLLOW_X = V_XEND - 50.0         # the hollow closes off from here out (the end is solid, the corners print cleanly)
V_LEG_FOOT = 16.0
V_LEG_S = (-70.0, 0.0, 40.0, 110.0)  # seen from the side: underside starts to sag, foot from .. to, back up by (s, mm)
V_TAIL = 4.0                       # thickness of the rear edge (it feathers onto the roof)
V_KICK_LEN = 90.0
_vs = np.arange(-400.0, 200.0, 1.0)
_vz = roof_z(V_XREF, -1115.0 - _vs)
_ys_ = np.arange(-1300.0, -850.0, 1.0); _sl = np.degrees(np.arctan(np.gradient(roof_z(V_XREF, _ys_), _ys_)))
Y_ROOF_EDGE = float(_ys_[np.where((_ys_ > -1200) & (_sl > 40))[0].max()])   # where the roof turns down into the glass
V_CORNER = float(np.clip(VISOR_CORNER, 5.0, VISOR_OUT - 20.0))
V_CORNER_B = float(max(5.0, min(VISOR_CORNER, VISOR_DEPTH - VISOR_OUT - 40.0)))   # the back corners
V_SR = VISOR_OUT - VISOR_DEPTH                                            # rear edge (s = mm forward of the roof edge)
_vs = np.arange(V_SR - 50.0, 0.0, 0.5)
_vsl = np.degrees(np.arctan(-np.gradient(roof_z(V_XREF, Y_ROOF_EDGE - _vs), _vs)))
_k = np.where(_vsl <= VISOR_SLOPE)[0]
V_SP = max(float(_vs[_k.max()]) if len(_k) else V_SR, V_SR + 30.0)       # it leaves the roof here
_vf = np.arange(V_SP, VISOR_OUT + 1.0, 0.5)
_va = -VISOR_SLOPE + VISOR_KICK*smoothstep((_vf - (VISOR_OUT - V_KICK_LEN))/V_KICK_LEN)
# where it sits on the roof: a smooth curve fitted to the roof (the roof's ribs and bumps don't show through), meeting
# the straight run at V_SP with the same height and slope
_ps = np.arange(min(V_SR - 40.0, V_SP - 60.0), V_SP + 20.0, 2.5)
_pc = np.polyfit(_ps - V_SP, roof_z(V_XREF, Y_ROOF_EDGE - _ps), 2)
_pc[1] = -np.tan(np.radians(VISOR_SLOPE))               # same slope as the run at V_SP
_pc[2] = float(np.polyval(np.polyfit(_ps - V_SP, roof_z(V_XREF, Y_ROOF_EDGE - _ps), 2), 0.0))
_pc[0] = min(_pc[0], 0.0)                                # crowned (never dished)
_vzf = float(_pc[2]) + np.r_[0, np.cumsum(np.tan(np.radians(0.5*(_va[1:] + _va[:-1])))*np.diff(_vf))]
def v_lower_ref(s):
    s = np.asarray(s, float)
    return np.where(s <= V_SP, np.polyval(_pc, np.minimum(s, V_SP) - V_SP), np.interp(s, _vf, _vzf))
# The roof is a little higher in the middle (camber). The back of the visor follows it, as a smooth curve fitted to
# the roof (so the roof's ribs and bumps never show), fading out towards the front: the front edge is straight and level.
_cx = np.arange(0.0, 501.0, 10.0)
_cz = np.array([roof_z(x_, Y_ROOF_EDGE - V_SP) for x_ in _cx]) - float(roof_z(0.0, Y_ROOF_EDGE - V_SP))
V_CAMB = float(np.sum(_cz*_cx**2)/np.sum(_cx**4))      # height = V_CAMB * x^2 (negative: lower at the sides)
def v_camber(x, s):
    w = 1.0 - smoothstep((np.asarray(s, float) - V_SR)/(VISOR_OUT - V_SR))
    return V_CAMB*(min(abs(x), V_XEND)**2 - V_XREF**2)*w
# Out at the ends the roof rolls down into its rounded side edge; the visor rolls down with it (all the way to the
# front edge), so the ends sit down on the roof instead of standing above it. Measured from the scan where the visor
# sits on the roof, smoothed, and never steeper than 45 degrees (the pieces print standing on end).
_rx = np.arange(0.0, V_XEND + 0.1, 2.5)
_rs = np.arange(V_SR, 0.1, 10.0)
_rd = np.array([np.mean(roof_z(x_, Y_ROOF_EDGE - _rs)) for x_ in _rx]) - float(np.mean(roof_z(V_XREF, Y_ROOF_EDGE - _rs)))
_rd = _rd - V_CAMB*(_rx**2 - V_XREF**2)                   # what the camber doesn't already cover
_rd[_rx < V_XREF] = 0.0
_rd = np.convolve(np.pad(_rd, 6, mode='edge'), np.ones(13)/13.0, mode='same')[6:-6]
_rxm = 0.5*(_rx[1:] + _rx[:-1])
_rsl = np.clip(-np.diff(_rd)/np.diff(_rx), 0.0, np.maximum(0.9 + 2.0*V_CAMB*_rxm, 0.0))   # how fast it falls: with
                                                         # the camber, never steeper than ~42 degrees (prints on end)
_rroll = -np.r_[0.0, np.cumsum(_rsl*np.diff(_rx))]
def v_roll(x):
    return float(np.interp(min(abs(x), V_XEND - V_FIN_T), _rx, _rroll))
def v_out(x):
    """How far forward the front edge reaches at x (before its corners are rounded): a shallow point in the middle."""
    a = np.sqrt(x*x + 60.0**2) - 60.0
    return VISOR_OUT + VISOR_POINT*max(0.0, 1.0 - a/(V_XEND - 60.0))
def v_map(x, s):
    """Where the visor's own shape (laid out for VISOR_OUT) is read at s: the forward run is stretched to reach v_out(x),
    so the front edge is at the same height all the way across."""
    s = np.asarray(s, float); o = v_out(x)
    return np.where(s <= V_SP, s, V_SP + (s - V_SP)*(VISOR_OUT - V_SP)/(o - V_SP))
def v_lo(x, s):
    """Height of the visor's underside at x, s."""
    sm = v_map(x, s); return v_lower_ref(sm) + v_camber(x, sm) + v_roll(x)
def _round_cut(x, r):
    d = min(max(0.0, abs(x) - (V_XEND - r)), r)
    return r - np.sqrt(max(r**2 - d**2, 0.0))
def v_tip(x): return v_out(x) - _round_cut(x, V_CORNER)        # front edge, with rounded corners seen from above
V_END_S = 0.0                                            # at the very ends the back edge comes forward to the roof's edge
def v_back(x):
    """Back edge, seen from above: rounded corners, and the ends angled back and inwards (VISOR_END_ANG) from the end
    plates, so the back edge is shorter than the front. Softly blended where the angled end meets the back edge."""
    b = V_SR + _round_cut(x, V_CORNER_B)
    if VISOR_END_ANG <= 0.5: return b
    a = V_END_S - (V_XEND - abs(x))/np.tan(np.radians(VISOR_END_ANG))   # the angled end, back from (V_XEND, V_END_S)
    k = 25.0                                             # blend width (mm)
    h = np.clip(0.5 + 0.5*(a - b)/k, 0.0, 1.0)
    return float(b*(1 - h) + a*h + k*h*(1 - h))          # smooth maximum of the two
V_EXTRA = max(VISOR_NOSE_T - VISOR_THK, 0.0)
def v_extra(x, s):
    """How far the underside drops below the line it would have (deepening from the roof's edge to the front)."""
    sm = v_map(x, s); return V_EXTRA*smoothstep(np.clip(np.asarray(sm, float)/max(VISOR_OUT - 25.0, 1.0), 0.0, 1.0))
def v_under(x, s, s_r):
    return v_lo(x, s) - v_extra(x, s)
def v_top(x, s, s_r):
    return v_lo(x, s) + v_thick(v_map(x, s), s_r) + v_rib(x, s, s_r)
# The flutes on top (like the Hello Special's): the roof's own ribs carried on over the visor from its back edge, fading
# out towards the front. Measured from the scan: six ribs, ~6 mm high, ~20 mm flat on top with ~5 mm shoulders, ending
# at the roof's front edge just where the visor's back edge sits.
V_RIB_X = (80.0, 235.0, 382.0)     # rib centres (x, both sides)
V_RIB_H = 5.0                      # height at the back edge
V_RIB_W = (11.0, 19.0)             # full height out to this far from the centre, nothing past this
V_RIB_RISE = 40.0                 # they rise out of the feathered back edge over this (the pieces still fit the P2S)
V_RIB_FADE = (0.35, 0.8)           # full height to this share of the way from the back edge to the front, gone by this
def v_rib(x, s, s_r):
    if not VISOR_FLUTES: return 0.0
    d = min(abs(abs(x) - c) for c in V_RIB_X)
    b = float(smoothstep((V_RIB_W[1] - d)/(V_RIB_W[1] - V_RIB_W[0])))
    if b <= 0: return 0.0
    s = np.asarray(s, float); L = v_tip(x) - s_r
    f = (s - s_r)/max(L, 1.0)
    w = 1.0 - smoothstep((f - V_RIB_FADE[0])/(V_RIB_FADE[1] - V_RIB_FADE[0]))
    return V_RIB_H*b*w*smoothstep((s - s_r)/V_RIB_RISE)
V_NL, V_NR = 90, 10
V_FEATHER = 120.0                                        # the back edge thickens over this length (the top keeps falling)
V_NOSE = 5.0                                             # thickness at the very front edge
V_TAPER = min(110.0, 0.6*VISOR_DEPTH)                    # it thins down to the front edge over this length
def v_thick(s, s_r):
    """Thickness above the reference line: feathered at the back edge, full from there on (the front edge gets its
    depth from the underside dropping, v_extra); without the deepening it tapers to a thin front edge."""
    t = V_TAIL + (VISOR_THK - V_TAIL)*smoothstep((s - s_r)/V_FEATHER)
    if V_EXTRA > 0: return t
    return np.minimum(t, V_NOSE + (VISOR_THK - V_NOSE)*smoothstep((VISOR_OUT - s)/V_TAPER))
_LEG_XA = []
def _leg_xa():
    """Where the leg starts to grow (x): so it is full depth (down on the roof) V_LEG_FOOT mm from the end."""
    if not _LEG_XA:
        x0 = V_XEND - V_LEG_FOOT; sr = v_back(x0)
        ss = np.linspace(max(V_LEG_S[1], sr), min(V_LEG_S[2], v_tip(x0)), 30)
        g = [float(v_under(x0, np.array([si]), sr)[0] - roof_z(x0, Y_ROOF_EDGE - si)) for si in ss]
        _LEG_XA.append(x0 - max(max(g), 10.0)/V_LEG_K - 8.0)
    return _LEG_XA[0]
def v_leg(x, s, lo):
    """How far the underside sags down into the leg at x, s (lo: the underside without it). Going out along x the
    leg's bottom comes down at most V_LEG_K per mm (it prints standing on its inner end), down onto the roof; where the
    roof falls away faster (over the A-pillar's side) the foot leaves it instead of following it down."""
    xa = abs(x); s = np.asarray(s, float)
    if V_BEND_X > 0: return np.zeros_like(s)                    # the ends bend down into the legs instead (_v_bend)
    a, b, c, d = V_LEG_S
    w = smoothstep((s - a)/(b - a))*(1.0 - smoothstep((s - c)/(d - c)))
    x0 = _leg_xa()
    if xa < x0 - 60.0 or not w.any(): return np.zeros_like(s)
    ys = Y_ROOF_EDGE - s
    zb, xp_ = None, None
    for xp in np.r_[np.arange(x0 - 60.0, xa, 2.0), xa]:
        t = xp - x0
        ramp = V_LEG_K*0.5*(t + np.sqrt(t*t + 15.0**2))            # a soft start, then V_LEG_K
        rz = np.mean([roof_z(xp, ys + o) for o in (-10.0, -5.0, 0.0, 5.0, 10.0)], axis=0)   # the roof, its ridges smoothed
        p_, q_ = v_lo(xp, s) - v_extra(xp, s) - ramp, rz + 0.5
        z = 0.5*(p_ + q_ + np.sqrt((p_ - q_)**2 + 36.0))            # no lower than the roof (smooth max)
        if zb is None: zb = z
        else:
            b_ = zb - V_LEG_K*(xp - xp_); zb = 0.5*(z + b_ + np.sqrt((z - b_)**2 + 4.0))     # smooth max: no creases
        xp_ = xp
    return np.maximum(lo - zb, 0.0)*w
def _v_shrink(P, r):
    """The closed outline P moved in by r (exact offset), resampled to the same points spread the same way along it,
    so the sweep stays smooth."""
    if r <= 1e-3: return P
    a0 = polyarea(P)
    cs = mf.CrossSection([P], mf.FillRule.EvenOdd)
    for rr in (r, 0.7*r, 0.45*r, 0.25*r):                   # a thin outline can't be moved in by all of r
        pl = [q for q in cs.offset(-rr, mf.JoinType.Round, 2.0, 16).to_polygons() if len(q) >= 3]
        if pl: break
    else:
        c = P.mean(0); return c + (P - c)*0.9
    Q = np.asarray(max(pl, key=lambda q: abs(polyarea(np.asarray(q)))), float)
    if np.sign(polyarea(Q)) != np.sign(a0): Q = Q[::-1]
    Q = np.roll(Q, -int(np.argmin(np.linalg.norm(Q - P[0], axis=1))), axis=0)
    def tpar(R_):
        R2 = np.vstack([R_, R_[:1]]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R2, axis=0), axis=1))]
        return R2, L/L[-1]
    Q2, tq = tpar(Q); _, tp = tpar(P)
    return np.c_[np.interp(tp[:-1], tq, Q2[:, 0]), np.interp(tp[:-1], tq, Q2[:, 1])]
V_FACE_N = 3.2                     # the front edge seen from the side: a squared-off round (superellipse power; 2 = round)
V_FACE_RAKE = 6.0                  # its bottom is set back this much (the face leans back a touch, like the Hello Special)
def v_nose(p_lo, p_up):
    """The front edge seen from the side, from the underside's end (p_lo) up to the top's (p_up): a near-flat front face
    with rounded top and bottom edges (the Hello Special's deep front band), not a half-round."""
    T = p_up[1] - p_lo[1]; r = T/2; c = (p_lo + p_up)/2
    rx = min(r, max(6.0, 0.42*T))                          # how far the face stands forward of the ends of the run
    a = np.linspace(0, np.pi, V_NR + 8)[1:-1]
    e = 2.0/V_FACE_N
    sa, ca = np.sin(a), np.cos(a)
    ds = rx*np.sign(sa)*np.abs(sa)**e
    dz = -r*np.sign(ca)*np.abs(ca)**e
    ds = ds - V_FACE_RAKE*np.clip(T/40.0, 0.0, 1.0)*(0.5 - dz/(2*r))*np.abs(sa)**e   # leans back at the bottom
    return np.c_[c[0] + ds, c[1] + dz]
def visor_profile(x):
    """(outer, inner) cross-sections at x, in (s, z): s mm forward of the roof's front edge, z height."""
    s_t, s_r = v_tip(x), v_back(x)
    s = np.linspace(s_r, s_t, V_NL)
    lo = v_under(x, s, s_r)
    up = v_top(x, s, s_r)
    T = up - lo
    lo0 = lo; lo = lo - v_leg(x, s, lo)
    def cap(p_lo, p_up, sgn):
        c = (p_lo + p_up)/2; r = np.linalg.norm(p_up - p_lo)/2
        a = np.linspace(0, np.pi, V_NR + 2)[1:-1]
        return np.c_[c[0] + sgn*r*np.sin(a), c[1] - r*np.cos(a)]
    nose = v_nose(np.r_[s[-1], lo[-1]], np.r_[s[-1], up[-1]])
    tail = cap(np.r_[s[0], lo[0]], np.r_[s[0], up[0]], -1.0)[::-1]
    outer = np.vstack([np.c_[s, lo], nose, np.c_[s, up][::-1], tail])
    e = abs(x) - (V_XEND - V_END_R)
    if e > 0:                                            # the end face's edges round over (a quarter circle)
        outer = _v_shrink(outer, V_END_R - np.sqrt(max(V_END_R**2 - min(e, V_END_R)**2, 0.0)))
    su = np.gradient(up, s)
    il, iu = lo0 + THK, up - THK*np.sqrt(1 + su**2)      # the hollow stays in the shelf (the leg is solid)
    room = np.where(T >= 2*THK + 2.0)[0]                 # the hollow: where there is room inside
    h0, h1 = (s[room[0]] + 2.0, s[room[-1]] - 2.0) if len(room) > 1 else (s[V_NL//2] - 1.0, s[V_NL//2] + 1.0)
    sh = np.linspace(h0, max(h1, h0 + 2.0), V_NL)
    il_ = np.interp(sh, s, il); iu_ = np.maximum(np.interp(sh, s, iu), il_ + 1.0)
    if abs(x) > V_HOLLOW_X:                              # the hollow closes off towards the ends: its floor rises (a
        il_ = np.minimum(il_ + 1.5*(abs(x) - V_HOLLOW_X), iu_ - 0.4)   # floor, standing on end, needs no support)
    inner = np.vstack([np.c_[sh, il_], np.c_[sh, iu_][::-1]])
    return outer, inner
def _v_stations(x0, x1):
    xf = min(V_XEND - V_CORNER, _leg_xa() - 60.0)          # finer towards the ends (rounded corners, the legs)
    xa = np.r_[np.arange(0.0, xf, 5.0), np.linspace(xf, V_XEND, int((V_XEND - xf)/2) + 1)]
    if VISOR_FLUTES:                                       # fine across each rib's shoulders
        xa = np.r_[xa, np.concatenate([np.arange(c - V_RIB_W[1] - 2.0, c + V_RIB_W[1] + 2.1, 1.5) for c in V_RIB_X])]
    xa = np.unique(np.r_[-xa, xa]); xa = xa[(xa > x0 + 0.5) & (xa < x1 - 0.5)]
    return np.r_[x0, xa, x1]
def _v_sweep(xs, which):
    P3 = np.c_[xs, np.full(len(xs), Y_ROOF_EDGE), np.zeros(len(xs))]
    S3 = np.tile([0.0, -1.0, 0.0], (len(xs), 1)); W3 = np.tile([0.0, 0.0, 1.0], (len(xs), 1))
    profs = [visor_profile(x)[which] for x in xs]
    return _tris_to_manifold(Sweep3(P3, S3, W3, profs, taper_ends=(False, False)).build(0, len(xs) - 1))
def _v_world2d(poly):
    """A cross-section in (s, z) as a 2D shape in world (y, z)."""
    p = np.asarray(poly, float); return mf.CrossSection([np.c_[Y_ROOF_EDGE - p[:, 0], p[:, 1]]], mf.FillRule.EvenOdd)
def _v_extrude(sec, x0, x1):
    """Extrude a world-(y, z) shape along x from x0 to x1."""
    m = mf.Manifold.extrude(sec, x1 - x0).translate([0, 0, x0])
    return m.transform(np.array([[0, 0, 1.0, 0], [1.0, 0, 0, 0], [0, 1.0, 0, 0]]))
def _v_rext(sec, x0, x1):
    """Extrude a world-(y, z) shape laid out without the roll at the ends (see _v_common) from x0 to x1, then bend it
    down with the roll, so it follows the shelf's hollow."""
    m = mf.Manifold.extrude(sec, x1 - x0, max(1, int((x1 - x0)/1.0))).translate([0, 0, x0])
    m = m.transform(np.array([[0, 0, 1.0, 0], [1.0, 0, 0, 0], [0, 1.0, 0, 0]]))
    def bend(v):
        v = np.array(v, float); v[:, 2] += np.interp(np.minimum(np.abs(v[:, 0]), V_XS), _rx, _rroll); return v
    return m.warp_batch(bend)
def _v_box(x0, x1):
    return mf.Manifold.cube([x1 - x0, 4000.0, 4000.0]).translate([x0, -3000.0, 0.0])
def _heightfield(x0, x1, s0, s1, zb, step=2.5):
    """A solid from the scanned surface down to zb (to trim parts that sit on it)."""
    xs = np.arange(x0, x1 + 1e-6, step); ss = np.arange(s0, s1 + 1e-6, step)
    Z = np.array([roof_z(x, Y_ROOF_EDGE - ss) for x in xs])
    P = lambda i, j, top: np.array([xs[i], Y_ROOF_EDGE - ss[j], Z[i, j] if top else zb])
    tris = []
    for i in range(len(xs) - 1):
        for j in range(len(ss) - 1):
            a, b, c, d = (i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)
            tris += [(P(*a, 1), P(*b, 1), P(*c, 1)), (P(*a, 1), P(*c, 1), P(*d, 1)),
                     (P(*a, 0), P(*c, 0), P(*b, 0)), (P(*a, 0), P(*d, 0), P(*c, 0))]
    def wall(idx):
        for (i, j), (k, l) in zip(idx[:-1], idx[1:]):
            tris.extend([(P(i, j, 1), P(k, l, 0), P(k, l, 1)), (P(i, j, 1), P(i, j, 0), P(k, l, 0))])
    nx, ns = len(xs) - 1, len(ss) - 1
    wall([(i, 0) for i in range(nx + 1)]); wall([(nx, j) for j in range(ns + 1)])
    wall([(i, ns) for i in range(nx, -1, -1)]); wall([(0, j) for j in range(ns, -1, -1)])
    T = np.array(tris)
    if np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2])).sum() < 0: T = T[:, [0, 2, 1]]
    return _tris_to_manifold(T)
V_XS = V_XEND - V_FIN_T                                  # the roll at the ends is held level from here on
def _bez(P0, P1, P2, P3, n=40):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t)**3*P0 + 3*(1 - t)**2*t*P1 + 3*(1 - t)*t**2*P2 + t**3*P3
def _v_common(x0, x1):
    """The hollow that every station from x0 to x1 has (a sleeve built inside it fits all along), laid out without
    the roll at the ends: build with _v_rext."""
    out = None
    for x in np.r_[np.arange(x0, x1, 2.5), x1]:
        q = _v_world2d(visor_profile(x)[1] - [0.0, v_roll(x)]); out = q if out is None else out ^ q
    return out
def _v_ring(I, a, b):
    J = mf.JoinType.Round
    return I.offset(a, J, 2.0, 24) - I.offset(b, J, 2.0, 24)
def _v_sleeve(x0, x1):
    """A sleeve inside the hollow from x0 to x1, JOINT_GAP clear of the skins."""
    return _v_rext(_v_ring(_v_common(x0, x1), -JOINT_GAP, -JOINT_GAP - THK), x0, x1)
def _v_fused(xc, d):
    """Where a sleeve starts inside its own piece (on the side -d of the cut at xc): fused to the skins, with a
    45-degree chamfer at its far end so it prints without support (the piece stands on its other end)."""
    x_far = xc - 6.0*d
    I = _v_common(min(xc, x_far), max(xc, x_far))
    m = _v_rext(_v_ring(I, 0.4, -THK), min(xc, xc - 3.0*d), max(xc, xc - 3.0*d))
    for k in range(12):                                    # 0.25 mm steps: 45 degrees
        xa, xb = xc - 3.0*d - 0.25*k*d, xc - 3.0*d - 0.25*(k + 1)*d
        m = m + _v_rext(_v_ring(I, 0.4, -THK*(11 - k)/12.0), min(xa, xb), max(xa, xb))
    return m
def _v_keys(xc, d, L, host, recv):
    """Two bumps on the sleeve (it runs from the cut at xc a length L in direction d), in dimples in recv."""
    g = JOINT_GAP; xk = xc + d*L/2; inn = visor_profile(xk)[1]; n2 = len(inn)//2
    sl_, iu_ = inn[:n2, 0], inn[n2:][::-1, 1]
    I = _v_rext(_v_common(min(xc, xc + d*L), max(xc, xc + d*L)), min(xc, xc + d*L), max(xc, xc + d*L))
    for u in (0.4, 0.75):
        sk = sl_[0] + u*(sl_[-1] - sl_[0]); zc = float(np.interp(sk, sl_, iu_)) - g + KEY_H - KEY_R
        ctr = [xk, Y_ROOF_EDGE - sk, zc]
        bump = mf.Manifold.sphere(KEY_R, 32).translate(ctr) ^ I
        dimple = mf.Manifold.sphere(KEY_R + g, 32).translate(ctr)
        if (bump ^ (recv - dimple)).volume() > 0.05: continue     # no room here: leave this key out
        recv = recv - dimple; host = host + bump
    return host, recv
def visor_joint(xc, L, A, B, d):
    """Keyed sleeve at the cut xc between A (x < xc) and B (x > xc): d = +1 it is on A and slides into B,
    d = -1 it is on B and slides into A."""
    if L <= 0: return A, B
    host, recv = (A, B) if d > 0 else (B, A)
    host = host + _v_sleeve(min(xc, xc + d*L), max(xc, xc + d*L)) + _v_fused(xc, d)
    host, recv = _v_keys(xc, d, L, host, recv)
    host, recv = _solid_only(host), _solid_only(recv)
    return (host, recv) if d > 0 else (recv, host)
def visor_coupler(xc, L, A, B):
    """A loose keyed sleeve for the middle joint: half in each piece (so every piece has a plain end to stand on)."""
    c = _v_sleeve(xc - L, xc + L)
    c, B = _v_keys(xc, 1.0, L, c, B)
    c, A = _v_keys(xc, -1.0, L, c, A)
    return _solid_only(A), _solid_only(B), _solid_only(c)
# The A-pillars' front faces, measured from the scan into pillar.npy (tools/measure_pillar.py): where the legs run.
_PIL = np.load(os.path.join(HERE, 'pillar.npy')).astype(float)
def _pil_fit(col, z):
    return float(np.polyval(np.polyfit(_PIL[:, 0], _PIL[:, col], 1), z))
def _pillar_at(z):
    """The pillar's front face at height z (right side): 9 points (x, y) from the glass edge out to the ridge (its
    outer edge), from straight-line fits to the measured rows (so it extends a little above and below them)."""
    return np.array([[_pil_fit(3 + 2*k, z), _pil_fit(4 + 2*k, z)] for k in range(9)])
def _v_antenna_base():
    """The antenna's base on the driver's A-pillar (measured into antenna_base.npy by tools/measure_pillar.py), grown
    1.5 mm: the driver's leg is pocketed round it."""
    K = np.load(os.path.join(HERE, 'antenna_base.npy')).astype(float)
    K = K[K[:, 2] < 1512.0]                               # the base (the post above it goes through the slot)
    c = np.array([[sx, sy, sz] for sx in (-1.5, 1.5) for sy in (-1.5, 1.5) for sz in (-1.5, 1.5)])
    return mf.Manifold.hull_points((K[:, None, :] + c[None]).reshape(-1, 3))
def _mast_at(z):
    (ax_, bx), (ay, by), _, _ = V_MAST
    return np.array([ax_*z + bx, ay*z + by, z])
def _capsule(p, q, r):
    s_ = mf.Manifold.sphere(r, 24)
    return (s_.translate(list(p)) + s_.translate(list(q))).hull()
def _v_mast(r):
    """Round the antenna's mast, from its foot up its line (on past its top, where it may pull out further), and open
    from there back into the pillar, so the driver's leg presses on over the mast."""
    F = _pillar_at(1480.0); u = F[-1] - F[0]; u /= np.linalg.norm(u)
    n = np.array([u[1], -u[0]]); n = -n if n[0] < 0 else n
    back = np.array([n[0], -n[1], 0.0])*20.0                 # into the driver's pillar (mirrored: x flips)
    m = _capsule(_mast_at(V_MAST[2]), _mast_at(1720.0), r)
    return (m + m.translate(list(back))).hull()
def _v_antenna():
    """The slot round the antenna (driver's side, -x) in the visor: along the mast's line, open out through the end."""
    ar = V_ANT[2]
    m = _capsule(_mast_at(1440.0), _mast_at(1720.0), ar)
    return (m + m.translate([-60.0, 0, 0])).hull()
def visor_parts(n):
    """The visor in n pieces (n even, left to right), each with its sleeves and keys, as manifolds, and the middle
    joint's loose coupler, and the two legs (the front band bent down each A-pillar, from the bend's start on: separate
    pieces, each on a tenon into a mortise in its end piece). The sleeves point outwards, so every shelf piece stands
    on a plain end to print."""
    outer = _v_sweep(_v_stations(-V_XEND, V_XEND), 0)
    xh = min(V_HOLLOW_X + 25.0, V_XEND - THK - 1.0, V_BEND_X - 10.0)   # the hollow stops before the ends bend down
    shelf = _v_outer_mod(outer, legs=False) - _v_sweep(_v_stations(-xh, xh), 1)
    cuts = np.linspace(-V_XEND, V_XEND, n + 1)
    parts = [_solid_only(shelf ^ _v_box(cuts[k] - (5.0 if k == 0 else 0.0), cuts[k + 1] + (5.0 if k == n - 1 else 0.0)))
             for k in range(n)]
    coupler = None
    for k in range(1, n):
        if k == n//2:
            if JOINT_LEN > 0: parts[k - 1], parts[k], coupler = visor_coupler(cuts[k], JOINT_LEN, parts[k - 1], parts[k])
        else:
            parts[k - 1], parts[k] = visor_joint(cuts[k], JOINT_LEN, parts[k - 1], parts[k], 1.0 if k > n//2 else -1.0)
    legs = visor_legs(outer)
    if legs is not None:                                   # a hole for each leg's peg, up into the end pieces
        hole = legs[2]
        parts[-1] = _solid_only(parts[-1] - hole); parts[0] = _solid_only(parts[0] - hole.mirror([1.0, 0, 0]))
    if VISOR_ANTENNA:
        if legs is not None:                               # the driver's leg: a channel round the mast (open to the
                                                           # pillar, so it presses on over it) and a pocket for its base
            bits = (legs[1] - _v_mast(V_MAST_R) - _v_antenna_base()).decompose()
            legs = (legs[0], max(bits, key=lambda m: m.volume()), legs[2])
    return parts, cuts, coupler, (legs[:2] if legs is not None else None)
V_BEND_X = 495.0                   # the front band starts to bend down into the leg here (x)
V_BEND_H = 0.40                    # how round the bend is (Bezier handle, as a share of its span)
V_LEG_FOOT_Z = 1440.0              # the legs' feet (height)
V_LEG_TAPER = 0.45                 # the band's cross-section is scaled down to this by the foot
V_BEND_DROP = 90.0                 # ... and has come down this far by where the straight run down the pillar starts
V_BAND_L = 55.0                    # how deep (front to back) the bent part of the band is
# Across the pillar (scan, z 1440..1550, measured out from the glass edge): the A-pillar's own flat face runs ~30 mm
# back from the glass edge, then a groove, then the rain gutter's lip (up to ~8 mm proud) out to the ridge ~55 mm back.
# The legs sit on the flat face and stay off the gutter.
V_LEG_U = -21.0                    # the leg's back edge: this far in front of the ridge (mm), short of the gutter's lip
V_LEG_LIP_U = -24.0                # the pillar's flat face is everything further forward than this (from the ridge)
V_LEG_BACK = 0.45                  # the leg's back ramps down onto the pillar over this share of its depth ...
V_LEG_BACK_H = 0.12                # ... to this share of its thickness at its back edge
def _hull2(P):
    """2D convex hull (monotone chain), counter-clockwise."""
    P = sorted(map(tuple, np.round(P, 4)))
    if len(P) < 3: return np.array(P)
    cr = lambda o_, a_, b_: (a_[0]-o_[0])*(b_[1]-o_[1]) - (a_[1]-o_[1])*(b_[0]-o_[0])
    lo, hi = [], []
    for q in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(P):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], q) <= 0: hi.pop()
        hi.append(q)
    return np.array(lo[:-1] + hi[:-1])
def _rot_to(a, b, v):
    """Rotate v by the rotation that takes unit a to unit b (parallel transport)."""
    c = float(a @ b); ax = np.cross(a, b); sn = float(np.linalg.norm(ax))
    if sn < 1e-9: return v
    k = ax/sn
    return v*c + np.cross(k, v)*sn + k*(k @ v)*(1 - c)
_BEND = {}
V_TRIM = 0.75                      # the end is trimmed back from its full depth to the band's by this share of the bend
V_RING_U, V_RING_F = 40, 40        # points along the underside / top: behind the band (trimmed) and in it (fixed)
def _v_roof_solid(x0, x1, y0, y1, step=2.5):
    """The cab below its surface as seen from above (roof, windscreen, A-pillar top; roof_z), as a solid between x0..x1,
    y0..y1, from z 900 up to 0.5 mm under the surface: what the visor's ends must stay clear of."""
    xs = np.arange(x0, x1 + 0.01, step); ys = np.arange(y0, y1 + 0.01, step)
    Z = np.array([[roof_z(x_, y_) - 0.5 for y_ in ys] for x_ in xs])
    nx, ny = len(xs), len(ys)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    top = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    bot = np.c_[X.ravel(), Y.ravel(), np.full(nx*ny, 900.0)]
    V = np.vstack([top, bot]); off = nx*ny
    idx = lambda i, j: i*ny + j
    F = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            a_, b_, c_, d_ = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            F += [(a_, b_, c_), (a_, c_, d_), (a_ + off, c_ + off, b_ + off), (a_ + off, d_ + off, c_ + off)]
    loop = ([idx(i, 0) for i in range(nx)] + [idx(nx - 1, j) for j in range(1, ny)] +
            [idx(i, ny - 1) for i in range(nx - 2, -1, -1)] + [idx(0, j) for j in range(ny - 2, 0, -1)])
    for p_, q_ in zip(loop, loop[1:] + loop[:1]):
        F.extend([(q_, p_, p_ + off), (q_, p_ + off, q_ + off)])
    F = np.array(F)
    m = _to_manifold(V, F)
    if m.volume() < 0 or m.status() != mf.Error.NoError:
        m = _to_manifold(V, F[:, [0, 2, 1]])
    return m
def _v_bend():
    """The right-hand end: the visor's own cross-section at V_BEND_X swept along a path that runs on along the visor,
    turns down in one smooth curve and runs on down the A-pillar's front face to a rounded foot. Through the bend the
    section is trimmed back from the visor's full depth to the front band's (so the end of the shelf sweeps down into
    the leg: one piece, no wing left standing out past it), then tapers to the foot. The front band's part of the
    section is the visor's exact shape, so there is no seam where the bend starts. Kept clear of the cab (the roof
    and glass seen from above, the pillar's face, the windscreen). Returns (band, None)."""
    if 'b' in _BEND: return _BEND['b']
    xb = V_BEND_X
    s_t, s_r = v_tip(xb), v_back(xb)
    sgrid = np.linspace(s_r, s_t, 400)
    lo = v_under(xb, sgrid, s_r); up = v_top(xb, sgrid, s_r)
    nose = v_nose(np.r_[s_t, lo[-1]], np.r_[s_t, up[-1]])
    sn = float(max(s_t, nose[:, 0].max()))
    s_cut = sn - V_BAND_L
    zu = lambda q: np.interp(q, sgrid, lo); zt = lambda q: np.interp(q, sgrid, up)
    def section(sb):
        """The visor's section at xb trimmed back to s >= sb (same point count for every sb)."""
        su = np.r_[np.linspace(sb, s_cut, V_RING_U, endpoint=False), np.linspace(s_cut, s_t, V_RING_F)]
        return np.vstack([np.c_[su, zu(su)], nose, np.c_[su[::-1], zt(su[::-1])]])
    band0 = section(s_cut)
    sc, zc = float(band0[:, 0].mean()), float(0.5*(band0[:, 1].min() + band0[:, 1].max()))
    P0 = np.array([xb, Y_ROOF_EDGE - sc, zc])
    def face(z):
        F = _pillar_at(z); Rg = np.array([_pil_fit(1, z), _pil_fit(2, z)])
        u = Rg - F[0]; u /= float(np.linalg.norm(u)); n = np.array([u[1], -u[0]]); n = -n if n[0] < 0 else n
        return F, Rg, u, n, max(float(np.max((F - Rg) @ n)), 0.0) + 1.0
    def flat(z):                                          # the pillar's flat face's height (n, from the ridge) + 1 mm
        F, Rg, u, n, _ = face(z)
        k_ = (F - Rg) @ u < V_LEG_LIP_U
        return max(float(np.max((F[k_] - Rg) @ n)), -3.0) + 1.0
    th = float(np.ptp(band0[:, 1]))
    def line(z):                                          # where the leg's middle runs, on the pillar's face
        F, Rg, u, n, d0 = face(z)
        c2 = Rg + u*(V_LEG_U - 0.5*V_BAND_L*0.8) + n*(flat(z) + 0.5*th*0.75)
        return np.array([c2[0], c2[1], z])
    zq = zc - V_BEND_DROP
    P3 = line(zq)
    dp = line(zq - 1.0) - P3; dp /= np.linalg.norm(dp)
    h = V_BEND_H*float(np.linalg.norm(P3 - P0))
    P1 = P0 + np.array([1.0, 0, 0])*h; P2 = P3 - dp*h
    tt = np.linspace(0, 1, 64)
    bez = [((1-t)**3)*P0 + 3*((1-t)**2)*t*P1 + 3*(1-t)*t*t*P2 + t**3*P3 for t in tt]
    nstr = max(int((zq - V_LEG_FOOT_Z)/3.0), 2)
    strt = [line(z) for z in np.linspace(zq, V_LEG_FOOT_Z, nstr + 1)[1:]]
    lead = [P0 + np.array([-3.0, 0, 0])]
    path = np.array(lead + bez + strt)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))] - 3.0
    Lb = L[len(lead) + len(bez) - 1]
    sb0 = s_r + 3.0
    T0 = np.array([1.0, 0, 0]); es, ez = np.array([0, -1.0, 0]), np.array([0, 0, 1.0])
    S3, W3, profs = [], [], []
    Tprev = T0
    for i, Pp in enumerate(path):
        T = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]); T /= np.linalg.norm(T)
        es, ez = _rot_to(Tprev, T, es), _rot_to(Tprev, T, ez); Tprev = T
        tb = max(L[i], 0.0)/Lb
        sb = sb0 + (s_cut - sb0)*float(smoothstep(tb/V_TRIM))
        f = min(max((L[i] - Lb*0.15)/max(L[-1] - Lb*0.15, 1.0), 0.0), 1.0)
        k = 1.0 - (1.0 - V_LEG_TAPER)*float(smoothstep(f))
        r_end = 0.25*th                                     # the foot rounds off over its last bit
        e = max(L[i] - (L[-1] - r_end), 0.0)/r_end
        k *= np.sqrt(max(1.0 - e*e, 0.04))
        Q = section(sb)
        pr = np.c_[(Q[:, 0] - sc)*k, (Q[:, 1] - zc)*k]
        # the back of the leg (the band's back, toward the door) ramps down onto the pillar: squashed toward the
        # underside (the side on the pillar), eased in round the bend
        wb = float(smoothstep((L[i] - 0.8*Lb)/(0.9*Lb)))   # (a long blend: from the bend on down)
        if wb > 0:
            p0a, p0b = pr[:, 0].min(), pr[:, 0].max(); pb = pr[:, 1].min()
            g = np.clip((pr[:, 0] - p0a)/max(V_LEG_BACK*(p0b - p0a), 1e-6), 0.0, 1.0)
            g = V_LEG_BACK_H + (1.0 - V_LEG_BACK_H)*(g*g*(3.0 - 2.0*g))
            pr[:, 1] = pb + (pr[:, 1] - pb)*(1.0 - wb*(1.0 - g))
        profs.append(pr)
        S3.append(es.copy()); W3.append(ez.copy())
    # Down the pillar the leg sits flat on its face and reaches right out to its outer edge (the ridge): each section of
    # the straight run is moved so its back is on the face (with the clearance the cut below leaves) and its outer side
    # is at the ridge; the bend takes the first one's move, eased in from its middle, so the curve stays smooth.
    def _move(i):
        F, Rg, u, n, d0 = face(path[i][2])
        Rg3, u3, n3 = np.r_[Rg, path[i][2]], np.r_[u, 0.0], np.r_[n, 0.0]
        R_ = path[i] + profs[i][:, :1]*S3[i] + profs[i][:, 1:2]*W3[i]
        dn = (flat(path[i][2]) + 0.5) - float(np.min((R_ - Rg3) @ n3))
        du = V_LEG_U - float(np.max((R_ - Rg3) @ u3))
        return dn*n3 + du*u3
    i_s = len(lead) + len(bez) - 1                          # where the straight run starts
    m0 = _move(i_s)
    moves = [m0*float(smoothstep((L[i] - 0.3*Lb)/(0.7*Lb))) if i < i_s else _move(i) for i in range(len(path))]
    for i in range(len(path)): path[i] = path[i] + moves[i]
    band = _tris_to_manifold(Sweep3(path, np.array(S3), np.array(W3), profs, taper_ends=(False, False)).build(0, len(path) - 1))
    if band.volume() < 0: band = _tris_to_manifold(Sweep3(path, np.array(S3), np.array(W3), [q[::-1] for q in profs], taper_ends=(False, False)).build(0, len(path) - 1))
    # Behind the band: the visor's end filled in down to the body, so the shelf runs on into the bend and the leg as one
    # piece (no step where the bend starts, no gap over the roof's edge or the pillar's top). The hull of the visor's
    # section at the bend's start and the bend's upper part, kept (seen from above) behind the band and inside a
    # smooth curve that carries the visor's angled end on round to the pillar's outer edge (ridge), then down it;
    # the cuts below sit it on the body.
    oP, _ = visor_profile(xb)
    pts = [np.c_[np.full(len(oP), xq), Y_ROOF_EDGE - oP[:, 0], oP[:, 1]] for xq in (xb - 1.0, xb + 3.0)]
    for i in range(len(path)):
        if L[i] <= 0.75*Lb: pts.append(path[i] + profs[i][:, :1]*S3[i] + profs[i][:, 1:2]*W3[i])
    hull_ = mf.Manifold.hull_points(np.vstack(pts))
    # ... and on down the bend's back (toward the door) to where the straight run starts, so there's no pocket under
    # the first hull; only the back part of each section, so nothing bulges out under the band's inside
    pts2 = []
    for i in range(len(path)):
        if 0.6*Lb <= L[i] <= Lb:
            pr = profs[i]; pr = pr[pr[:, 0] <= pr[:, 0].min() + 0.4*np.ptp(pr[:, 0])]
            pts2.append(path[i] + pr[:, :1]*S3[i] + pr[:, 1:2]*W3[i])
    if pts2: hull_ = hull_ + mf.Manifold.hull_points(np.vstack(pts2))
    zt_, zb_ = 1545.0, V_LEG_FOOT_Z
    _, RgT, uT, _, _ = face(zt_); FB, RgB, uB, _, _ = face(zb_)
    RgT, RgB = RgT + uT*V_LEG_U, RgB + uB*V_LEG_U          # out to the leg's back edge (not over the gutter)
    sA = v_back(xb); mA = 1.0/np.tan(np.radians(VISOR_END_ANG)) if VISOR_END_ANG > 0.5 else 0.0
    A2 = np.array([xb, sA]); B2 = np.array([RgT[0], Y_ROOF_EDGE - RgT[1]]); C2 = np.array([RgB[0], Y_ROOF_EDGE - RgB[1]])
    dA = np.array([1.0, mA]); dA /= np.linalg.norm(dA); dB = C2 - B2; dB /= np.linalg.norm(dB)
    hh_ = 0.5*float(np.linalg.norm(B2 - A2))
    cur = [((1-t)**3)*A2 + 3*((1-t)**2)*t*(A2 + dA*hh_) + 3*(1-t)*t*t*(B2 - dB*hh_) + t**3*B2 for t in np.linspace(0, 1, 24)]
    G2 = np.array([FB[0][0], Y_ROOF_EDGE - FB[0][1]])          # the glass edge at the foot: nothing in front of it
    poly = np.array([[xb - 1.0, s_cut + 20.0], [xb - 1.0, sA]] + cur[1:] + [C2, G2])   # (overlapping the band)
    polyW = np.c_[poly[:, 0], Y_ROOF_EDGE - poly[:, 1]]
    if polyarea(polyW) < 0: polyW = polyW[::-1]
    prism = mf.Manifold.extrude(mf.CrossSection([polyW], mf.FillRule.Positive), 500.0).translate([0, 0, 1350.0])
    # ... and never above the band: its top is the visor's own top (behind the band) let down as far as the band's top
    # has come down at each point round the bend, so the two meet flush
    i_top = V_RING_U + V_RING_F + len(nose) + (V_RING_F - 1)   # (in each section: the band's back top corner)
    s_top = np.linspace(s_r - 5.0, s_cut + 25.0, 60); z0 = float(zt(s_cut))
    cx, cprof = [], []
    for i in range(len(path)):
        if L[i] > Lb: break
        q = path[i] + profs[i][i_top, 0]*S3[i] + profs[i][i_top, 1]*W3[i]
        if cx and q[0] <= cx[-1] + 0.2: continue
        drop = z0 - float(q[2])
        lo_ = zt(s_top) - drop
        cx.append(float(q[0]))
        cprof.append(np.vstack([np.c_[s_top, lo_], np.c_[s_top[::-1], np.full(len(s_top), z0 + 300.0)]]))
    ceil_ = None
    if len(cx) > 2:                                       # one smooth lofted surface (not facets)
        cx[0] = min(cx[0], xb - 2.0)
        P3c = np.c_[cx, np.full(len(cx), Y_ROOF_EDGE), np.zeros(len(cx))]
        S3c = np.tile([0.0, -1.0, 0.0], (len(cx), 1)); W3c = np.tile([0.0, 0.0, 1.0], (len(cx), 1))
        ceil_ = _tris_to_manifold(Sweep3(P3c, S3c, W3c, cprof, taper_ends=(False, False)).build(0, len(cx) - 1))
        if ceil_.volume() < 0:
            ceil_ = _tris_to_manifold(Sweep3(P3c, S3c, W3c, [c_[::-1] for c_ in cprof], taper_ends=(False, False)).build(0, len(cx) - 1))
    fill = hull_ ^ prism
    if ceil_ is not None: fill = fill - ceil_
    band = band + fill
    # clear of the cab: the pillar's face and the windscreen (level slabs), and everything below the surface seen
    # from above (roof, glass, pillar top)
    slabs = []
    for z in np.arange(V_LEG_FOOT_Z - 30.0, 1560.0, 6.0):
        F, Rg, u, n, d0 = face(z)
        q = Rg + n*(d0 + 0.5); qf = Rg + n*(flat(z) + 0.5); lu = V_LEG_LIP_U + 2.0
        lip = F[(F - Rg) @ u > lu] + n*1.0                                               # the gutter: its own shape
        P = np.vstack([lip, [qf + u*lu, Rg + u*60 - n*40, Rg + u*60 - n*120, Rg + u*lu - n*120]])
        Pf = np.array([qf - u*70, qf + u*lu, qf + u*lu - n*120, qf - u*70 - n*120])     # the flat face
        yw = -1120.0 - (1575.0 - z)*0.747
        G = np.array([[F[0][0] + 2.0, yw - 3.0], [0.0, yw - 3.0], [0.0, yw + 150.0], [F[0][0] + 2.0, yw + 150.0]])
        slabs.append((z, P, G, Pf))
    cut = None
    for (za, Pa, Ga, Fa), (zb, Pb_, Gb, Fb) in zip(slabs[:-1], slabs[1:]):
        for A2, B2 in ((Pa, Pb_), (Ga, Gb), (Fa, Fb)):
            hh = mf.Manifold.hull_points(np.vstack([np.c_[A2, np.full(len(A2), za)], np.c_[B2, np.full(len(B2), zb)]]))
            cut = hh if cut is None else cut + hh
    bb = band.bounding_box()
    roof = _v_roof_solid(max(bb[0] - 5.0, 0.0), bb[3] + 5.0, bb[1] - 5.0, bb[4] + 5.0)
    band = _solid_only(band - cut - (roof ^ mf.Manifold.cube([3000.0, 3000.0, 3000.0]).translate([xb + 2.0, -2000.0, 0])))
    _BEND['b'] = (band, None)
    _BEND['j'] = (xb, Y_ROOF_EDGE - sc, zc, V_BAND_L, th, s_cut)
    return _BEND['b']
def _v_leg_zone():
    """Where the right leg piece is: everything out past the bend's start (x > V_BEND_X)."""
    return mf.Manifold.cube([3000.0, 3000.0, 3000.0]).translate([V_BEND_X, -2000.0, 0])
def _v_outer_mod(outer, both=True, legs=True):
    """The visor's outer solid with its ends swept down into the legs (both ends, or the right one only): past the
    bend's start the visor is the swept end (_v_bend). legs=False leaves the swept end out (that is the leg piece)."""
    band, _ = _v_bend()
    def side(sg):
        lz = _v_leg_zone() if sg > 0 else _v_leg_zone().mirror([1.0, 0, 0])
        b_ = band if sg > 0 else band.mirror([1.0, 0, 0])
        return b_ if legs else b_ - lz
    mid = outer - _v_leg_zone() - _v_leg_zone().mirror([1.0, 0, 0])
    out = mid + side(1.0)
    out = out + (side(-1.0) if both else (outer ^ _v_leg_zone().mirror([1.0, 0, 0])))
    return out
V_TENON_L = 14.0                   # the leg's tenon reaches this far into its mortise in the end piece
def visor_legs(outer):
    """The legs as their own pieces (right, left): the bent band from the bend's start on, joined to the end piece
    across the band by a box tenon (on the leg) into a mortise (in the end piece), glued; and the right one's mortise
    (left: mirrored)."""
    band, _ = _v_bend()
    xb, yc, zc, dep, th, s_cut = _BEND['j']
    vis = _v_outer_mod(outer, both=False, legs=False)
    leg = _solid_only((band ^ _v_leg_zone()) - vis)
    if leg.volume() < 1.0: return None
    tw, tt = 0.45*dep, max(0.45*th, 4.0)                  # across the band: front to back, thick
    ten = mf.Manifold.cube([V_TENON_L + 2.0, tw, tt], True).translate([xb - V_TENON_L/2 + 1.0, yc, zc])
    hole = mf.Manifold.cube([V_TENON_L + 1.0, tw + 0.5, tt + 0.5], True).translate([xb - (V_TENON_L + 1.0)/2 + 0.01, yc, zc])
    leg = leg + ten
    return leg, leg.mirror([1.0, 0, 0]), hole
def visor_preview():
    """For the 3D view, solid: the right half (x >= 0; the app mirrors it), or with the antenna slot the whole visor
    as (right, left) halves (shown as they are)."""
    V0 = _v_sweep(_v_stations(0.0, V_XEND), 0)
    R_ = _v_outer_mod(V0, both=False) ^ mf.Manifold.cube([3000.0, 3000.0, 3000.0]).translate([0, -2000.0, 0])
    if not VISOR_ANTENNA: return _from_manifold(R_)
    vis = _v_outer_mod(V0, both=False, legs=False) ^ mf.Manifold.cube([3000.0, 3000.0, 3000.0]).translate([0, -2000.0, 0])
    leg = R_ - vis                                         # the visor's own part, and the leg (printed apart, glued on)
    L_ = vis.mirror([1.0, 0, 0]) + (leg.mirror([1.0, 0, 0]) - _v_mast(V_MAST_R) - _v_antenna_base())
    return _from_manifold(R_), _from_manifold(L_)

# ======================= printers =======================
def _find_bambu():
    """Bambu Studio's install folder (set BAMBU_STUDIO to override)."""
    cands = [os.environ.get('BAMBU_STUDIO', ''), r'C:\Program Files\Bambu Studio',
             '/Applications/BambuStudio.app/Contents', '/Applications/BambuStudio.app/Contents/Resources',
             os.path.expanduser('~/.local/share/BambuStudio'), '/opt/bambu-studio', '/usr/share/bambu-studio']
    for c in cands:
        if c and os.path.isdir(os.path.join(c, 'resources', 'profiles')):
            return c
    return cands[1]
BBL = _find_bambu()
PROFILES = os.path.join(BBL, 'resources', 'profiles', 'BBL')
def have(kind, name): return os.path.exists(os.path.join(PROFILES, kind, name + '.json'))
PRINTERS = {
    # bed = full plate (mm); usable = area parts may use (x0, y0, x1, y1); no_go = excluded rectangles;
    # rects = largest usable rectangles (either way round) for sizing pieces. Values from Bambu Studio's
    # own printer profiles (P2S, H2C) and published specs (H3C: 330 x 320 x 325).
    0: dict(name='P2S', bed=(256, 256), usable=(0, 0, 256, 256), no_go=[],   # 0.4 nozzle profile: whole plate
            rects=[(256, 256)], height=256,
            machine='Bambu Lab P2S 0.4 nozzle', process='0.20mm Standard @BBL P2S',
            fil={0: 'Bambu PETG HF @BBL P2S 0.4 nozzle', 1: 'Bambu ASA @BBL P2S 0.4 nozzle'}),
    1: dict(name='H2C', bed=(330, 320), usable=(25, 0, 325, 320), no_go=[],   # area both nozzles can reach
            rects=[(300, 320)], height=320,
            machine='Bambu Lab H2C 0.4 nozzle', process='0.20mm Standard @BBL H2C',
            fil={0: 'Bambu PETG HF @BBL H2C', 1: 'Bambu ASA @BBL H2C'}),
    2: dict(name='H3C', bed=(330, 320), usable=(0, 0, 330, 320), no_go=[],    # every toolhead reaches the full plate
            rects=[(330, 320)], height=325,
            machine='Bambu Lab H3C 0.4 nozzle', process='0.20mm Standard @BBL H3C',
            fil={0: 'Bambu PETG HF @BBL H3C', 1: 'Bambu ASA @BBL H3C'}),
}
PR_ = PRINTERS[int(PRINTER)]
if PR_['name'] == 'H3C' and not have('machine', PR_['machine']):
    # this Bambu Studio has no H3C profile yet: lay out for the H2C's shared-nozzle area so the file
    # opens with H2C settings and is still valid when you switch the printer to H3C
    PR_ = dict(PRINTERS[1], name='H3C', label_presets='H2C')
EDGE = 6.0        # room for the brim around each piece (same margin the plate layout uses)
FIT_RECTS = [(a - 2*EDGE, b - 2*EDGE) for a, b in PR_['rects']]
FIT_H = PR_['height'] - 5

# ======================= orienting pieces for printing =======================
OVERHANG_NZ = -0.72     # faces pointing down more steeply than ~44 deg from horizontal need support
def rot_to_down(d):
    """Rotation matrix that turns direction d to point straight down (-Z)."""
    d = d/np.linalg.norm(d); t = np.array([0, 0, -1.0])
    v = np.cross(d, t); c = float(d @ t)
    if np.linalg.norm(v) < 1e-7 or 1 + c < 1e-7:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * (1/(1 + c))
def score(T, R):
    V = T.reshape(-1,3) @ R.T
    V[:,2] -= V[:,2].min()
    Tr = V.reshape(-1,3,3)
    n = np.cross(Tr[:,1]-Tr[:,0], Tr[:,2]-Tr[:,0]); a = np.linalg.norm(n, axis=1)/2
    nz = n[:,2]/np.maximum(2*a, 1e-12)
    zc = Tr[:,:,2].mean(1); zmax = Tr[:,:,2].max(1)
    bed = (nz < -0.98) & (zmax < 0.3)
    over = (nz < OVERHANG_NZ) & ~bed
    contact = a[bed].sum()
    hgt = V[:,2].max()
    s = a[over].sum() + 20*hgt + 300*max(0, hgt - 80) + (1e6 if contact < 150 else 0)   # tall thin shells topple: keep pieces low
    return s, a[over].sum(), contact, V[:,2].max()
def hull2d(P):
    P = np.unique(P.round(3), axis=0); P = P[np.lexsort((P[:,1], P[:,0]))]
    if len(P) < 3: return P
    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and ((h[-1][0]-h[-2][0])*(p[1]-h[-2][1]) - (h[-1][1]-h[-2][1])*(p[0]-h[-2][0])) <= 0: h.pop()
            h.append(p)
        return h
    lo, up = half(P), half(P[::-1])
    return np.array(lo[:-1] + up[:-1])
def best_yaw(V):
    H = hull2d(V[:,:2]); best = None
    for deg in np.arange(0, 180, 1.0):
        a = np.radians(deg); c, s_ = np.cos(a), np.sin(a)
        X = H[:,0]*c - H[:,1]*s_; Y = H[:,0]*s_ + H[:,1]*c
        w, d = X.max()-X.min(), Y.max()-Y.min()
        fits = any((w <= A and d <= B) or (d <= A and w <= B) for A, B in FIT_RECTS)
        key = (not fits, w*d)
        if best is None or key < best[0]: best = (key, a, w, d, fits)
    return best[1], best[2], best[3], best[4]
def level(T, d, nu=None, a=None, tol=2.0):
    """Turn resting direction d to lie exactly flat on the piece's largest nearly flat face facing that way (within
    tol degrees, at the very bottom): a face tilted even 0.2 degrees lifts one end of a long piece off the plate."""
    if nu is None:
        n = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); a = np.linalg.norm(n, axis=1); nu = n/np.maximum(a, 1e-12)[:,None]
    d = np.asarray(d, float); d = d/np.linalg.norm(d)
    h = T.mean(1) @ d
    m = (nu @ d > np.cos(np.radians(tol))) & (h > h.max() - 1.0)
    if not m.any(): return d
    seed = nu[np.argmax(np.where(m, a, 0))]
    g = m & (nu @ seed > np.cos(np.radians(0.1)))          # the faces of that one plane
    if a[g].sum() < 0.1*a[m].sum(): return d
    out = (a[g, None]*nu[g]).sum(0)
    return out/np.linalg.norm(out)
ORIENT_DIRS = 160      # extra resting directions tried on top of each piece's own faces (spread over a sphere)
H_COST = 5.0           # mm2 of support that one mm of extra print height is worth (low: supports matter more,
                       #     the parts are wrapped in fibreglass so marks from supports do not)
MIN_CONTACT = 600.0    # a resting position must have at least this much (mm2) flat on the plate (a brim helps)...
MIN_MARGIN = 5.0       # ...and its centre of mass this far inside the base, so it cannot topple
def _sphere(n):
    i = np.arange(n) + 0.5; ph = np.arccos(1 - 2*i/n); th = np.pi*(1 + 5**0.5)*i
    return np.c_[np.cos(th)*np.sin(ph), np.sin(th)*np.sin(ph), np.cos(ph)]
def stable(V3):
    """(flat area on the plate, how far the centre of mass is inside the base) of a piece already laid down."""
    n = np.cross(V3[:,1]-V3[:,0], V3[:,2]-V3[:,0]); a = np.linalg.norm(n, axis=1)/2
    bed = (n[:,2] < -0.98*2*a) & (V3[:,:,2].max(1) < 0.3)
    area = a[bed].sum()
    if area < MIN_CONTACT*max(1.0, V3[:,:,2].max()/120.0): return area, -1.0   # taller pieces need a bigger base
    vol = np.einsum('ij,ij->i', V3[:,0], np.cross(V3[:,1], V3[:,2]))/6
    com = (vol[:,None]*V3.sum(1)/4).sum(0)/vol.sum()
    H = hull2d(V3[bed].reshape(-1, 3)[:, :2])
    if len(H) < 3: return area, -1.0
    e = np.roll(H, -1, 0) - H; nn = np.c_[e[:,1], -e[:,0]]/np.linalg.norm(e, axis=1)[:,None]
    return area, float(np.min(((H - com[:2])*nn).sum(1)))
def orient(T, extra=()):
    """Lay the piece down needing the least support (each mm of height costs a little) that fits the plate and is
    stable: flat on the plate on one of its own faces, exactly, with its weight over that base. (extra: more
    directions to try)."""
    n = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); a = np.linalg.norm(n, axis=1)
    nu = n/np.maximum(a, 1e-12)[:,None]
    key = np.round(nu*6).astype(int)
    groups = {}
    for k_, ar, nv in zip(map(tuple, key), a, nu):
        g = groups.setdefault(k_, [0.0, np.zeros(3)]); g[0] += ar; g[1] += ar*nv
    cands = ([g[1]/np.linalg.norm(g[1]) for g in sorted(groups.values(), key=lambda g: -g[0])[:14]]
             + [np.asarray(e, float) for e in extra] + list(_sphere(ORIENT_DIRS)))
    cands = np.unique(np.round([level(T, d, nu, a, tol=6.0) for d in cands], 6), axis=0)
    scored = []
    for d in cands:
        sc, over, contact, hgt = score(T, rot_to_down(d))
        if hgt > FIT_H: continue
        scored.append((over + H_COST*hgt + (1e6 if contact < 150 else 0), len(scored), d))   # curved pieces: least bad
    fallback = None
    for sc, _, d in sorted(scored, key=lambda t: t[0]):
        R = rot_to_down(d)
        V = T.reshape(-1,3) @ R.T
        V -= V.min(0)
        yaw, w, dep, fits = best_yaw(V)
        if not fits: continue
        c, s_ = np.cos(yaw), np.sin(yaw)
        V = V @ np.array([[c, s_, 0], [-s_, c, 0], [0, 0, 1]])
        V -= V.min(0)
        V3 = V.reshape(-1,3,3)
        _, over, contact, hgt = score(V3, np.eye(3))
        out = V3, dict(w=w, d=dep, h=hgt, support=over, contact=contact)
        if stable(V3)[1] >= MIN_MARGIN: return out
        old = over + 20*hgt + 300*max(0, hgt - 80) + (1e6 if contact < 150 else 0)   # nothing stable: lie low, as before
        if fallback is None or old < fallback[0]: fallback = (old, out)
    return fallback[1] if fallback else (None, None)
def mirror_piece(T):
    T = T.copy(); T[...,0] *= -1; T = T[:, [0,2,1]]
    V = T.reshape(-1,3); V -= V.min(0); return V.reshape(-1,3,3)

def footprint_fits(sw, i0, i1):
    """Quick check: does this piece fit the plate lying on its body side?"""
    idx = list(range(i0, i1 + 1, 3)) + [i1]
    wd = np.mean([sw.frame(i)[2] for i in idx], axis=0); wd /= np.linalg.norm(wd)
    R = axis_frame(wd)
    pts = np.vstack([sw.ring(i) for i in idx]) @ R[:, :2]
    return best_yaw(pts)[3]
def end_caps(sw, xs, tol=1.5):
    """Stations where the body starts curving in near each end; the curved bit becomes its own short piece."""
    top = np.max(xs); flat = np.where(np.abs(xs - top) < tol)[0]
    a, b = flat[0], flat[-1]
    cuts = []
    if 20 < sw.arc[a] < 160: cuts.append(int(a))
    if 20 < sw.arc[-1] - sw.arc[b] < 160: cuts.append(int(b))
    return cuts
def choose_cuts(sw, r0, r1, n, caps=(), avoid=()):
    """Cuts for n pieces between the end caps (short curved ends that print standing), or None if a piece
    would not fit the printer."""
    lo = max([b for a, b in caps if a == r0], default=r0)
    hi = min([a for a, b in caps if b == r1], default=r1)
    cuts = sorted(set([r0, lo, hi, r1] + list(np.linspace(lo, hi, n + 1).round().astype(int))))
    for k in range(1, len(cuts)-1):           # keep cuts clear of fixings
        for ic in avoid:
            if abs(sw.arc[cuts[k]] - sw.arc[ic]) < TAB_W:
                cuts[k] = int(np.searchsorted(sw.arc, sw.arc[ic] + np.sign(cuts[k]-ic or 1)*(TAB_W + 5)))
    cuts = sorted(set(min(max(c, r0), r1) for c in cuts))
    if all(footprint_fits(sw, a, b) for a, b in zip(cuts[:-1], cuts[1:]) if (a, b) not in caps):
        return cuts
    return None
def preview_cuts(sw, r0, r1, n_min=1, caps=()):
    for n in range(max(1, n_min), 25):
        c = choose_cuts(sw, r0, r1, n, caps)
        if c: return c
    return [r0, r1]
def split_run(sw, r0, r1, label, holes_fn=lambda cuts: [], n_min=1, caps=(), post=None, keep=None):
    """Use the fewest pieces for which every piece fits the printer, oriented for least support. Neighbouring
    pieces are joined by a keyed sleeve (keep: what the run's own cuts leave, applied to each sleeve)."""
    for n in range(max(1, n_min), 25):
        cuts = choose_cuts(sw, r0, r1, n, caps)
        if cuts is None: continue
        holes = holes_fn(cuts)
        Ts = []
        for k in range(len(cuts)-1):
            T = sw.build(cuts[k], cuts[k+1], holes, ())
            if post: T = post(T, cuts[k], cuts[k+1])
            Ts.append(T)
        for k in range(1, len(cuts)-1):
            Ts[k-1], Ts[k] = add_joint(sw, cuts[k-1], cuts[k], cuts[k+1], Ts[k-1], Ts[k], keep, caps)
        pieces = []
        for T in Ts:
            P, info = orient(T)
            if P is None: break
            pieces.append((P, info))
        else:
            return pieces, cuts
    sys.exit(f'{label}: could not split into pieces that fit the {PR_["name"]}')

# ---- print joints: the earlier piece carries a sleeve that slides JOINT_LEN mm into the next piece, hugging the
#      inside of its shell (and sitting on its mounting foot) with JOINT_GAP clearance. Two bumps on the sleeve click
#      into dimples inside the next piece's face, so the pieces cannot slide while the glue sets. All hidden inside.
KEY_R, KEY_H = 3.0, 1.0      # key bump: sphere radius, and how far it stands up off the sleeve
def _section(sw, i, outline):
    """A profile (or its filled outline) at station i as a 2D shape, with that station's outer-line stretch."""
    p = np.asarray(outline, float).copy(); wm = max(sw.profs[i][:, 1].max(), 1e-6)
    st = sw.wstretch[i] if sw.wstretch is not None else 0.0
    p[:, 1] *= 1 + (st or 0.0)/wm
    return mf.CrossSection([p], mf.FillRule.EvenOdd), 1 + (st or 0.0)/wm
def _sleeve_band(sw, i):
    g = JOINT_GAP
    S, _ = _section(sw, i, sw.profs[i]); F, _ = _section(sw, i, FILLED[id(sw.profs[i])])
    J = mf.JoinType.Round
    inner = mf.CrossSection.square([2000.0, 2000.0]).translate([-REACH_IN + THK + g, -1000.0])   # not round the lip's curl
    return (S.offset(g + THK, J, 2.0, 24) - S.offset(g, J, 2.0, 24)) ^ F ^ inner
def _to_world(sw, i, j, sec):
    """Loft a 2D shape from station i's frame to station j's (a ruled slab, like the shell between stations)."""
    m = mf.Manifold.extrude(sec, 1.0)
    fa, fb = sw.frame(i), sw.frame(j)
    flip = np.dot(np.cross(fa[1], fa[2]), fb[0] - fa[0]) < 0
    def warp(V):
        V = np.asarray(V, float); t = V[:, 2:3]
        if flip: t = 1 - t
        pa = fa[0] + V[:, 0:1]*fa[1] + V[:, 1:2]*fa[2]
        pb = fb[0] + V[:, 0:1]*fb[1] + V[:, 1:2]*fb[2]
        return (1 - t)*pa + t*pb
    return m.warp_batch(warp)
DOVE_ANGLE = 60.0    # filled pieces: sides of the joint's dovetail, degrees from the back (prints without support)
def _dovetail(sw, c, j):
    """A dovetail section (s, w) that fits inside the filled shell at every station c..j: its base on the back
    (w = 0, against the body), wider at its top, kept THK+1 clear of the outer face. None if nothing fits."""
    secs = [_section(sw, i, sw.profs[i])[0] for i in range(c, j + 1)]
    s_bk = getattr(front_profile, 'last_back', 0.0)
    s_hi = min(float(np.max(np.asarray(sw.profs[i])[:, 0])) for i in range(c, j + 1))
    ok = [S.offset(-(THK + 1.0), mf.JoinType.Miter) + (S ^ mf.CrossSection.square([max(s_hi - 3*THK - s_bk - 1.0, 0.1), THK + 2.5]).translate([s_bk + 1.0, -1.0]))
          for S in secs]
    k = 1/np.tan(np.radians(DOVE_ANGLE))
    for h in (10.0, 8.0, 6.0, 5.0, 4.0):
        for bw in (10.0, 8.0, 6.0):
            for c0 in np.arange(s_bk + 2.0 + bw/2 + h*k, s_hi, 1.0):
                t = mf.CrossSection([np.array([(c0 - bw/2, 0.0), (c0 + bw/2, 0.0), (c0 + bw/2 + h*k, h), (c0 - bw/2 - h*k, h)])])
                if all((t - A).area() < 1e-3 for A in ok): return c0, bw, h, k
    return None
def _dove_sec(c0, bw, h, k, grow=0.0, below=0.0):
    pts = [(c0 - bw/2 - grow, -below), (c0 + bw/2 + grow, -below), (c0 + bw/2 + grow + (h + grow)*k, h + grow),
           (c0 - bw/2 - grow - (h + grow)*k, h + grow)]
    return mf.CrossSection([np.array(pts)])
def add_joint(sw, a, c, b, Ta, Tb, keep=None, caps=()):
    """Join piece a..c (gets the sleeve) to piece c..b (gets the dimples)."""
    if JOINT_LEN <= 0: return Ta, Tb
    if SOLID:
        # Filled pieces: a dovetail tongue on the back of one piece slides into a slot in the other. It lines the
        # faces up and stops them shifting while the glue sets; the slot is open only at the back, against the
        # body. The tongue runs straight off its piece's cut face (it does not bend with the next piece, so it never
        # pokes out below a back that curves away). A short curved end piece always gets the slot, so its cut face
        # is flat to stand on.
        flip = (a, c) in caps                         # piece a..c is an end piece: the tongue goes on c..b
        L = min(JOINT_LEN, 0.5*((sw.arc[c] - sw.arc[a]) if flip else (sw.arc[b] - sw.arc[c])))
        if flip:
            j = int(min(c - 1, np.searchsorted(sw.arc, sw.arc[c] - L, side='left')))
            rng = range(max(j, a), c + 1)
        else:
            j = int(max(c + 1, np.searchsorted(sw.arc, sw.arc[c] + L, side='right') - 1))
            rng = range(c, min(j + 1, b) + 1)
        d = _dovetail(sw, min(rng), max(rng))
        if d is None: return Ta, Tb
        base, sd, wd = sw.frame(c)
        tdir = np.cross(sd, wd); tdir /= np.linalg.norm(tdir)
        if np.dot(sw.frame(min(c + 1, len(sw.arc) - 1))[0] - sw.frame(max(c - 1, 0))[0], tdir) < 0: tdir = -tdir
        if flip: tdir = -tdir                         # towards the piece that gets the slot
        drop = max(0.0, -min(float(np.dot(sw.frame(i)[0] - base, wd)) for i in rng))
        def prism(sec, length):
            m = mf.Manifold.extrude(sec, length)
            M = np.c_[sd, wd, tdir, base]             # (s, w, along) -> world
            if np.linalg.det(M[:, :3]) < 0:
                m = mf.Manifold.extrude(sec, length).mirror([0, 0, 1]); M = np.c_[sd, wd, -tdir, base]
            return m.transform(M)
        tongue = prism(_dove_sec(*d), L - JOINT_GAP)
        slot = prism(_dove_sec(*d, grow=JOINT_GAP, below=1.0 + drop), L + 0.5)
        if keep is not None: tongue = keep(tongue)
        if flip:
            ma = _tris_to_manifold(Ta) - slot; mb = _tris_to_manifold(Tb) + tongue
        else:
            ma = _tris_to_manifold(Ta) + tongue; mb = _tris_to_manifold(Tb) - slot
        return _from_manifold(_solid_only(ma)), _from_manifold(_solid_only(mb))
    lim = min(sw.arc[c] + JOINT_LEN, sw.arc[c] + 0.5*(sw.arc[b] - sw.arc[c]))
    j = int(max(c + 1, np.searchsorted(sw.arc, lim, side='right') - 1))
    i0 = max(a, c - 1)
    bands = {i: _sleeve_band(sw, i) for i in range(i0, j + 1)}
    sl = None
    for i in range(i0, j):
        sec = bands[i] ^ bands[i + 1]
        if sec.is_empty(): continue
        m = _to_world(sw, i, i + 1, sec)
        sl = m if sl is None else sl + m
    if sl is None: return Ta, Tb
    if i0 < c:            # where it starts, inside the earlier piece, it is fused to that piece's shell
        J = mf.JoinType.Round
        inner = mf.CrossSection.square([2000.0, 2000.0]).translate([-REACH_IN + THK + JOINT_GAP, -1000.0])
        fz = [(_section(sw, i, sw.profs[i])[0].offset(THK + JOINT_GAP, J, 2.0, 24) ^ _section(sw, i, FILLED[id(sw.profs[i])])[0] ^ inner)
              for i in (i0, c)]
        sl = sl + _to_world(sw, i0, c, fz[0] ^ fz[1])
    if keep is not None: sl = keep(sl)
    mb = _tris_to_manifold(Tb)
    sl = sl - mb                                   # (only ever a sliver: the sleeve is built clear of the shell)
    # keys: on the face, at the middle of the sleeve
    im = int(np.searchsorted(sw.arc, 0.5*(sw.arc[c] + sw.arc[j]))); im = min(max(im, c + 1), j)
    face = np.asarray(FACE.get(id(sw.profs[im]), []), float)
    bumps = None
    if len(face) > 3:
        F2, k_ = _section(sw, im, FILLED[id(sw.profs[im])])
        f2 = face.copy(); f2[:, 1] *= k_
        al = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f2, axis=0), axis=1))]
        base, sd, wd = sw.frame(im)
        filled = filled_part(sw, c, j)
        for u in (0.5, 0.8):
            q = np.array([np.interp(u*al[-1], al, f2[:, 0]), np.interp(u*al[-1], al, f2[:, 1])])
            kk = min(int(np.searchsorted(al, u*al[-1])), len(f2) - 1); kk = max(kk, 1)
            tv = f2[kk] - f2[kk - 1]; nv = np.array([tv[1], -tv[0]]) / max(np.linalg.norm(tv), 1e-9)
            probe = q + 0.5*nv
            if any(_inside(pp, probe) for pp in F2.to_polygons()): nv = -nv   # point outwards
            ctr2 = q - (THK + JOINT_GAP + KEY_R - KEY_H)*nv
            ctr = base + ctr2[0]*sd + ctr2[1]*wd
            bump = mf.Manifold.sphere(KEY_R, 32).translate(ctr) ^ filled
            dimple = mf.Manifold.sphere(KEY_R + JOINT_GAP, 32).translate(ctr)
            if (bump ^ (mb - dimple)).volume() > 0.05: continue      # no room here: leave this key out
            mb = mb - dimple
            bumps = bump if bumps is None else bumps + bump
    if bumps is not None: sl = sl + bumps
    if keep is not None: sl = keep(sl)
    ma = _tris_to_manifold(Ta) + sl
    ma, mb = _solid_only(ma), _solid_only(mb)
    return _from_manifold(ma), _from_manifold(mb)
def _solid_only(m):
    """Drop the zero-thickness slivers booleans can leave."""
    parts = [q for q in m.decompose() if q.volume() > 1.0]
    out = parts[0]
    for q in parts[1:]: out = out + q
    return out
def _inside(poly, pt):
    poly = np.asarray(poly); x, y = pt; n = len(poly); c = False
    for k in range(n):
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1)*(x2 - x1)/(y2 - y1): c = not c
    return c

# ---- closed ends: where a segment ends at a panel gap (the door line, the level split at the bottom of the door,
#      the rear legs' square ends) it gets a solid end wall THK thick; joints between printed pieces stay open ----
def filled_part(sw, a, b):
    """The piece's outside shape from station a to b, filled in solid."""
    return _tris_to_manifold(sw.part(a, b, [FILLED[id(p)] for p in sw.profs[a:b + 1]]).build(0, b - a))
def close_cut(T, sw, a, b, band):
    """Before a cut: fill the piece solid within band (the THK-thick layer just inside the cut face)."""
    return _from_manifold(_tris_to_manifold(T) + (filled_part(sw, a, b) ^ band))

# ---- how the front and rear are divided ----
_caps = end_caps(front, xsF_body)
BODY_CAPS = {(0, c) for c in _caps if c < I_LO}
DOOR_CAPS = {(c, NSF - 1) for c in _caps if c > I_HI}
def front_post(side):
    def post(T, a, b):
        ends = []
        if ends:
            m = _tris_to_manifold(T)
            for e in ends: m = m + _tris_to_manifold(e)
            T = _from_manifold(m)
        T = apply_fixings(T, [ic for ic in POCKETS.get('front_' + side, []) if a < ic < b], front)
        if a == 0:        # the back end: cut off level at the sill's edge, closed and rounded (like the rear legs)
            y0_, y1_, z_ = FRONT_WHEEL[0], 3000.0, F_END_Z
            T = close_cut(T, front, a, b, _box(y0_, y1_, z_ + END_CAP, z_ + END_CAP + THK))
            T = _from_manifold(round_bottom(_tris_to_manifold(T) - _box(y0_, y1_, -1000.0, z_), z_, END_CAP, y0_, y1_))
        if b == NSF - 1 and not FRONT_LIP:   # no lip: the front end is cut off level at the bumper corner, the same
            y0_, y1_, z_ = -3000.0, FRONT_WHEEL[0], F_FRONT_END_Z
            T = close_cut(T, front, a, b, _box(y0_, y1_, z_ + END_CAP, z_ + END_CAP + THK))
            T = _from_manifold(round_bottom(_tris_to_manifold(T) - _box(y0_, y1_, -1000.0, z_), z_, END_CAP, y0_, y1_))
        trim_a, trim_b = side == 'door' and a == I_LO, side == 'body' and b == I_HI
        lvl = side == 'door' and FRONT_LIP and b > I_RUN
        if trim_a or trim_b:
            T = door_trim(T, side, a, b)
        if lvl:
            T = level_cut(T, keep='above', sw=front, a=a, b=b)
        return T
    return post
def keep_front(side):
    """What the door line and the level cut leave of a front piece, for the joint sleeves."""
    Y, Z, LO, HI = Y_SHUT, DOOR_Z, -1000.0, 3000.0
    def keep(m):
        if side == 'body': m = (m ^ _box(Y + G2, HI, LO, Z - G2)) - _box(FRONT_WHEEL[0], 3000.0, -1000.0, F_END_Z)
        else:
            m = m - _box(Y - G2, HI, LO, Z + G2)
            if FRONT_LIP:
                m = m - mf.Manifold.cube([4000, 4000, 2000]).translate([-2000, FRONT_WHEEL[0] - 4000, Zb - 2000])
            else:
                m = m - _box(-3000.0, FRONT_WHEEL[0], -1000.0, F_FRONT_END_Z)
        return m
    return keep
def level_cut(T, keep, sw, a, b):
    """Split the corner at the bottom of the door: the flare keeps what is above, the lip what is below. The cut
    face is closed."""
    if keep == 'above':
        band = _box(-4000.0, FRONT_WHEEL[0], Zb, Zb + THK)
    else:                 # only round the corner, where the lip rises up the arch (not along its level top)
        band = _box(RUN_Y0 - 5.0, 3000.0, Zb - SEAM_GAP - THK, Zb - SEAM_GAP)
    T = close_cut(T, sw, a, b, band)
    m = _tris_to_manifold(T)
    if keep == 'above':   # in front of the wheel, nothing below the bottom of the door
        box = mf.Manifold.cube([4000, 4000, 2000]).translate([-2000, FRONT_WHEEL[0] - 4000, Zb - 2000])
    else:                 # from just in front of the shut line back, nothing above SEAM_GAP under the door
        box = mf.Manifold.cube([4000, 4000, 2000]).translate([-2000, DOOR_FRONT_Y - LIP_FLUSH_AT, Zb - SEAM_GAP])
    parts = sorted((m - box).decompose(), key=lambda q: -q.volume())
    keep_ = [q for q in parts if q.volume() > 0.25*parts[0].volume()]   # cutting through the open shell can leave
    out = keep_[0]                                                          # a loose stub of the foot: drop it
    for q in keep_[1:]: out = out + q
    return _from_manifold(out)
def round_bottom(m, zb, h, y0=-3000.0, y1=3000.0):
    """Round off the closed, level-cut bottom ends of m (at zb) between y0 and y1 (along the truck): above zb + h it
    is kept as it is; below, each end is a smooth dome that closes in like a quarter circle of radius h, leaning with
    its leg and flat against the body (the body is the side nearer the middle of the truck), still reaching down to
    zb."""
    if h <= 0.5: return m
    region = _box(y0, y1, -1000.0, 3000.0)
    rest, m = m - region, m ^ region
    zt = zb + h
    above = m - _box(-3000.0, 3000.0, -1000.0, zt)
    S0, S1 = m.slice(zt + 0.2), m.slice(zt + THK - 0.2)        # inside the solid end wall: filled sections
    tops = [q for q in S0.decompose() if q.area() > 1.0]
    cs1 = [np.mean(np.vstack(q.to_polygons()), 0) for q in S1.decompose() if q.area() > 1.0]
    caps = []
    for S in tops:
        c0 = np.mean(np.vstack(S.to_polygons()), 0)
        lean = (min(cs1, key=lambda c: np.linalg.norm(c - c0)) - c0)/(THK - 0.4) if cs1 else np.zeros(2)
        x0, _, x1, _ = S.bounds()
        inb = 1.0 if abs(x0) < abs(x1) else -1.0           # +1: the body is at the low-x side
        layers = []
        for t in np.linspace(0.0, h, 17):
            d = h - np.sqrt(max(h*h - t*t, 0.0))
            q = S.offset(-d, mf.JoinType.Round, 2.0, 24) if d > 0 else S
            if q.is_empty() or q.area() < 0.5: break
            q = q.translate([-inb*d - lean[0]*t, -lean[1]*t])
            layers.append(mf.Manifold.extrude(q, 0.01).translate([0, 0, zt - t]))
        cap = mf.Manifold.batch_hull(layers) ^ _box(-3000.0, 3000.0, zb, zt + 0.01)
        xa, xb_ = (-3000.0, x0) if inb > 0 else (x1, 3000.0)   # nothing past the body side
        body_side = mf.Manifold.cube([xb_ - xa, 6000.0, 4000.0]).translate([xa, -3000.0, -1000.0])
        caps.append(cap - body_side)
    out = above + rest
    for c in caps: out = out + c
    return out
def rear_post(T, a, b):
    T = apply_fixings(T, [ic for ic in POCKETS.get('rear', []) if a < ic < b], rear)
    if a == 0 or b == NSR - 1:     # the legs end square, level with the bottoms of the metal strips (closed)
        T = close_cut(T, rear, a, b, _box(-1000.0, 3000.0, R_LEG_BOTTOM + END_CAP, R_LEG_BOTTOM + END_CAP + THK))
        T = _from_manifold(round_bottom(_tris_to_manifold(T) - _box(-1000.0, 3000.0, -1000.0, R_LEG_BOTTOM),
                                        R_LEG_BOTTOM, END_CAP))
    return T

# ======================= tyre fitment against the flares =======================
FRONT_AXLE = FRONT_WHEEL - np.array([0.0, LIFT_F])   # where the wheels really sit (the arches are measured
REAR_AXLE = REAR_WHEEL - np.array([0.0, LIFT_R])     # round the scan's wheel centres and do not move)
def fit_report():
    f = dict(FIT)
    f['cover_front'] = float(front.xb.max() + FLARE_OUT - FIT['outer_x'])     # + = flare lip outside the tyre
    f['cover_rear'] = float(XB_R + FLARE_OUT - FIT['outer_x']) if REAR else None
    f['top_gap_front'] = float(front.P[:, 1].max() - (FRONT_AXLE[1] + FIT['radius']))   # opening edge over the tyre
    f['top_gap_rear'] = float(R_EDGE_Z - (REAR_AXLE[1] + FIT['radius']))
    # a rear tyre that sits out past the flare's body line passes under the top run, not behind it
    f['rear_flare_gap'] = (float(ZU - REACH_IN - (REAR_AXLE[1] + FIT['radius']))
                           if REAR and FIT['outer_x'] > XB_R - 3.0 else None)
    f['front_wheel'] = FRONT_AXLE.tolist(); f['rear_wheel'] = REAR_AXLE.tolist()
    # the ground under each axle, for the 3D view: at the bottom of the tyres (3 mm up for the tyre's squash), so
    # it follows the tyre size and ride height
    f['ground'] = [float(FRONT_AXLE[1] - FIT['radius'] + 3.0), float(REAR_AXLE[1] - FIT['radius'] + 3.0)]
    f['top_gap_front_stock'] = float(front.P[:, 1].max() - (FRONT_WHEEL[1] + R0))
    f['top_gap_rear_stock'] = float(R_EDGE_Z - (REAR_WHEEL[1] + R0))
    return {k: (round(v, 1) if isinstance(v, float) else v) for k, v in f.items()}

# ======================= shapes for the window's 3/4 view =======================
if MESH_OUT:
    out_ = {}
    fF = front
    if FRONT:
        pocket_choice('front_body', front, ok_front)(preview_cuts(front, 0, I_HI, 1, BODY_CAPS))
        pocket_choice('front_door', front, ok_front)(preview_cuts(front, I_LO, NSF - 1, SEGMENTS, DOOR_CAPS))
        out_['front'] = np.vstack([front_post('body')(fF.build(0, I_HI), 0, I_HI),
                                   front_post('door')(fF.build(I_LO, NSF - 1), I_LO, NSF - 1)]).astype(np.float32)
    if REAR:
        fR = rear
        pocket_choice('rear', rear, legs_ok)(preview_cuts(rear, 0, NSR - 1, R_SEGMENTS))
        out_['rear'] = rear_post(fR.build(0, NSR - 1), 0, NSR - 1).astype(np.float32)
    if lip is not None:
        pocket_choice('lip', lip, lip_ok)(preview_cuts(lip, 0, NSL - 1))
        out_['lip'] = lip_post(lip.build(0, NSL - 1), 0, NSL - 1).astype(np.float32)
    if VISOR:
        vp_ = visor_preview()
        if VISOR_ANTENNA: out_['one_visor_r'], out_['one_visor_l'] = vp_[0].astype(np.float32), vp_[1].astype(np.float32)
        else: out_['visor'] = vp_.astype(np.float32)
    # where the printed pieces join: a loop round the outside at each joint (right-hand side; the app mirrors it)
    def _loop(R_):
        R_ = np.asarray(R_, float); c = R_.mean(0); d = R_ - c
        R_ = R_ + 0.8*d/np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)   # just proud of the surface
        return np.stack([R_, np.roll(R_, -1, axis=0)], 1)
    seams = []
    if FRONT:
        for r0, r1, nm, cp in ((0, I_HI, 1, BODY_CAPS), (I_LO, NSF - 1, SEGMENTS, DOOR_CAPS)):
            seams += [_loop(front.ring(i)) for i in preview_cuts(front, r0, r1, nm, cp)[1:-1]]
    if REAR:
        seams += [_loop(rear.ring(i)) for i in preview_cuts(rear, 0, NSR - 1, R_SEGMENTS)[1:-1]]
    if lip is not None:
        seams += [_loop(lip.ring(i)) for i in preview_cuts(lip, 0, NSL - 1)[1:-1]]
    if VISOR:
        _n = max(2, int(np.ceil(2*V_XEND/(FIT_H - JOINT_LEN - 10)))); _n += _n % 2
        for x in [x_ for x_ in np.linspace(-V_XEND, V_XEND, _n + 1) if x_ >= -1e-6]:
            o = visor_profile(x)[0]; seams.append(_loop(np.c_[np.full(len(o), x), Y_ROOF_EDGE - o[:, 0], o[:, 1]]))
    if seams: out_['seams'] = np.vstack(seams).astype(np.float32)
    np.savez(MESH_OUT, **out_)
    print('ok'); sys.exit(0)

# ======================= preview data for the UI =======================
if PROFILE_ONLY:
    def band(sw, every=4):
        lo = np.array([p[:,0].min() for p in sw.profs]); hi = np.array([p[:,0].max() for p in sw.profs])
        o = (sw.P + hi[:,None]*sw.n)[::every]; i = (sw.P + lo[:,None]*sw.n)[::every]
        return np.vstack([o, i[::-1]]).round(1).tolist()
    def fixings(sw, cuts, ok, name):
        pocket_choice(name, sw, ok)(cuts)
        cs = getattr(sw, 'clip_s', None)
        return [[*np.round(sw.P[i] + (CLIP_S if cs is None else cs[i])*sw.n[i], 1).tolist(), 'clip']
                for i in POCKETS[name]]
    F_ = front_profile.shape
    fx = fixings(front, preview_cuts(front, 0, I_HI, 1, BODY_CAPS), ok_front, 'front_body') + \
         fixings(front, preview_cuts(front, I_LO, NSF - 1, SEGMENTS, DOOR_CAPS), ok_front, 'front_door')
    data = {'front_profile': fprof.round(2).tolist(), 'front_band': band(front),
            'front_wheel': FRONT_WHEEL.tolist(),
            'foot': [*front_profile.foot, THK, CLIP_S], 'lip_bottom': front_profile.lip_bottom,
            'shape': {k: np.round(F_[k], 2).tolist() for k in ('B', 'C1', 'C2', 'T', 'lip', 'Cc')},
            'leg_angle': R_LEG_ANGLE,
            'door': {'z': DOOR_Z, 'gap': DOOR_GAP, 'cut': door_cut_line(),
                     'lines': [[[DOOR_FRONT_Y, 1100], [DOOR_FRONT_Y, DOOR_BOTTOM_Z], [-1130, DOOR_BOTTOM_Z]],
                               [[Y_SHUT, DOOR_Z], [DOOR_REAR_Y, DOOR_Z], [DOOR_REAR_Y, 1100]]]},
            'fixings': fx, 'fit': fit_report(), 'seam': {'y': DOOR_FRONT_Y, 'gap': SEAM_GAP}}
    if REAR:
        data.update({'rear_profile': (fp(1.0, S_B_TOP) if S_B_TOP < S_B - 0.5 else fprof).round(2).tolist(), 'rear_band': band(rear),
                     'rear_wheel': REAR_WHEEL.tolist(), 'rear_r': REAR_R, 'flat_side_z': FLAT_SIDE_Z,
                     'rear_top': R_TOP, 'rear_edge_z': ZU, 'notch_z': NOTCH_Z, 'tyre_x': TYRE_X_R,
                     'tyre_top': REAR_WHEEL[1] + REAR_R, 'sill_x': SILL_X, 'xb_r': XB_R})
        data['fixings'] += fixings(rear, preview_cuts(rear, 0, NSR - 1, R_SEGMENTS), legs_ok, 'rear')
    print(json.dumps(data)); sys.exit(0)

# ======================= build everything =======================
def write_stl(path, T, name):
    with open(path, 'wb') as f:
        f.write(name.encode()[:80].ljust(80, b' ')); f.write(struct.pack('<I', len(T)))
        for t in T:
            nrm = np.cross(t[1]-t[0], t[2]-t[0]); l = np.linalg.norm(nrm); nrm = nrm/l if l else nrm
            f.write(struct.pack('<12fH', *nrm, *t[0], *t[1], *t[2], 0))
def mirror(T): T = T.copy(); T[...,0] *= -1; return T[:, [0,2,1]]

WHEELS = [('FRONT_LEFT', WHEEL_FL), ('FRONT_RIGHT', WHEEL_FR), ('REAR_LEFT', WHEEL_RL), ('REAR_RIGHT', WHEEL_RR)]
want = [w for w, on in WHEELS if on and (FRONT if w.startswith('FRONT') else REAR)]
want_lip = bool(FRONT_LIP and WHEEL_LIP)
want_visor = bool(VISOR and WHEEL_VISOR)
if not want and not want_lip and not want_visor: sys.exit('Nothing selected to make')
want_front = any(w.startswith('FRONT') for w in want) and FRONT
want_rear = any(w.startswith('REAR') for w in want) and REAR
mat = ['PETG HF', 'ASA'][int(MATERIAL)]
print(f'Printer: Bambu Lab {PR_["name"]} - pieces must fit {FIT_RECTS[0][0]:.0f} x {FIT_RECTS[0][1]:.0f} mm '
      f'(plate less brim room). Material: {mat}')
def sup_text(info, filled=True):
    if info['support'] < 50: return 'no supports'
    return (f'small supports (~{info["support"]/100:.0f} cm2 of overhang: clip pockets, under the lip)' if SOLID and filled else
            f'tree supports inside the open underside (~{info["support"]/100:.0f} cm2 of overhang)')

per_wheel = {}
if want_front:
    pb, cb = split_run(front, 0, I_HI, 'Front flare (cab part)', pocket_choice('front_body', front, ok_front),
                       caps=BODY_CAPS, post=front_post('body'), keep=keep_front('body'))
    pd, cd = split_run(front, I_LO, NSF - 1, 'Front flare (door part)', pocket_choice('front_door', front, ok_front),
                       n_min=SEGMENTS, caps=DOOR_CAPS, post=front_post('door'), keep=keep_front('door'))
    n_pk = len(POCKETS.get('front_body', [])) + len(POCKETS.get('front_door', []))
    pieces = [(P, info, 'cab') for P, info in pb] + [(P, info, 'door') for P, info in pd]
    print(f'FRONT: {len(pieces)} pieces per side, split at the door line ({len(pb)} on the cab, {len(pd)} on the door); ' +
          (f'{n_pk} clip holes per side in the mounting foot ({HOLE_D:g} mm push-in trim clips) + tape' if n_pk else
           'no fixings (tape only)'))
    for i, (P, info, where) in enumerate(pieces):
        print(f'  piece {i+1} ({where}): {info["w"]:.0f} x {info["d"]:.0f} x {info["h"]:.0f} mm, {sup_text(info)}')
    for side in ('RIGHT', 'LEFT'):
        if f'FRONT_{side}' in want:
            items = [(f'Front {side.lower()} piece {i+1} of {len(pieces)} ({where})', P if side == 'RIGHT' else mirror_piece(P))
                     for i, (P, _, where) in enumerate(pieces)]
            per_wheel[f'FRONT_{side}'] = items
if want_rear:
    pieces, cr = split_run(rear, 0, NSR - 1, 'Rear flare', pocket_choice('rear', rear, legs_ok),
                           n_min=R_SEGMENTS, post=rear_post,
                           keep=lambda m: m - _box(-1000.0, 3000.0, -1000.0, R_LEG_BOTTOM))
    n_pk = len(POCKETS.get('rear', []))
    print(f'REAR: {len(pieces)} pieces per side; the legs sit on the metal strips beside the wheel ({sbR[0]:.0f} / {sbR[-1]:.0f} mm wide) '
          f'and end in a rounded cap at their bottoms ({R_LEG_BOTTOM:.0f} mm); along the top it hangs to {ZU:.0f} mm, below the opening\'s edge ({R_EDGE_Z:.0f}), outside the tyre; '
          f'top at {R_TOP:.0f} mm (folded-flat bed side underside {FLAT_SIDE_Z:.0f}); ' +
          (f'{n_pk} clip holes per side in the mounting foot + tape' if n_pk else 'no fixings (tape only)'))
    for i, (P, info) in enumerate(pieces):
        print(f'  piece {i+1}: {info["w"]:.0f} x {info["d"]:.0f} x {info["h"]:.0f} mm, {sup_text(info)}')
    for side in ('RIGHT', 'LEFT'):
        if f'REAR_{side}' in want:
            items = [(f'Rear {side.lower()} piece {i+1} of {len(pieces)}', P if side == 'RIGHT' else mirror_piece(P))
                     for i, (P, _) in enumerate(pieces)]
            per_wheel[f'REAR_{side}'] = items
_fr = fit_report()
print(f"TYRES: {TYRE_W:.0f}/{TYRE_AR:.0f}R{RIM_D:g} on {RIM_D:g} x {RIM_W:g} ET{RIM_ET:+.0f}" +
      (f" + {SPACER:g} mm spacers" if SPACER else "") + f": {_fr['dia']:.0f} mm tall, outer sidewall "
      f"{_fr['outer_x'] - 685:+.0f} mm vs stock; flares cover it by {_fr['cover_front']:+.0f} mm (front)" +
      (f", {_fr['cover_rear']:+.0f} mm (rear)" if REAR else ""))
if min(c for c in (_fr['cover_front'], _fr['cover_rear']) if c is not None) < 0:
    print("  note: the tyres stick out past the flares - make the flares stand out further")
if _fr['rear_flare_gap'] is not None and _fr['rear_flare_gap'] < 40:
    _g = _fr['rear_flare_gap']
    print(f"  note: the rear tyre sits out past the rear flare's body line, and its top is "
          + (f"only {_g:.0f} mm under" if _g >= 0 else f"{-_g:.0f} mm up into") +
          " the flare's top run at the scan's ride height - set Rear ride height to match your truck")
if want_lip:
    pl, cl = split_run(lip, 0, NSL - 1, 'Bumper lip', pocket_choice('lip', lip, lip_ok), post=lip_post,
                      keep=lambda m: m - mf.Manifold.cube([4000, 4000, 2000]).translate([-2000, DOOR_FRONT_Y - LIP_FLUSH_AT, Zb - SEAM_GAP]))
    n_pk = len(POCKETS.get('lip', []))
    print(f'BUMPER LIP: {len(pl)} pieces per half, from the middle of the front round the corner, '
          f'hanging under the bumper on a {LIP_TAB:g} mm tab ({len(TAB_HOLES)} holes per half up into the bumper + tape), '
          f'then level under the door ({SEAM_GAP:g} mm below it) to the arch, where it rounds up into the flare; '
          f'under the door a {SILL_TAB:g} mm tab reaches in under the cab ({len(SILL_HOLES)} holes per half up into the sill + tape)')
    for i, (P, info) in enumerate(pl):
        print(f'  piece {i+1}: {info["w"]:.0f} x {info["d"]:.0f} x {info["h"]:.0f} mm, {sup_text(info)}')
    per_wheel['FRONT_LIP'] = ([(f'Bumper lip right piece {i+1} of {len(pl)}', P) for i, (P, _) in enumerate(pl)] +
                              [(f'Bumper lip left piece {i+1} of {len(pl)}', mirror_piece(P)) for i, (P, _) in enumerate(pl)])

if want_visor:
    _o = visor_profile(0.0)[0]
    _yw, _w, _d, _fits = best_yaw(np.c_[_o, np.zeros(len(_o))])
    if not _fits:
        sys.exit(f'Roof visor: its cross-section ({np.ptp(_o[:, 0]):.0f} x {np.ptp(_o[:, 1]):.0f} mm) is too big to stand on the '
                 f'{PR_["name"]} plate - make "Front to back" smaller')
    for n in range(max(2, int(np.ceil(2*V_XEND/(FIT_H - JOINT_LEN - 10)))), 16):
        if n % 2: continue
        parts, vcuts, coupler, vlegs = visor_parts(n)
        ends = ([1.0, 0, 0], [-1.0, 0, 0])                 # standing on a cut end: no supports
        vp = [orient(_from_manifold(m), ends) for m in parts]
        vc = orient(_from_manifold(coupler), ends) if coupler is not None else None
        vl = [orient(_from_manifold(m)) for m in vlegs] if vlegs is not None else []
        if all(P is not None for P, _ in vp + vl) and (vc is None or vc[0] is not None): break
    else:
        sys.exit(f'Roof visor: could not split into pieces that fit the {PR_["name"]}')
    print(f'ROOF VISOR: {len(vp)} pieces across, {2*V_XEND:.0f} mm wide, reaching {VISOR_OUT:.0f} mm out past the roof\'s '
          f'front edge ({VISOR_DEPTH:.0f} mm front to back), joined by keyed sleeves; sits on the roof '
          f'{V_SP - V_SR:.0f} mm deep (tape), the front band bending down each A-pillar into a leg (printed apart, glued to the end piece on a tenon; tape on the pillar)'
          + (', with a slot round the antenna on the driver side (piece 1)' if VISOR_ANTENNA else ''))
    for i, (P, info) in enumerate(vp):
        ov = 'no overhangs' if info['support'] < 50 else f'~{info["support"]/100:.0f} cm2 of short overhangs inside'
        print(f'  piece {i+1}: {info["w"]:.0f} x {info["d"]:.0f} x {info["h"]:.0f} mm, standing on end, {ov} '
              f'(the sleeve base is a 45-degree step of 0.25 mm ledges; the ends close off solid)')
    if vc is not None:
        print(f'  middle coupler: {vc[1]["w"]:.0f} x {vc[1]["d"]:.0f} x {vc[1]["h"]:.0f} mm, {sup_text(vc[1], False)}')
    for nm, (P, info) in zip(('left (passenger)', 'right (driver, antenna side)'), vl):
        print(f'  leg, {nm}: {info["w"]:.0f} x {info["d"]:.0f} x {info["h"]:.0f} mm, {sup_text(info, False)}; '
              f'its tenon glued into a mortise in the end piece')
    per_wheel['VISOR'] = ([(f'Roof visor piece {i+1} of {len(vp)} (from the left)', P) for i, (P, _) in enumerate(vp)] +
                          ([('Roof visor middle coupler', vc[0])] if vc is not None else []) +
                          [(f'Roof visor leg {nm}', P) for nm, (P, _) in zip(('left', 'right'), vl)])

# ======================= plate layout =======================
import subprocess, shutil, tempfile, zipfile, uuid, datetime
RES = 2.0          # layout grid (mm)
GAP = 8.0          # clear space between parts (brim + gap); half of it is also kept from the plate edge
BW, BD = PR_['bed']
def usable_grid():
    W, H = int(np.ceil(BW/RES)), int(np.ceil(BD/RES))
    free = np.zeros((H, W), bool)                     # rows = y, cols = x
    x0, y0, x1, y1 = PR_['usable']
    free[int(np.ceil(y0/RES)):int(y1//RES), int(np.ceil(x0/RES)):int(x1//RES)] = True
    for (a, b, c, d) in PR_.get('no_go', []):
        free[int(b//RES):int(np.ceil(d/RES)), int(a//RES):int(np.ceil(c/RES))] = False
    out = free
    return out
def footprint(T):
    """Raster of the part's footprint (cells it covers when viewed from above). Each triangle is filled by sampling it
    at half a cell apart (numpy only)."""
    P = T[:, :, :2]/RES
    W, H = int(np.ceil(P[:, :, 0].max())) + 2, int(np.ceil(P[:, :, 1].max())) + 2
    out = np.zeros((H, W), bool)
    e = np.max(np.linalg.norm(P - np.roll(P, 1, axis=1), axis=2), axis=1)
    n = np.maximum(1, np.ceil(2.0*e)).astype(int)
    for nv in np.unique(n):
        Q = P[n == nv]
        i, j = np.meshgrid(np.arange(nv + 1), np.arange(nv + 1), indexing='ij'); k = i + j <= nv
        a, b = i[k]/nv, j[k]/nv
        pts = Q[:, None, 0] + a[None, :, None]*(Q[:, None, 1] - Q[:, None, 0]) + b[None, :, None]*(Q[:, None, 2] - Q[:, None, 0])
        c = np.clip(np.floor(pts).astype(int).reshape(-1, 2), 0, [W - 1, H - 1])
        out[c[:, 1], c[:, 0]] = True
    return out
def dilate(m, k):
    out = np.zeros((m.shape[0] + 2*k, m.shape[1] + 2*k), bool)
    for dy in range(2*k + 1):
        for dx in range(2*k + 1):
            out[dy:dy+m.shape[0], dx:dx+m.shape[1]] |= m
    return out
def rotz(T, quarter):
    c, s_ = [(1, 0), (0, 1), (-1, 0), (0, -1)][quarter]
    V = T.reshape(-1,3) @ np.array([[c, s_, 0], [-s_, c, 0], [0, 0, 1]])
    V -= V.min(0); return V.reshape(-1,3,3)
def overlap_counts(occ, mask):
    """For every placement offset, how many cells of mask land on occupied cells (FFT correlation)."""
    H, W = occ.shape; h, w = mask.shape
    if h > H or w > W: return None
    F = np.fft.rfft2(occ.astype(float), s=(H + h, W + w))
    G = np.fft.rfft2(mask[::-1, ::-1].astype(float), s=(H + h, W + w))
    c = np.fft.irfft2(F * G, s=(H + h, W + w))
    return c[h-1:H, w-1:W]                            # valid offsets only
def pack(items):
    """One part per plate, in the middle of the plate's usable area (largest part first). Returns
    ([(plate, name, T, x, y)], number of plates)."""
    base = usable_grid()
    k = int(np.ceil(GAP/RES/2))
    placed = []
    order = sorted(items, key=lambda it: -footprint(it[1]).sum())
    for pi, (name, T) in enumerate(order):
        best = None
        for q in range(4):
            Tq = rotz(T, q); fm = dilate(footprint(Tq), k)
            cnt = overlap_counts(~base, fm)
            if cnt is None: continue
            ok = np.argwhere(cnt < 0.5)
            if len(ok) == 0: continue
            c = ok.mean(0)                                     # the middle of where it can go
            i = int(np.argmin(((ok - c)**2).sum(1)))
            if best is None or len(ok) > best[0]: best = (len(ok), Tq, *ok[i])
        if best is None: sys.exit(f'{name} does not fit on the {PR_["name"]} plate')
        _, Tq, oy, ox = best
        placed.append((pi, name, Tq, (ox + k)*RES, (oy + k)*RES))
    return placed, len(placed)

# ======================= 3MF per wheel =======================
MFDIR = os.path.join(OUT, '3mf')
os.makedirs(MFDIR, exist_ok=True)
# only the 3MF files are written; clear out loose STLs that older versions left behind
for d_ in ('print_pieces', 'print_segments'):
    if os.path.isdir(os.path.join(OUT, d_)): shutil.rmtree(os.path.join(OUT, d_), ignore_errors=True)
for p in glob.glob(os.path.join(OUT, 'acty_*_flare_*_full.stl')) + glob.glob(os.path.join(MFDIR, '*.3mf')): os.remove(p)   # fresh set each build
EXE = next((e for e in (os.path.join(BBL, 'bambu-studio.exe'), os.path.join(BBL, 'MacOS', 'BambuStudio'),
                        os.path.join(BBL, 'bin', 'bambu-studio'), os.path.join(BBL, 'bambu-studio')) if os.path.exists(e)),
           os.path.join(BBL, 'bambu-studio.exe'))
presets = PRINTERS[1] if PR_.get('label_presets') == 'H2C' else PR_
if PR_.get('label_presets') == 'H2C':
    print('  note: this Bambu Studio has no H3C profile yet, so the 3MF opens with H2C settings '
          '(same plate). Switch the printer to H3C after opening, or update Bambu Studio first.')
work = tempfile.mkdtemp(prefix='acty_flare_')
settings_cfg = None
if os.path.exists(EXE) and have('machine', presets['machine']):
    # let Bambu Studio resolve the full printer / filament / print settings once, from a tiny test cube
    proc = {"type": "process", "name": f"Acty flare {presets['name']}", "from": "User",
            "inherits": presets['process'], "compatible_printers": [presets['machine']],
            "enable_support": "1", "support_type": "tree(auto)", "support_on_build_plate_only": "1",
            "wall_loops": "4", "sparse_infill_density": "25%", "sparse_infill_pattern": "gyroid",
            "brim_type": "auto_brim"}
    proc_path = os.path.join(work, 'process.json'); json.dump(proc, open(proc_path, 'w'))
    cube = np.array([[[0,0,0],[10,10,0],[10,0,0]],[[0,0,0],[0,10,0],[10,10,0]],[[0,0,10],[10,0,10],[10,10,10]],
                     [[0,0,10],[10,10,10],[0,10,10]],[[0,0,0],[10,0,0],[10,0,10]],[[0,0,0],[10,0,10],[0,0,10]],
                     [[0,10,0],[10,10,10],[10,10,0]],[[0,10,0],[0,10,10],[10,10,10]],[[0,0,0],[0,0,10],[0,10,10]],
                     [[0,0,0],[0,10,10],[0,10,0]],[[10,0,0],[10,10,0],[10,10,10]],[[10,0,0],[10,10,10],[10,0,10]]], float)
    write_stl(os.path.join(work, 'cube.stl'), cube, 'cube')
    # Bambu Studio's command line does not follow a profile's whole parent chain (it falls back to a
    # 200 x 200 bed), so merge each preset with all of its parents here and hand over complete files.
    def resolved(kind, name, _seen=None):
        path = os.path.join(PROFILES, kind, name + '.json')
        d = json.load(open(path, encoding='utf-8'))
        parent = d.get('inherits')
        base_ = resolved(kind, parent) if parent else {}
        base_.update(d); return base_
    def flat(kind, name, extra=None):
        d = resolved(kind, name); d.update(extra or {}); d['inherits'] = ''; d['name'] = name
        d['from'] = 'system'; d['instantiation'] = 'true'
        out_ = os.path.join(work, f'{kind}.json'); json.dump(d, open(out_, 'w', encoding='utf-8')); return out_
    m = flat('machine', presets['machine'])
    proc_d = resolved('process', presets['process']); proc_d.update({k: v for k, v in proc.items() if k not in ('inherits',)})
    proc_d['inherits'] = ''; proc_d['compatible_printers'] = [presets['machine']]
    json.dump(proc_d, open(proc_path, 'w', encoding='utf-8'))
    fl = flat('filament', presets['fil'][int(MATERIAL)])
    subprocess.run([EXE, '--load-settings', f'{m};{proc_path}', '--load-filaments', fl, '--export-3mf', 'settings.3mf',
                    '--outputdir', work, os.path.join(work, 'cube.stl')],
                   capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        with zipfile.ZipFile(os.path.join(work, 'settings.3mf')) as z:
            _cfg = json.loads(z.read('Metadata/project_settings.config'))
            _cfg['curr_bed_type'] = 'Textured PEI Plate'      # suits both PETG and ASA
            settings_cfg = json.dumps(_cfg, indent=4)
            client = z.read('Metadata/slice_info.config')
            app = [l for l in z.read('3D/3dmodel.model').decode().splitlines() if 'name="Application"' in l][0].strip()
    except Exception:
        settings_cfg = None
if settings_cfg is None:
    print('  note: Bambu Studio not found or could not make settings - the 3MFs hold the parts only '
          '(choose printer + filament after opening).')

def plate_origin(i, n):
    cols = int(round(np.sqrt(n))); cols = cols + 1 if np.sqrt(n) > cols else cols
    cols = max(cols, 1)
    return (i % cols) * BW * 1.2, -(i // cols) * BD * 1.2
def clean_mesh(T):
    """Ready a part for the 3MF as (vertices, triangles): one closed solid, without the zero-thickness slivers booleans
    can leave (a slicer sees them as reversed, non-manifold shells) and without edges too short to keep. The mesh is
    the solid modeller's own, vertex numbering included: welding vertices by position instead would join surfaces
    that only touch along an edge into non-manifold edges. None if it is not a valid solid."""
    m = _tris_to_manifold(T)
    if m.status() != mf.Error.NoError: return None
    def solids(m):
        parts = [q for q in m.decompose() if q.volume() > 1.0]
        if not parts: return None
        out = parts[0]
        for q in parts[1:]: out = out + q
        return out
    m = solids(m)
    for _ in range(4):                                       # simplifying can pinch off new slivers: drop them too
        if m is None or not hasattr(m, 'simplify'): break   # (simplify: manifold3d 3.1+)
        n0 = m.num_tri(); m = solids(m.simplify(0.005))
        if m is not None and m.num_tri() == n0: break
    if m is None: return None
    out = m.to_mesh()
    return np.asarray(out.vert_properties)[:, :3].astype(float), np.asarray(out.tri_verts).astype(np.int64)
def mesh_xml(T):
    c = clean_mesh(T)
    if c is None:                                                 # not a closed solid: write it as it is
        V = T.reshape(-1,3); uniq, inv = np.unique(V.round(4), axis=0, return_inverse=True)
        F = inv.reshape(-1,3); F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    else:
        uniq, F = c
    vs = '\n'.join(f'     <vertex x="{a:.6f}" y="{b:.6f}" z="{c_:.6f}"/>' for a, b, c_ in uniq)
    ts = '\n'.join(f'     <triangle v1="{a}" v2="{b}" v3="{c_}"/>' for a, b, c_ in F)
    return vs, ts, len(F)
def write_bambu_3mf(path, placed, nplates):
    NS_ = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
           'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
           'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
    today = datetime.date.today().isoformat()
    res, build, rels, objcfg, cut = [], [], [], [], []
    plates = {i: [] for i in range(nplates)}
    files = {}
    for k, (pi, name, T, x, y) in enumerate(placed, 1):
        V = T.reshape(-1,3); c = (V.min(0) + V.max(0)) / 2; c[2] = 0
        local = (T - c)
        vs, ts, nf = mesh_xml(local)
        sub, oid = 2*k - 1, 2*k
        files[f'3D/Objects/object_{k}.model'] = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS_}>\n'
            f' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n'
            f'  <object id="{sub}" p:UUID="{uuid.uuid4()}" type="model">\n   <mesh>\n    <vertices>\n{vs}\n    </vertices>\n'
            f'    <triangles>\n{ts}\n    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
        res.append(f'  <object id="{oid}" p:UUID="{uuid.uuid4()}" type="model">\n   <components>\n'
                   f'    <component p:path="/3D/Objects/object_{k}.model" objectid="{sub}" p:UUID="{uuid.uuid4()}" '
                   f'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>')
        ox, oy = plate_origin(pi, nplates)
        tx, ty = ox + x + c[0], oy + y + c[1]
        build.append(f'  <item objectid="{oid}" p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} 0" printable="1"/>')
        rels.append(f' <Relationship Target="/3D/Objects/object_{k}.model" Id="rel-{k}" '
                    f'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        objcfg.append(f'  <object id="{oid}">\n    <metadata key="name" value="{name}"/>\n    <metadata key="extruder" value="1"/>\n'
                      f'    <metadata face_count="{nf}"/>\n    <part id="{sub}" subtype="normal_part">\n'
                      f'      <metadata key="name" value="{name}"/>\n'
                      f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                      f'      <mesh_stat face_count="{nf}" edges_fixed="0" degenerate_facets="0" facets_removed="0" '
                      f'facets_reversed="0" backwards_edges="0"/>\n    </part>\n  </object>')
        cut.append(f' <object id="{oid}">\n  <cut_id id="0" check_sum="1" connectors_cnt="0"/>\n </object>')
        plates[pi].append((oid, 100 + k))
    model = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS_}>\n'
             f' {app if settings_cfg else "<metadata name=\"Application\">BambuStudio-02.08.00.00</metadata>"}\n'
             f' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
             f' <metadata name="CreationDate">{today}</metadata>\n <metadata name="ModificationDate">{today}</metadata>\n'
             f' <metadata name="Title">{os.path.splitext(os.path.basename(path))[0]}</metadata>\n'
             f' <resources>\n' + '\n'.join(res) + f'\n </resources>\n <build p:UUID="{uuid.uuid4()}">\n' +
             '\n'.join(build) + '\n </build>\n</model>\n')
    plate_xml = []
    for pi in range(nplates):
        inst = ''.join(f'    <model_instance>\n      <metadata key="object_id" value="{o}"/>\n'
                       f'      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{ident}"/>\n'
                       f'    </model_instance>\n' for o, ident in plates[pi])
        plate_xml.append(f'  <plate>\n    <metadata key="plater_id" value="{pi+1}"/>\n    <metadata key="plater_name" value=""/>\n'
                         f'    <metadata key="locked" value="false"/>\n    <metadata key="filament_map_mode" value="Auto For Flush"/>\n'
                         f'    <metadata key="filament_maps" value="1"/>\n    <metadata key="filament_volume_maps" value="0"/>\n'
                         f'{inst}  </plate>')
    cfg = ('<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + '\n'.join(objcfg) + '\n' + '\n'.join(plate_xml) +
           '\n  <assemble>\n  </assemble>\n</config>\n')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n <Default Extension="png" ContentType="image/png"/>\n <Default Extension="gcode" ContentType="text/x.gcode"/>\n</Types>\n')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
        z.writestr('3D/3dmodel.model', model)
        z.writestr('3D/_rels/3dmodel.model.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + '\n'.join(rels) + '\n</Relationships>\n')
        for fn, txt in files.items(): z.writestr(fn, txt)
        z.writestr('Metadata/model_settings.config', cfg)
        z.writestr('Metadata/cut_information.xml', '<?xml version="1.0" encoding="utf-8"?>\n<objects>\n' + '\n'.join(cut) + '\n</objects>\n')
        if settings_cfg:
            z.writestr('Metadata/project_settings.config', settings_cfg)
            z.writestr('Metadata/slice_info.config', client)
        z.writestr('Metadata/filament_sequence.json', json.dumps({f'plate_{i+1}': {"nozzle_sequence": [], "optimal_assignment": [], "sequence": []} for i in range(nplates)}))

for wheel, items in per_wheel.items():
    placed, nplates = pack(items)
    out3 = os.path.join(MFDIR, f'Acty_{wheel}_{PR_["name"]}.3mf')
    write_bambu_3mf(out3, placed, nplates)
    print(f'{wheel}: {len(items)} parts on {nplates} plate(s) -> 3mf\\{os.path.basename(out3)}')
if os.environ.get('ACTY_KEEP'): print('work folder', work)
else: shutil.rmtree(work, ignore_errors=True)
print('Done.')
