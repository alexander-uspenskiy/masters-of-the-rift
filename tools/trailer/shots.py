"""Animated trailer shots, built from the game's own Blender scenes.
    blender -b -P tools/trailer/shots.py -- <out dir> [scale=1] [samples=40] [step=1] [shot ...]
Frames go to <out>/<shot>/0000.png at 24 fps; frames that exist are skipped, so a stopped render resumes."""
import sys, os, math, random, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "blender"))
import bpy
from mathutils import Vector as V, Matrix, Quaternion
import artkit as K, portraits as P, events as E

A = sys.argv[sys.argv.index("--") + 1:]
OUT, SCALE, SAMPLES, STEP = A[0], float(A[1]), int(A[2]), int(A[3])
FPS = 24
REC = {}                                    # what the current scene made: ships, beams, booms, flares, boards


# ---- record what a scene builds, so it can move
def recorder(mod, name, key):
    real = getattr(mod, name)

    def wrap(*a, **k):
        before = set(bpy.data.objects)
        r = real(*a, **k)
        REC.setdefault(key, []).append({"args": a, "kw": k, "obj": r, "made": [o for o in bpy.data.objects if o not in before]})
        return r
    setattr(mod, name, wrap)
    return real


recorder(E, "beam", "beams"); recorder(E, "explosion", "booms"); recorder(E, "split", "splits"); recorder(E, "ship", "ships")
_bb = E.billboard


def billboard(pos, size, fn, cam=None, roll=0.0):
    o = _bb(pos, size, fn, cam, roll)
    REC.setdefault("boards", []).append({"obj": o, "roll": roll, "spin": 0.0})
    return o


E.billboard = billboard
_tube = K.tube


def tube(*a, **k):                          # a tube made right after a landing craft is its trail
    o = _tube(*a, **k)
    if REC.get("ships") and REC["ships"][-1]["args"][0] == "transport":
        REC["ships"][-1].setdefault("trail", []).append(o)
    return o


K.tube = tube
_reset = K.reset
K.reset = lambda w, h, *a, **k: _reset(1920, 1080, 96)
K.render = lambda *a, **k: None


def build(fn):
    REC.clear()
    fn()
    bpy.context.view_layer.update()
    for key in ("ships", "beams", "booms"):
        for r in REC.get(key, []):
            objs = ([r["obj"]] + r.get("trail", [])) if key == "ships" else [o for o in r["made"] if o.parent is None]
            alive = []
            for o in objs:
                try:
                    alive.append((o, o.matrix_world.copy()))
                except ReferenceError:      # the ship was split in two
                    pass
            r["base"] = alive


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def heading(r):
    a = r["args"]
    return V(a[2]).normalized()


def fly(i, dist, u):
    r = REC["ships"][i]
    for o, m in r["base"]:
        o.matrix_world = Matrix.Translation(heading(r) * dist * u) @ m


def look(cam, pos, target, roll=0.0, lens=None):
    cam.location = pos
    cam.rotation_euler = ((V(target) - V(pos)).to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(roll, 3, "Z")).to_euler()
    if lens:
        cam.data.lens = lens


def show(objs, on):
    for o in objs:
        o.hide_render = not on


def shoot(name, n, fn):
    sc = bpy.context.scene
    sc.render.resolution_percentage = int(SCALE * 100)
    sc.cycles.samples = SAMPLES
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.compression = 25
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    t0 = time.time()
    done = 0
    for i in range(0, n, STEP):
        path = os.path.join(OUT, name, "%04d.png" % i)
        if os.path.exists(path):
            continue
        fn(i / (n - 1), i / FPS)
        for b in REC.get("boards", []):
            o = b["obj"]
            if b.get("fixed"):
                continue
            q = (sc.camera.location - o.location).to_track_quat("Z", "Y")
            o.rotation_euler = (q.to_matrix() @ Matrix.Rotation(b["roll"] + b["spin"], 3, "Z")).to_euler()
        sc.cycles.seed = i
        tmp = path + ".part.png"
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, path)               # a killed render never leaves half a frame
        done += 1
    print("SHOT %s %d frames %.0fs" % (name, done, time.time() - t0), flush=True)


