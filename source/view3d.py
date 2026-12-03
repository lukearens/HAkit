"""GPU (OpenGL) clay view for the Flare Designer: the scanned truck with the flares on it.
Drawn by the graphics card, so rotating is smooth at full detail."""
import ctypes
import numpy as np
from OpenGL import GL, GLU
from pyopengltk import OpenGLFrame

BG = (0.925, 0.933, 0.945)
FOV = 30.0


def interleave(T):
    """Triangles (N,3,3) -> float32 array of (x, y, z, nx, ny, nz) per vertex, flat normals."""
    T = np.asarray(T, np.float32)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    N = np.repeat(n[:, None, :], 3, axis=1)
    return np.ascontiguousarray(np.concatenate([T, N], axis=2).reshape(-1, 6), np.float32)


class ClayView(OpenGLFrame):
    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.parts = {}            # name -> {'data', 'color', 'vbo', 'count', 'dirty'}
        self.cam = [35.0, 18.0, 1.0]
        self.target = np.array([700.0, -830.0, 450.0])
        self.span = 400.0
        self._fbo = None
        self._size = None

    # ---------- content ----------
    def set_part(self, name, tris, color):
        p = self.parts.setdefault(name, {'vbo': None})
        p.update(data=None if tris is None or len(tris) == 0 else interleave(tris), color=color, dirty=True)

    def refresh(self):
        if self.context_created and self.winfo_ismapped():
            self._display()

    # ---------- GL ----------
    def initgl(self):
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glEnable(GL.GL_LIGHT1)
        GL.glEnable(GL.GL_NORMALIZE)
        GL.glEnable(GL.GL_COLOR_MATERIAL)
        GL.glColorMaterial(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE)
        GL.glLightModeli(GL.GL_LIGHT_MODEL_TWO_SIDE, GL.GL_TRUE)       # the scan's faces point either way
        GL.glLightModelfv(GL.GL_LIGHT_MODEL_AMBIENT, (0.36, 0.36, 0.37, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, (0.62, 0.62, 0.60, 1.0))
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_DIFFUSE, (0.22, 0.23, 0.25, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_SPECULAR, (0.08, 0.08, 0.08, 1.0))
        GL.glMaterialfv(GL.GL_FRONT_AND_BACK, GL.GL_SPECULAR, (0.15, 0.15, 0.15, 1.0))
        GL.glMaterialf(GL.GL_FRONT_AND_BACK, GL.GL_SHININESS, 18.0)
        GL.glShadeModel(GL.GL_FLAT)
        GL.glClearColor(*BG, 1.0)
        self._make_fbo()

    def _make_fbo(self):
        """Off-screen buffer with 8x anti-aliasing and a fine depth buffer; copied to the window each frame."""
        w, h = max(1, self.winfo_width()), max(1, self.winfo_height())
        if self._size == (w, h) and self._fbo is not None:
            return
        try:
            if self._fbo is not None:
                GL.glDeleteFramebuffers(1, [self._fbo[0]])
                GL.glDeleteRenderbuffers(2, list(self._fbo[1:]))
            fbo = GL.glGenFramebuffers(1)
            col, dep = GL.glGenRenderbuffers(2)
            GL.glBindRenderbuffer(GL.GL_RENDERBUFFER, col)
            GL.glRenderbufferStorageMultisample(GL.GL_RENDERBUFFER, 8, GL.GL_RGBA8, w, h)
            GL.glBindRenderbuffer(GL.GL_RENDERBUFFER, dep)
            GL.glRenderbufferStorageMultisample(GL.GL_RENDERBUFFER, 8, GL.GL_DEPTH_COMPONENT24, w, h)
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
            GL.glFramebufferRenderbuffer(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_RENDERBUFFER, col)
            GL.glFramebufferRenderbuffer(GL.GL_FRAMEBUFFER, GL.GL_DEPTH_ATTACHMENT, GL.GL_RENDERBUFFER, dep)
            ok = GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER) == GL.GL_FRAMEBUFFER_COMPLETE
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
            self._fbo = (fbo, col, dep) if ok else None
        except Exception:
            self._fbo = None
        self._size = (w, h)

    def _upload(self):
        for p in self.parts.values():
            if not p.get('dirty'):
                continue
            if p['vbo'] is None:
                p['vbo'] = GL.glGenBuffers(1)
            if p['data'] is not None:
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, p['vbo'])
                GL.glBufferData(GL.GL_ARRAY_BUFFER, p['data'].nbytes, p['data'], GL.GL_STATIC_DRAW)
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
                p['count'] = len(p['data'])
            else:
                p['count'] = 0
            p['data'] = None
            p['dirty'] = False

    def redraw(self):
        w, h = max(1, self.winfo_width()), max(1, self.winfo_height())
        self._make_fbo()
        self._upload()
        if self._fbo:
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self._fbo[0])
        GL.glViewport(0, 0, w, h)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        az, el, zoom = self.cam
        span = self.span / zoom
        dist = span / np.tan(np.radians(FOV / 2))
        # close on the wheel from the right-hand side; swing out round the whole truck when looking from elsewhere
        k = float(np.clip(1 - np.cos(np.radians(az)), 0, 1)) * float(np.cos(np.radians(el)))
        target = self.target * np.array([1 - k, 1, 1]) + np.array([0, 0, 0])
        dist = dist + k * 1500.0
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        GLU.gluPerspective(FOV, w / h, max(50.0, dist * 0.2), dist * 6)
        GL.glMatrixMode(GL.GL_MODELVIEW)
        GL.glLoadIdentity()
        # lights fixed to the camera: key above-left, soft fill from the right
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (-0.45, 0.6, 1.0, 0.0))
        GL.glLightfv(GL.GL_LIGHT1, GL.GL_POSITION, (0.8, -0.3, 0.5, 0.0))
        a, e = np.radians(az), np.radians(el)
        eye_dir = np.array([np.cos(e) * np.cos(a), -np.cos(e) * np.sin(a), np.sin(e)])
        eye = target + eye_dir * dist
        GLU.gluLookAt(*eye, *target, 0, 0, 1)
        GL.glEnableClientState(GL.GL_VERTEX_ARRAY)
        GL.glEnableClientState(GL.GL_NORMAL_ARRAY)
        for p in self.parts.values():
            if not p.get('count'):
                continue
            GL.glColor3f(*p['color'])
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, p['vbo'])
            GL.glVertexPointer(3, GL.GL_FLOAT, 24, ctypes.c_void_p(0))
            GL.glNormalPointer(GL.GL_FLOAT, 24, ctypes.c_void_p(12))
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, p['count'])
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, 0)
        GL.glDisableClientState(GL.GL_VERTEX_ARRAY)
        GL.glDisableClientState(GL.GL_NORMAL_ARRAY)
        if self._fbo:
            GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self._fbo[0])
            GL.glBindFramebuffer(GL.GL_DRAW_FRAMEBUFFER, 0)
            GL.glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, GL.GL_COLOR_BUFFER_BIT, GL.GL_NEAREST)
            GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)

    def snapshot(self):
        """The current picture as an (h, w, 3) uint8 array (for testing)."""
        w, h = max(1, self.winfo_width()), max(1, self.winfo_height())
        self.tkMakeCurrent()
        self.redraw()
        GL.glReadBuffer(GL.GL_BACK)
        px = GL.glReadPixels(0, 0, w, h, GL.GL_RGB, GL.GL_UNSIGNED_BYTE)
        return np.frombuffer(px, np.uint8).reshape(h, w, 3)[::-1]
