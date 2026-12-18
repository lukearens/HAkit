"""Check every mesh in the given 3MF files is one clean closed solid, the way a slicer reads it (needs manifold3d).

For each object, using the file's own vertex numbering:
  - it loads as a closed solid with a positive volume;
  - every edge is shared by exactly two triangles, running opposite ways (no non-manifold or flipped faces);
  - no triangle uses the same vertex twice (collapsed);
  - it is one solid: no extra shells, such as the zero-thickness slivers booleans can leave (a slicer reports
    those as reversed, non-manifold faces).
"""
import sys, zipfile, re, glob, numpy as np, manifold3d as mf
bad = 0
for f in [g for a in sys.argv[1:] for g in glob.glob(a)]:
    z = zipfile.ZipFile(f)
    for n in sorted(z.namelist()):
        if not n.startswith('3D/Objects/'): continue
        x = z.read(n).decode()
        V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', x), float)
        T = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', x), np.int64)
        problems = []
        collapsed = int(((T[:, 0] == T[:, 1]) | (T[:, 1] == T[:, 2]) | (T[:, 0] == T[:, 2])).sum())
        if collapsed: problems.append(f'{collapsed} collapsed triangles')
        E = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        _, n_dir = np.unique(E, axis=0, return_counts=True)
        _, n_und = np.unique(np.sort(E, 1), axis=0, return_counts=True)
        if (n_und != 2).any(): problems.append(f'{int((n_und != 2).sum())} non-manifold edges')
        if (n_dir > 1).any(): problems.append(f'{int((n_dir > 1).sum())} flipped edges')
        m = mf.Manifold(mf.Mesh(V.astype(np.float32), T.astype(np.uint32)))
        if m.status() != mf.Error.NoError:
            problems.append(f'not a closed solid ({m.status().name})'); vol, shells = 0.0, []
        else:
            vol = m.volume(); shells = m.decompose()
            if vol <= 0: problems.append('inside out')
            extra = [c for c in shells if c.volume() <= 1.0]
            if extra: problems.append(f'{len(extra)} stray shell(s) (slivers or inside out)')
        bad += bool(problems)
        print(f'{f.split(chr(92))[-1].split("/")[-1]:32s} {n.split("/")[-1]:18s} {"BAD" if problems else "ok "} '
              f'{vol/1000:6.1f} cm3  {len(shells)} solid(s)  size {np.ptp(V, 0).round(0)}'
              + (('  - ' + '; '.join(problems)) if problems else ''))
print('all valid' if not bad else f'{bad} invalid meshes')
sys.exit(1 if bad else 0)