# ---- the shots
def visor():
    bokeh, cam_fn = P.bokeh, K.camera
    P.bokeh = lambda *a, **k: None
    build(P.terran)
    P.bokeh = bokeh
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            c = sum((o.matrix_world @ V(b) for b in o.bound_box), V()) / 8
            if c.y > 4 or c.y < -3:
                bpy.data.objects.remove(o)
    vis = bpy.data.materials["visor"]
    b = K.bsdf_of(vis)
    for l in list(b.inputs["Emission Strength"].links):
        vis.node_tree.links.remove(l)
    b.inputs["Emission Strength"].default_value = 0
    K.ellipsoid((0, 0.05, -0.25), (0.5, 0.5, 0.4), bpy.data.materials["dark"], sub=4)
    K.sky((0.02, 0.06, 0.2), (0.16, 0.025, 0.18), 1.0, 1.5, 1.0, seed=21, density=(0.43, 0.76), c3=(0, 0.09, 0.13))
    REC.clear()
    cam = K.camera((2.5, -9.0, 0.35), (0.3, 0, 0.5), lens=72)
    f = (V((0.3, 0, 0.5)) - cam.location).normalized()
    r = f.cross(V((0, 0, 1))).normalized()
    u = r.cross(f)

    def at(x, y, d):
        return cam.location + f * d + r * (x * 0.25 * d) + u * (y * 0.14 * d)
    E.rift(at(0.6, 0.35, 40), 9.0, roll=0.45, squash=0.62, power=1.1)
    E.planet(at(-0.85, -0.7, 46), 7.0, "earth", sun=(0.7, -0.55, 0.55), atmo=(0.15, 0.45, 1.0), seed=23, tilt=(-0.15, -0.3, 1.0))
    E.ship("terran_huge", at(-0.62, 0.62, 28), r * -0.8 + u * 0.12 - f * 0.6, 4.6, roll=0.25)
    E.ship("terran_small", at(-0.78, 0.2, 22), r * -0.8 + u * 0.12 - f * 0.6, 1.0, roll=0.3)
    REC["ships"] = [dict(x, base=[(x["obj"], x["obj"].matrix_world.copy())]) for x in REC["ships"]]
    p = V((-4.0, -14, 3.0))
    m = E.rift(p, 13.0, roll=0.5, squash=0.75, power=1.5)
    REC["boards"][-1]["fixed"] = True
    base = (V((0, 0, 0.6)) - p).to_track_quat("Z", "Y").to_matrix()
    m.visible_glossy, m.visible_camera = True, False
    rng = random.Random(5)
    star = [K.emit(c, 14) for c in ((.8, .9, 1), (1, .8, .55), (.55, .75, 1))]
    for _ in range(150):
        s = K.ellipsoid((rng.uniform(-9, 9), rng.uniform(-15, -11), rng.uniform(-3, 8)), (rng.uniform(.012, .035),) * 3, rng.choice(star), sub=1)
        s.visible_camera = s.visible_diffuse = False
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.location.y < -1:
            o.visible_glossy = False
    K.sun((0.5, -0.7, 0.6), (1.0, 0.92, 0.82), 1.6)
    K.area((-4.5, 2.5, 2.5), (0.6, 0.25, 1.0), 500, 1.5, (0, 0, .5))
    K.area((4, 2.5, 2.8), (0.2, 0.8, 1.0), 500, 1.5, (0, 0, .5))

    def fr(k, t):
        e = smooth(k)
        look(cam, V((2.5, -9.0, 0.35)).lerp(V((0.55, -5.6, 0.75)), e), V((0.35, 0, 0.5)).lerp(V((-0.12, 0, 0.66)), e), 0.03 * (1 - e))
        m.rotation_euler = (base @ Matrix.Rotation(0.5 - t * 0.5, 3, "Z")).to_euler()
        REC["boards"][0]["spin"] = -t * 0.06
        fly(0, 1.6, k)
        fly(1, 2.6, k)
    shoot("visor", 60, fr)


