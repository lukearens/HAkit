"""Outer face of the flare cross-section, shared by the generator and the Flare Designer window.

Coordinates: s = mm from the arch edge (+ = onto the body), w = mm out from the body side.
The face is a cubic Bezier from the body (B) to where it runs tangent into the rounded lip edge (T).
Its two inner control points (C1 near the body, C2 near the lip) are set by:
    u1, u2 = position along the straight face (0 = at the body, 1 = at the lip)
    o1, o2 = mm out (+, fuller) or in (-, dished) from the straight face
They are kept inside printable limits: the face only ever climbs away from the body and never folds
back over itself, so printed body-side down it needs no support.
"""
import numpy as np

EDGE_T = 1.0     # thickness of the face's edge where it meets the paint


def lip_radius(THK):
    return max(4.0, THK + 1.5)


def _tangent(P, Cc, rr):
    """Point on the circle (Cc, rr) where a line from P touches it, on the outer (+s, +w) side."""
    v = Cc - P
    dd = np.linalg.norm(v)
    al = np.arcsin(min(rr / dd, 0.999))
    best = None
    for sg in (1, -1):
        c_, s_ = np.cos(sg * al), np.sin(sg * al)
        dirv = np.array([c_ * v[0] - s_ * v[1], s_ * v[0] + c_ * v[1]]) / dd
        T = P + dirv * dd * np.cos(al)
        k = (T - Cc).sum()
        if best is None or k > best[1]:
            best = (T, k)
    return best[0]


def outer(FO, RI, angle_deg, THK, u1=1/3, o1=0.0, u2=2/3, o2=0.0, n=30, dense=False):
    """Returns a dict with the key points of the outer face and lip, clamped to printable limits."""
    rr = lip_radius(THK)
    a = np.radians(angle_deg)
    Cc = np.array([-RI + rr, FO - rr])                 # centre of the rounded lip edge; its top is exactly FO
    s_B = max(-RI + (FO - EDGE_T) / np.tan(a), Cc[0] + rr + 2.0)
    B = np.array([s_B, EDGE_T])
    T0 = _tangent(B, Cc, rr)                           # straight face
    chord = T0 - B
    L = float(np.linalg.norm(chord))
    nrm = np.array([chord[1], -chord[0]]) / L
    if nrm.sum() < 0:
        nrm = -nrm
    u1, u2 = float(np.clip(u1, 0.02, 0.98)), float(np.clip(u2, 0.02, 0.98))
    C1 = B + u1 * chord + o1 * nrm
    C2 = B + u2 * chord + o2 * nrm
    T = T0
    for _ in range(6):
        d = C2 - Cc                                    # the lip handle must stay outside the rounded edge
        if np.linalg.norm(d) < rr + 0.5:
            C2 = Cc + d / max(np.linalg.norm(d), 1e-9) * (rr + 0.5)
        T = _tangent(C2, Cc, rr)
        # printable: s only decreases and w only increases from the body to the lip
        C1 = np.array([np.clip(C1[0], T[0], B[0]), np.clip(C1[1], B[1], T[1])])
        C2 = np.array([np.clip(C2[0], T[0], C1[0]), np.clip(C2[1], C1[1], T[1])])
    t = np.linspace(0, 1, n)[:, None]
    face = (1-t)**3*B + 3*(1-t)**2*t*C1 + 3*(1-t)*t**2*C2 + t**3*T
    a1 = np.arctan2(T[1] - Cc[1], T[0] - Cc[0]) % (2*np.pi)
    arc = np.array([Cc + rr*np.array([np.cos(q), np.sin(q)]) for q in np.linspace(a1, np.pi, 9)[1:]])
    res = dict(B=B, C1=C1, C2=C2, T=T, T0=T0, Cc=Cc, rr=rr, chord=chord, nrm=nrm, L=L,
               lip=np.array([-RI, FO]), face=face, arc=arc, a1=a1,
               u1=float((C1 - B) @ chord / L**2), o1=float((C1 - B) @ nrm),
               u2=float((C2 - B) @ chord / L**2), o2=float((C2 - B) @ nrm))
    if dense:
        tt = np.linspace(0, 1, 300)[:, None]
        res['dense'] = np.vstack([(1-tt)**3*B + 3*(1-tt)**2*tt*C1 + 3*(1-tt)*tt**2*C2 + tt**3*T,
                                  [Cc + rr*np.array([np.cos(q), np.sin(q)]) for q in np.linspace(a1, np.pi, 60)]])
    return res


def outline(FO, RI, angle_deg, THK, **kw):
    """Closed outer outline (s, w): body -> face -> lip -> back to the body line."""
    r = outer(FO, RI, angle_deg, THK, **kw)
    return np.vstack([[r['B'][0], 0.0], r['face'], r['arc'], [-RI, 0.0]]), r
