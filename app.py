"""HAkit - local web app for designing Honda Acty HA3/HA4 fender flares and a front bumper lip,
and turning them into print-ready Bambu Studio 3MF files.

    python app.py            start it and open it in your browser
    python app.py --no-open  start it without opening a browser
    python app.py --port N   use another port (default 8765, or the next free one)

Everything runs on your own computer: the page talks only to this little server, which runs the generator
(source/make_flare.py) and writes the 3MF files into the 3mf folder.
"""
import json, os, socket, struct, subprocess, sys, tempfile, threading, time, uuid, webbrowser, base64, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'source')
WEB = os.path.join(HERE, 'web')
OUT_DIR = os.path.join(HERE, '3mf')
DOCS = os.path.join(HERE, 'docs')
SCRIPT = os.path.join(SRC, 'make_flare.py')
SAVED = os.path.join(SRC, 'settings.json')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
VERSION = '1.0.0'

try:
    import numpy as np
except ImportError:
    sys.exit('numpy is missing - run:  python -m pip install -r requirements.txt')

# ---------------------------------------------------------------------------------------------------------
# The controls shown in the app. One list, used for the sidebar, the defaults and the range checks.
# kind: slider (min, max, step), choice (options), toggle
# ---------------------------------------------------------------------------------------------------------
GROUPS = [
    {'id': 'wheels', 'title': 'Wheels & tyres', 'icon': 'wheel', 'note': 'Stock is 145R12 on 12 x 3.5 ET40. '
     'Shown on the truck and checked against the flares; the rear flare keeps clear of the tyre.', 'controls': [
        dict(name='TYRE_W', label='Tyre width', unit='mm', kind='slider', default=145.0, min=125, max=235, step=5,
             help='Section width - the 145 in 145/80R12.'),
        dict(name='TYRE_AR', label='Aspect ratio', unit='%', kind='slider', default=80.0, min=40, max=95, step=5,
             help='Sidewall height as % of width - the 80 in 145/80R12 (an "R12" truck tyre with no ratio is ~80).'),
        dict(name='RIM_D', label='Wheel diameter', unit='in', kind='slider', default=12.0, min=12, max=17, step=1,
             help='Rim size - the 12 in 145/80R12.'),
        dict(name='RIM_W', label='Wheel width', unit='in', kind='slider', default=3.5, min=3.5, max=8, step=0.5,
             help='Rim width (the 3.5 in 12 x 3.5J). Wider rims spread the tyre ~0.4 in per inch.'),
        dict(name='RIM_ET', label='Offset (ET)', unit='mm', kind='slider', default=40.0, min=-30, max=50, step=1,
             help='Lower offset puts the wheel further out. Stock is +40.'),
        dict(name='SPACER', label='Wheel spacers', unit='mm', kind='slider', default=0.0, min=0, max=50, step=1,
             help='Spacer thickness per wheel - pushes the wheel out by this much.'),
        dict(name='LIFT_F', label='Front ride height', unit='mm', kind='slider', default=0.0, min=-40, max=120, step=1,
             help='How much higher your body sits on the front wheels than the scanned truck (+ = more room above the '
                  'tyre). Measure the gap from the top of the tyre to the arch on your truck and match "Room above, front".'),
        dict(name='LIFT_R', label='Rear ride height', unit='mm', kind='slider', default=0.0, min=-40, max=120, step=1,
             help='The same at the back. The scanned truck sits low at the rear; 4WD trucks sit higher. Measure from the '
                  'top of the rear tyre to the metal edge above it and match "Room above, rear".'),
    ]},
    {'id': 'profile', 'title': 'Profile', 'icon': 'profile', 'note': 'The cross-section shared by the front flares, '
     'rear flares and bumper lip. Drag the handles in the cross-section to shape the face.', 'controls': [
        dict(name='FLARE_OUT', label='Stands out', unit='mm', kind='slider', default=45.0, min=20, max=100, step=1,
             help='How far the flares and lip stand off the body.'),
        dict(name='END_ROUND', label='Taper the ends', unit='mm', kind='slider', default=100.0, min=0, max=200, step=5,
             help='Where the rear legs and the back of each front flare are cut off, the lip tapers in towards the '
                  'body in a straight line over this length. 0 = a square corner.'),
        dict(name='LEAN_IN', label='Lean in lower down', unit='°', kind='slider', default=5.0, min=0, max=15, step=0.5,
             help='Seen from the front, the flares\' outer edge leans in towards the body lower down, by this angle '
                  'from vertical. They stand out the full amount at the top. 0 = straight up and down.'),
        dict(name='FACE_ANGLE', label='Face angle', unit='°', kind='slider', default=35.0, min=15, max=70, step=1,
             help='Slope of the outer face, measured out from the body side.'),
        dict(name='FACE_C1', label='Curve near body', unit='mm', kind='slider', default=0.0, min=-20, max=30, step=0.5,
             help='How the face bows near the body: + fuller, - dished.'),
        dict(name='FACE_C2', label='Curve near lip', unit='mm', kind='slider', default=0.0, min=-20, max=30, step=0.5,
             help='How the face bows near the lip: + fuller, - dished.'),
        dict(name='REACH_IN', label='Lip overhang', unit='mm', kind='slider', default=10.0, min=5, max=30, step=1,
             help='How far the rounded lip hangs past the edge of the body (into the wheel opening, or below the bumper).'),
        dict(name='THK', label='Wall thickness', unit='mm', kind='slider', default=3.0, min=2, max=6, step=0.5,
             help='Plastic thickness of the shell.'),
    ]},
    {'id': 'front', 'title': 'Front flares', 'icon': 'front', 'note': 'Flares round the front wheel openings, '
     "shaped by the Profile card above. The ends narrow like the rear flare's legs and end square and closed.", 'controls': [
        dict(name='FRONT', label='Front flares', kind='toggle', default=1, help='Make the front flares.'),
    ]},
    {'id': 'rear', 'title': 'Rear flares', 'icon': 'rear', 'controls': [
        dict(name='REAR', label='Rear flares', kind='toggle', default=1, help='Make the rear flares too.'),
        dict(name='R_TOP_DROP', label='Top run hangs down', unit='mm', kind='slider', default=40.0, min=0, max=60, step=1,
             help='How far the top of the rear flare hangs below the top edge of the wheel opening. More looks as tall as '
                  'the front flare (it stops there); less leaves more room over tyres that sit out past the flare - '
                  'watch "Under rear flare" in Wheels & tyres.'),
        dict(name='R_FOLD_CLEAR', label='Gap under folded-flat side', unit='mm', kind='slider', default=8.0, min=3, max=25, step=1,
             help='Clearance below a bed side folded out flat. Along the top the face gets steeper to stay under it.'),
        dict(name='R_LEG_ANGLE', label='Leg angle', unit='°', kind='slider', default=25.0, min=0, max=40, step=1,
             help='Lean of the legs from vertical. 25 follows the metal strips beside the wheel.'),
        dict(name='R_CORNER', label='Corner radius', unit='mm', kind='slider', default=60.0, min=20, max=100, step=1,
             help='Roundness where the top meets the legs.'),
    ]},
    {'id': 'lip', 'title': 'Bumper lip', 'icon': 'lip', 'note': 'An under-lip below the front bumper with the same profile. '
     'It runs level under the door to the wheel arch, where it rounds up into the front flare.', 'controls': [
        dict(name='FRONT_LIP', label='Bumper lip', kind='toggle', default=1,
             help='Add the under-lip. Off: the front flares end at the bottom of the arch instead.'),
        dict(name='SEAM_GAP', label='Gap under the door', unit='mm', kind='slider', default=3.0, min=1.5, max=8, step=0.5,
             help='The top of the lip stays this far below the bottom of the door, so the door never touches it. '
                  'The front flare is split level with the bottom of the door, with the same gap.'),
        dict(name='LIP_TAB', label='Mounting tab', unit='mm', kind='slider', default=30.0, min=20, max=45, step=1,
             help='How far the tab on top of the lip reaches in under the bumper. Clips go up through it into the bumper.'),
        dict(name='SILL_TAB', label='Tab under the door', unit='mm', kind='slider', default=40.0, min=20, max=80, step=1,
             help='Under the door the lip has its own level tab, reaching in under the cab. Clips go up through it '
                  'into the underside of the cab sill. It sits below the door, so the door still swings clear.'),
        dict(name='F_CORNER', label='Lip corner radius', unit='mm', kind='slider', default=60.0, min=40, max=120, step=1,
             help='Roundness where the front of the wheel arch turns forward into the lip.'),
    ]},
    {'id': 'visor', 'title': 'Roof visor', 'icon': 'visor', 'note': 'A thin shelf along the front edge of the roof, out '
     'over the top of the windscreen, with a leg at each end down onto the A-pillar. Printed in pieces standing on end '
     '(no supports), joined by keyed sleeves; mounts with tape on the roof and on the A-pillars.', 'controls': [
        dict(name='VISOR', label='Roof visor', kind='toggle', default=1, help='Add the roof visor.'),
        dict(name='VISOR_OUT', label='Reaches forward', unit='mm', kind='slider', default=130.0, min=60, max=200, step=5,
             help="How far it reaches out past the roof's front edge, over the top of the windscreen."),
        dict(name='VISOR_DEPTH', label='Front to back', unit='mm', kind='slider', default=300.0, min=200, max=400, step=10,
             help='Its depth from the front edge to the back edge. More depth puts more of it on the roof '
                  '(the back part sits on the roof, taped down).'),
        dict(name='VISOR_SLOPE', label='Slope', unit='°', kind='slider', default=12.0, min=0, max=25, step=1,
             help='How much it slopes down towards the front. It sits on the roof where the roof has this slope, so a '
                  'steeper slope sits it further forward and lower, closer to the roof line.'),
        dict(name='VISOR_KICK', label='Front kick', unit='°', kind='slider', default=16.0, min=0, max=30, step=1,
             help='How much the front edge turns up, over its last 90 mm.'),
        dict(name='VISOR_THK', label='Thickness', unit='mm', kind='slider', default=14.0, min=10, max=24, step=1,
             help='How thick the shelf is. It is hollow inside, with 3 mm skins.'),
        dict(name='VISOR_NOSE_T', label='Front edge thickness', unit='mm', kind='slider', default=34.0, min=14, max=50, step=1,
             help='How deep the front edge is: the band you see from the front. The underside drops from the roof\'s '
                  'edge to a thick, rounded front edge. Set it to the same as Thickness for a thin, flat shelf. Thicker '
                  'and deeper visors may not fit standing on the print plate.'),
        dict(name='VISOR_END_ANG', label='End angle', unit='°', kind='slider', default=30.0, min=0, max=50, step=1,
             help='Seen from above, the ends angle back and inwards from the front corners, so the back edge is '
                  'shorter than the front. 0 = square ends.'),
        dict(name='VISOR_CORNER', label='Corner radius', unit='mm', kind='slider', default=80.0, min=10, max=150, step=5,
             help='Roundness of the front corners, seen from above.'),
        dict(name='VISOR_POINT', label='Point in the middle', unit='mm', kind='slider', default=10.0, min=0, max=60, step=1,
             help='How much further forward the middle of the front edge reaches than its ends: a shallow point, seen '
                  'from above. 0 = straight across.'),
        dict(name='VISOR_FLUTES', label='Ribs on top', kind='toggle', default=1,
             help="The roof's own ribs carried on over the top of the visor, fading out towards the front, like the "
                  'Hello Special.'),
        dict(name='VISOR_ANTENNA', label='Antenna slot', kind='toggle', default=1,
             help="A slot round the antenna on the driver's (right-hand) A-pillar, through that end of the visor."),
    ]},
    {'id': 'mount', 'title': 'Mounting', 'icon': 'mount', 'controls': [
        dict(name='CLIP_SPACING', label='Clip spacing', unit='mm', kind='slider', default=70.0, min=0, max=400, step=10,
             help='Push-in trim clips through the hidden mounting foot, plus tape. They are spread evenly along each '
                  'mounted piece (the front flare cab part and door part, the rear flare, the lip), not per printed '
                  'piece, about this far apart. 0 = tape only.'),
        dict(name='MOUNT_TAB', label='Mounting tab length', unit='mm', kind='slider', default=40.0, min=20, max=55, step=1,
             help='How wide the hidden tab under each flare is, from the edge of the face in towards the wheel opening. '
                  'The clips go through it; a longer tab gives more tape area. It never reaches past the edge of the body.'),
        dict(name='HOLE_D', label='Hole size', unit='mm', kind='slider', default=6.5, min=3, max=12, step=0.5,
             help='6.5 suits common push-in trim clips.'),
    ]},
    {'id': 'print', 'title': 'Print', 'icon': 'print', 'controls': [
        dict(name='PRINTER', label='Printer', kind='choice', default=0,
             options=[{'value': 0, 'label': 'P2S'}, {'value': 1, 'label': 'H2C'}, {'value': 2, 'label': 'H3C'}],
             help="Pieces are split and laid out to fit this printer's plate (Bambu Lab)."),
        dict(name='MATERIAL', label='Filament', kind='choice', default=0,
             options=[{'value': 0, 'label': 'PETG HF'}, {'value': 1, 'label': 'ASA'}],
             help='Print settings are filled in for this filament. ASA handles sun and heat best.'),
        dict(name='SOLID', label='Filled pieces', kind='toggle', default=1,
             help='Fill the inside of each flare piece down to the body line. The slicer prints it as sparse infill, '
                  'so the pieces lie flat on their backs and need next to no supports. Clips get a pocket each, '
                  'reached from under the lip. Off = open shells, which need supports inside.'),
        dict(name='JOINT_LEN', label='Joint length', unit='mm', kind='slider', default=20.0, min=0, max=30, step=1,
             help='Where a flare is split into printed pieces, they key together over this length so they hold still '
                  'while the glue sets. Filled pieces: a dovetail tongue on the back slides into a slot in the next '
                  'piece. Open shells: a sleeve slides inside the next, with bumps that click into dimples. '
                  'Hidden against the body. 0 = plain butt joints.'),
        dict(name='SHOW_SEAMS', label='Show seams', kind='toggle', default=0,
             help='Draw a line in the 3D view wherever two printed pieces join, so you can see where the joints '
                  'fall. Only changes the view, not the parts.'),
        dict(name='WHEEL_FL', label='Front left', kind='toggle', default=1, help='Make the 3MF for this flare.'),
        dict(name='WHEEL_FR', label='Front right', kind='toggle', default=1, help='Make the 3MF for this flare.'),
        dict(name='WHEEL_RL', label='Rear left', kind='toggle', default=1, help='Make the 3MF for this flare.'),
        dict(name='WHEEL_RR', label='Rear right', kind='toggle', default=1, help='Make the 3MF for this flare.'),
        dict(name='WHEEL_LIP', label='Bumper lip', kind='toggle', default=1, help='Make the 3MF for the bumper lip (both halves).'),
        dict(name='WHEEL_VISOR', label='Roof visor', kind='toggle', default=1, help='Make the 3MF for the roof visor.'),
    ]},
]
HIDDEN = {'FACE_U1': 0.333, 'FACE_U2': 0.667}      # where the curve handles sit along the face (set by dragging)
CONTROLS = {c['name']: c for g in GROUPS for c in g['controls']}
DEFAULTS = {n: c['default'] for n, c in CONTROLS.items()}
DEFAULTS.update(HIDDEN)