def world(name, n, kind, seed, sun, atmo, light, sky, craft, sweep):
    def make():
        E.scene(**sky)
        K.camera((0, -13, 0), (0, 0, 0), lens=34)
        E.planet((3, 15, -20.5), 19, kind, sun=sun, atmo=atmo, seed=seed, atmo_h=1.022)
        E.rim(sun, light, 4.5, (0.25, 0.45, 1.0), 1.6)
        for c in craft:
            E.ship(*c[0], **c[1])
    build(make)
    cam = bpy.context.scene.camera

    def fr(k, t):
        look(cam, V((-sweep + 2 * sweep * k, -13 + 1.6 * k, 0.9 - 0.7 * k)), V((-0.4 * sweep + sweep * k, 0, -0.7)), 0.07 - 0.1 * k)
        for i, c in enumerate(craft):
            fly(i, c[2], k)
    shoot(name, n, fr)


def desert():
    world("desert", 24, "desert", 5, (-0.8, -0.35, 0.45), (0.9, 0.45, 0.2), (1.0, 0.8, 0.55),
          dict(c1=(0.03, 0.03, 0.09), c2=(0.1, 0.04, 0.03), seed=12, density=(0.45, 0.8)),
          [(("terran_medium", (-3.2, -1.5, -0.7), (0.9, 0.38, -0.05), 4.6), dict(roll=0.3), 3.0),
           (("terran_small", (-0.6, -3.6, 1.2), (0.9, 0.38, -0.05), 1.1), dict(roll=0.35), 4.2),
           (("terran_small", (-5.2, -3.4, 1.7), (0.9, 0.38, -0.05), 1.1), dict(roll=0.2), 4.0)], 1.3)


def lava():
    world("lava", 20, "lava", 8, (0.75, -0.2, 0.5), (1.0, 0.3, 0.08), (1.0, 0.75, 0.6),
          dict(c1=(0.09, 0.02, 0.02), c2=(0.02, 0.03, 0.1), seed=33, density=(0.44, 0.8)),
          [(("syllith_large", (3.6, -0.8, 0.1), (-0.9, 0.36, -0.03), 5.4), dict(roll=-0.3), 3.0),
           (("syllith_small", (1.0, -4.0, -1.5), (-0.9, 0.36, -0.03), 1.1), dict(roll=-0.4), 4.4),
           (("syllith_small", (5.0, -3.8, 1.8), (-0.9, 0.36, -0.03), 1.0), dict(roll=-0.2), 4.4)], -1.3)


def colony():
    build(E.colony)
    cam = bpy.context.scene.camera

    def fr(k, t):
        look(cam, (0.9 - 1.6 * k, -12 + 1.5 * k, 0.4 - 0.5 * k), (0.2 + 0.2 * k, 0, 0.0), -0.03 + 0.05 * k)
        for i, d in enumerate((1.3, 1.9, 1.7, 2.6)):
            fly(i, d, k)
    shoot("colony", 28, fr)


def discovery():
    build(E.discovery)
    cam = bpy.context.scene.camera

    def fr(k, t):
        look(cam, V((-2.2, -13, 0.2)).lerp(V((-0.6, -8.8, 0.9)), smooth(k)), V((0, 0, 0.2)).lerp(V((1.2, 0, 0.5)), smooth(k)))
        fly(0, 1.5, k)
        fly(1, 2.8, k)
    shoot("discovery", 48, fr)


def contact():
    build(E.contact)
    cam = bpy.context.scene.camera
    rings = [o for o in bpy.data.objects if o.type == "MESH" and o.data.materials and o not in [x["obj"] for x in REC["ships"]]
             and abs(o.matrix_world.translation.y + 0.2) < 0.01 and o.matrix_world.translation.length < 1.2]
    size = [o.scale.copy() for o in rings]
    flare = REC["boards"][-1]["obj"]
    fs = flare.scale.copy()

    def fr(k, t):
        look(cam, V((-1.6, -15.5, 1.3)).lerp(V((0.9, -11.8, 0.1)), smooth(k)), (0.1 * k, 0, 0.1), 0.02 - 0.04 * k)
        fly(0, 0.9, k)
        fly(1, 0.9, k)
        on = smooth((t - 0.6) / 0.7)
        for j, (o, s) in enumerate(zip(rings, size)):
            w = (t * 0.9 + j * 0.13) % 1.0
            o.scale = s * max(1e-3, on * (0.55 + 0.6 * w))
        flare.scale = fs * max(1e-3, on * (1 + 0.18 * math.sin(t * 9)))
    shoot("contact", 72, fr)


