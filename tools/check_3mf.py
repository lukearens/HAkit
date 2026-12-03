"""Check every mesh in the given 3MF files is a valid closed solid (needs manifold3d)."""
import sys, zipfile, re, glob, numpy as np, manifold3d as mf
bad = 0
for f in [g for a in sys.argv[1:] for g in glob.glob(a)]:
    z = zipfile.ZipFile(f)
    names = {}
    cfg = z.read('Metadata/model_settings.config').decode() if 'Metadata/model_settings.config' in z.namelist() else ''
    for n in sorted(z.namelist()):
        if not n.startswith('3D/Objects/'): continue
        x = z.read(n).decode()
        V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', x), float)
        T = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', x), np.uint32)
        m = mf.Manifold(mf.Mesh(V.astype(np.float32), T))
        ok = m.status() == mf.Error.NoError and m.volume() > 0
        bad += not ok
        print(f'{f.split(chr(92))[-1].split("/")[-1]:32s} {n.split("/")[-1]:18s} {"ok " if ok else "BAD"} genus {m.genus():2d}  '
              f'{m.volume()/1000:6.1f} cm3  size {np.ptp(V, 0).round(0)}')
print('all valid' if not bad else f'{bad} invalid meshes')
sys.exit(1 if bad else 0)