def clean(values):
    """Known settings only, numbers only, inside their ranges."""
    out = dict(DEFAULTS)
    for k, v in (values or {}).items():
        if k not in DEFAULTS:
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        c = CONTROLS.get(k)
        if c and c['kind'] == 'slider':
            v = min(max(v, c['min']), c['max'])
        elif c and c['kind'] in ('toggle', 'choice'):
            v = int(round(v))
        elif k in HIDDEN:
            v = min(max(v, 0.05), 0.95)
        out[k] = v
    return out


def load_saved():
    try:
        with open(SAVED, encoding='utf-8') as f:
            return clean(json.load(f))
    except Exception:
        return dict(DEFAULTS)


def save_settings(values):
    with open(SAVED, 'w', encoding='utf-8') as f:
        json.dump(clean(values), f, indent=2)


def gen_args(values):
    a = []
    for k, v in clean(values).items():
        a += ['--set', f'{k}={v:g}']
    return a


def error_text(stderr, stdout=''):
    """The generator stops with a plain sentence when something is not possible - show just that."""
    lines = [l.strip() for l in (stderr or '').strip().splitlines() if l.strip()]
    if not lines:
        lines = [l.strip() for l in (stdout or '').strip().splitlines() if l.strip()][-1:]
    if not lines:
        return 'The generator stopped without saying why.'
    last = lines[-1]
    for p in ('SystemExit: ', 'RuntimeError: ', 'ValueError: ', 'Exception: '):
        last = last.replace(p, '')
    return last


