"""Shared scene kit for art.py: materials, sky, lights, organic meshing, post (bloom / vignette) and JPEG output."""
import bpy, bmesh, math, os, random, tempfile
import numpy as np
from mathutils import Vector as V, Matrix, noise
from lib import ROOT, MODELS, load_object, B

ART = os.path.join(ROOT, "web", "assets", "art")
PREVIEW = os.environ.get("ART_PREVIEW")  # fraction of samples / size for quick looks


def reset(w, h, samples=64, exposure=0.0, look="AgX - Medium High Contrast"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type != "CPU"
    sc.cycles.device = "GPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transparent_max_bounces = 64
    sc.cycles.volume_step_rate = 0.6
    sc.render.resolution_x, sc.render.resolution_y = w, h
    if PREVIEW:
        sc.render.resolution_percentage = int(float(PREVIEW) * 100)
        sc.cycles.samples = max(16, samples // 2)
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = look
    sc.view_settings.exposure = exposure
    return sc


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ node helpers
class NT:
    def __init__(self, tree):
        self.t = tree
        self.N, self.L = tree.nodes, tree.links

    def node(self, kind, **props):
        n = self.N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def set(self, sock, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.L.new(val, sock)
        else:
            sock.default_value = val

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        return n.outputs[0]

    def vmath(self, op, a, b=None, out=0):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def noise(self, vec, scale, detail=8, rough=0.6, dist=0.0):
        n = self.node("ShaderNodeTexNoise")
        self.set(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = dist
        return n.outputs["Fac"]

    def voronoi(self, vec, scale, feature="F1", out="Distance", metric="EUCLIDEAN"):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        if feature in ("F1", "F2"):
            n.distance = metric
        self.set(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        return n.outputs[out]

    def ramp(self, fac, stops, interp="LINEAR"):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p
            e.color = (*c, 1) if len(c) == 3 else c
        self.set(n.inputs[0], fac)
        return n.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, fac), (6, a), (7, b)):
            if not isinstance(v, bpy.types.NodeSocket) and i and len(v) == 3:
                v = (*v, 1)
            self.set(n.inputs[i], v)
        return n.outputs[2]

    def remap(self, val, a, b, c=0.0, d=1.0, smooth=False):
        n = self.node("ShaderNodeMapRange")
        if smooth:
            n.interpolation_type = "SMOOTHSTEP"
        for i, v in ((0, val), (1, a), (2, b), (3, c), (4, d)):
            self.set(n.inputs[i], v)
        return n.outputs[0]


def pbr(name, color, metal=0.0, rough=0.5, emis=None, strength=0.0, coat=0.0, transmission=0.0, ior=1.45,
        alpha=1.0, sss=0.0, aniso=0.0, specular=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = NT(m.node_tree)
    b = next(n for n in nt.N if n.type == "BSDF_PRINCIPLED")
    I = b.inputs
    nt.set(I["Base Color"], color if isinstance(color, bpy.types.NodeSocket) else (*color, 1))
    I["Metallic"].default_value = metal
    I["Roughness"].default_value = rough
    I["Coat Weight"].default_value = coat
    I["Transmission Weight"].default_value = transmission
    I["IOR"].default_value = ior
    I["Alpha"].default_value = alpha
    I["Specular IOR Level"].default_value = specular
    if sss:
        I["Subsurface Weight"].default_value = sss
        I["Subsurface Scale"].default_value = 0.08
    if emis is not None:
        I["Emission Color"].default_value = (*emis, 1)
        I["Emission Strength"].default_value = strength
    return m


def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mottled(m, c1, c2, scale=4.0, bump=0.3, bump_scale=None, dist=0.02, cells=False, rough_var=0.1):
    """Two-tone noise variation + bump on a pbr material."""
    nt = NT(m.node_tree)
    b = bsdf_of(m)
    co = nt.node("ShaderNodeTexCoord").outputs["Object"]
    f = nt.noise(co, scale, 6, 0.65)
    nt.L.new(nt.ramp(f, [(0.38, c1), (0.66, c2)]), b.inputs["Base Color"])
    r = b.inputs["Roughness"].default_value
    nt.L.new(nt.remap(nt.noise(co, scale * 2.3, 4), 0.3, 0.7, max(r - rough_var, 0.02), min(r + rough_var, 1)),
             b.inputs["Roughness"])
    if bump:
        bs = bump_scale or scale * 8
        h = nt.voronoi(co, bs, "DISTANCE_TO_EDGE") if cells else nt.noise(co, bs, 5, 0.6)
        if cells:
            h = nt.math("POWER", nt.math("MINIMUM", nt.math("MULTIPLY", h, 3.0), 1.0), 0.6)
        bn = nt.node("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        bn.inputs["Distance"].default_value = dist
        nt.L.new(h, bn.inputs["Height"])
        nt.L.new(bn.outputs[0], b.inputs["Normal"])
    return m


def emit(color, strength):
    m = bpy.data.materials.new("emit")
    m.use_nodes = True
    nt = NT(m.node_tree)
    nt.N.clear()
    e = nt.node("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    o = nt.node("ShaderNodeOutputMaterial")
    nt.L.new(e.outputs[0], o.inputs["Surface"])
    return m


def glow_mat(color_socket_fn, additive=True):
    """Emission over transparent; color_socket_fn(nt) -> (color, strength) sockets or values."""
    m = bpy.data.materials.new("glow")
    m.use_nodes = True
    nt = NT(m.node_tree)
    nt.N.clear()
    col, strength = color_socket_fn(nt)
    e = nt.node("ShaderNodeEmission")
    nt.set(e.inputs["Color"], col if isinstance(col, bpy.types.NodeSocket) else (*col, 1))
    nt.set(e.inputs["Strength"], strength)
    t = nt.node("ShaderNodeBsdfTransparent")
    a = nt.node("ShaderNodeAddShader")
    nt.L.new(e.outputs[0], a.inputs[0])
    nt.L.new(t.outputs[0], a.inputs[1])
    o = nt.node("ShaderNodeOutputMaterial")
    nt.L.new(a.outputs[0], o.inputs["Surface"])
    return m


# ------------------------------------------------------------------ world / lights / camera
def sky(c1=(0.02, 0.05, 0.14), c2=(0.12, 0.03, 0.16), strength=1.0, scale=1.6, stars=1.0, seed=0,
        base=(0.002, 0.003, 0.008), density=(0.42, 0.75), c3=None):
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = NT(w.node_tree)
    nt.N.clear()
    d = nt.node("ShaderNodeTexCoord").outputs["Generated"]
    off = nt.vmath("ADD", d, (seed * 1.37, seed * 2.11, seed * 0.73))
    n1 = nt.noise(off, scale, 14, 0.62, 0.6)
    n2 = nt.noise(nt.vmath("ADD", off, (5.2, 1.3, 9.1)), scale * 1.7, 14, 0.66, 1.0)
    n3 = nt.noise(nt.vmath("ADD", off, (2.2, 7.3, 4.1)), scale * 3.5, 10, 0.7, 0.2)
    m1 = nt.math("POWER", nt.remap(n1, density[0], density[1]), 1.6)
    m2 = nt.math("POWER", nt.remap(n2, density[0] + 0.02, density[1]), 2.0)
    dust = nt.remap(n3, 0.42, 0.62, 0.25, 1.15, smooth=True)
    col = nt.mix(1.0, (*base, 1), nt.mix(m1, (0, 0, 0, 1), c1), "ADD")
    col = nt.mix(1.0, col, nt.mix(m2, (0, 0, 0, 1), c2), "ADD")
    if c3:
        n4 = nt.noise(nt.vmath("ADD", off, (8.2, 3.3, 1.1)), scale * 2.6, 14, 0.7, 1.4)
        col = nt.mix(1.0, col, nt.mix(nt.math("POWER", nt.remap(n4, 0.5, 0.72), 2.0), (0, 0, 0, 1), c3), "ADD")
    col = nt.mix(1.0, col, nt.vmath("MULTIPLY", (1, 1, 1), nt.vmath("ADD", (0, 0, 0), dust)) if False else
                 nt.ramp(dust, [(0, (0, 0, 0)), (1, (1, 1, 1))]), "MULTIPLY")
    for sc_, thr, br in ((140, 0.085, 6.0), (380, 0.12, 2.2)):
        vd = nt.voronoi(d, sc_)
        rnd = nt.voronoi(d, sc_, out="Color")
        sep = nt.node("ShaderNodeSeparateColor")
        nt.L.new(rnd, sep.inputs[0])
        s = nt.math("LESS_THAN", vd, thr)
        s = nt.math("MULTIPLY", s, nt.math("POWER", sep.outputs[0], 5.0))
        s = nt.math("MULTIPLY", s, br * stars)
        tint = nt.ramp(sep.outputs[1], [(0, (0.6, 0.72, 1.0)), (0.5, (1, 1, 1)), (1, (1.0, 0.8, 0.6))])
        col = nt.mix(1.0, col, nt.mix(1.0, tint, nt.ramp(nt.math("MINIMUM", s, 1.0), [(0, (0, 0, 0)), (1, (1, 1, 1))]),
                                      "MULTIPLY"), "ADD")
    bg = nt.node("ShaderNodeBackground")
    nt.L.new(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    o = nt.node("ShaderNodeOutputWorld")
    nt.L.new(bg.outputs[0], o.inputs["Surface"])


def area(pos, color, energy, size=1.0, target=(0, 0, 0)):
    l = bpy.data.lights.new("a", "AREA")
    l.energy, l.color, l.size = energy, color, size
    o = link(bpy.data.objects.new("a", l))
    o.location = pos
    o.rotation_euler = (V(target) - V(pos)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return o


def point(pos, color, energy, radius=0.5):
    l = bpy.data.lights.new("p", "POINT")
    l.energy, l.color, l.shadow_soft_size = energy, color, radius
    o = link(bpy.data.objects.new("p", l))
    o.location = pos
    o.visible_camera = False
    return o


def sun(direction, color, energy, angle=0.5):
    """direction: where the light comes from."""
    l = bpy.data.lights.new("s", "SUN")
    l.energy, l.color, l.angle = energy, color, math.radians(angle)
    o = link(bpy.data.objects.new("s", l))
    o.rotation_euler = (-V(direction)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(pos, target, lens=60, fstop=None, focus=None, shift=(0, 0), roll=0.0):
    c = bpy.data.cameras.new("c")
    c.lens = lens
    c.clip_end = 100000
    c.shift_x, c.shift_y = shift
    o = link(bpy.data.objects.new("c", c))
    o.location = pos
    q = (V(target) - V(pos)).to_track_quat("-Z", "Y")
    o.rotation_euler = (q.to_matrix() @ Matrix.Rotation(roll, 3, "Z")).to_euler()
    if fstop:
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
        c.dof.focus_distance = (V(focus or target) - V(pos)).length
    bpy.context.scene.camera = o
    return o


# ------------------------------------------------------------------ geometry
def obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if mat:
        me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def ellipsoid(c, r, mat=None, sub=4, rot=None, smooth=True, fn=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    bm.verts.index_update()
    vs = []
    for v in bm.verts:
        u = v.co.normalized()
        p = V((u.x * r[0], u.y * r[1], u.z * r[2]))
        if fn:
            p = fn(u, p)
        if rot:
            p = rot @ p
        vs.append(V(c) + p)
    fs = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return obj("ell", vs, fs, mat, smooth)


def bez(p0, p1, p2, p3, n):
    p0, p1, p2, p3 = V(p0), V(p1), V(p2), V(p3)
    return [p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3
            for t in [i / n for i in range(n + 1)]]


def tube(pts, radii, mat=None, n=12, flat=1.0, smooth=True, ridges=0.0, ridge_n=1.0, up=(0, 0, 1)):
    pts = [V(p) for p in pts]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    vs, prev = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = (V(up).cross(d) if prev is None else prev - d * prev.dot(d))
        if u.length < 1e-4:
            u = d.orthogonal()
        u.normalize()
        prev = u
        w = d.cross(u)
        r = radii[i] * (1 + ridges * max(0, math.sin(i * ridge_n)) )
        vs += [p + u * math.cos(2 * math.pi * k / n) * r + w * math.sin(2 * math.pi * k / n) * r * flat
               for k in range(n)]
    fs = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
          for i in range(len(pts) - 1) for k in range(n)]
    fs += [tuple(range(n))[::-1], tuple(range((len(pts) - 1) * n, len(pts) * n))]
    return obj("tube", vs, fs, mat, smooth)


def horn(p0, p1, p2, p3, r, mat, n=28, ridges=0.0, flat=1.0, sides=14, tip=0.04, power=1.2):
    rad = [r * (1 - (1 - tip) * (i / n) ** power) for i in range(n + 1)]
    return tube(bez(p0, p1, p2, p3, n), rad, mat, n=sides, ridges=ridges, ridge_n=2.1, flat=flat)


def mirrored(fn):
    """Call fn(sx) for sx = +1 and -1."""
    return [fn(1), fn(-1)]


def join(objs):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    return objs[0]


def remesh(o, voxel, smooth_iters=3, mat=None):
    """Voxel-fuse a union of primitives into one organic surface."""
    o.data.remesh_voxel_size = voxel
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.voxel_remesh()
    if smooth_iters:
        m = o.modifiers.new("s", "SMOOTH")
        m.iterations, m.factor = smooth_iters, 0.6
        bpy.ops.object.modifier_apply(modifier=m.name)
    for p in o.data.polygons:
        p.use_smooth = True
    if mat:
        o.data.materials.clear()
        o.data.materials.append(mat)
    return o


def displace(o, fn):
    """fn(co, normal) -> offset along normal."""
    me = o.data
    me.update()
    normals = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, normals):
        v.co += n * fn(v.co, n)
    me.update()


def bevel_box(c, size, mat, bevel=0.02, rot=None, seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges, offset=bevel, segments=seg, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new("box")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = link(bpy.data.objects.new("box", me))
    o.location = c
    if rot:
        o.rotation_euler = rot
    return o


def torus(c, R, r, mat, rot=None, n=96, m=10, arc=(0, 2 * math.pi), taper=0.0):
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-3
    pts = [V((math.cos(t) * R, math.sin(t) * R, 0)) for t in [arc[0] + (arc[1] - arc[0]) * i / n for i in range(n + 1)]]
    rad = [r * (1 - taper * abs(i / n * 2 - 1) ** 1.5) for i in range(n + 1)]
    o = tube(pts, rad, mat, n=m, up=(0, 0, 1))
    o.location = c
    if rot:
        o.rotation_euler = rot
    return o


# ------------------------------------------------------------------ render + post
def _blur(a, sigma):
    r = max(1, int(sigma * 2.5))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (r, r)
        p = np.pad(a, pad, mode="edge")
        out = np.zeros_like(a)
        for i, w in enumerate(k):
            sl = [slice(None)] * 3
            sl[axis] = slice(i, i + a.shape[axis])
            out += p[tuple(sl)] * w
        a = out
    return a


def _down(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w]
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def _resize(a, h, w):
    yi = np.clip((np.arange(h) + 0.5) * a.shape[0] / h - 0.5, 0, a.shape[0] - 1)
    xi = np.clip((np.arange(w) + 0.5) * a.shape[1] / w - 0.5, 0, a.shape[1] - 1)
    y0, x0 = yi.astype(int), xi.astype(int)
    y1, x1 = np.minimum(y0 + 1, a.shape[0] - 1), np.minimum(x0 + 1, a.shape[1] - 1)
    fy, fx = (yi - y0)[:, None, None], (xi - x0)[None, :, None]
    return (a[y0][:, x0] * (1 - fy) * (1 - fx) + a[y1][:, x0] * fy * (1 - fx) +
            a[y0][:, x1] * (1 - fy) * fx + a[y1][:, x1] * fy * fx).astype(np.float32)


def render(name, bloom=0.7, threshold=0.62, vignette=0.35, tint=None, post=None):
    sc = bpy.context.scene
    tmp = os.path.join(tempfile.gettempdir(), "mor_art_%s_%d.png" % (name, os.getpid()))
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    W, H = img.size
    a = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(H, W, 4)[..., :3].copy()
    bpy.data.images.remove(img)
    os.remove(tmp)
    if bloom:
        lum = a.max(axis=2, keepdims=True)
        hi = a * np.clip((lum - threshold) / (1 - threshold), 0, 1)
        acc = np.zeros_like(a)
        level = hi
        for i, wgt in enumerate((0.25, 0.3, 0.3, 0.28, 0.22)):
            level = _down(level)
            acc += _resize(_blur(level, 2.0), H, W) * wgt
        acc = np.clip(acc * bloom, 0, 1)
        a = 1 - (1 - a) * (1 - acc)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx / W - 0.5) * 2) ** 2 + ((yy / H - 0.5) * 2) ** 2
    a *= (1 - vignette * np.clip((r2 - 0.35) / 1.4, 0, 1))[..., None]
    if tint:
        a *= np.array(tint, np.float32)
    if post:
        a = post(a)
    a += (np.random.default_rng(1).random((H, W, 1)).astype(np.float32) - 0.5) / 160
    a = np.clip(a, 0, 1).astype(np.float32)
    out = bpy.data.images.new("o", W, H, alpha=True)
    rgba = np.ones((H, W, 4), np.float32)
    rgba[..., :3] = a
    out.pixels.foreach_set(rgba.ravel())
    out.file_format = "JPEG"
    os.makedirs(ART, exist_ok=True)
    path = os.path.join(os.environ.get("ART_OUT", ART), name + ".jpg")
    out.save(filepath=path, quality=88)
    print("ART", path, W, H, os.path.getsize(path) // 1024, "KB", flush=True)
