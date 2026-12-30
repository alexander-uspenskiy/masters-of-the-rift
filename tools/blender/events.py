"""Title and event illustrations (imported by art.py).  Blender space: +X ship nose, +Z up; cameras look mostly +Y."""
import bpy, bmesh, json, math, os, random
from mathutils import Vector as V, Matrix, noise
import artkit as K
from lib import load_object, ship_material, MODELS, read_mrm

PI = math.pi
W, H = 1280, 720

TEAM = {"terran": (50, 110, 215), "vrakh": (190, 40, 36), "syllith": (214, 150, 36), "aethari": (140, 92, 232),
        "pirate": (190, 40, 30), "warden": (214, 164, 62), "colony": (60, 140, 220), "transport": (60, 140, 220),
        "starbase": (60, 140, 220)}
FLAME = {"terran": (0.25, 0.55, 1.0), "vrakh": (1.0, 0.22, 0.02), "syllith": (0.25, 1.0, 0.03),
         "aethari": (0.4, 0.3, 1.0), "warden": (1.0, 0.55, 0.05), "pirate": (1.0, 0.05, 0.35),
         "colony": (0.25, 0.55, 1.0), "transport": (0.25, 0.55, 1.0)}


# ------------------------------------------------------------------ ships
def flame_mat(color, length, strength):
    def fn(nt):
        co = nt.node("ShaderNodeTexCoord").outputs["Object"]
        sep = nt.node("ShaderNodeSeparateXYZ")
        nt.L.new(co, sep.inputs[0])
        t = nt.remap(sep.outputs[0], -length, 0.0, 0.0, 1.0)
        lw = nt.node("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        core = nt.math("POWER", nt.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 2.0)
        s = nt.math("MULTIPLY", nt.math("MULTIPLY", nt.math("POWER", t, 2.2), core), strength)
        hot = nt.math("POWER", t, 5.0)
        return nt.mix(nt.math("MULTIPLY", hot, 0.6), (*color, 1), (1, 1, 1, 1)), s
    return K.glow_mat(fn)


def ship(name, pos, heading, length=None, roll=0.0, trail=1.0, emis=5.0, glow=1.0):
    race = name.split("_")[0]
    ob = load_object(os.path.join(MODELS, name + ".mrm"), team=TEAM.get(race, (90, 140, 220)), emis=emis)
    meta = json.loads(ob["meta"])
    mlen = max(v.co.x for v in ob.data.vertices) - min(v.co.x for v in ob.data.vertices)
    s = (length / mlen) if length else 1.0
    if trail and race in FLAME:
        for x, y, z, r in meta["engines"]:
            L = r * 9 * trail
            n = 20
            vs, fs = [], []
            prof = [(0.05, 0.62), (-L * 0.12, 0.85), (-L * 0.35, 0.66), (-L * 0.7, 0.36), (-L, 0.02)]
            for px, pr in prof:
                vs += [V((px, math.cos(2 * PI * i / n) * r * pr, math.sin(2 * PI * i / n) * r * pr)) for i in range(n)]
            for k in range(len(prof) - 1):
                fs += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
            f = K.obj("flame", vs, fs, flame_mat(FLAME[race], L, 14 * glow))
            f.parent = ob
            f.location = (x, -z, y)
            f.visible_shadow = False
    f = V(heading).normalized()
    left = V((0, 0, 1)).cross(f)
    if left.length < 1e-3:
        left = V((0, 1, 0))
    left.normalize()
    up = f.cross(left)
    rot = Matrix((f, left, up)).transposed() @ Matrix.Rotation(roll, 3, "X")
    ob.matrix_world = Matrix.Translation(V(pos)) @ rot.to_4x4() @ Matrix.Scale(s, 4)
    bpy.context.view_layer.update()
    return ob


def guns(ob):
    meta = json.loads(ob["meta"])
    return [ob.matrix_world @ V((g[0], -g[2], g[1])) for g in meta["guns"]]


def split(ob, co, no, moveA, moveB, rotA=(0, 0, 0), rotB=(0, 0, 0), seed=1):
    """Break a ship in two along a jagged plane (object space)."""
    halves = []
    for keep in (1, -1):
        me = ob.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no,
                               clear_inner=keep > 0, clear_outer=keep < 0)
        for v in bm.verts:
            if abs((v.co - V(co)).dot(V(no).normalized())) < 1e-4:
                v.co.x += noise.noise(v.co * 9 + V((seed, 0, 0))) * 0.25
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("half", me)
        K.link(o)
        halves.append(o)
    base = ob.matrix_world.copy()
    bpy.data.objects.remove(ob)
    for o, mv, rt in zip(halves, (moveA, moveB), (rotA, rotB)):
        t = base.to_translation() + V(mv)
        rot = Matrix.Rotation(rt[2], 3, "Z") @ Matrix.Rotation(rt[1], 3, "Y") @ Matrix.Rotation(rt[0], 3, "X")
        m3 = base.to_3x3()
        o.matrix_world = Matrix.Translation(t) @ (rot @ m3).to_4x4()
    bpy.context.view_layer.update()
    return halves