# ---------------------------------------------------------------------------------------------------------
# Running the generator. A newer preview request replaces an older one that is still running.
# ---------------------------------------------------------------------------------------------------------
_running = {}
_run_lock = threading.Lock()


def run_generator(kind, args, timeout=600):
    cmd = [sys.executable, SCRIPT] + args
    p = subprocess.Popen(cmd, cwd=SRC, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         creationflags=NO_WINDOW)
    with _run_lock:
        old = _running.get(kind)
        _running[kind] = p
    if old and old.poll() is None:
        try:
            old.kill()
        except Exception:
            pass
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        return None, 'Timed out', True
    with _run_lock:
        superseded = _running.get(kind) is not p
    return (out, err, superseded) if p.returncode == 0 else (None, error_text(err, out), superseded)


def preview(values):
    out, err, superseded = run_generator('preview', [tempfile.gettempdir(), '--profile-only'] + gen_args(values), timeout=120)
    if superseded:
        return {'superseded': True}
    if out is None:
        return {'error': err}
    try:
        return {'data': json.loads(out.strip().splitlines()[-1])}
    except Exception:
        return {'error': 'Could not read the preview.'}


def mesh(values):
    """Flare shapes for the 3D view, packed as: u32 header length, JSON header, float32 triangle arrays."""
    fd, path = tempfile.mkstemp(suffix='.npz', prefix='acty_mesh_')
    os.close(fd)
    try:
        out, err, superseded = run_generator('mesh', [os.path.dirname(path), '--mesh', path] + gen_args(values), timeout=300)
        if superseded:
            return None, 'superseded'
        if out is None:
            return None, err
        z = np.load(path)
        parts, blobs, off = [], [], 0
        for k in ('front', 'rear', 'lip', 'visor', 'one_visor_r', 'one_visor_l', 'seams'):
            if k in z.files:
                a = np.ascontiguousarray(z[k].reshape(-1), np.float32)
                parts.append({'name': k, 'offset': off, 'count': int(a.size)})
                blobs.append(a.tobytes()); off += a.nbytes
        head = json.dumps({'parts': parts}).encode()
        pad = (4 - (len(head) % 4)) % 4
        head += b' ' * pad
        return struct.pack('<I', len(head)) + head + b''.join(blobs), None
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


