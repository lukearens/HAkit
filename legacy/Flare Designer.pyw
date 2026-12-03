"""Flare Designer - window for adjusting the Acty HA3/HA4 flares and generating print-ready 3MF files.
Double-click "Flare Designer.bat" to open it. Settings are remembered in source/settings.json."""
import json, math, os, queue, subprocess, sys, tempfile, threading
import numpy as np
import tkinter as tk
from tkinter import ttk, messagebox
try:
    from PIL import Image, ImageTk
except Exception:
    Image = None

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the project folder (this file lives in legacy/)
SRC = os.path.join(HERE, 'source')
sys.path.insert(0, SRC)
import face_shape  # noqa: E402  (shared with the generator: the outer face and its handles)
import clay  # noqa: E402  (3/4 clay render, used only if the graphics card can't be)
try:
    import view3d  # noqa: E402  (3/4 view drawn by the graphics card)
except Exception:
    view3d = None

SCRIPT = os.path.join(SRC, 'make_flare.py')
SAVED = os.path.join(SRC, 'settings.json')
PY = os.path.join(os.path.dirname(sys.executable), 'python.exe')
if not os.path.exists(PY):
    PY = sys.executable
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

# rows: ('slider', name, label, hint, default, min, max, step)
#       ('choice', name, label, hint, default, [(value, text, enabled)...])
#       ('check',  name, label, hint, default)
TABS = {
    'Shared': [
        ('slider', 'FLARE_OUT', 'Sticks out from body', 'How far front and rear flares stand off the body side (mm)', 45.0, 20, 100, 1),
        ('slider', 'FACE_ANGLE', 'Face angle', 'Slope of the outer face, out from the body side (degrees)', 35.0, 15, 70, 1),
        ('slider', 'FACE_C1', 'Curve near body', 'How the face bows near the body: + fuller, - dished (mm).', 0.0, -20, 30, 0.5),
        ('slider', 'FACE_C2', 'Curve near lip', 'How the face bows near the lip: + fuller, - dished (mm).', 0.0, -20, 30, 0.5),
        ('slider', 'REACH_IN', 'Lip overhang', 'How far the lip hangs into the wheel opening (mm)', 10.0, 5, 30, 1),
        ('choice', 'MOUNT', 'Mounting style', 'Hidden = mounting foot on the body side with push-in trim clips + tape. '
         'Pocket = bolts through recessed pockets with washer seats',
         1, [(1, 'Hidden (OE style)', True), (0, 'Bolt-on (pocket style)', True)]),
        ('slider', 'HOLES_PER_SEG', 'Fixings per piece', 'Trim clips or bolt pockets per printed piece (0 = tape only)', 2, 0, 4, 1),
        ('slider', 'THK', 'Wall thickness', 'Plastic thickness (mm)', 3.0, 2, 6, 0.5),
        ('slider', 'HOLE_D', 'Hole size', 'Clip or bolt hole. 6.5 suits common push-in trim clips and M6 bolts (mm)', 6.5, 3, 12, 0.5),
        ('slider', 'TAPER_LEN', 'End taper length (mm)', 'How far along the arch each end takes to fade into the body (0 = square ends)', 70.0, 0, 150, 5),
        ('slider', 'TAPER_SMOOTH', 'End taper smoothness', 'How gently each end fades in: 0 = straight ramp, 50 = smooth, 100 = extra gentle', 50, 0, 100, 5),
    ],
    'Front': [
        ('slider', 'END_ABOVE_EDGE', 'Ends above body edge', 'Where each end stops, above the bottom edge of the body panel (mm)', 0.0, 0, 80, 1),
    ],
    'Rear': [
        ('slider', 'R_FOLD_CLEAR', 'Gap under folded-flat side', 'Clearance below a bed side folded out flat (mm)', 8.0, 3, 25, 1),
        ('slider', 'R_LEG_ANGLE', 'Leg angle', 'Lean of the legs from vertical. 24 follows the panel edges beside the wheel (degrees)', 24.0, 0, 40, 1),
        ('slider', 'R_CORNER', 'Corner radius', 'Roundness where the top meets the legs (mm)', 60.0, 20, 100, 1),
    ],
    'Print': [
        ('choice', 'PRINTER', 'Printer', "Pieces are split and laid out to fit this printer's plate",
         0, [(0, 'P2S', True), (1, 'H2C', True), (2, 'H3C', True)]),
        ('check', 'WHEEL_FL', 'Front left', 'Make a 3MF for this wheel', 1),
        ('check', 'WHEEL_FR', 'Front right', 'Make a 3MF for this wheel', 1),
        ('check', 'WHEEL_RL', 'Rear left', 'Make a 3MF for this wheel', 1),
        ('check', 'WHEEL_RR', 'Rear right', 'Make a 3MF for this wheel', 1),
    ],
}
HIDDEN = {'FACE_U1': 0.333, 'FACE_U2': 0.667}      # where the curve handles sit along the face (set by dragging)
DEFAULTS = {row[1]: row[4] for rows in TABS.values() for row in rows}
DEFAULTS.update(HIDDEN)
RANGES = {row[1]: (row[5], row[6]) for rows in TABS.values() for row in rows if row[0] == 'slider'}
RANGES.update({k: (0.05, 0.95) for k in HIDDEN})
WHEELS = ('WHEEL_FL', 'WHEEL_FR', 'WHEEL_RL', 'WHEEL_RR')
HANDLE_R = 6
BODY_RGB = (0.80, 0.81, 0.83)        # 3/4 view clay colours
FLARE_RGB = (0.86, 0.66, 0.48)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Acty Flare Designer')
        self.minsize(1100, 720)
        self.vars, self.labels, self.meta = {}, {}, {}
        self.q = queue.Queue()
        self.after(100, self.poll)
        self._preview_job = None
        self._preview_busy = False
        self.data, self.err = None, None
        self._truck = None
        self.view = tk.StringVar(value='side')     # lower panel: 'side' or '3q'
        self.mesh, self._bodies, self._clay = None, {}, None
        self.cam_default = [35.0, 18.0, 1.0]       # 3/4 from the front corner: degrees round, degrees up, zoom
        self.cam = list(self.cam_default)
        self._rot = None
        self._rot_pending = False
        self._xf = None          # current cross-section transform (for dragging handles)
        self._drag = None
        self._handles = {}
        saved = self.load_saved()

        left = ttk.Frame(self, padding=10)
        left.grid(row=0, column=0, sticky='ns')
        right = ttk.Frame(self, padding=(0, 10, 10, 10))
        right.grid(row=0, column=1, sticky='nsew')
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self.nb = ttk.Notebook(left)
        self.nb.grid(row=0, column=0, sticky='nsew')
        for tab, rows in TABS.items():
            frame = ttk.Frame(self.nb, padding=10)
            self.nb.add(frame, text=f'  {tab}  ')
            r = 0
            for row in rows:
                kind, name, label, hint, default = row[:5]
                ttk.Label(frame, text=label, font=('Segoe UI', 10, 'bold')).grid(row=r, column=0, sticky='w')
                if kind == 'slider':
                    lo, hi, step = row[5:]
                    is_int = isinstance(default, int)
                    v0 = min(max(float(saved.get(name, default)), lo), hi)
                    var = tk.DoubleVar(value=v0)
                    self.meta[name] = (is_int, step)
                    val = ttk.Label(frame, width=6, anchor='e')
                    val.grid(row=r, column=2, sticky='e')
                    self.labels[name] = val
                    ttk.Scale(frame, from_=lo, to=hi, variable=var, length=220,
                              command=lambda _v, n=name: self.on_slide(n)).grid(row=r, column=1, padx=8, sticky='ew')
                elif kind == 'check':
                    var = tk.IntVar(value=int(saved.get(name, default)))
                    self.meta[name] = (True, 1)
                    ttk.Checkbutton(frame, variable=var, command=self.schedule_preview).grid(row=r, column=1, sticky='w', padx=8)
                else:
                    choices = row[5]
                    allowed = [c[0] for c in choices if c[2]]
                    v0 = int(saved.get(name, default))
                    var = tk.IntVar(value=v0 if v0 in allowed else default)
                    self.meta[name] = (True, 1)
                    box = ttk.Frame(frame)
                    box.grid(row=r, column=1, columnspan=2, sticky='w', padx=8)
                    for value, text, enabled in choices:
                        rb = ttk.Radiobutton(box, text=text, value=value, variable=var, command=self.schedule_preview)
                        if not enabled:
                            rb.state(['disabled'])
                        rb.pack(side='left', padx=(0, 10))
                self.vars[name] = var
                ttk.Label(frame, text=hint, foreground='#666', font=('Segoe UI', 8), wraplength=360).grid(
                    row=r + 1, column=0, columnspan=3, sticky='w', pady=(0, 5))
                if kind == 'slider':
                    self.on_slide(name, schedule=False)
                r += 2
            if tab == 'Shared':
                ttk.Label(frame, text='Tip: drag the handles in the cross-section to shape the face.',
                          foreground='#1d3f80', font=('Segoe UI', 8, 'italic')).grid(row=r, column=0, columnspan=3, sticky='w')
        for name, default in HIDDEN.items():
            self.vars[name] = tk.DoubleVar(value=min(max(float(saved.get(name, default)), 0.05), 0.95))
            self.meta[name] = (False, 0.001)
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.redraw())
        self.enforce(None)

        btns = ttk.Frame(left)
        btns.grid(row=1, column=0, sticky='ew', pady=(10, 0))
        self.build_btn = ttk.Button(btns, text='Generate 3MF files', command=self.build)
        self.build_btn.pack(side='left', fill='x', expand=True)
        ttk.Button(btns, text='Reset', command=self.reset).pack(side='left', padx=6)
        ttk.Button(btns, text='Open 3MF folder', command=self.open_3mf).pack(side='left')

        self.sec_title = ttk.Label(right, font=('Segoe UI', 10, 'bold'))
        self.sec_title.grid(row=0, column=0, sticky='w')
        self.sec = tk.Canvas(right, height=280, bg='white', highlightthickness=1, highlightbackground='#ccc')
        self.sec.grid(row=1, column=0, sticky='nsew', pady=(2, 8))
        hdr = ttk.Frame(right)
        hdr.grid(row=2, column=0, sticky='ew')
        self.side_title = ttk.Label(hdr, text='Side view - right-hand side, front of truck on the left',
                                    font=('Segoe UI', 10, 'bold'))
        self.side_title.pack(side='left')
        for val, txt in (('3q', '3/4 view'), ('side', 'Side view')):
            ttk.Radiobutton(hdr, text=txt, value=val, variable=self.view, command=self.view_changed).pack(side='right', padx=4)
        self.side = tk.Canvas(right, height=260, bg='white', highlightthickness=1, highlightbackground='#ccc')
        self.side.grid(row=3, column=0, sticky='nsew', pady=(2, 8))
        self.gl = None
        if view3d is not None:
            try:
                self.gl = view3d.ClayView(right, height=260)
                for w_ in (self.gl,):
                    w_.bind('<ButtonPress-1>', self.rot_press)
                    w_.bind('<B1-Motion>', self.rot_drag)
                    w_.bind('<ButtonRelease-1>', self.rot_release)
                    w_.bind('<Double-Button-1>', self.rot_reset)
                    w_.bind('<MouseWheel>', self.rot_zoom)
            except Exception:
                self.gl = None
        self.log = tk.Text(right, height=7, font=('Consolas', 9), state='disabled', bg='#f7f7f7')
        self.log.grid(row=4, column=0, sticky='nsew')
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        right.rowconfigure(3, weight=1)
        self.sec.bind('<Configure>', lambda e: self.redraw())
        self.side.bind('<Configure>', lambda e: self.redraw())
        self.side.bind('<ButtonPress-1>', self.rot_press)
        self.side.bind('<B1-Motion>', self.rot_drag)
        self.side.bind('<ButtonRelease-1>', self.rot_release)
        self.side.bind('<Double-Button-1>', self.rot_reset)
        self.side.bind('<MouseWheel>', self.rot_zoom)
        self.sec.bind('<Motion>', self.on_hover)
        self.sec.bind('<ButtonPress-1>', self.on_press)
        self.sec.bind('<B1-Motion>', self.on_drag)
        self.sec.bind('<ButtonRelease-1>', self.on_release)
        self.say('Shape the flares on the Shared tab (or drag the handles in the cross-section), then the Front and '
                 'Rear tabs. Pick printer and wheels on the Print tab, then click "Generate 3MF files".\n')
        self.schedule_preview()

    def poll(self):
        while not self.q.empty():
            self.q.get()()
        self.after(100, self.poll)

    # ---------- settings ----------
    def values(self):
        out = {}
        for name, var in self.vars.items():
            is_int, step = self.meta[name]
            v = round(var.get() / step) * step
            out[name] = int(round(v)) if is_int else round(v, 3)
        return out

    def set_value(self, name, v):
        lo, hi = RANGES[name]
        self.vars[name].set(min(max(v, lo), hi))
        if name in self.labels:
            self.on_slide(name, schedule=False)

    def enforce(self, changed):
        """Keep settings that depend on each other valid (nothing to tie together at the moment)."""
        return

    def on_slide(self, name, schedule=True):
        is_int, step = self.meta[name]
        v = round(self.vars[name].get() / step) * step
        self.labels[name].config(text=f'{int(round(v))}' if is_int else f'{v:g}')
        if schedule:
            self.enforce(name)
            if self._drag is None and self.data and name in ('FLARE_OUT', 'FACE_ANGLE', 'FACE_C1', 'FACE_C2', 'REACH_IN', 'THK'):
                self.redraw()          # handles follow the sliders straight away
            self.schedule_preview()

    def load_saved(self):
        try:
            with open(SAVED) as f:
                return json.load(f)
        except Exception:
            return {}

    def save(self):
        with open(SAVED, 'w') as f:
            json.dump(self.values(), f, indent=2)

    def reset(self):
        for name, var in self.vars.items():
            var.set(DEFAULTS[name])
            if name in self.labels:
                self.on_slide(name, schedule=False)
        self.schedule_preview()

    def args(self):
        a = []
        for k, v in self.values().items():
            a += ['--set', f'{k}={v}']
        return a

    # ---------- preview ----------
    def schedule_preview(self):
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(150, self.run_preview)

    def run_preview(self):
        if self._preview_busy or self._drag is not None:
            self.schedule_preview()
            return
        self._preview_busy = True
        for c in (self.sec, self.side):
            c.delete('busy')
            c.create_text(c.winfo_width() - 8, c.winfo_height() - 6, anchor='se', text='updating...',
                          fill='#888', font=('Segoe UI', 8, 'italic'), tags='busy')
        args = [PY, SCRIPT, '--profile-only'] + self.args()
        want_mesh = self.view.get() == '3q'
        mesh_file = os.path.join(tempfile.gettempdir(), 'acty_flare_view.npz')
        mesh_args = [PY, SCRIPT, '--mesh', mesh_file] + self.args()

        def work():
            try:
                p = subprocess.run(args, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=60)
                data = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
                err = None if data else (p.stderr.strip().splitlines() or ['Something went wrong'])[-1]
            except Exception as e:
                data, err = None, str(e)
            self.q.put(lambda: self.got_preview(data, err, final=not (want_mesh and data)))
            if want_mesh and data:
                mesh = None
                try:
                    p = subprocess.run(mesh_args, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=120)
                    if p.returncode == 0:
                        with np.load(mesh_file) as z:
                            mesh = {k: z[k] for k in z.files}
                except Exception:
                    mesh = None
                self.q.put(lambda: self.got_mesh(mesh))
        threading.Thread(target=work, daemon=True).start()

    def got_preview(self, data, err, final=True):
        if final:
            self._preview_busy = False
        if data:
            self.data = data
        self.err = err
        if self._drag is None:
            self.redraw()
        if not final:
            self.side.delete('busy')
            self.side.create_text(self.side.winfo_width() - 8, self.side.winfo_height() - 6, anchor='se',
                                  text='updating 3/4 view...', fill='#888', font=('Segoe UI', 8, 'italic'), tags='busy')

    def got_mesh(self, mesh):
        self._preview_busy = False
        if mesh:
            self.mesh = mesh
            self._clay = None
            if self.gl is not None:
                for k in ('front', 'rear'):
                    T = mesh.get(k)
                    M = None
                    if T is not None:
                        M = T.copy(); M[..., 0] *= -1          # the left-hand flare is a mirror image
                    self.gl.set_part(k + '_R', T, FLARE_RGB)
                    self.gl.set_part(k + '_L', M, FLARE_RGB)
        if self.view.get() == '3q' and self._drag is None:
            self.redraw()

    def current_tab(self):
        return self.nb.tab(self.nb.select(), 'text').strip()

    def redraw(self, section_only=False):
        self.sec.delete('all')
        if not section_only:
            self.side.delete('all')
        if self.data:
            if self.current_tab() == 'Rear' and 'rear_profile' in self.data:
                self.draw_rear_section()
            else:
                self.draw_front_section()
            if not section_only:
                self.draw_side()
        if self.err:     # keep the last good drawing and say what is wrong on top of it
            msg = self.err.replace('RuntimeError: ', '').replace('SystemExit: ', '')
            self.sec.create_rectangle(0, 0, self.sec.winfo_width(), 26, fill='#fde8e8', outline='')
            self.sec.create_text(8, 13, anchor='w', fill='#b00', font=('Segoe UI', 9), text='Not possible: ' + msg)

    # ---------- front cross-section with handles ----------
    def shape(self, v=None):
        v = v or self.values()
        return face_shape.outline(v['FLARE_OUT'], v['REACH_IN'], v['FACE_ANGLE'], v['THK'],
                                  u1=v['FACE_U1'], o1=v['FACE_C1'], u2=v['FACE_U2'], o2=v['FACE_C2'])

    def draw_front_section(self):
        d, v, c = self.data, self.values(), self.sec
        self.sec_title.config(text='Cross-section (front and rear share it)' + (' - drag the handles to shape the face' if self.current_tab() in ('Shared', 'Front') else ''))
        prof = d['front_profile']
        W, H = c.winfo_width(), c.winfo_height()
        live, sh = self.shape(v)
        front_tab = self.current_tab() == 'Front'
        foot = d.get('foot') if v['MOUNT'] == 1 and v['HOLES_PER_SEG'] > 0 and front_tab else None
        if self._drag is None or self._xf is None:
            ss = [p[0] for p in prof] + [p[0] for p in live]
            ws = [p[1] for p in prof] + [p[1] for p in live]
            smin, smax = min(ss + [-40]), max(ss + [70]) + 6
            wmin, wmax = -60, max(ws + [60]) + 8
            sc = min((W - 60) / (wmax - wmin + 30), (H - 70) / (smax - smin))
            self._xf = (30 - wmin * sc, 30 + smax * sc, sc, smin, smax, wmin, wmax)
        ox, oy, sc, smin, smax, wmin, wmax = self._xf
        X = lambda w: ox + w * sc
        Y = lambda s: oy - s * sc
        c.create_rectangle(X(wmin), Y(smax + 5), X(0), Y(0), fill='#d8dde6', outline='')
        c.create_text(X(wmin / 2), Y(smax / 2 + 5), text='body', fill='#556')
        c.create_line(X(wmin), Y(0), X(4), Y(0), fill='#556', dash=(3, 2))
        c.create_text(X(wmin) + 4, Y(0) - 8, anchor='w', text='arch edge', fill='#556', font=('Segoe UI', 8))
        c.create_text(X(wmin) + 4, Y(smin) + 4, anchor='w', text='wheel opening', fill='#889', font=('Segoe UI', 8))
        if self._drag is None:
            c.create_polygon(*[q for p in prof for q in (X(p[1]), Y(p[0]))], fill='#4a7bd0', outline='#1d3f80')
        else:     # live outline while dragging; the full section comes back when you let go
            c.create_polygon(*[q for p in live for q in (X(p[1]), Y(p[0]))], fill='#bcd0f2', outline='#1d3f80', width=2)
        if foot and self._drag is None:   # push-in trim clip through the mounting foot, into a hole in the body side
            s0, s1, thk, cs = foot
            r = v['HOLE_D'] / 2
            c.create_rectangle(X(0), Y(cs + r), X(thk), Y(cs - r), fill='white', outline='')
            c.create_rectangle(X(-14), Y(cs + r * 0.7), X(thk + 0.5), Y(cs - r * 0.7), fill='#f2b134', outline='#8a5a00')
            c.create_rectangle(X(thk), Y(cs + r * 1.7), X(thk + 2.5), Y(cs - r * 1.7), fill='#f2b134', outline='#8a5a00')
            c.create_line(X(0), Y(s1), X(0), Y(s0), fill='#c0392b', width=3)
            lx, ly = X(wmin) + 4, Y(smin) + 22
            c.create_line(X(-7), Y(cs - r), lx + 60, ly - 7, fill='#8a5a00')
            c.create_text(lx, ly, anchor='w', fill='#8a5a00', font=('Segoe UI', 8),
                          text='mounting foot on the body (red = tape) + push-in trim clip into a drilled hole')
        pk = d.get('pocket') if v['MOUNT'] == 0 and v['HOLES_PER_SEG'] > 0 and self._drag is None else None
        if pk:   # section through a bolt pocket
            c.create_polygon(*[q for p in pk['boss'] for q in (X(p[1]), Y(p[0]))], fill='#3f6cc0', outline='#1d3f80')
            c.create_polygon(*[q for p in pk['void'] for q in (X(p[1]), Y(p[0]))], fill='white', outline='#1d3f80')
            c.create_polygon(*[q for p in pk['hole'] for q in (X(p[1]), Y(p[0]))], fill='white', outline='#1d3f80')
            c.create_text(X(wmin) + 4, Y(smin) + 22, anchor='w', fill='#1d3f80', font=('Segoe UI', 8),
                          text='cut through a bolt pocket: tapered, rounded rim, washer seat')
        # handles: body end (face angle), two curve handles, lip (sticks out + overhang)
        if self.current_tab() not in ('Shared', 'Front'):
            self._handles = {}
            c.create_text(W - 10, 34, anchor='ne', fill='#333', font=('Segoe UI', 8),
                          text=f'face angle {v["FACE_ANGLE"]:g} deg\ncurve: {v["FACE_C1"]:+g} mm near body, '
                               f'{v["FACE_C2"]:+g} mm near lip\n(drag the handles on the Shared or Front tab)')
            c.create_line(X(0), Y(smin) + 8, X(v['FLARE_OUT']), Y(smin) + 8, arrow='both', fill='#333')
            c.create_text(X(v['FLARE_OUT'] / 2), Y(smin) - 1, text=f'{v["FLARE_OUT"]:g} mm out', font=('Segoe UI', 8))
            return
        B, C1, C2, T, lip = sh['B'], sh['C1'], sh['C2'], sh['T'], sh['lip']
        P = lambda p: (X(p[1]), Y(p[0]))
        c.create_line(*P(B), *P(C1), fill='#e07b00', dash=(4, 2))
        c.create_line(*P(T), *P(C2), fill='#e07b00', dash=(4, 2))
        self._handles = {'B': P(B), 'C1': P(C1), 'C2': P(C2), 'lip': P(lip)}
        hot = self._drag or getattr(self, '_hover', None)
        for name, (hx, hy) in self._handles.items():
            fill = '#ffd27a' if name == hot else 'white'
            r = HANDLE_R
            if name == 'B':
                c.create_rectangle(hx - r, hy - r, hx + r, hy + r, fill=fill, outline='#e07b00', width=2)
            elif name == 'lip':
                c.create_polygon(hx, hy - r - 2, hx + r + 2, hy, hx, hy + r + 2, hx - r - 2, hy, fill=fill, outline='#e07b00', width=2)
            else:
                c.create_oval(hx - r, hy - r, hx + r, hy + r, fill=fill, outline='#e07b00', width=2)
        tips = {'B': 'drag along the body: face angle', 'C1': 'curve near the body', 'C2': 'curve near the lip',
                'lip': 'drag: sticks out / lip overhang'}
        if hot in tips:
            hx, hy = self._handles[hot]
            c.create_text(hx + 10, hy - 12, anchor='w', text=tips[hot], fill='#a05000', font=('Segoe UI', 8, 'bold'))
        c.create_text(W - 10, 34, anchor='ne', fill='#333', font=('Segoe UI', 8),
                      text=f'face angle {v["FACE_ANGLE"]:g} deg\ncurve: {v["FACE_C1"]:+g} mm near body, '
                           f'{v["FACE_C2"]:+g} mm near lip')
        c.create_line(X(0), Y(smin) + 8, X(v['FLARE_OUT']), Y(smin) + 8, arrow='both', fill='#333')
        c.create_text(X(v['FLARE_OUT'] / 2), Y(smin) - 1, text=f'{v["FLARE_OUT"]:g} mm out', font=('Segoe UI', 8))

    def _hit(self, x, y):
        best = None
        for name, (hx, hy) in self._handles.items():
            dd = math.hypot(x - hx, y - hy)
            if dd <= HANDLE_R + 4 and (best is None or dd < best[0]):
                best = (dd, name)
        return best[1] if best else None

    def on_hover(self, e):
        if self._drag is not None or self.current_tab() not in ('Shared', 'Front'):
            return
        h = self._hit(e.x, e.y)
        if h != getattr(self, '_hover', None):
            self._hover = h
            self.sec.config(cursor='hand2' if h else '')
            if self.data:
                self.redraw(section_only=True)

    def on_press(self, e):
        if self.current_tab() not in ('Shared', 'Front') or not self.data:
            return
        self._drag = self._hit(e.x, e.y)

    def on_drag(self, e):
        if self._drag is None or self._xf is None:
            return
        ox, oy, sc = self._xf[:3]
        s, w = (oy - e.y) / sc, (e.x - ox) / sc
        v = self.values()
        if self._drag == 'B':          # body end: changes the face angle
            fo, ri = v['FLARE_OUT'], v['REACH_IN']
            run = max(s + ri, 1e-3)
            self.set_value('FACE_ANGLE', round(math.degrees(math.atan2(fo - face_shape.EDGE_T, run))))
        elif self._drag == 'lip':      # lip: how far it sticks out and hangs into the opening
            self.set_value('FLARE_OUT', round(w))
            self.set_value('REACH_IN', round(-s))
        else:                          # curve handles: position along the face and how far off it
            _, sh = self.shape(v)
            B, chord, nrm, L = sh['B'], sh['chord'], sh['nrm'], sh['L']
            dp = (s - B[0], w - B[1])
            u = (dp[0] * chord[0] + dp[1] * chord[1]) / L ** 2
            o = dp[0] * nrm[0] + dp[1] * nrm[1]
            k = self._drag[-1]
            lo, hi = RANGES['FACE_C' + k]
            trial = dict(v)
            trial['FACE_U' + k], trial['FACE_C' + k] = min(max(u, 0.05), 0.95), min(max(o, lo), hi)
            _, cl = self.shape(trial)          # printable limits applied
            self.set_value('FACE_U' + k, cl['u' + k])
            self.set_value('FACE_C' + k, round(cl['o' + k] * 2) / 2)
        self.redraw(section_only=True)

    def on_release(self, e):
        if self._drag is None:
            return
        self._drag = None
        self.enforce(None)
        self._xf = None
        self.redraw(section_only=True)
        self.schedule_preview()

    # ---------- rear cross-section ----------
    def draw_rear_section(self):
        d, v, c = self.data, self.values(), self.sec
        self.sec_title.config(text='Rear cross-section across the top of the flare (looking from behind) - steeper face here, front profile on the legs')
        prof = d['rear_profile']
        ze = d['rear_edge_z']
        pts = [(d['xb_r'] + p[1], ze + p[0]) for p in prof]
        W, H = c.winfo_width(), c.winfo_height()
        x0, x1 = d['sill_x'] - 70, d['xb_r'] + max(v['FLARE_OUT'], 60) + 60
        z0, z1 = min(ze - v['REACH_IN'], d['tyre_top']) - 30, d['flat_side_z'] + 40
        sc = min((W - 20) / (x1 - x0), (H - 40) / (z1 - z0))
        X = lambda x: 10 + (x - x0) * sc
        Y = lambda z: H - 10 - (z - z0) * sc
        # bed rail (cut out over the wheel below the notch line) and the folded-flat bed side
        c.create_rectangle(X(x0), Y(z1), X(d['sill_x']), Y(d['notch_z']), fill='#d8dde6', outline='')
        c.create_text(X(x0) + 6, Y(z1) + 10, anchor='w', text='bed rail', fill='#556', font=('Segoe UI', 8))
        c.create_rectangle(X(d['sill_x'] + 8), Y(d['flat_side_z'] + 30), X(x1), Y(d['flat_side_z']), fill='#c9b48a', outline='#8a7650')
        c.create_text(X(x1) - 6, Y(d['flat_side_z'] + 15), anchor='e', text='bed side folded out flat', fill='#5a4a2a', font=('Segoe UI', 8))
        # tyre (parked) and how far it can travel up
        c.create_rectangle(X(x0), Y(d['tyre_top']), X(d['tyre_x']), Y(z0), fill='#4a4c52', outline='')
        c.create_text(X(x0) + 6, Y(d['tyre_top']) + 10, anchor='w', text='tyre (parked)', fill='white', font=('Segoe UI', 8))
        c.create_rectangle(X(x0), Y(d['notch_z']), X(d['tyre_x']), Y(d['tyre_top']), outline='#4a4c52', dash=(3, 3))
        c.create_text(X(x0) + 6, Y(d['notch_z']) + 8, anchor='w', text='tyre travel on bump', fill='#4a4c52', font=('Segoe UI', 8))
        c.create_polygon(*[q for p in pts for q in (X(p[0]), Y(p[1]))], fill='#4a7bd0', outline='#1d3f80')
        top = max(p[1] for p in pts)
        gap = d['flat_side_z'] - top
        xm = X(d['xb_r'] + 6)
        c.create_line(xm, Y(top), xm, Y(d['flat_side_z']), arrow='both', fill='#b00')
        c.create_text(xm + 6, Y((top + d['flat_side_z']) / 2), anchor='w', text=f'{gap:.0f} mm', fill='#b00', font=('Segoe UI', 8, 'bold'))
        side_gap = d['xb_r'] - d['tyre_x']
        zg = (ze - v['REACH_IN'] + d['tyre_top']) / 2
        c.create_line(X(d['tyre_x']), Y(zg), X(d['xb_r']), Y(zg), arrow='both', fill='#b00')
        c.create_text(W - 10, H - 8, anchor='se', fill='#333', font=('Segoe UI', 8),
                      text=f'Along the top the edge sits on the metal edge of the opening ({ze:.0f} mm) with a steeper face,\n'
                           f'so it stays under a folded-flat side. Top of flare {top:.0f} mm, folded-flat side {d["flat_side_z"]:.0f} mm.')

    # ---------- 3/4 clay view ----------
    def view_changed(self):
        self.side_title.config(text='Side view - right-hand side, front of truck on the left' if self.view.get() == 'side'
                               else '3/4 view - drag to rotate, scroll to zoom, double-click to reset')
        if self.gl is not None:
            if self.view.get() == '3q':
                self.side.grid_remove()
                self.gl.grid(row=3, column=0, sticky='nsew', pady=(2, 8))
                if 'body' not in self.gl.parts:
                    try:
                        self.gl.set_part('body', np.load(os.path.join(SRC, 'body.npy')), BODY_RGB)
                    except Exception:
                        pass
            else:
                self.gl.grid_remove()
                self.side.grid()
        if self.view.get() == '3q' and self.mesh is None:
            self.schedule_preview()
        self.redraw()

    def body(self, which):
        """Scanned body around one wheel (for the slower drawing used without a graphics card)."""
        if which not in self._bodies:
            try:
                B = np.load(os.path.join(SRC, 'body.npy'))
                c = B.mean(1)
                y0, y1 = (-1750, 100) if which == 'front' else (250, 1750)
                self._bodies[which] = B[(c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 0] > 0)]
            except Exception:
                self._bodies[which] = None
        return self._bodies[which]

    def draw_3q(self, quick=False):
        which = 'rear' if self.current_tab() == 'Rear' else 'front'
        if self.gl is not None:
            self.gl.target = np.array([700.0, -830.0, 450.0] if which == 'front' else [700.0, 1100.0, 450.0])
            self.gl.cam = list(self.cam)
            self.gl.refresh()
            return
        c = self.side
        W, H = c.winfo_width(), c.winfo_height()
        c.delete('all')
        which = 'rear' if self.current_tab() == 'Rear' else 'front'
        if not self.mesh or which not in self.mesh or W < 20:
            c.create_text(W / 2, H / 2, text='making the 3/4 view...', fill='#888', font=('Segoe UI', 10, 'italic'))
            return
        az, el, zoom = self.cam
        tgt = (700.0, -830.0, 450.0) if which == 'front' else (700.0, 1100.0, 450.0)
        key = (which, W, H, round(az, 1), round(el, 1), round(zoom, 3), quick)
        if self._clay is None or self._clay[0] != key:
            img = clay.render([(self.body(which), (205, 207, 212), False), (self.mesh[which], (214, 172, 132), True, 30.0)],
                              az, el, W, H, tgt, 400.0 / zoom, ss=0.4 if quick else 1.5)
            self._clay = (key, ImageTk.PhotoImage(img))
        c.create_image(0, 0, anchor='nw', image=self._clay[1])
        c.create_text(10, 8, anchor='nw', fill='#555', font=('Segoe UI', 8),
                      text=f'{which} right flare on the scanned body  |  drag to rotate, scroll to zoom, double-click for 3/4')

    def rot_press(self, e):
        if self.view.get() == '3q':
            self._rot = (e.x, e.y, list(self.cam))

    def rot_drag(self, e):
        if self._rot is None:
            return
        x0, y0, cam = self._rot
        if self.gl is not None:            # whole truck on the graphics card: go all the way round
            self.cam[0] = cam[0] + (e.x - x0) * 0.4
            self.cam[1] = max(-10.0, min(85.0, cam[1] + (e.y - y0) * 0.4))
        else:                              # only the right-hand side is loaded: stay outside it
            self.cam[0] = max(-75.0, min(75.0, cam[0] + (e.x - x0) * 0.4))
            self.cam[1] = max(-5.0, min(55.0, cam[1] + (e.y - y0) * 0.4))
        if not self._rot_pending:          # draw once the window is idle, skipping frames it can't keep up with
            self._rot_pending = True
            self.after_idle(self._rot_frame)

    def _rot_frame(self):
        self._rot_pending = False
        if self._rot is not None:
            self.draw_3q(quick=True)

    def rot_release(self, e):
        if self._rot is not None:
            self._rot = None
            self.draw_3q()

    def rot_reset(self, e):
        if self.view.get() == '3q':
            self.cam = list(self.cam_default)
            self.draw_3q()

    def rot_zoom(self, e):
        if self.view.get() == '3q':
            self.cam[2] = max(0.5, min(4.0, self.cam[2] * (1.15 if e.delta > 0 else 1 / 1.15)))
            self.draw_3q()

    # ---------- side view ----------
    def draw_side(self):
        if self.view.get() == '3q':
            self.draw_3q()
            return
        d, v, c = self.data, self.values(), self.side
        W, H = c.winfo_width(), c.winfo_height()
        y0, y1, z0, z1 = -1660, 1660, -10, 1720
        sc = min((W - 20) / (y1 - y0), (H - 30) / (z1 - z0))
        X = lambda y: 10 + (y - y0) * sc
        Y = lambda z: H - 10 - (z - z0) * sc
        meta = os.path.join(SRC, 'truck_side.json'); png = os.path.join(SRC, 'truck_side.png')
        if Image and os.path.exists(png) and os.path.exists(meta):
            m = json.load(open(meta))
            key = (W, H)
            if self._truck is None or self._truck[0] != key:
                img = Image.open(png)
                img = img.resize((max(1, int(m['w'] * m['res'] * sc)), max(1, int(m['h'] * m['res'] * sc))), Image.LANCZOS)
                self._truck = (key, ImageTk.PhotoImage(img))
            c.create_image(X(m['y0']), Y(m['z1']), anchor='nw', image=self._truck[1])
        c.create_line(X(y0), Y(0), X(y1), Y(0), fill='#999')
        fw = d['front_wheel']; rw = d.get('rear_wheel', [1100, 258]); rr = d.get('rear_r', 249)
        for (wy, wz), r in ((fw, 253), (rw, rr)):
            c.create_oval(X(wy - r), Y(wz + r), X(wy + r), Y(wz - r), fill='#4a4c52', outline='')
            c.create_oval(X(wy - r * .55), Y(wz + r * .55), X(wy + r * .55), Y(wz - r * .55), fill='#a5a8af', outline='')
        if 'flat_side_z' in d:
            c.create_line(X(-150), Y(d['flat_side_z']), X(1640), Y(d['flat_side_z']), fill='#8a7650', dash=(5, 3))
            c.create_text(X(1640), Y(d['flat_side_z']) - 8, anchor='e', fill='#5a4a2a', font=('Segoe UI', 8),
                          text='bed side folded flat')
        door = d.get('door')
        if door:   # door shut lines
            for line in door['lines']:
                c.create_line(*[q for p in line for q in (X(p[0]), Y(p[1]))], fill='#555', dash=(2, 2))
        for key in ('front_band', 'rear_band'):
            if key in d:
                c.create_polygon(*[q for p in d[key] for q in (X(p[0]), Y(p[1]))], fill='#4a7bd0', outline='#1d3f80')
        if door and door.get('cut'):   # the split, carried on from the door line
            cut = door['cut']
            c.create_line(*[q for p in cut for q in (X(p[0]), Y(p[1]))], fill='white', width=3)
            c.create_line(X(cut[-1][0]) + 3, Y(cut[-1][1]), X(cut[-1][0]) + 40, Y(cut[-1][1]) + 22, fill='#333')
            c.create_text(X(cut[-1][0]) + 42, Y(cut[-1][1]) + 22, anchor='w', fill='#333', font=('Segoe UI', 8),
                          text='split at door line')
        pockets = [f for f in d.get('fixings', []) if f[2] == 'pocket']
        for y, z, _ in pockets:
            c.create_oval(X(y) - 4, Y(z) - 4, X(y) + 4, Y(z) + 4, fill='white', outline='#c0392b', width=2)
        if pockets:
            lx, ly = 10, 28
            c.create_oval(lx, ly - 4, lx + 8, ly + 4, fill='white', outline='#c0392b', width=2)
            c.create_text(lx + 14, ly, anchor='w', text='bolt pockets', fill='#333', font=('Segoe UI', 8))
        wheels = [n for k, n in zip(WHEELS, ('front left', 'front right', 'rear left', 'rear right')) if v.get(k)]
        printer = ['P2S', 'H2C', 'H3C'][v.get('PRINTER', 0)]
        c.create_text(10, 8, anchor='nw', fill='#333', font=('Segoe UI', 8),
                      text=f'Printer: Bambu Lab {printer}  |  making: ' +
                           (', '.join(wheels) if wheels else 'nothing - tick wheels on the Print tab') +
                           '  |  pieces are split automatically to fit')

    # ---------- generate ----------
    def say(self, text):
        self.log.config(state='normal')
        self.log.insert('end', text)
        self.log.see('end')
        self.log.config(state='disabled')

    def build(self):
        if not any(self.values()[k] for k in WHEELS):
            messagebox.showinfo('No wheels', 'Tick at least one wheel on the Print tab.')
            return
        self.save()
        self.build_btn.config(state='disabled', text='Generating...')
        self.say('\nGenerating (about 15-30 seconds)...\n')
        args = [PY, SCRIPT, HERE] + self.args()

        def work():
            p = subprocess.run(args, capture_output=True, text=True, creationflags=NO_WINDOW)
            self.q.put(lambda: self.done(p))
        threading.Thread(target=work, daemon=True).start()

    def open_3mf(self):
        d = os.path.join(HERE, '3mf')
        os.startfile(d if os.path.isdir(d) else HERE)

    def done(self, p):
        self.build_btn.config(state='normal', text='Generate 3MF files')
        if p.returncode == 0:
            self.say(p.stdout + 'Done - open the 3MF files in Bambu Studio (Open 3MF folder button).\n')
        else:
            err = (p.stderr.strip().splitlines() or ['Something went wrong'])[-1]
            self.say(p.stdout + 'Could not generate: ' + err + '\n')
            messagebox.showerror('Could not generate', err)


if __name__ == '__main__':
    App().mainloop()