# ------------------------------------------------------------------ celestial
def planet(c, R, kind="earth", sun=(-1, -0.5, 0.5), atmo=None, seed=0, atmo_h=1.035, tilt=(0.3, 0.2, 0), dim=1.0, cover=0.48):
    sun = V(sun).normalized()
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7, radius=1.0)
    me = bpy.data.meshes.new("planet")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    m = K.pbr("planet", (0.5, 0.5, 0.5), 0.0, 0.8, specular=0.2)
    nt = K.NT(m.node_tree)
    b = K.bsdf_of(m)
    co = nt.node("ShaderNodeTexCoord").outputs["Object"]
    co = nt.vmath("ADD", co, (seed * 3.1, seed * 1.7, seed * 5.3))
    n1 = nt.noise(co, 1.5, 15, 0.62, 0.3)
    n2 = nt.noise(co, 5.0, 12, 0.65, 0.2)
    h = nt.math("ADD", n1, nt.math("MULTIPLY", nt.math("SUBTRACT", n2, 0.5), 0.35))
    geo = nt.node("ShaderNodeNewGeometry")
    night = nt.remap(nt.vmath("DOT_PRODUCT", geo.outputs["True Normal"], tuple(sun)), -0.08, 0.25, 1.0, 0.0, smooth=True)
    clouds = None
    emis_col, emis_str = None, None
    wn = nt.node("ShaderNodeTexNoise")
    nt.L.new(co, wn.inputs["Vector"])
    wn.inputs["Scale"].default_value = 4.0
    wn.inputs["Detail"].default_value = 8
    warp = nt.vmath("ADD", co, nt.vmath("MULTIPLY", nt.vmath("SUBTRACT", wn.outputs["Color"], (0.5, 0.5, 0.5)), (0.55,) * 3))
    land = nt.remap(h, 0.505, 0.52, 0, 1, smooth=True)

    def cities(density, size, color, strength, mask):
        region = nt.math("POWER", nt.remap(nt.noise(co, density, 6, 0.6), 0.45, 0.68), 1.5)
        dots = nt.math("LESS_THAN", nt.voronoi(co, size), 0.34)
        grid = nt.math("LESS_THAN", nt.voronoi(warp, size * 0.45, "DISTANCE_TO_EDGE"), 0.03)
        lit = nt.math("MAXIMUM", dots, grid)
        v = nt.math("MULTIPLY", nt.math("MULTIPLY", lit, region), nt.math("MULTIPLY", mask, night))
        return (*color, 1), nt.math("MULTIPLY", v, strength)

    if kind == "earth":
        sea = nt.ramp(h, [(0.3, (0.002, 0.012, 0.05)), (0.5, (0.006, 0.06, 0.14))])
        ground = nt.ramp(h, [(0.51, (0.22, 0.17, 0.08)), (0.535, (0.04, 0.12, 0.025)), (0.6, (0.08, 0.1, 0.035)),
                             (0.66, (0.16, 0.11, 0.07)), (0.74, (0.5, 0.5, 0.52))])
        col = nt.mix(land, sea, ground)
        lat = nt.node("ShaderNodeSeparateXYZ")
        nt.L.new(nt.node("ShaderNodeTexCoord").outputs["Object"], lat.inputs[0])
        ice = nt.remap(nt.math("ADD", nt.math("ABSOLUTE", lat.outputs[2]), nt.math("MULTIPLY", n2, 0.25)), 0.93, 1.0)
        col = nt.mix(ice, col, (0.75, 0.8, 0.85))
        nt.L.new(nt.remap(land, 0, 1, 0.28, 0.85), b.inputs["Roughness"])
        clouds = (0.93, 0.93, 0.95)
        emis_col, emis_str = cities(3.0, 70, (1.0, 0.55, 0.18), 3.0, land)
    elif kind == "city":
        col = nt.ramp(h, [(0.3, (0.012, 0.018, 0.035)), (0.5, (0.07, 0.065, 0.06)), (0.65, (0.22, 0.17, 0.1))])
        circ = nt.math("MULTIPLY", nt.math("LESS_THAN", nt.voronoi(warp, 11, "DISTANCE_TO_EDGE"), 0.012),
                       nt.remap(n2, 0.46, 0.6))
        col = nt.mix(circ, col, (0.4, 0.27, 0.1))
        emis_col, emis_str = cities(2.2, 46, (1.0, 0.62, 0.22), 5.0, 1.0)
        ring_v = nt.math("MULTIPLY", nt.math("MULTIPLY", circ, night), 2.2)
        emis_str = nt.math("ADD", emis_str, ring_v)
    elif kind == "plague":
        col = nt.ramp(h, [(0.3, (0.02, 0.045, 0.012)), (0.48, (0.1, 0.13, 0.015)), (0.6, (0.2, 0.16, 0.03)),
                          (0.75, (0.3, 0.24, 0.08))])
        rot = nt.voronoi(nt.vmath("ADD", co, nt.vmath("MULTIPLY", (0.35, 0.35, 0.35),
                                                      nt.vmath("ADD", (0, 0, 0), nt.vmath("MULTIPLY", (1, 1, 1), co)))), 4)
        blotch = nt.remap(nt.math("ADD", nt.voronoi(co, 5), nt.math("MULTIPLY", n2, 0.5)), 0.42, 0.6, 1.0, 0.0)
        col = nt.mix(blotch, col, (0.018, 0.004, 0.022))
        veins = nt.remap(nt.voronoi(warp, 5, "DISTANCE_TO_EDGE"), 0.0, 0.035, 1.0, 0.0)
        vm = nt.math("MULTIPLY", veins, nt.remap(n2, 0.45, 0.6))
        col = nt.mix(vm, col, (0.25, 0.5, 0.01))
        emis_col, emis_str = (0.5, 1.0, 0.05, 1), nt.math("MULTIPLY", vm, 1.6)
        clouds = (0.45, 0.5, 0.14)
    elif kind == "lava":
        col = nt.ramp(h, [(0.35, (0.008, 0.005, 0.005)), (0.55, (0.05, 0.025, 0.018)), (0.7, (0.12, 0.06, 0.035))])
        cr = nt.math("POWER", nt.remap(nt.voronoi(warp, 4, "DISTANCE_TO_EDGE"), 0.0, 0.09, 1, 0), 2.0)
        cr = nt.math("MULTIPLY", cr, nt.remap(n1, 0.45, 0.62))
        emis_col, emis_str = (1.0, 0.18, 0.01, 1), nt.math("MULTIPLY", cr, 9.0)
    elif kind == "gas":
        sep = nt.node("ShaderNodeSeparateXYZ")
        nt.L.new(nt.node("ShaderNodeTexCoord").outputs["Object"], sep.inputs[0])
        band = nt.math("ADD", sep.outputs[2], nt.math("MULTIPLY", nt.math("SUBTRACT", nt.noise(co, 3, 10, 0.6, 2.0), 0.5), 0.3))
        col = nt.ramp(nt.noise(nt.vmath("MULTIPLY", (0.02, 0.02, 4.0), nt.vmath("ADD", co, (0, 0, 0))), 1.0, 8, 0.7),
                      [(0.3, (0.06, 0.02, 0.05)), (0.45, (0.3, 0.14, 0.09)), (0.55, (0.55, 0.4, 0.25)),
                       (0.68, (0.14, 0.07, 0.14))])
    elif kind == "dead":
        col = nt.ramp(h, [(0.35, (0.012, 0.014, 0.02)), (0.55, (0.06, 0.065, 0.075)), (0.72, (0.16, 0.16, 0.17))])
    elif kind == "desert":
        col = nt.ramp(h, [(0.32, (0.08, 0.025, 0.012)), (0.5, (0.34, 0.13, 0.04)), (0.62, (0.55, 0.3, 0.11)),
                          (0.75, (0.3, 0.2, 0.15))])
        emis_col, emis_str = cities(3.0, 60, (1.0, 0.6, 0.2), 2.0, 1.0)
    if dim != 1.0:
        col = nt.mix(1.0, col, (dim, dim, dim), "MULTIPLY")
    nt.L.new(col, b.inputs["Base Color"])
    if emis_col is not None:
        b.inputs["Emission Color"].default_value = emis_col
        nt.L.new(emis_str, b.inputs["Emission Strength"])
    bump = nt.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.03 * R
    nt.L.new(h if kind != "gas" else n2, bump.inputs["Height"])
    if kind != "gas":
        nt.L.new(bump.outputs[0], b.inputs["Normal"])
    me.materials.append(m)
    o = K.link(bpy.data.objects.new("planet", me))
    o.location, o.scale, o.rotation_euler = c, (R, R, R), tilt

    if clouds:
        cm = K.pbr("clouds", tuple(c_ * dim for c_ in clouds), 0.0, 0.9, specular=0.1)
        ct = K.NT(cm.node_tree)
        cc = ct.node("ShaderNodeTexCoord").outputs["Object"]
        cc = ct.vmath("ADD", cc, (seed * 2.0 + 4, 1, 2))
        stretched = ct.vmath("MULTIPLY", cc, (1, 1, 2.2))
        sw = ct.noise(stretched, 2.4, 14, 0.68, 1.6)
        a = ct.math("MULTIPLY", ct.remap(sw, cover, cover + 0.24, 0, 1, smooth=True), 0.92)
        ct.L.new(a, K.bsdf_of(cm).inputs["Alpha"])
        cme = me.copy()
        cme.materials.clear()
        cme.materials.append(cm)
        co_ = K.link(bpy.data.objects.new("clouds", cme))
        co_.location, co_.scale, co_.rotation_euler = c, (R * 1.008,) * 3, tilt
        co_.visible_shadow = False
    if atmo:
        limb = math.sqrt(1 - (1 / atmo_h) ** 2)

        def fn(at):
            g = at.node("ShaderNodeNewGeometry")
            d = at.math("ABSOLUTE", at.vmath("DOT_PRODUCT", g.outputs["True Normal"], g.outputs["Incoming"]))
            f = at.ramp(d, [(0.0, (0, 0, 0)), (limb * 0.55, (0.16,) * 3), (limb * 0.98, (0.8,) * 3), (limb * 1.12, (0.25,) * 3),
                            (limb * 1.8, (0.04,) * 3), (1.0, (0.0,) * 3)], "EASE")
            lit = at.remap(at.vmath("DOT_PRODUCT", g.outputs["True Normal"], tuple(sun)), -0.35, 0.55, 0.02, 1.0, smooth=True)
            back = at.math("GREATER_THAN", at.vmath("DOT_PRODUCT", g.outputs["True Normal"], g.outputs["Incoming"]), 0.0)
            s = at.math("MULTIPLY", at.math("MULTIPLY", f, lit), 1.5)
            return atmo, at.math("MULTIPLY", s, back)
        am = K.glow_mat(fn)
        ame = me.copy()
        ame.materials.clear()
        ame.materials.append(am)
        a_ = K.link(bpy.data.objects.new("atmo", ame))
        a_.location, a_.scale = c, (R * atmo_h,) * 3
        a_.visible_shadow = False
        a_.visible_diffuse = False
    return o