_body_cache = None


def body_bin():
    """The scanned truck as an indexed mesh: u32 vertex count, u32 index count, float32 xyz, uint32 indices."""
    global _body_cache
    if _body_cache is None:
        cache = os.path.join(tempfile.gettempdir(), f'acty_body_{os.path.getmtime(os.path.join(SRC, "body.npy")):.0f}.bin')
        if os.path.exists(cache):
            _body_cache = open(cache, 'rb').read()
        else:
            T = np.load(os.path.join(SRC, 'body.npy')).reshape(-1, 3)
            V, idx = np.unique(T.round(2), axis=0, return_inverse=True)
            V = V.astype(np.float32); idx = idx.reshape(-1).astype(np.uint32)
            _body_cache = struct.pack('<II', len(V), len(idx)) + V.tobytes() + idx.tobytes()
            try:
                open(cache, 'wb').write(_body_cache)
            except Exception:
                pass
    return _body_cache


# ---------------------------------------------------------------------------------------------------------
# Generating the 3MFs runs as a background job; the page polls it for progress.
# ---------------------------------------------------------------------------------------------------------
class Job:
    def __init__(self, values):
        self.id = uuid.uuid4().hex[:8]
        self.log, self.done, self.ok, self.error = [], False, False, None
        self.started = time.time()
        self.proc = None
        threading.Thread(target=self.run, args=(values,), daemon=True).start()

    def run(self, values):
        try:
            self.proc = subprocess.Popen([sys.executable, '-u', SCRIPT, HERE] + gen_args(values), cwd=SRC,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                         creationflags=NO_WINDOW, bufsize=1)
            for line in self.proc.stdout:
                self.log.append(line.rstrip())
            self.proc.wait()
            self.ok = self.proc.returncode == 0
            if not self.ok:
                self.error = error_text('\n'.join(self.log))
        except Exception as e:
            self.error = str(e)
        self.done = True

    def state(self, since=0):
        return {'id': self.id, 'done': self.done, 'ok': self.ok, 'error': self.error,
                'log': self.log[since:], 'next': len(self.log), 'elapsed': round(time.time() - self.started, 1)}