def leader(name, fn, eye):
    def go():
        build(fn)
        cam = bpy.context.scene.camera
        p0, aim = cam.location.copy(), V(eye)

        def fr(k, t):
            look(cam, p0.lerp(aim, 0.02 + 0.09 * k) + V((0.25 - 0.4 * k, 0, 0)), aim, 0.02 - 0.03 * k, 74)
        shoot(name, 12, fr)
    return go


def invasion():
    build(E.invasion)
    cam = bpy.context.scene.camera
    n_ship = len(REC["ships"])

    def fr(k, t):
        look(cam, V((-1.0, -15, 2.0)).lerp(V((1.2, -12.6, 1.0)), k), V((-0.6, 2, -0.6)).lerp(V((0.8, 2, -1.1)), k), 0.05 - 0.08 * k)
        for i in range(n_ship):
            fly(i, 4.6 if REC["ships"][i]["args"][0] == "transport" else 1.1, k)
        for j, b in enumerate(REC["beams"]):
            show([o for o, _ in b["base"]], (t * 1.6 + j * 0.31) % 1.0 < 0.62)
    shoot("invasion", 48, fr)


def boom():
    build(E.boom)
    cam = bpy.context.scene.camera
    halves = REC["splits"][0]["obj"]
    h0 = [o.matrix_world.copy() for o in halves]
    away = [V((-2.3, -0.6, -0.7)), V((2.3, -0.6, 0.75))]
    flare = REC["boards"][-1]["obj"]
    fs = flare.scale.copy()
    for b in REC["booms"]:                  # no loose block right in front of the flash
        c = V(b["args"][0])
        for o, m in b["base"]:
            d = m.translation - c
            if o.type == "MESH" and len(o.data.vertices) < 100 and d.y < 0 and math.hypot(d.x, d.z) < 1.6 and "ell" not in o.name and "tube" not in o.name:
                o.hide_render = True
    small = [r for r in REC["ships"] if r["args"][0] == "terran_small"]

    def fr(k, t):
        look(cam, (-0.8 + 1.4 * k, -14.5 + 1.5 * k, 0.5), (0, 0, 0), 0.03 - 0.06 * k)
        g = 1 - (1 - k) ** 2.2
        for o, m, d in zip(halves, h0, away):
            o.matrix_world = Matrix.Translation(d * (g * 1.35 - 0.95)) @ m
        for j, b in enumerate(REC["booms"]):
            c = V(b["args"][0])
            s = 0.18 + 1.25 * (1 - (1 - max(0, k - 0.12 * j)) ** 2.4)
            for o, m in b["base"]:
                o.matrix_world = Matrix.Translation(c) @ Matrix.Scale(s, 4) @ Matrix.Translation(-c) @ m
        flare.scale = fs * (0.4 + 1.9 * g)
        for r in small:
            for o, m in r["base"]:
                o.matrix_world = Matrix.Translation(heading(r) * 4.0 * k) @ m
    shoot("boom", 28, fr)


SHOTS = {"visor": visor, "desert": desert, "lava": lava, "colony": colony, "discovery": discovery, "contact": contact,
         "vrakh": leader("vrakh", P.vrakh, (0, -0.6, 0.5)), "syllith": leader("syllith", P.syllith, (0, -0.4, 0.5)),
         "aethari": leader("aethari", P.aethari, (0, -0.4, 0.5)), "invasion": invasion, "boom": boom}
for s in A[4:] or SHOTS:
    SHOTS[s]()