def billboard(pos, size, fn, cam=None, roll=0.0):
    """Camera facing additive quad; fn(nt, x, y) with x,y in [-1,1] -> (color, strength)."""
    cam = cam or bpy.context.scene.camera

    def shade(nt):
        co = nt.node("ShaderNodeTexCoord").outputs["Object"]
        sep = nt.node("ShaderNodeSeparateXYZ")
        nt.L.new(co, sep.inputs[0])
        return fn(nt, sep.outputs[0], sep.outputs[1], co)
    o = K.obj("bb", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], K.glow_mat(shade), False)
    q = (cam.location - V(pos)).to_track_quat("Z", "Y")
    o.rotation_euler = (q.to_matrix() @ Matrix.Rotation(roll, 3, "Z")).to_euler()
    o.location = pos
    o.scale = (size, size, size)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = False
    return o


def flare(pos, size, color=(1.0, 0.8, 0.55), power=6.0, streak=1.0, rays=0.35):
    def fn(nt, x, y, co):
        r = nt.vmath("LENGTH", co)
        fall = nt.remap(r, 0.0, 1.0, 1.0, 0.0)
        core = nt.math("MULTIPLY", nt.math("POWER", fall, 14.0), 3.0)
        halo = nt.math("MULTIPLY", nt.math("POWER", fall, 3.5), 0.22)
        ay = nt.math("ABSOLUTE", y)
        st = nt.math("MULTIPLY", nt.math("POWER", nt.remap(ay, 0, 0.035, 1, 0), 2.0),
                     nt.math("POWER", nt.remap(nt.math("ABSOLUTE", x), 0, 1, 1, 0), 2.0))
        ang = nt.math("ARCTAN2", y, x)
        cx = nt.node("ShaderNodeCombineXYZ")
        nt.set(cx.inputs[0], nt.math("COSINE", ang))
        nt.set(cx.inputs[1], nt.math("SINE", ang))
        ry = nt.math("POWER", nt.remap(nt.noise(cx.outputs[0], 7, 3, 0.7), 0.5, 0.75), 2.0)
        ry = nt.math("MULTIPLY", ry, nt.math("POWER", fall, 2.5))
        s = nt.math("ADD", nt.math("ADD", core, halo), nt.math("MULTIPLY", st, streak))
        s = nt.math("ADD", s, nt.math("MULTIPLY", ry, rays))
        hot = nt.remap(core, 0.3, 1.8)
        return nt.mix(hot, (*color, 1), (1, 1, 1, 1)), nt.math("MULTIPLY", s, power)
    return billboard(pos, size, fn)


def rift(pos, size, roll=0.5, squash=0.6, power=1.0, c1=(0.35, 0.1, 1.0), c2=(0.1, 0.8, 1.0), c3=(1.0, 0.2, 0.7)):
    """A swirling tear in space."""
    def fn(nt, x, y, co):
        y2 = nt.math("DIVIDE", y, squash)
        r = nt.math("SQRT", nt.math("ADD", nt.math("MULTIPLY", x, x), nt.math("MULTIPLY", y2, y2)))
        ang = nt.math("ARCTAN2", y2, x)
        tw = nt.math("ADD", ang, nt.math("MULTIPLY", nt.math("LOGARITHM", nt.math("ADD", r, 0.04), 2.718), -2.4))
        cx = nt.node("ShaderNodeCombineXYZ")
        nt.set(cx.inputs[0], nt.math("COSINE", tw))
        nt.set(cx.inputs[1], nt.math("SINE", tw))
        nt.set(cx.inputs[2], nt.math("MULTIPLY", r, 2.6))
        n = nt.noise(cx.outputs[0], 1.7, 12, 0.68, 0.7)
        arms = nt.math("POWER", nt.remap(n, 0.42, 0.72), 1.7)
        env = nt.math("POWER", nt.remap(r, 0.08, 1.0, 1.0, 0.0), 1.6)
        inner = nt.remap(r, 0.03, 0.17, 0.0, 1.0, smooth=True)
        ring = nt.math("POWER", nt.remap(nt.math("ABSOLUTE", nt.math("SUBTRACT", r, 0.15)), 0, 0.085, 1, 0), 3.0)
        s = nt.math("MULTIPLY", nt.math("MULTIPLY", arms, env), nt.math("MULTIPLY", inner, 7.0))
        s = nt.math("ADD", s, nt.math("MULTIPLY", ring, 3.5))
        s = nt.math("ADD", s, nt.math("MULTIPLY", nt.math("POWER", nt.remap(r, 0.0, 1.0, 1, 0), 3.0),
                                      nt.math("MULTIPLY", inner, 0.5)))
        col = nt.ramp(r, [(0.1, (0.95, 0.95, 1.0)), (0.22, c2), (0.5, c1), (0.8, c3)])
        return col, nt.math("MULTIPLY", s, power)
    return billboard(pos, size, fn, roll=roll)


def explosion(c, R, seed=0, power=1.0, sparks=260, smoke=True, color=None, debris=30):
    rng = random.Random(seed)
    stops = color or [(0.0, (0.05, 0.005, 0.002)), (0.25, (0.6, 0.03, 0.005)), (0.5, (1.0, 0.22, 0.01)),
                      (0.75, (1.0, 0.62, 0.1)), (1.0, (1.0, 0.95, 0.75))]
    m = bpy.data.materials.new("boom")
    m.use_nodes = True
    nt = K.NT(m.node_tree)
    nt.N.clear()
    co = nt.node("ShaderNodeTexCoord").outputs["Object"]
    off = nt.vmath("ADD", co, (seed * 2.3, seed, seed * 0.7))
    r = nt.vmath("LENGTH", co)
    n = nt.noise(off, 2.3, 9, 0.66, 0.9)
    big = nt.noise(off, 1.1, 3, 0.5)
    d = nt.math("SUBTRACT", nt.math("MULTIPLY", nt.math("ADD", n, nt.math("MULTIPLY", big, 0.6)), 2.6),
                nt.math("ADD", nt.math("MULTIPLY", r, 1.75), 0.95))
    d = nt.math("ADD", d, nt.math("MULTIPLY", nt.remap(r, 0.0, 0.35, 1.0, 0.0), 0.9))
    d = nt.math("MULTIPLY", nt.math("MINIMUM", nt.math("MAXIMUM", d, 0.0), 1.0), nt.remap(r, 0.85, 1.0, 1.0, 0.0))
    heat = nt.math("SUBTRACT", nt.math("ADD", d, nt.math("MULTIPLY", nt.remap(r, 0.0, 0.8, 1, 0), 0.55)),
                   nt.math("MULTIPLY", nt.noise(off, 5, 6), 0.35), clamp=True)
    col = nt.ramp(heat, stops)
    e = nt.node("ShaderNodeEmission")
    nt.L.new(col, e.inputs["Color"])
    nt.set(e.inputs["Strength"], nt.math("MULTIPLY", nt.math("MULTIPLY", d, nt.math("POWER", heat, 1.5)),
                                         6.5 * power / R))
    out = nt.node("ShaderNodeOutputMaterial")
    if smoke:
        ab = nt.node("ShaderNodeVolumeAbsorption")
        ab.inputs["Color"].default_value = (0.12, 0.08, 0.07, 1)
        nt.set(ab.inputs["Density"], nt.math("MULTIPLY", d, 5.0 / R))
        add = nt.node("ShaderNodeAddShader")
        nt.L.new(e.outputs[0], add.inputs[0])
        nt.L.new(ab.outputs[0], add.inputs[1])
        nt.L.new(add.outputs[0], out.inputs["Volume"])
    else:
        nt.L.new(e.outputs[0], out.inputs["Volume"])
    o = K.ellipsoid((0, 0, 0), (1, 1, 1), m, sub=4)
    o.location, o.scale = c, (R, R, R)
    o.rotation_euler = (rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))
    K.point(c, (1.0, 0.45, 0.12), 30 * R * R * power, R * 0.3)
    sm = [K.emit((1.0, 0.38, 0.04), 7), K.emit((1.0, 0.75, 0.35), 12), K.emit((1.0, 0.12, 0.01), 5)]
    for i in range(sparks):
        dv = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        a = R * rng.uniform(0.45, 1.5)
        L = R * rng.uniform(0.04, 0.4)
        p0 = V(c) + dv * a
        K.tube([p0, p0 + dv * L * 0.5, p0 + dv * L], [R * 0.0008, R * rng.uniform(0.002, 0.006), R * 0.0004],
               rng.choice(sm), n=4)
    dm = K.pbr("debris", (0.06, 0.05, 0.05), 0.8, 0.45)
    for i in range(debris):
        dv = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        p = V(c) + dv * R * rng.uniform(0.7, 1.8)
        s = R * rng.uniform(0.02, 0.09)
        b = K.bevel_box(p, (s * rng.uniform(1, 3), s * rng.uniform(0.3, 1.2), s * rng.uniform(0.1, 0.4)), dm, s * 0.04,
                        rot=(rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6)), seg=1)