JOB = None


def list_files():
    out = []
    if os.path.isdir(OUT_DIR):
        for n in sorted(os.listdir(OUT_DIR)):
            if n.lower().endswith('.3mf'):
                p = os.path.join(OUT_DIR, n)
                out.append({'name': n, 'size': os.path.getsize(p), 'mtime': os.path.getmtime(p)})
    return out


def open_path(path):
    if sys.platform.startswith('win'):
        os.startfile(path)                                          # noqa (Windows only)
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', path])
    else:
        subprocess.Popen(['xdg-open', path])


# ---------------------------------------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------------------------------------
TYPES = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json', '.ico': 'image/x-icon',
         '.woff2': 'font/woff2'}


class Handler(BaseHTTPRequestHandler):
    server_version = 'HAkit/' + VERSION

    def log_message(self, fmt, *args):            # keep the console quiet except for errors
        if args and str(args[1])[:1] in '45':
            sys.stderr.write('%s %s\n' % (self.address_string(), fmt % args))

    def send(self, code, body, ctype='application/json', extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n > 20_000_000:
            raise ValueError('too large')
        raw = self.rfile.read(n) if n else b'{}'
        return json.loads(raw or b'{}')

    def local_only(self):
        host = (self.headers.get('Host') or '').split(':')[0]
        return host in ('127.0.0.1', 'localhost', '[::1]')

    def do_GET(self):
        if not self.local_only():
            return self.send(403, {'error': 'local use only'})
        path = unquote(urlparse(self.path).path)
        if path == '/api/schema':
            return self.send(200, {'groups': GROUPS, 'defaults': DEFAULTS, 'hidden': HIDDEN, 'saved': load_saved(),
                                   'version': VERSION})
        if path == '/api/body':
            return self.send(200, body_bin(), 'application/octet-stream')
        if path == '/api/files':
            return self.send(200, {'files': list_files(), 'folder': OUT_DIR})
        if path == '/api/job':
            q = urlparse(self.path).query
            since = int(dict(p.split('=') for p in q.split('&') if '=' in p).get('since', 0)) if q else 0
            return self.send(200, JOB.state(since) if JOB else {'id': None})
        if path.startswith('/3mf/'):
            name = os.path.basename(path[5:])
            p = os.path.join(OUT_DIR, name)
            if name.lower().endswith('.3mf') and os.path.isfile(p):
                return self.send(200, open(p, 'rb').read(), 'model/3mf',
                                 {'Content-Disposition': f'attachment; filename="{name}"'})
            return self.send(404, {'error': 'not found'})
        # static files
        rel = 'index.html' if path in ('/', '') else path.lstrip('/')
        full = os.path.normpath(os.path.join(WEB, rel))
        if not full.startswith(os.path.normpath(WEB)) or not os.path.isfile(full):
            return self.send(404, 'Not found', 'text/plain')
        ext = os.path.splitext(full)[1].lower()
        return self.send(200, open(full, 'rb').read(), TYPES.get(ext, 'application/octet-stream'))

    def do_POST(self):
        global JOB
        if not self.local_only():
            return self.send(403, {'error': 'local use only'})
        path = urlparse(self.path).path
        try:
            req = self.body()
        except Exception:
            return self.send(400, {'error': 'bad request'})
        values = req.get('values') or {}
        if path == '/api/preview':
            return self.send(200, preview(values))
        if path == '/api/mesh':
            data, err = mesh(values)
            if data is None:
                return self.send(200 if err == 'superseded' else 422, {'error': err, 'superseded': err == 'superseded'})
            return self.send(200, data, 'application/octet-stream')
        if path == '/api/save':
            save_settings(values)
            return self.send(200, {'ok': True})
        if path == '/api/generate':
            if JOB and not JOB.done:
                return self.send(409, {'error': 'Already making the files'})
            save_settings(values)
            JOB = Job(values)
            return self.send(200, JOB.state())
        if path == '/api/cancel':
            if JOB and not JOB.done and JOB.proc:
                JOB.proc.kill()
            return self.send(200, {'ok': True})
        if path == '/api/open':
            target = req.get('file')
            p = os.path.join(OUT_DIR, os.path.basename(target)) if target else OUT_DIR
            os.makedirs(OUT_DIR, exist_ok=True)
            if os.path.exists(p):
                try:
                    open_path(p)
                    return self.send(200, {'ok': True})
                except Exception as e:
                    return self.send(500, {'error': str(e)})
            return self.send(404, {'error': 'not found'})
        if path == '/api/save-image':                   # used to make the README screenshots
            name = re.sub(r'[^a-z0-9_-]', '', str(req.get('name', 'shot')).lower())[:40] or 'shot'
            data = str(req.get('data', ''))
            if not data.startswith('data:image/png;base64,'):
                return self.send(400, {'error': 'png only'})
            os.makedirs(DOCS, exist_ok=True)
            with open(os.path.join(DOCS, name + '.png'), 'wb') as f:
                f.write(base64.b64decode(data.split(',', 1)[1]))
            return self.send(200, {'ok': True})
        return self.send(404, {'error': 'unknown'})


def free_port(start):
    for p in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', p))
                return p
            except OSError:
                continue
    raise SystemExit('No free port found')


def main():
    args = sys.argv[1:]
    port = int(args[args.index('--port') + 1]) if '--port' in args else free_port(8765)
    srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    url = f'http://localhost:{port}/'
    print(f'HAkit {VERSION} is running at {url}')
    print('Leave this window open while you use it; close it (or press Ctrl+C) to stop.')
    threading.Thread(target=body_bin, daemon=True).start()          # get the truck ready while the page loads
    if '--no-open' not in args:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