def beam(p0, p1, color, r, power=14.0):
    p0, p1 = V(p0), V(p1)
    K.tube([p0, p1], r * 0.35, K.emit(tuple(min(1, c * 0.4 + 0.6) for c in color), power), n=8)

    def fn(nt):
        lw = nt.node("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        f = nt.math("POWER", nt.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 2.0)
        return color, nt.math("MULTIPLY", f, power * 0.35)
    o = K.tube([p0, p1], r * 1.6, K.glow_mat(fn), n=16)
    o.visible_shadow = False


def bolt(p0, p1, color, r, seed, depth=6, jag=0.18, power=16.0, branches=3):
    rng = random.Random(seed)
    pts = [V(p0), V(p1)]
    for d in range(depth):
        new = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            L = (b - a).length
            new += [(a + b) / 2 + V((rng.gauss(0, 1), rng.gauss(0, 0.4), rng.gauss(0, 1))) * L * jag, b]
        pts = new
    n = len(pts)
    K.tube(pts, [r * (1 - 0.7 * i / n) for i in range(n)], K.emit(color, power), n=5)
    for _ in range(branches):
        i = rng.randrange(n // 6, n - 4)
        L = (V(p1) - V(p0)).length * rng.uniform(0.12, 0.3)
        end = pts[i] + V((rng.gauss(0, 1), rng.gauss(0, 0.3), rng.gauss(-0.4, 1))).normalized() * L
        bolt(pts[i], end, color, r * 0.45, seed * 31 + i, depth - 2, jag, power * 0.7, 0)


def rocks(n, fn, seed=4, emis=1.0):
    rng = random.Random(seed)
    base = [load_object(os.path.join(MODELS, "rock%d.mrm" % i), detail=False) for i in (1, 2, 3)]
    for o in base:
        m = o.data.materials[0]
        nt = K.NT(m.node_tree)
        b = K.bsdf_of(m)
        co = nt.node("ShaderNodeTexCoord").outputs["Object"]
        bump = nt.node("ShaderNodeBump")
        bump.inputs["Distance"].default_value = 0.06
        nt.L.new(nt.noise(co, 9, 8, 0.7), bump.inputs["Height"])
        nt.L.new(bump.outputs[0], b.inputs["Normal"])
        o.location = (0, 0, -1e5)
    for i in range(n):
        p, s = fn(rng, i)
        o = bpy.data.objects.new("rk", base[i % 3].data)
        K.link(o)
        o.location, o.scale = p, (s, s, s)
        o.rotation_euler = (rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))


def motes(n, box, size, color, strength, seed=2):
    rng = random.Random(seed)
    m = K.emit(color, strength)
    proto = K.ellipsoid((0, 0, -1e5), (1, 1, 1), m, sub=1)
    for _ in range(n):
        o = bpy.data.objects.new("mote", proto.data)
        K.link(o)
        o.location = [rng.uniform(*box[k]) for k in range(3)]
        s = rng.uniform(*size)
        o.scale = (s, s, s)


def scene(samples=80, w=W, h=H, **skykw):
    K.reset(w, h, samples)
    K.sky(**skykw)


def rim(sun_dir, color=(1.0, 0.92, 0.82), energy=4.0, back=(0.25, 0.45, 1.0), be=2.0):
    K.sun(sun_dir, color, energy)
    K.sun((-sun_dir[0], 0.6, -0.25), back, be)
    K.sun((0.2, -1, 0.3), (0.5, 0.6, 0.9), 0.35)


# ================================================================== scenes
def title():
    scene(96, 1920, 1080, c1=(0.02, 0.06, 0.2), c2=(0.16, 0.025, 0.18), scale=1.5, seed=21, density=(0.43, 0.76),
          c3=(0.0, 0.09, 0.13))
    cam = K.camera((0, -20, 0.5), (0, 0, 0.5), lens=38)
    rift((10, 34, 6.5), 19, roll=0.45, squash=0.55, power=0.9)
    planet((-24, 24, -19), 20, "earth", sun=(0.45, 0.5, 0.75), atmo=(0.15, 0.45, 1.0), seed=23, tilt=(-0.15, -0.3, 1.0), dim=0.6, cover=0.53)
    rim((0.6, -0.4, 0.6), (0.85, 0.85, 1.0), 5.0, (1.0, 0.55, 0.3), 3.0)
    K.sun((-0.35, -0.8, 0.45), (0.75, 0.8, 1.0), 1.8)
    K.point((8, 24, 6), (0.45, 0.6, 1.0), 14000, 4)
    ship("terran_huge", (3.4, -4.5, -2.1), (-0.8, -0.5, 0.14), 8.0, roll=0.2)
    ship("vrakh_huge", (-6.6, 1.0, 1.7), (0.8, -0.58, -0.04), 6.8, roll=-0.25)
    ship("aethari_huge", (8.0, 4.0, -0.3), (-0.75, -0.66, 0.02), 6.2, roll=0.1)
    ship("syllith_huge", (-3.8, 7.0, -3.4), (0.7, -0.7, 0.14), 6.2, roll=0.35)
    for name, p, h, L in (("terran_medium", (8.6, -2, -3.4), (-0.8, -0.5, 0.14), 2.2),
                          ("terran_small", (-1.6, -7, -2.5), (-0.8, -0.3, 0.3), 0.9),
                          ("terran_small", (-0.4, -8, -2.8), (-0.8, -0.3, 0.3), 0.8),
                          ("vrakh_medium", (-11, 5, -0.6), (0.85, -0.5, 0), 2.6),
                          ("vrakh_small", (-6, -1, 4.0), (0.85, -0.5, -0.08), 1.1),
                          ("aethari_medium", (14, 9, 2.6), (-0.8, -0.55, 0), 2.4),
                          ("syllith_medium", (1.0, 12, -5.4), (0.7, -0.7, 0.1), 2.4)):
        ship(name, p, h, L)
    K.render("title", bloom=0.8, threshold=0.62, vignette=0.4)


def colony():
    scene(c1=(0.012, 0.03, 0.1), c2=(0.06, 0.02, 0.09), seed=2, density=(0.45, 0.8))
    K.camera((0, -12, 0), (0, 0, 0), lens=45)
    planet((6.5, 16, -9.5), 13, "earth", sun=(-0.85, -0.25, 0.4), atmo=(0.18, 0.5, 1.0), seed=11)
    rim((-0.85, -0.35, 0.4), (1.0, 0.9, 0.74), 5.0, (0.2, 0.45, 1.0), 1.6)
    flare((-13.5, 20, 7.0), 9, (1.0, 0.72, 0.4), 3.0, 1.4)
    ship("colony", (-0.5, -0.9, 0.25), (0.82, 0.5, -0.26), 5.7, roll=0.25, trail=1.1)
    ship("transport", (2.9, -2.2, -1.55), (0.72, 0.58, -0.38), 1.3)
    ship("transport", (4.5, 0.5, -0.4), (0.7, 0.6, -0.4), 1.2)
    ship("terran_small", (-4.6, 0, 2.2), (0.85, 0.45, -0.2), 1.0)
    K.render("colony", bloom=0.7)


def council():
    scene(c1=(0.1, 0.055, 0.015), c2=(0.02, 0.03, 0.14), seed=5, density=(0.43, 0.78))
    K.camera((0, -17, 9.0), (0, 0.6, -0.4), lens=42)
    planet((0, 38, -15), 21, "earth", sun=(-0.65, -0.35, 0.45), atmo=(0.22, 0.45, 1.0), seed=23)
    rim((-0.5, -0.5, 0.65), (1.0, 0.92, 0.78), 4.0, (0.3, 0.45, 1.0), 2.0)
    ship("starbase", (0, 0, 0), (1, 0.45, 0), 6.0, emis=6)
    gold = K.emit((1.0, 0.65, 0.18), 5)
    for R, r in ((4.3, 0.025), (4.55, 0.01)):
        K.torus((0, 0, -0.4), R, r, gold, n=160, m=6)
    for race, ang, col in (("terran", 215, (0.15, 0.45, 1.0)), ("vrakh", 325, (1.0, 0.1, 0.04)),
                           ("aethari", 40, (0.55, 0.3, 1.0)), ("syllith", 140, (0.6, 0.9, 0.05))):
        a = math.radians(ang)
        d = V((math.cos(a), math.sin(a), 0))
        p = d * 7.4
        ship(race + "_huge", (p.x, p.y, 0.1), tuple(-d), 4.8, trail=0.6)
        beam(d * 4.6 + V((0, 0, -0.35)), d * 2.9 + V((0, 0, -0.2)), col, 0.05, 8)
        tip = d * 4.45 + V((0, 0, -0.4))
        flare(tuple(tip), 0.7, col, 3.0, 0.6, 0.2)
    flare((0, 0, 3.0), 2.2, (1.0, 0.75, 0.3), 2.0, 1.0)
    K.render("council", bloom=0.7)


def supernova():
    scene(96, c1=(0.12, 0.03, 0.015), c2=(0.03, 0.02, 0.12), seed=9, density=(0.45, 0.8))
    K.camera((0, -16, 0), (0, 0, 0), lens=40)
    star = V((3.2, 22, 1.8))
    K.point(star - V((0, 4, 0)), (1.0, 0.6, 0.3), 30000, 3)
    flare(tuple(star + V((0, -11, 0))), 8, (1.0, 0.55, 0.18), 2.2, 1.2, 0.9)
    explosion(tuple(star), 10.5, seed=5, power=3.0, sparks=0, smoke=False, debris=0,
              color=[(0.0, (0.12, 0.01, 0.09)), (0.3, (0.55, 0.03, 0.08)), (0.55, (1.0, 0.25, 0.02)),
                     (0.8, (1.0, 0.65, 0.18)), (1.0, (1.0, 0.95, 0.85))])
    # shock front
    def shock(nt, x, y, co):
        r = nt.vmath("LENGTH", co)
        band = nt.math("POWER", nt.remap(nt.math("ABSOLUTE", nt.math("SUBTRACT", r, 0.74)), 0, 0.14, 1, 0), 4.0)
        wisp = nt.math("POWER", nt.remap(nt.noise(co, 6, 10, 0.7, 1.2), 0.4, 0.72), 1.5)
        return (1.0, 0.42, 0.14), nt.math("MULTIPLY", nt.math("MULTIPLY", band, nt.math("ADD", wisp, 0.12)), 2.2)
    billboard(tuple(star + V((0, -6, 0))), 17, shock)
    planet((-6.5, 5, -3.4), 3.6, "lava", sun=(0.7, 0.55, 0.3), atmo=(1.0, 0.28, 0.04), seed=2, atmo_h=1.05)
    K.sun((0.6, 0.6, 0.3), (1.0, 0.55, 0.22), 9.0)
    K.sun((-0.3, -1, 0.4), (0.25, 0.35, 0.8), 0.5)
    motes(260, ((-12, 14), (-4, 18), (-7, 7)), (0.008, 0.05), (1.0, 0.45, 0.08), 9)
    for name, p, h, L in (("transport", (1.5, -7.0, -1.9), (-0.55, -0.75, -0.2), 2.3),
                          ("colony", (6.0, -3.0, -2.6), (-0.3, -0.9, -0.12), 3.0),
                          ("terran_medium", (-1.8, -4.0, 1.3), (-0.7, -0.7, 0.08), 1.7)):
        ship(name, p, h, L, trail=1.4)
    K.render("supernova", bloom=0.85, threshold=0.66)


def plague():
    scene(c1=(0.015, 0.07, 0.015), c2=(0.07, 0.02, 0.09), seed=14, density=(0.45, 0.8))
    K.camera((0, -12, 0), (0, 0, 0), lens=48)
    planet((0.9, 6, -0.5), 4.3, "plague", sun=(-0.75, -0.55, 0.4), atmo=(0.45, 0.9, 0.06), seed=7, atmo_h=1.045)
    rim((-0.8, -0.5, 0.45), (0.95, 1.0, 0.8), 3.6, (0.4, 1.0, 0.15), 1.4)
    rng = random.Random(8)
    sp = K.pbr("spore", (0.08, 0.14, 0.02), 0.1, 0.4, emis=(0.4, 0.9, 0.02), strength=0.35)
    tip = K.emit((0.6, 1.0, 0.1), 5)
    for i in range(75):
        t = rng.random()
        p = V((-6.5 + 9.5 * t + rng.gauss(0, 0.7), -4 + 4.5 * t + rng.gauss(0, 0.9),
               1.8 * math.sin(t * 4.5) - 0.8 + rng.gauss(0, 0.8)))
        s = rng.uniform(0.02, 0.14) * (1.4 - t)
        K.ellipsoid(tuple(p), (s, s, s), sp, sub=2, smooth=False)
        for k in range(9):
            d = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            K.tube([p + d * s * 0.8, p + d * s * 2.2], [s * 0.14, s * 0.02], sp, n=4)
            if k % 3 == 0:
                K.ellipsoid(tuple(p + d * s * 2.2), (s * 0.12,) * 3, tip, sub=1)
    motes(500, ((-7, 6), (-5, 5), (-3.5, 3.5)), (0.003, 0.018), (0.5, 1.0, 0.08), 6)
    ship("transport", (-4.1, -0.8, 1.7), (-0.8, -0.45, 0.25), 2.0)
    ship("terran_medium", (4.7, -2.0, -2.1), (-0.75, 0.45, 0.2), 2.1)
    K.render("plague", bloom=0.7)


def pirates():
    scene(c1=(0.11, 0.025, 0.07), c2=(0.02, 0.06, 0.09), seed=17, density=(0.43, 0.78))
    K.camera((0, -13, 0.3), (0, 0, 0), lens=42)
    rim((-0.6, -0.55, 0.6), (1.0, 0.82, 0.62), 4.2, (1.0, 0.15, 0.4), 2.4)
    t = ship("transport", (2.6, 2.0, -0.3), (0.9, 0.3, -0.05), 5.0, trail=0.8)
    p1 = ship("pirate", (-2.7, -2.4, 1.0), (0.8, 0.55, -0.2), 3.3, roll=0.45, trail=1.1)
    p2 = ship("pirate", (5.0, -1.0, 2.5), (-0.6, 0.6, -0.45), 2.4, roll=-0.3)
    ship("pirate", (-5.4, 7, -2.6), (0.95, -0.1, 0.2), 2.4)
    hit = V((1.4, 1.3, 0.2))
    for g in guns(p1)[:2] if len(guns(p1)) > 2 else guns(p1):
        beam(g, hit + (g - p1.location) * 0.25, (1.0, 0.08, 0.3), 0.04, 14)
    g = guns(p2)
    beam(g[0], (3.6, 2.2, 0.4), (1.0, 0.25, 0.05), 0.035, 12)
    explosion(tuple(hit), 0.95, seed=3, power=1.1, sparks=120, debris=14)
    explosion((3.7, 2.1, 0.45), 0.45, seed=6, power=0.9, sparks=40, debris=4, smoke=False)
    rocks(150, lambda r, i: ((r.uniform(-16, 16), r.uniform(1.5, 26), r.gauss(-2.6, 1.7) - 0.3),
                             r.uniform(0.15, 1.1) ** 1.5 + 0.08), seed=5)
    rocks(5, lambda r, i: (((-6.0, -2.5, -2.6), (6.2, -3.5, -2.4), (-5.6, 0, 3.2), (7.5, 3, -1.2), (-1.0, -4.5, -3.0))[i],
                           r.uniform(1.1, 2.0)), seed=12)
    motes(220, ((-10, 10), (-5, 14), (-5, 5)), (0.004, 0.015), (1.0, 0.6, 0.4), 2)
    K.render("pirates", bloom=0.75)


def derelict():
    scene(c1=(0.015, 0.075, 0.09), c2=(0.02, 0.025, 0.07), seed=23, density=(0.42, 0.78), stars=0.8)
    K.camera((0, -18, 1.0), (0, 0, 0), lens=44)
    planet((-17, 34, 9), 9, "gas", sun=(0.9, -0.15, 0.25), atmo=(0.25, 0.5, 0.7), seed=6)
    K.sun((0.85, -0.05, 0.45), (0.6, 0.85, 1.0), 3.0)
    K.sun((-0.6, 0.7, 0.1), (0.2, 0.8, 0.75), 2.2)
    K.sun((-0.2, -1, 0.25), (0.45, 0.55, 0.8), 0.7)
    w = ship("warden", (1.6, 2.0, -0.2), (-0.75, -0.45, -0.22), 14.0, roll=0.55, trail=0, emis=0.25)
    split(w, (-2.2, 0, 0), (1, 0.25, 0.1), (-0.7, -0.4, -0.2), (1.9, 1.0, 0.55), rotA=(0.05, -0.04, 0.02),
          rotB=(0.3, 0.16, -0.12), seed=4)
    rocks(90, lambda r, i: ((r.gauss(3.0, 4.5), r.gauss(1.0, 2.5), r.gauss(0, 2.2)), r.uniform(0.04, 0.3) ** 1.3),
          seed=9)
    s = ship("terran_small", (-5.2, -5.0, -1.9), (0.85, 0.48, 0.2), 2.0, roll=0.2, trail=0.7)
    start = s.matrix_world @ V((0.5, 0, 0.02))
    end = V((0.6, 0.0, 0.2))

    def cone(nt):
        co = nt.node("ShaderNodeTexCoord").outputs["Object"]
        sep = nt.node("ShaderNodeSeparateXYZ")
        nt.L.new(co, sep.inputs[0])
        lw = nt.node("ShaderNodeLayerWeight")
        f = nt.math("POWER", nt.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 2.0)
        t = nt.remap(nt.vmath("DISTANCE", co, tuple(start)), 0.0, (end - start).length, 1.0, 0.04)
        return (0.55, 0.8, 1.0), nt.math("MULTIPLY", nt.math("MULTIPLY", f, t), 0.45)
    c = K.tube([start, start.lerp(end, 0.5), end], [0.03, 0.6, 1.25], K.glow_mat(cone), n=32)
    c.visible_shadow = False
    l = bpy.data.lights.new("sp", "SPOT")
    l.energy, l.color, l.spot_size = 2600, (0.7, 0.88, 1.0), math.radians(24)
    o = K.link(bpy.data.objects.new("sp", l))
    o.location = start
    o.rotation_euler = (end - start).to_track_quat("-Z", "Y").to_euler()
    flare(tuple(start + V((0.02, -0.1, 0))), 0.8, (0.6, 0.85, 1.0), 2.5, 1.0, 0.2)
    motes(350, ((-9, 11), (-4, 9), (-5, 5)), (0.004, 0.02), (0.5, 0.8, 0.9), 1.0)
    K.render("derelict", bloom=0.7, threshold=0.58)


def riftstorm():
    scene(96, c1=(0.08, 0.015, 0.2), c2=(0.015, 0.06, 0.16), seed=31, density=(0.38, 0.74), c3=(0.15, 0.01, 0.1))
    K.camera((0, -16, 0), (0, 0, 0), lens=36)
    centre = V((2.0, 22, 1.2))
    rift(tuple(centre), 18, roll=0.3, squash=0.8, power=1.15)
    rift(tuple(centre + V((0, -1, 0))), 9, roll=2.2, squash=0.8, power=0.7)
    flare(tuple(centre + V((0, -2, 0))), 7, (0.55, 0.45, 1.0), 2.2, 1.2, 0.6)
    for k, (end, seed) in enumerate((((-11, 12, -5), 3), ((13, 10, -6), 8), ((-8, 16, 9), 12), ((12, 14, 7), 21),
                                     ((-1.0, 0, -2.0), 40))):
        bolt(centre + V((0, -2, 0)), end, (0.5, 0.55, 1.0) if k % 2 else (0.75, 0.35, 1.0), 0.055, seed, power=14)
    K.sun((0.35, 0.8, 0.25), (0.55, 0.45, 1.0), 6.0)
    K.sun((-0.6, -0.4, 0.5), (0.35, 0.85, 1.0), 1.8)
    ship("terran_large", (-4.0, -3.0, -1.6), (0.62, -0.62, -0.3), 6.0, roll=0.75, trail=1.2)
    ship("aethari_medium", (4.6, -1.5, -2.2), (-0.55, -0.7, 0.35), 3.4, roll=-0.9)
    ship("vrakh_medium", (5.8, 3, 3.0), (-0.8, -0.1, 0.55), 2.2, roll=1.3)
    rocks(60, lambda r, i: ((r.gauss(1.0, 6), r.uniform(2, 18), r.gauss(-0.5, 3.6)), r.uniform(0.08, 0.5)), seed=15)
    motes(350, ((-12, 14), (-4, 18), (-8, 8)), (0.005, 0.028), (0.6, 0.5, 1.0), 6)
    K.render("riftstorm", bloom=0.85, threshold=0.6)


def throneworld():
    scene(c1=(0.11, 0.065, 0.01), c2=(0.03, 0.015, 0.08), seed=41, density=(0.43, 0.8))
    K.camera((0, -18, -0.5), (0, 0, 0.3), lens=40)
    pc = V((0.0, 30, -1.0))
    planet(tuple(pc), 12.5, "city", sun=(-0.9, 0.25, 0.4), atmo=(0.65, 0.38, 0.08), seed=9, atmo_h=1.035)
    gold = K.pbr("gring", (0.8, 0.55, 0.15), 1.0, 0.3)
    glow = K.emit((1.0, 0.65, 0.15), 6)
    rot = (math.radians(12), math.radians(-14), 0)
    K.torus(tuple(pc), 17.0, 0.2, gold, rot=rot, n=200, m=8)
    K.torus(tuple(pc), 17.6, 0.035, glow, rot=rot, n=200, m=6)
    K.torus(tuple(pc), 19.0, 0.06, gold, rot=rot, n=200, m=6)
    M = Matrix.Rotation(rot[1], 3, "Y") @ Matrix.Rotation(rot[0], 3, "X")
    for k in range(36):
        a = 2 * PI * k / 36
        p = pc + M @ V((math.cos(a) * 17, math.sin(a) * 17, 0))
        K.bevel_box(p, (0.5, 0.5, 1.3), gold, 0.08, rot=(rot[0], rot[1], a))
        K.ellipsoid(tuple(p + M @ V((0, 0, 0.8))), (0.13,) * 3, glow, sub=1)
    flare((-15.5, 40, 9.5), 12, (1.0, 0.68, 0.25), 4.0, 1.4, 0.5)
    K.sun((-0.8, 0.35, 0.45), (1.0, 0.76, 0.4), 5.0)
    K.sun((0.55, -0.75, 0.3), (1.0, 0.82, 0.55), 2.4)
    K.sun((0.8, 0.3, -0.3), (0.3, 0.4, 0.9), 1.5)
    ship("warden", (1.2, -0.5, -1.1), (-0.55, -0.82, -0.08), 10.5, roll=0.0, trail=0.7, emis=6)
    ship("terran_small", (-7.6, -4.0, -3.4), (0.75, 0.6, 0.18), 1.1)
    ship("terran_small", (-6.6, -4.4, -4.0), (0.75, 0.6, 0.18), 0.9)
    motes(200, ((-12, 12), (-2, 14), (-7, 7)), (0.004, 0.022), (1.0, 0.7, 0.25), 4)
    K.render("throneworld", bloom=0.8, threshold=0.62)


def discovery():
    scene(c1=(0.015, 0.09, 0.12), c2=(0.09, 0.02, 0.12), seed=47, density=(0.42, 0.78))
    K.camera((0, -13, 0.4), (0, 0, 0.3), lens=40)
    planet((0, 14, -19.5), 17, "dead", sun=(-0.6, -0.1, 0.75), atmo=(0.1, 0.35, 0.5), seed=13, atmo_h=1.025)
    K.sun((-0.6, -0.15, 0.7), (0.75, 0.85, 1.0), 2.5)
    c = V((1.5, 1.0, 0.6))
    crystal = K.pbr("relic", (0.05, 0.25, 0.3), 0.7, 0.08, coat=1.0, emis=(0.05, 0.9, 1.0), strength=0.55)
    core = K.emit((0.55, 1.0, 0.95), 9)
    gold = K.pbr("relicg", (0.85, 0.6, 0.2), 1.0, 0.25)
    from portraits import gem
    gem(c + V((0, 0, -2.3)), c + V((0, 0, 2.3)), 0.82, crystal, n=6)
    for off in ((-0.02, -0.83, 0),):
        K.tube([c + V((0, -0.72, -1.0)), c + V((0, -0.86, 0)), c + V((0, -0.72, 1.0))], [0.01, 0.035, 0.01], core)
    for k in range(6):
        a = 2 * PI * k / 6 + 0.4
        p = c + V((math.cos(a) * 1.45, math.sin(a) * 1.45, 0.25 * math.sin(a * 2)))
        gem(p + V((0, 0, -0.6)), p + V((0, 0, 0.6)), 0.17, crystal)
    for R, rot, r in ((2.35, (1.35, 0.35, 0), 0.05), (2.75, (1.2, -0.5, 0.5), 0.035), (3.2, (1.5, 0.1, -0.3), 0.012)):
        K.torus(tuple(c), R, r, gold if r > 0.02 else core, rot=rot, n=180, m=8)
    flare(tuple(c + V((0, -0.9, 0))), 3.6, (0.15, 0.9, 1.0), 1.5, 1.2, 0.7)
    beam(c + V((0, 0, -2.3)), c + V((0, 0.2, -5.5)), (0.1, 0.8, 1.0), 0.07, 9)
    K.point(tuple(c + V((0, -1.8, 0))), (0.2, 0.9, 1.0), 260, 0.5)
    K.area((-6, -6, 3), (0.9, 0.9, 1.0), 200, 3, tuple(c))
    ship("terran_medium", (-4.6, -2.0, -0.6), (0.85, 0.5, 0.14), 3.6, roll=0.25, trail=0.8)
    ship("terran_small", (-2.6, -2.8, 1.5), (0.85, 0.5, -0.1), 0.8)
    motes(400, ((-8, 9), (-4, 8), (-3, 5)), (0.003, 0.018), (0.3, 1.0, 0.9), 5)
    K.render("discovery", bloom=0.75, threshold=0.6)


def invasion():
    scene(c1=(0.12, 0.02, 0.008), c2=(0.02, 0.025, 0.09), seed=53, density=(0.44, 0.8))
    K.camera((0, -14, 1.5), (0, 2, -0.8), lens=36)
    pc = V((3, 16, -24))
    R = 23.0
    planet(tuple(pc), R, "earth", sun=(-0.8, -0.25, 0.45), atmo=(0.3, 0.5, 1.0), seed=4, atmo_h=1.025, tilt=(1.2, 0.5, 2.0))
    rim((-0.85, -0.2, 0.4), (1.0, 0.78, 0.55), 2.6, (1.0, 0.25, 0.08), 2.2)
    K.point((-10, -8, 8), (1.0, 0.7, 0.5), 2500, 2)
    rng = random.Random(6)

    def surf(x, z):
        d = math.sqrt(max(R * R - (x - pc.x) ** 2 - (z - pc.z) ** 2, 0))
        return V((x, pc.y - d, z))
    for i, (x, z) in enumerate(((-4, -5.5), (1.5, -4.2), (6, -6), (0, -8), (9, -3.6), (-9, -7))):
        p = surf(x, z)
        n = (p - pc).normalized()
        flare(tuple(p + n * 0.5), rng.uniform(0.7, 1.5), (1.0, 0.32, 0.03), 3.5, 0.3, 0.6)
    # landing craft streaking down
    for i in range(11):
        a = V((rng.uniform(-5, 9), rng.uniform(-3, 1.5), rng.uniform(-0.2, 2.6)))
        b = surf(a.x + rng.uniform(-3.5, -1.0), rng.uniform(-6.0, -3.5))
        d = (b - a).normalized()
        p = a.lerp(b, rng.uniform(0.12, 0.45))
        ship("transport", tuple(p), tuple(d), rng.uniform(0.55, 0.9), trail=0)
        streak = [p - d * 2.6, p - d * 1.0, p + d * 0.3]
        K.tube(streak, [0.005, 0.07, 0.11], K.glow_mat(lambda nt: ((1.0, 0.35, 0.04), 1.6)), n=10)
        K.tube(streak[1:], [0.004, 0.035], K.emit((1.0, 0.7, 0.3), 9), n=8)
    v = ship("vrakh_huge", (-4.6, -1.5, 2.6), (0.92, 0.32, -0.16), 8.6, roll=0.28, trail=0.8)
    ship("vrakh_large", (7.0, 3.0, 3.4), (0.8, 0.5, -0.2), 4.4, roll=0.2)
    ship("vrakh_medium", (8.6, -1.0, 0.6), (0.85, 0.4, -0.3), 2.2)
    ship("vrakh_medium", (-8.0, 6, 0.2), (0.85, 0.4, -0.25), 2.2)
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and "meta" in o:
            o.visible_shadow = False
    for g in sorted(guns(v), key=lambda g: g.y)[:3]:
        t = surf(g.x + 4.5 + rng.uniform(-1, 1), rng.uniform(-6, -4.5))
        beam(g, t, (1.0, 0.18, 0.03), 0.022, 9)
        flare(tuple(t + V((0, -0.6, 0.2))), 0.9, (1.0, 0.45, 0.1), 4.0, 0.3)
    K.render("invasion", bloom=0.75)


def contact():
    scene(c1=(0.02, 0.06, 0.18), c2=(0.11, 0.025, 0.17), seed=61, density=(0.4, 0.76), c3=(0.0, 0.1, 0.12))
    K.camera((0, -14, 0.4), (0, 0, 0), lens=42)
    rim((-0.35, -0.75, 0.55), (0.95, 0.93, 1.0), 3.2, (0.6, 0.4, 1.0), 2.5)
    planet((0, 46, -30), 24, "gas", sun=(-0.4, -0.3, 0.8), atmo=(0.45, 0.35, 0.9), seed=3)
    a = ship("terran_large", (-4.2, 0.4, -0.5), (0.86, -0.5, 0.04), 5.3, roll=0.2, trail=0.7)
    b = ship("aethari_large", (4.2, 0.4, 0.4), (-0.86, -0.5, -0.04), 4.8, roll=-0.12, trail=0.7)
    mid = V((0.1, -0.2, 0.0))
    ring = K.emit((0.45, 0.85, 1.0), 4)
    for i, R in enumerate((0.28, 0.55, 0.85)):
        K.torus(tuple(mid), R, 0.014 - i * 0.003, ring, rot=(PI / 2, 0, 0), n=128, m=6)
        for sx in (-1, 1):
            K.torus(tuple(mid + V((sx * R * 0.9, 0, 0))), R * 0.55, 0.008, ring, rot=(0, PI / 2, 0), n=96, m=5)
    flare(tuple(mid), 2.3, (0.45, 0.7, 1.0), 2.6, 1.4, 0.5)
    K.point(tuple(mid + V((0, -0.8, 0))), (0.4, 0.75, 1.0), 120, 0.4)
    motes(160, ((-8, 8), (-3, 6), (-4, 4)), (0.003, 0.012), (0.6, 0.8, 1.0), 5)
    K.render("contact", bloom=0.75, threshold=0.6)


def victory():
    scene(c1=(0.14, 0.075, 0.015), c2=(0.02, 0.05, 0.17), seed=67, density=(0.42, 0.78))
    K.camera((0, -18, -2.2), (0, 0, 0.6), lens=36)
    planet((0, 36, -33), 29, "earth", sun=(0.0, 0.45, 0.85), atmo=(1.0, 0.55, 0.14), seed=29, atmo_h=1.04)
    flare((0, 44, -1.5), 24, (1.0, 0.7, 0.25), 3.2, 1.2, 0.8)
    K.sun((0.1, 0.8, 0.35), (1.0, 0.72, 0.3), 6.0)
    K.sun((-0.55, -0.7, 0.45), (1.0, 0.86, 0.62), 2.6)
    K.sun((0.8, -0.3, -0.3), (0.3, 0.45, 1.0), 1.0)
    h = (0.0, -0.93, 0.3)
    ship("terran_huge", (0.0, 1.0, 0.1), (0.62, -0.76, 0.18), 10.5, trail=0.8)
    for sx in (-1, 1):
        ship("terran_large", (sx * 7.0, 5.0, 0.3), (sx * 0.06, -0.95, 0.24), 4.6)
        ship("terran_medium", (sx * 10.5, 9.0, 2.2), (sx * 0.05, -0.95, 0.24), 2.7)
        for k in range(3):
            ship("terran_small", (sx * (3.6 + k * 2.1), -2.5 + k * 1.6, 3.2 + k * 0.65), (0, -0.8, 0.45), 1.0, trail=1.6)
    rng = random.Random(3)
    cols = [(1.0, 0.7, 0.2), (0.4, 0.7, 1.0), (1.0, 0.35, 0.15)]
    for x, z, r, ci in ((-9.5, 4.8, 1.7, 0), (9.0, 5.6, 1.5, 1), (-4.0, 6.6, 1.0, 2), (5.0, 6.9, 0.9, 0),
                        (12.5, 1.6, 1.0, 2), (-13, 0.6, 1.1, 1)):
        m = K.emit(cols[ci], 7)
        c = V((x, 8, z))
        for i in range(70):
            d = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            a = r * 0.75 * rng.uniform(0.5, 1.0)
            K.tube([c + d * a * 0.6, c + d * a + V((0, 0, -0.08 * a))], [0.003, 0.02], m, n=4)
            K.ellipsoid(tuple(c + d * a + V((0, 0, -0.08 * a))), (0.033,) * 3, m, sub=1)
    motes(300, ((-14, 14), (-6, 14), (-6, 9)), (0.004, 0.022), (1.0, 0.75, 0.25), 5)
    K.render("victory", bloom=0.75, threshold=0.64)


def defeat():
    scene(c1=(0.03, 0.035, 0.055), c2=(0.075, 0.012, 0.008), seed=71, density=(0.44, 0.8), stars=0.6)
    K.camera((0, -14, 0.5), (0, 0, -0.2), lens=40, roll=-0.12)
    planet((-12, 28, -13), 15, "lava", sun=(0.2, -0.3, 0.8), atmo=(0.6, 0.1, 0.03), seed=8)
    K.sun((-0.7, -0.3, 0.55), (0.55, 0.65, 0.85), 2.2)
    K.sun((0.6, 0.5, -0.1), (1.0, 0.2, 0.05), 2.5)
    s = ship("terran_huge", (0.3, 0.6, -0.1), (-0.82, -0.45, -0.22), 11.5, roll=0.35, trail=0, emis=1.5)
    split(s, (-0.3, 0, 0), (1, 0.3, 0.15), (-1.2, -0.3, -0.7), (1.5, 0.45, 0.65), rotA=(0.12, -0.15, 0.06),
          rotB=(-0.3, 0.2, -0.14), seed=9)
    explosion((0.4, 1.1, 0.0), 2.5, seed=14, power=0.85, sparks=90, debris=55)
    explosion((-3.4, -1.0, -1.5), 0.7, seed=22, power=0.8, sparks=20, debris=8)
    explosion((4.2, 0.6, 1.4), 0.9, seed=25, power=0.7, sparks=25, debris=8)
    motes(350, ((-9, 9), (-6, 6), (-5, 5)), (0.004, 0.022), (1.0, 0.3, 0.03), 7)
    ship("transport", (-5.6, -2.5, 2.4), (-0.85, -0.4, 0.25), 1.1, trail=1.3)
    ship("vrakh_large", (8.5, 14, 4.0), (-0.9, -0.3, -0.1), 4.8)
    ship("vrakh_medium", (-7.0, 16, 5.0), (0.6, -0.7, -0.2), 2.6)
    K.render("defeat", bloom=0.8, threshold=0.62, vignette=0.55,
             post=lambda a: a * 0.82 + a.mean(axis=2, keepdims=True) * 0.18)


def leviathan():
    scene(c1=(0.0, 0.085, 0.1), c2=(0.07, 0.015, 0.14), seed=73, density=(0.4, 0.76), c3=(0.0, 0.06, 0.1))
    K.camera((0, -16, -0.8), (0, 0, 0.2), lens=36)
    K.sun((-0.45, -0.55, 0.65), (0.82, 0.92, 1.0), 3.4)
    K.sun((0.55, 0.7, 0.2), (0.15, 1.0, 0.85), 4.0)
    K.sun((-0.7, 0.5, -0.5), (0.75, 0.2, 1.0), 2.5)
    ship("leviathan", (2.4, 3.0, 0.4), (-0.78, -0.6, -0.04), 17.0, roll=0.12, trail=0, emis=6)
    K.point((-3.2, -3.6, -0.6), (1.0, 0.3, 0.55), 90, 0.4)
    s1 = ship("terran_medium", (-4.7, -2.8, -2.0), (0.75, 0.45, 0.42), 2.3, roll=0.3, trail=1.1)
    s2 = ship("terran_small", (-5.3, -1.0, 2.5), (0.9, 0.35, -0.3), 1.2, trail=1.3)
    s3 = ship("terran_small", (4.4, -4.0, -2.4), (-0.55, 0.7, 0.4), 1.1, trail=1.3)
    for s, t in ((s1, V((-2.7, -1.8, -0.3))), (s2, V((-2.0, -0.6, 0.9)))):
        for g in guns(s)[:2]:
            beam(g, t + (g - s.location) * 0.2, (0.2, 0.65, 1.0), 0.022, 11)
        flare(tuple(t + V((0, -0.3, 0))), 0.8, (0.5, 0.8, 1.0), 4.0, 0.5, 0.8)
    rocks(45, lambda r, i: ((r.uniform(-18, 18), r.uniform(8, 30), r.gauss(-4.5, 2.6)), r.uniform(0.15, 0.9)), seed=33)
    motes(500, ((-12, 12), (-5, 16), (-7, 7)), (0.004, 0.022), (0.2, 1.0, 0.85), 3)
    K.render("leviathan", bloom=0.7)


def boom():
    scene(96, c1=(0.04, 0.03, 0.1), c2=(0.1, 0.025, 0.015), seed=83, density=(0.45, 0.8))
    K.camera((0, -13, 0.3), (0, 0, 0), lens=42)
    K.sun((-0.6, -0.55, 0.55), (0.75, 0.85, 1.0), 2.6)
    K.sun((0.8, 0.4, 0.2), (1.0, 0.4, 0.1), 2.0)
    s = ship("vrakh_large", (0.0, 0.2, 0.0), (0.88, -0.36, 0.16), 8.4, roll=0.3, trail=0, emis=3)
    split(s, (0.1, 0, 0), (1, -0.2, 0.25), (-2.3, -0.6, -0.7), (2.3, -0.6, 0.75), rotA=(0.2, -0.18, 0.1),
          rotB=(-0.25, 0.22, -0.08), seed=2)
    explosion((0.1, 1.2, 0.1), 2.5, seed=1, power=0.9, sparks=200, debris=70)
    explosion((-2.9, -0.8, -0.9), 0.9, seed=31, power=0.9, sparks=60, debris=10)
    flare((0.1, -1.6, 0.1), 3.8, (1.0, 0.55, 0.15), 0.9, 1.4, 0.8)
    ship("terran_small", (-4.2, -3.6, 2.0), (-0.85, -0.3, 0.35), 1.5, roll=0.7, trail=1.6)
    ship("terran_small", (-5.8, -1.0, 1.2), (-0.85, -0.3, 0.25), 1.2, roll=0.4, trail=1.6)
    K.render("boom", bloom=0.8, threshold=0.66)


EVENTS = {f.__name__: f for f in (title, colony, council, supernova, plague, pirates, derelict, riftstorm,
                                  throneworld, discovery, invasion, contact, victory, defeat, leviathan, boom)}
