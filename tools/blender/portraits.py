"""Leader portraits (imported by art.py)."""
import bpy, math, random
from mathutils import Vector as V, Matrix, Euler, noise
import artkit as K

PI = math.pi
PW, PH = 832, 1040


def bokeh(colors, n, box, size, strength, seed=3):
    """Out-of-focus lights behind the sitter."""
    rng = random.Random(seed)
    mats = [K.emit(c, strength) for c in colors]
    for _ in range(n):
        p = (rng.uniform(*box[0]), rng.uniform(*box[1]), rng.uniform(*box[2]))
        K.ellipsoid(p, (rng.uniform(*size),) * 3, rng.choice(mats), sub=1)


# =============================================================== Terran: helmeted admiral
def terran():
    K.reset(PW, PH, 96)
    K.sky((0.015, 0.07, 0.19), (0.03, 0.03, 0.12), 1.0, 1.8, 1.0, seed=3, density=(0.4, 0.78))
    navy = K.mottled(K.pbr("navy", (0.012, 0.022, 0.06), 0.1, 0.55), (0.01, 0.018, 0.05), (0.018, 0.032, 0.08),
                     3, 0.25, 60, 0.008)
    shell = K.mottled(K.pbr("shell", (0.55, 0.57, 0.58), 0.45, 0.3, coat=0.4), (0.42, 0.45, 0.48), (0.62, 0.63, 0.62),
                      2.5, 0.06, 40, 0.004)
    blue = K.pbr("blue", (0.03, 0.12, 0.34), 0.6, 0.3, coat=0.3)
    dark = K.pbr("dark", (0.012, 0.014, 0.018), 0.6, 0.38)
    gold = K.pbr("gold", (0.75, 0.48, 0.14), 1.0, 0.27)
    visor = K.pbr("visor", (0.02, 0.05, 0.09), 0.9, 0.07, coat=1.0)
    nt = K.NT(visor.node_tree)
    tc = nt.node("ShaderNodeTexCoord").outputs["Object"]
    sep = nt.node("ShaderNodeSeparateXYZ")
    nt.L.new(tc, sep.inputs[0])
    nt.L.new(nt.ramp(nt.remap(sep.outputs[2], 0.3, 0.95), [(0, (0.55, 0.22, 0.05)), (0.45, (0.06, 0.12, 0.2)),
                                                          (1, (0.015, 0.04, 0.12))]),
             K.bsdf_of(visor).inputs["Base Color"])
    ex = nt.math("ABSOLUTE", sep.outputs[0])
    eyes = nt.math("MULTIPLY", nt.math("POWER", nt.remap(nt.math("ABSOLUTE", nt.math("SUBTRACT", ex, 0.27)), 0, 0.2, 1, 0), 2),
                   nt.math("POWER", nt.remap(nt.math("ABSOLUTE", nt.math("SUBTRACT", sep.outputs[2], 0.66)), 0, 0.09, 1, 0), 2))
    K.bsdf_of(visor).inputs["Emission Color"].default_value = (0.3, 0.75, 1.0, 1)
    nt.L.new(nt.math("MULTIPLY", eyes, 0.9), K.bsdf_of(visor).inputs["Emission Strength"])
    led = K.emit((0.25, 0.65, 1.0), 7)
    amber = K.emit((1.0, 0.55, 0.12), 6)
    red = K.emit((1.0, 0.08, 0.04), 6)

    hz = 0.62  # head centre

    def helm_fn(u, p):
        # flatten the back-bottom, pull a chin guard forward
        if u.z < -0.45:
            p.z = -0.45 * 0.98 + (p.z + 0.45 * 0.98) * 0.6
            p.x *= 1 + (u.z + 0.45) * 0.35
        return p
    head = K.ellipsoid((0, 0.02, hz), (0.86, 0.92, 0.98), shell, sub=6, fn=helm_fn)

    # visor, rim, brow hood and chin guard: patches of slightly larger shells with smooth boundaries
    def surf(az, el, lift):
        u = V((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        return V((0, 0.02, hz)) + helm_fn(u, V((u.x * 0.86, u.y * 0.92, u.z * 0.98))) * lift

    def patch(name, mat, lift, az_max, bot, top, nu=96, nv=32):
        verts = []
        for jj in range(nv + 1):
            for ii in range(nu + 1):
                az = -az_max + 2 * az_max * ii / nu
                lo, hi = bot(az), top(az)
                verts.append(surf(az, lo + (hi - lo) * jj / nv, lift))
        faces = [(a, a + 1, a + nu + 2, a + nu + 1) for jj in range(nv) for a in
                 range(jj * (nu + 1), jj * (nu + 1) + nu)]
        return K.obj(name, verts, faces, mat)

    def vtop(az, g=0.0):
        a = abs(az) / 1.2
        return 0.3 + g - 0.16 * a ** 4 - max(0, a - 0.85) * 0.9

    def vbot(az, g=0.0):
        a = abs(az) / 1.2
        return -0.27 - g + 0.2 * a ** 2 + 0.09 * math.exp(-(az / 0.16) ** 2) + max(0, a - 0.85) * 0.5

    patch("rim", gold, 1.014, 1.24, lambda a: vbot(a, 0.045), lambda a: vtop(a, 0.045))
    patch("visor", visor, 1.026, 1.2, vbot, vtop)
    patch("chin", dark, 1.03, 1.35, lambda a: -0.92 + 0.05 * abs(a), lambda a: vbot(min(abs(a), 1.0)) - 0.11)
    patch("hood", blue, 1.05, 1.42, lambda a: vtop(min(abs(a), 1.2), 0.05), lambda a: vtop(min(abs(a), 1.2), 0.2))
    K.tube([surf(-1.42 + 2.84 * i / 60, vtop(min(abs(-1.42 + 2.84 * i / 60), 1.2), 0.2), 1.055) for i in range(61)],
           0.022, gold, n=8)
    K.tube([surf(-1.42 + 2.84 * i / 60, vtop(min(abs(-1.42 + 2.84 * i / 60), 1.2), 0.055), 1.065) for i in range(61)],
           0.03, dark, n=8)
    for sx in (-1, 1):
        for k in range(4):
            K.tube([surf(sx * (0.42 + k * 0.1), -0.46 - k * 0.012, 1.045), surf(sx * (0.42 + k * 0.1), -0.66, 1.045)],
                   0.018, shell, n=6)
    # HUD glints on the visor
    for el, a0, a1, w, m in ((0.16, -0.72, -0.34, 0.005, led), (0.11, -0.72, -0.52, 0.003, led),
                             (-0.08, 0.42, 0.72, 0.004, led), (-0.13, 0.54, 0.72, 0.003, amber)):
        pts = []
        for i in range(20):
            az = a0 + (a1 - a0) * i / 19
            u = V((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
            pts.append(V((0, 0.02, hz)) + V((u.x * 0.86, u.y * 0.92, u.z * 0.98)) * 1.034)
        K.tube(pts, w, m, n=6)
    # crest, brow plate, side modules
    crest = [V((0, 0.02 - math.cos(t) * 0.945, hz + math.sin(t) * 1.0)) for t in [0.72 + i * 0.07 for i in range(25)]]
    K.tube(crest, 0.085, blue, n=10, flat=0.55, up=(1, 0, 0))
    K.tube([p + V((0, 0, 0.055)) for p in crest[2:-2]], 0.014, gold, n=6)
    for sx in (-1, 1):
        K.tube([p + V((sx * 0.17, 0.02, -0.01)) for p in crest[3:]], 0.012, dark, n=6)
        K.ellipsoid((sx * 0.82, 0.05, hz - 0.08), (0.17, 0.36, 0.36), dark, sub=4)
        K.torus((sx * 0.975, 0.05, hz - 0.08), 0.22, 0.035, gold, rot=(0, PI / 2, 0))
        K.ellipsoid((sx * 0.985, 0.05, hz - 0.08), (0.04, 0.11, 0.11), blue, sub=3)
        K.ellipsoid((sx * 1.025, 0.05, hz - 0.08), (0.02, 0.035, 0.035), led, sub=2)
        K.tube(K.bez((sx * 0.92, -0.1, hz - 0.3), (sx * 0.85, -0.6, hz - 0.55), (sx * 0.6, -0.85, hz - 0.62),
                     (sx * 0.34, -0.83, hz - 0.6), 16), 0.035, dark, n=8)
        for k in range(3):
            K.bevel_box((sx * (0.34 + k * 0.1), -0.78 + k * 0.08, hz - 0.62), (0.03, 0.05, 0.12), dark, 0.008,
                        rot=(0, 0, sx * 0.5))
    K.bevel_box((0, -0.82, hz - 0.62), (0.34, 0.12, 0.17), dark, 0.035)
    K.bevel_box((0, -0.89, hz - 0.62), (0.2, 0.02, 0.022), led, 0)
    # rank stars on the brow
    for k in (-1, 0, 1):
        el = 0.53
        az = k * 0.13
        u = V((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        K.ellipsoid(V((0, 0.02, hz)) + V((u.x * 0.86, u.y * 0.92, u.z * 0.98)) * 1.02 + V((0, -0.035, 0)),
                    (0.036, 0.018, 0.036), gold, sub=1, smooth=False)
    # neck seal
    for k in range(4):
        K.torus((0, 0.03, -0.3 - k * 0.085), 0.5 + 0.015 * k, 0.055, dark)
    # collar and torso
    def torso_fn(u, p):
        p.x *= 1 + 0.55 * max(0, u.z) * abs(u.x) ** 0.5
        if u.z > 0.55:
            p.z = 0.55 * 1.2 + (p.z - 0.55 * 1.2) * 0.45
        return p
    K.ellipsoid((0, 0.12, -1.75), (1.45, 0.8, 1.25), navy, sub=6, fn=torso_fn)
    K.torus((0, 0.05, -0.66), 0.7, 0.13, shell)
    K.torus((0, 0.05, -0.55), 0.66, 0.028, gold)
    for sx in (-1, 1):
        # standing collar wings
        K.tube(K.bez((sx * 0.14, -0.72, -0.68), (sx * 0.55, -0.7, -0.55), (sx * 0.88, -0.2, -0.42),
                     (sx * 0.7, 0.45, -0.3), 20), [0.045 + 0.035 * math.sin(PI * i / 20) for i in range(21)], blue,
               n=10, flat=0.45)
        # pauldron with board
        K.ellipsoid((sx * 1.33, 0.1, -1.0), (0.62, 0.62, 0.36), shell, sub=5,
                    rot=Matrix.Rotation(sx * 0.42, 3, "Y"))
        K.ellipsoid((sx * 1.38, 0.08, -0.93), (0.54, 0.55, 0.33), blue, sub=5,
                    rot=Matrix.Rotation(sx * 0.42, 3, "Y"))
        for k in range(3):
            K.bevel_box((sx * (1.07 + k * 0.17), -0.42, -0.71 - k * 0.075), (0.085, 0.3, 0.035), gold, 0.012,
                        rot=(-0.35, sx * 0.42, 0))
        for k in range(7):
            x = sx * (0.95 + k * 0.13)
            K.tube([(x, -0.3 - 0.015 * k, -0.95 - k * 0.04), (x + sx * 0.03, -0.45, -1.28 - k * 0.075)],
                   0.022, gold, n=6)
        # chest seams
        K.tube(K.bez((sx * 0.1, -0.73, -0.82), (sx * 0.25, -0.8, -1.2), (sx * 0.45, -0.74, -1.6),
                     (sx * 0.62, -0.62, -2.1), 16), 0.016, gold, n=6)
    # ribbons and insignia
    cols = [(0.6, 0.03, 0.02), (0.02, 0.1, 0.5), (0.7, 0.5, 0.05), (0.02, 0.3, 0.1), (0.5, 0.5, 0.52)]
    for r in range(3):
        for i in range(4):
            m = K.pbr("rib", cols[(i * 2 + r) % 5], 0.1, 0.5)
            K.bevel_box((0.38 + i * 0.125, -0.73 + i * 0.022, -1.16 - r * 0.075), (0.11, 0.035, 0.055), m, 0.006,
                        rot=(-0.12, 0, 0.18))
    K.ellipsoid((-0.52, -0.73, -1.2), (0.13, 0.04, 0.13), gold, sub=1, smooth=False)
    K.torus((-0.52, -0.73, -1.2), 0.17, 0.016, gold, rot=(PI / 2, 0, 0.15))
    K.ellipsoid((-0.52, -0.77, -1.2), (0.045, 0.02, 0.045), led, sub=2)
    # bridge frame behind, out of focus
    frame = K.pbr("frame", (0.05, 0.07, 0.11), 0.8, 0.4)
    for sx in (-1, 1):
        K.bevel_box((sx * 3.4, 5.5, 0.5), (0.32, 0.3, 9), frame, 0.06, rot=(0, sx * 0.2, 0))
    K.bevel_box((0, 5.6, -1.9), (10, 0.4, 0.7), frame, 0.08)
    bokeh([(0.2, 0.6, 1.0), (1.0, 0.55, 0.2), (0.6, 0.8, 1.0)], 46, ((-3.2, 3.2), (5.0, 5.4), (-2.6, -1.3)),
          (0.02, 0.06), 9)
    K.area((-3.2, -3.4, 2.4), (1.0, 0.93, 0.85), 180, 2.2, (0, 0, 0))
    K.area((3.4, 0.8, 1.6), (0.15, 0.45, 1.0), 420, 1.4, (0, 0, 0.2))
    K.area((-3.2, 1.4, 0.8), (0.4, 0.75, 1.0), 260, 1.0, (0, 0, 0.2))
    K.area((1.6, -3.2, -0.4), (0.35, 0.45, 0.7), 35, 2.5, (0, 0, 0))
    K.area((0, -1.6, 3.6), (0.8, 0.88, 1.0), 70, 1.2, (0, 0, 0.6))
    # soft boxes give the visor something to reflect
    for x, z, w, h, col, s in ((-3.2, 2.2, 0.14, 2.4, (0.5, 0.75, 1.0), 2.5), (3.4, -0.2, 0.1, 2.6, (1.0, 0.6, 0.3), 2),
                               (0.6, 3.6, 2.6, 0.08, (0.9, 0.95, 1.0), 1.5)):
        p = K.bevel_box((x, -4.2, z), (w, 0.05, h), K.emit(col, s), 0)
        p.visible_camera = False
    K.camera((2.4, -9.2, 0.5), (0, 0, -0.12), lens=100, fstop=0.55, focus=(0, -0.9, 0.6))
    K.render("portrait_terran", bloom=0.55, threshold=0.7, vignette=0.45)


# =============================================================== Vrakh: saurian warlord
def vrakh():
    K.reset(PW, PH, 96)
    K.sky((0.3, 0.045, 0.008), (0.16, 0.008, 0.012), 1.0, 1.7, 0.4, seed=8, base=(0.008, 0.002, 0.002),
          density=(0.4, 0.75))
    R = random.Random(5)
    skin = K.pbr("skin", (0.1, 0.035, 0.02), 0.05, 0.42, coat=0.15)
    bone = K.mottled(K.pbr("bone", (0.45, 0.33, 0.18), 0.0, 0.38), (0.2, 0.13, 0.06), (0.62, 0.48, 0.28), 5, 0.35, 30, 0.015)
    horn = K.mottled(K.pbr("horn", (0.2, 0.13, 0.08), 0.1, 0.32), (0.035, 0.022, 0.016), (0.3, 0.19, 0.09), 3.5, 0.3,
                     24, 0.015)
    steel = K.mottled(K.pbr("steel", (0.09, 0.085, 0.085), 0.95, 0.34), (0.045, 0.042, 0.045), (0.17, 0.14, 0.12),
                      3, 0.35, 14, 0.02)
    crim = K.mottled(K.pbr("crim", (0.22, 0.008, 0.008), 0.55, 0.32, coat=0.3), (0.09, 0.004, 0.004),
                     (0.3, 0.012, 0.008), 2.5, 0.15, 20, 0.01)
    mouth = K.pbr("mouth", (0.05, 0.004, 0.004), 0.0, 0.3)

    # ---- head: union of blobs, voxel fused.  Faces -Y.
    def E(c, r, rx=0.0):
        return K.ellipsoid(c, r, sub=4, rot=Matrix.Rotation(rx, 3, "X"))
    parts = [E((0, 0.15, 0.55), (0.66, 0.8, 0.6)),                 # cranium
             E((0, -0.35, 0.46), (0.5, 0.65, 0.36), 0.14),          # bridge
             E((0, -0.85, 0.3), (0.35, 0.62, 0.27), 0.16),          # snout
             E((0, -1.32, 0.2), (0.28, 0.27, 0.22), 0.1),           # nose
             E((0, -0.1, 0.2), (0.62, 0.62, 0.4))]
    for sx in (-1, 1):
        parts += [K.tube(K.bez((sx * 0.12, -1.0, 0.52), (sx * 0.34, -0.8, 0.72), (sx * 0.6, -0.45, 0.96),
                               (sx * 0.76, 0.2, 0.86), 16), [0.07 + 0.11 * math.sin(PI * i / 18) for i in range(17)]),
                  E((sx * 0.5, -0.05, 0.14), (0.3, 0.45, 0.3)),      # cheek
                  E((sx * 0.17, -1.42, 0.34), (0.11, 0.13, 0.1))]    # nostril bump
    neck = K.tube([(0, 0.45, 0.35), (0, 0.55, -0.25), (0, 0.48, -0.85), (0, 0.4, -1.5)], [0.58, 0.55, 0.66, 0.9], n=24)
    head = K.remesh(K.join(parts + [neck]), 0.016, 5, skin)
    # lower jaw, slightly open
    jp = [E((0, -0.62, -0.2), (0.3, 0.68, 0.16), -0.06), E((0, -1.1, -0.19), (0.21, 0.25, 0.13)),
          E((0, -0.1, -0.12), (0.52, 0.45, 0.28))]
    for sx in (-1, 1):
        jp.append(K.tube([(sx * 0.52, 0.1, 0.12), (sx * 0.4, -0.35, -0.2), (sx * 0.14, -1.15, -0.2)], [0.2, 0.17, 0.09]))
    jaw = K.remesh(K.join(jp), 0.016, 4, skin)

    # sockets, nostrils, mouth line
    def carve(o):
        def fn(co, n):
            d = 0.0
            for sx in (-1, 1):
                e = (co - V((sx * 0.45, -0.63, 0.53))).length
                d -= 0.13 * math.exp(-(e / 0.16) ** 2)
                nz = (co - V((sx * 0.16, -1.55, 0.3))).length
                d -= 0.07 * math.exp(-(nz / 0.055) ** 2)
            return d
        K.displace(o, fn)
    carve(head)

    # scales: cells of a jittered lattice, raised centres and deep grooves; bigger on top
    def scales(o, freq=11.5, amp=0.03):
        def fn(co, n):
            top = max(0.0, n.z)
            f = freq * (1.0 - 0.35 * top)
            q = V((co.x * f, co.y * f * 0.85, co.z * f))
            d = noise.voronoi(q, distance_metric="DISTANCE")[0]
            edge = max(0.0, min(1.0, (d[1] - d[0]) * 2.6))
            fine = noise.noise(co * 40) * 0.004
            return amp * (edge ** 0.55) * (1 - 0.5 * min(1, max(0, -co.y - 1.1) * 2)) + fine - amp * 0.45
        K.displace(o, fn)
    scales(head)
    scales(jaw, 13, 0.024)
    # skin colour: darker grooves and dorsal stripe
    nt = K.NT(skin.node_tree)
    geo = nt.node("ShaderNodeNewGeometry")
    point = geo.outputs["Pointiness"]
    tc = nt.node("ShaderNodeTexCoord").outputs["Object"]
    blotch = nt.ramp(nt.noise(tc, 2.2, 5), [(0.38, (0.055, 0.016, 0.01)), (0.55, (0.2, 0.06, 0.022)),
                                           (0.72, (0.11, 0.05, 0.022))])
    groove = nt.remap(point, 0.42, 0.56, 0.12, 1.5)
    col = nt.mix(1.0, blotch, nt.ramp(nt.math("MULTIPLY", groove, 0.667), [(0, (0, 0, 0)), (1, (1.5, 1.5, 1.5))]),
                 "MULTIPLY")
    nt.L.new(col, K.bsdf_of(skin).inputs["Base Color"])

    # eyes
    iris = K.pbr("iris", (0.8, 0.35, 0.02), 0.0, 0.05, emis=(1.0, 0.45, 0.02), strength=2.2, coat=1.0)
    pupil = K.pbr("pupil", (0.0, 0.0, 0.0), 0.0, 0.03)
    for sx in (-1, 1):
        c = V((sx * 0.40, -0.60, 0.52))
        K.ellipsoid(c, (0.105, 0.105, 0.098), iris, sub=4)
        look = V((sx * 0.45, -1, 0.0)).normalized()
        K.ellipsoid(c + look * 0.098, (0.018, 0.02, 0.078), pupil, sub=3, rot=Matrix.Rotation(sx * 0.42, 3, "Z"))
        # lids
        for up in (1, -1):
            K.tube(K.bez(c + V((-0.14 * sx, -0.08, up * 0.015)), c + V((-0.03 * sx, -0.13, up * 0.11)),
                         c + V((0.1 * sx, -0.08, up * 0.12)), c + V((0.16 * sx, 0.03, up * 0.02 + 0.02)), 16),
                   [0.02 + 0.03 * math.sin(PI * i / 16) * (1.3 if up > 0 else 0.8) for i in range(17)], skin, n=10)
        # brow scutes
        for k in range(5):
            p0 = V((sx * (0.27 + k * 0.11), -0.8 + k * 0.17, 0.75 + k * 0.045))
            K.horn(p0, p0 + V((sx * 0.02, 0.05, 0.07)), p0 + V((sx * 0.04, 0.12, 0.13)),
                   p0 + V((sx * 0.07, 0.25, 0.15 + k * 0.012)), 0.07 + k * 0.006, horn, n=14, sides=8)
        # great horns
        K.horn((sx * 0.45, 0.05, 0.9), (sx * 0.95, 0.35, 1.45), (sx * 1.15, 0.8, 1.6), (sx * 0.98, 1.05, 2.15),
               0.19, horn, n=60, ridges=0.1, tip=0.03)
        K.horn((sx * 0.66, 0.15, 0.55), (sx * 1.15, 0.3, 0.6), (sx * 1.45, 0.2, 0.85), (sx * 1.5, -0.15, 1.25),
               0.12, horn, n=40, ridges=0.08)
        # jaw spikes and chin frill
        for k in range(5):
            p0 = V((sx * (0.55 - k * 0.012), 0.12 - k * 0.16, -0.05 - k * 0.04))
            K.horn(p0, p0 + V((sx * 0.14, 0.06, -0.04)), p0 + V((sx * 0.22, 0.13, -0.1)),
                   p0 + V((sx * (0.3 - k * 0.03), 0.24, -0.2 + k * 0.012)), 0.065 - k * 0.006, horn, n=12, sides=8)
        # teeth
        for k in range(8):
            y = -1.42 + k * 0.13
            x = sx * (0.14 + k * 0.035 - (0.02 if k == 0 else 0))
            L = (0.17 if k in (1, 4) else 0.09 + R.random() * 0.03)
            z = 0.075 - 0.008 * k
            K.horn((x, y, z), (x * 1.04, y - 0.015, z - L * .4), (x * 1.08, y, z - L * .75), (x * 1.08, y + .03, z - L),
                   0.03 if L < .15 else 0.045, bone, n=10, sides=8)
            if k < 6:
                y2, x2 = y + 0.065, sx * (0.13 + k * 0.03)
                K.horn((x2, y2, -0.14), (x2 * 1.05, y2 - .01, -0.09), (x2 * 1.08, y2, -0.05),
                       (x2 * 1.08, y2 + .02, -0.005), 0.024, bone, n=8, sides=8)
        K.tube(K.bez((sx * 0.55, -0.05, 0.02), (sx * 0.46, -0.5, -0.06), (sx * 0.25, -1.2, -0.02), (0, -1.45, -0.01), 24),
               0.022, mouth, n=8)
    K.ellipsoid((0, -0.62, -0.04), (0.22, 0.66, 0.06), mouth, sub=4)
    # crest of spines over the skull
    for k in range(8):
        y = -0.55 + k * 0.19
        z = 0.82 + 0.34 * math.sin(PI * (k + 1.3) / 10.5)
        K.horn((0, y, z - 0.08), (0, y + 0.03, z + 0.12), (0, y + 0.13, z + 0.22), (0, y + 0.3, z + 0.24),
               0.055 + 0.04 * math.sin(PI * (k + 1) / 9), horn, n=14, flat=2.2, sides=10)
    # nose horn
    K.horn((0, -1.38, 0.4), (0, -1.5, 0.55), (0, -1.45, 0.7), (0, -1.28, 0.8), 0.085, horn, n=20)

    # ---- armour: gorget lames, pauldrons, spikes, chain of skull-tokens
    def arc_plate(z, r, ry, thick, m, a0=-2.3, a1=2.3, drop=0.35):
        pts = [V((math.sin(t) * r, 0.42 - math.cos(t) * ry, z - drop * math.cos(t) * math.cos(t) * (1 if abs(t) < 1.5 else 0)))
               for t in [a0 + (a1 - a0) * i / 40 for i in range(41)]]
        K.tube(pts, thick, m, n=10, flat=0.45, up=(0, 0, 1))
        K.tube([p + V((0, -0.02, thick * 0.5)) * 1 for p in pts], 0.02, bone, n=6)
    for k in range(3):
        arc_plate(-0.52 - k * 0.22, 0.78 + k * 0.17, 0.78 + k * 0.2, 0.15, steel if k != 1 else crim, drop=0.15 + k * 0.08)
    K.ellipsoid((0, 0.42, -2.3), (1.45, 0.95, 1.3), steel, sub=5)
    K.ellipsoid((0, -0.38, -1.62), (0.34, 0.2, 0.44), crim, sub=2, smooth=False)
    core = K.emit((1.0, 0.16, 0.02), 9)
    K.ellipsoid((0, -0.6, -1.55), (0.1, 0.05, 0.14), core, sub=1, smooth=False)
    K.torus((0, -0.57, -1.55), 0.2, 0.03, bone, rot=(PI / 2, 0, 0))
    for sx in (-1, 1):
        for k, (dx, dz, s) in enumerate(((1.35, -0.78, 1.0), (1.55, -1.12, 0.9), (1.68, -1.46, 0.8))):
            K.ellipsoid((sx * dx, 0.35 + k * 0.02, dz), (0.66 * s, 0.68 * s, 0.34 * s), crim if k != 1 else steel, sub=5,
                        rot=Matrix.Rotation(sx * (0.38 + k * 0.1), 3, "Y"))
            K.torus((sx * dx, 0.35 + k * 0.02, dz - 0.06), 0.64 * s, 0.028, bone, rot=(0, sx * (0.38 + k * 0.1), 0))
        for k, (x, y, L) in enumerate(((1.2, 0.35, 0.75), (1.55, 0.2, 0.65), (1.78, 0.5, 0.5), (1.3, -0.15, 0.4))):
            z = -0.52 - (x - 1.2) * 0.45
            K.horn((sx * x, y, z), (sx * (x + 0.12), y, z + L * .45), (sx * (x + 0.3), y + .05, z + L * .8),
                   (sx * (x + 0.55), y + .12, z + L), 0.11 * (L + 0.4), horn, n=24, ridges=0.05)
        K.tube(K.bez((sx * 0.75, -0.2, -0.85), (sx * 0.55, -0.75, -1.2), (sx * 0.25, -0.8, -1.4), (0, -0.62, -1.38), 20),
               [0.028 + 0.012 * (i % 2) for i in range(21)], steel, n=8)
        for k in range(5):
            K.ellipsoid((sx * (0.42 + k * 0.17), -0.52 + k * 0.06, -0.82 - k * 0.015), (0.04, 0.03, 0.04), bone, sub=2)
    # banners / pillars behind
    dk = K.pbr("dk", (0.03, 0.01, 0.008), 0.6, 0.5)
    for sx in (-1, 1):
        K.horn((sx * 2.9, 4.5, -3), (sx * 3.5, 4.5, 0.5), (sx * 2.8, 4.5, 2.2), (sx * 1.2, 4.5, 3.4), 0.3, dk, n=40,
               ridges=0.15)
    bokeh([(1.0, 0.25, 0.02), (1.0, 0.5, 0.05)], 90, ((-3, 3), (2.4, 5.5), (-3.0, 0.8)), (0.008, 0.035), 14, seed=11)

    K.area((-3.6, -2.4, 2.6), (1.0, 0.8, 0.62), 260, 1.4, (0, -0.4, 0.2))
    K.area((3.2, 1.2, 1.2), (1.0, 0.16, 0.03), 520, 1.0, (0, -0.2, 0.3))
    K.area((-2.8, 2.0, 0.2), (1.0, 0.35, 0.05), 320, 0.8, (0, -0.2, 0.2))
    K.area((0.6, -2.6, -1.8), (1.0, 0.3, 0.08), 45, 1.2, (0, -0.6, 0))
    K.area((2.4, -3.4, 0.8), (0.3, 0.4, 0.7), 40, 2.0, (0, 0, 0))
    K.area((0, -0.4, 3.6), (1.0, 0.7, 0.5), 70, 1.0, (0, -0.2, 0.6))
    K.camera((4.0, -8.3, 0.25), (0, -0.45, 0.2), lens=100, fstop=0.6, focus=(0.4, -0.7, 0.5))
    K.render("portrait_vrakh", bloom=0.6, threshold=0.68, vignette=0.5)


# =============================================================== Syllith: brood queen
def syllith():
    K.reset(PW, PH, 96)
    K.sky((0.03, 0.2, 0.025), (0.02, 0.07, 0.05), 0.75, 2.0, 0.15, seed=5, base=(0.002, 0.008, 0.003),
          density=(0.4, 0.76))
    chit = K.mottled(K.pbr("chit", (0.02, 0.07, 0.04), 0.55, 0.2, coat=0.8), (0.008, 0.035, 0.022), (0.035, 0.13, 0.055),
                     2.4, 0.25, 26, 0.012, cells=False)
    chit_d = K.mottled(K.pbr("chitd", (0.008, 0.018, 0.014), 0.5, 0.26, coat=0.5), (0.004, 0.01, 0.008),
                       (0.015, 0.032, 0.02), 4, 0.35, 30, 0.012, cells=True)
    amber = K.mottled(K.pbr("amber", (0.4, 0.17, 0.008), 0.55, 0.2, coat=1.0), (0.18, 0.06, 0.004), (0.55, 0.27, 0.015),
                      3, 0.2, 26, 0.01)
    flesh = K.pbr("flesh", (0.05, 0.1, 0.02), 0.0, 0.4, sss=0.3)
    hair = K.pbr("hair", (0.25, 0.2, 0.08), 0.1, 0.4)

    # facet eyes: flat shaded geodesic with iridescent varying facets
    eye = K.pbr("eye", (0.05, 0.3, 0.02), 0.85, 0.07, coat=1.0, emis=(0.25, 1.0, 0.03), strength=0.3)
    nt = K.NT(eye.node_tree)
    tc = nt.node("ShaderNodeTexCoord").outputs["Object"]
    cells = nt.voronoi(tc, 17, out="Color")
    sep = nt.node("ShaderNodeSeparateColor")
    nt.L.new(cells, sep.inputs[0])
    col = nt.ramp(sep.outputs[0], [(0.0, (0.01, 0.09, 0.01)), (0.45, (0.08, 0.36, 0.015)), (0.75, (0.35, 0.5, 0.01)),
                                   (1.0, (0.55, 0.22, 0.01))])
    b = K.bsdf_of(eye)
    nt.L.new(col, b.inputs["Base Color"])
    nt.L.new(col, b.inputs["Emission Color"])
    nt.L.new(nt.math("POWER", sep.outputs[1], 3.0), b.inputs["Emission Strength"])

    def E(c, r, m=None, rot=None, fn=None, sub=5):
        return K.ellipsoid(c, r, m, sub=sub, rot=rot, fn=fn)

    # head wedge (faces -Y): wide at the eyes, narrowing to the mouth
    def head_fn(u, p):
        t = max(0.0, -u.z)
        p.x *= 1 - 0.62 * t ** 1.2
        p.y *= 1 - 0.3 * t
        if u.z > 0.3:
            p.z += 0.16 * max(0, 1 - abs(u.x) * 3) * u.z
        return p
    E((0, 0.05, 0.45), (0.74, 0.55, 0.82), chit, fn=head_fn, sub=6)
    for sx in (-1, 1):
        rot = Matrix.Rotation(sx * -0.45, 3, "Y")
        E((sx * 0.56, -0.24, 0.62), (0.34, 0.37, 0.5), eye, rot=rot, sub=4)
        for o in bpy.context.scene.collection.objects[-1:]:
            for p in o.data.polygons:
                p.use_smooth = False
        # orbital ridge
        K.tube(K.bez((sx * 0.14, -0.55, 0.72), (sx * 0.34, -0.55, 1.28), (sx * 0.82, -0.3, 1.3), (sx * 0.93, 0.0, 0.62), 30),
               [0.04 + 0.06 * math.sin(PI * i / 30) for i in range(31)], amber, n=12)
        K.tube(K.bez((sx * 0.93, 0.0, 0.62), (sx * 0.92, -0.3, 0.05), (sx * 0.45, -0.5, 0.0), (sx * 0.2, -0.52, -0.05), 24),
               [0.055 - 0.03 * i / 24 for i in range(25)], chit_d, n=12)
        # ocelli
        E((sx * 0.1, -0.53, 1.0), (0.055, 0.04, 0.055), eye, sub=3)
        # mandibles
        K.horn((sx * 0.3, -0.42, -0.18), (sx * 0.85, -0.85, -0.45), (sx * 0.6, -1.15, -1.0), (sx * 0.06, -1.05, -0.95),
               0.17, amber, n=40, flat=0.55, tip=0.03, power=1.5)
        for k in range(3):
            t = 0.34 + k * 0.17
            p = K.bez((sx * 0.3, -0.42, -0.18), (sx * 0.85, -0.85, -0.45), (sx * 0.6, -1.15, -1.0),
                      (sx * 0.06, -1.05, -0.95), 100)[int(t * 100)]
            K.horn(p, p + V((-sx * 0.08, -0.02, 0.03)), p + V((-sx * 0.14, -0.03, 0.04)),
                   p + V((-sx * 0.19, -0.02, 0.12)), 0.045, chit_d, n=10, sides=8)
        # palps
        K.tube(K.bez((sx * 0.14, -0.55, -0.22), (sx * 0.25, -0.95, -0.35), (sx * 0.2, -1.0, -0.6),
                     (sx * 0.1, -0.95, -0.75), 20), [0.05 * (1 - 0.5 * i / 20) + 0.012 * (i % 3 == 0) for i in range(21)],
               flesh, n=10)
        # antennae: segmented
        K.tube(K.bez((sx * 0.14, -0.5, 1.15), (sx * 0.3, -0.9, 2.0), (sx * 0.95, -0.7, 2.35), (sx * 1.45, -0.1, 1.95), 48),
               [(0.045 - 0.026 * i / 48) * (1 + 0.45 * (i % 3 == 0)) for i in range(49)], amber, n=10)
        E((sx * 0.14, -0.5, 1.16), (0.09, 0.09, 0.09), chit_d, sub=3)
        # cheek plates and hairs
        E((sx * 0.45, -0.2, 0.0), (0.24, 0.3, 0.34), chit, rot=Matrix.Rotation(sx * 0.6, 3, "Y"))
    # face plates
    E((0, -0.47, 0.5), (0.13, 0.12, 0.42), chit_d, sub=4)
    K.tube([(0, -0.55, 1.05), (0, -0.62, 0.7), (0, -0.6, 0.2), (0, -0.5, -0.08)], [0.025, 0.045, 0.04, 0.02], amber, n=8)
    E((0, -0.45, -0.06), (0.24, 0.16, 0.2), chit, sub=4)
    for k in range(3):
        K.tube(K.bez((-0.17 + k * 0.02, -0.56, -0.02 - k * 0.075), (-0.08, -0.63, -0.05 - k * 0.075),
                     (0.08, -0.63, -0.05 - k * 0.075), (0.17 - k * 0.02, -0.56, -0.02 - k * 0.075), 10), 0.015, chit_d, n=6)
    jewel = K.pbr("jewel", (0.3, 0.9, 0.1), 0.0, 0.05, emis=(0.4, 1.0, 0.1), strength=6)
    E((0, -0.55, 0.86), (0.05, 0.035, 0.11), jewel, sub=2)
    R = random.Random(9)
    for _ in range(140):
        sx = R.choice((-1, 1))
        p = V((sx * R.uniform(0.12, 0.42), -0.5 + R.uniform(-.02, .04), R.uniform(-0.3, 0.02)))
        d = V((sx * R.uniform(-.02, .08), -R.uniform(.05, .11), -R.uniform(.02, .1)))
        K.tube([p, p + d], [0.004, 0.001], hair, n=4)
    # royal crest: fan of horns behind the head
    for i, (a, L, r) in enumerate(((0.0, 1.35, 0.13), (0.42, 1.25, 0.11), (0.84, 1.1, 0.095), (1.26, 0.95, 0.08))):
        for sx in ((1,) if a == 0 else (1, -1)):
            d = V((math.sin(a) * sx, 0, math.cos(a)))
            base = V((0, 0.35, 0.55)) + d * 0.6
            K.horn(base, base + d * L * 0.5 + V((0, 0.2, 0)), base + d * L * 0.9 + V((0, 0.2, 0.05)),
                   base + d * L * 1.05 + V((sx * 0.02, -0.2, 0.15)), r, amber if i % 2 == 0 else chit, n=30, flat=0.6,
                   ridges=0.07)
    # membrane frill between the horns
    verts, faces = [], []
    for i in range(41):
        a = -1.26 + 2.52 * i / 40
        d = V((math.sin(a), 0, math.cos(a)))
        L = 1.45 + 0.22 * abs(math.sin(a / 0.42 * PI))
        verts += [V((0, 0.5, 0.55)) + d * 0.4, V((0, 0.62, 0.55)) + d * (L * (1.0 - 0.12 * abs(a)))]
    faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(40)]
    mem = K.pbr("mem", (0.12, 0.2, 0.02), 0.0, 0.3, emis=(0.25, 0.5, 0.02), strength=0.18, alpha=0.7)
    K.obj("frill", verts, faces, mem)
    for i in range(1, 40, 3):
        a, b_ = verts[2 * i], verts[2 * i + 1]
        K.tube([a, a.lerp(b_, .5) + V((0.03, -0.01, 0)), b_], [0.018, 0.01, 0.003], chit_d, n=5)
    # neck and thorax
    for k in range(7):
        z = -0.25 - k * 0.14
        K.torus((0, 0.3 + 0.02 * k, z), 0.27 + 0.012 * k * k * 0.3, 0.09, chit_d if k % 2 else chit)
    for i, (z, rx, ry, rz) in enumerate(((-1.45, 0.92, 0.6, 0.42), (-1.8, 1.15, 0.72, 0.45), (-2.2, 1.35, 0.85, 0.5))):
        E((0, 0.3 + i * 0.05, z), (rx, ry, rz), chit if i % 2 == 0 else chit_d)
        K.torus((0, 0.3 + i * 0.05, z - rz * 0.35), rx * 0.93, 0.035, amber)
    for sx in (-1, 1):
        for k, (x, z, s) in enumerate(((1.15, -1.3, 1.0), (1.55, -1.62, 0.85))):
            E((sx * x, 0.3, z), (0.52 * s, 0.5 * s, 0.3 * s), chit, rot=Matrix.Rotation(sx * 0.55, 3, "Y"))
            K.horn((sx * x, 0.3, z + .15), (sx * (x + .25), 0.3, z + .65), (sx * (x + .65), 0.35, z + .85),
                   (sx * (x + .75), 0.2, z + 1.25 - k * .2), 0.12 * s, amber, n=28, ridges=0.05)
        K.horn((sx * 0.45, -0.1, -1.35), (sx * 0.75, -0.6, -1.15), (sx * 0.65, -0.8, -0.8), (sx * 0.4, -0.7, -0.45),
               0.09, chit, n=24)
        E((sx * 0.33, -0.4, -1.55), (0.11, 0.08, 0.16), jewel, sub=2)
    E((0, -0.45, -1.78), (0.14, 0.1, 0.2), jewel, sub=2)
    # egg chamber behind
    pod = K.pbr("pod", (0.15, 0.35, 0.02), 0.0, 0.25, emis=(0.3, 0.9, 0.03), strength=1.6)
    for _ in range(46):
        sx = R.choice((-1, 1))
        p = (sx * R.uniform(1.1, 3.4), R.uniform(3.5, 7.0), R.uniform(-3.4, 0.2))
        r = R.uniform(0.09, 0.26)
        E(p, (r, r, r * 1.4), pod, sub=3)
    for sx in (-1, 1):
        for k in range(4):
            K.horn((sx * (2.0 + k * .5), 4 + k, -4), (sx * (3.2 + k * .2), 4 + k, -1), (sx * (2.6 + k * .2), 4 + k, 2.0),
                   (sx * 0.6, 4.5 + k, 3.2 + k * .2), 0.16, chit_d, n=40, ridges=0.2)
    bokeh([(0.4, 1.0, 0.1), (0.8, 1.0, 0.1)], 70, ((-3, 3), (2.0, 5), (-2.5, 2.5)), (0.006, 0.022), 10, seed=4)

    K.area((-3.4, -2.8, 2.0), (0.85, 1.0, 0.82), 190, 1.6, (0, -0.2, 0.2))
    K.area((3.0, 1.4, 1.4), (0.45, 1.0, 0.1), 460, 0.9, (0, -0.1, 0.3))
    K.area((-3.0, 1.8, 0.0), (0.15, 0.9, 0.55), 300, 0.9, (0, 0, 0))
    K.area((1.8, -3.0, -1.4), (1.0, 0.6, 0.12), 60, 1.4, (0, -0.4, -0.3))
    K.area((0, -1.0, 3.6), (0.75, 0.95, 1.0), 110, 0.8, (0, 0, 0.6))
    for x, z, w, h, col_, s in ((-2.6, 1.8, 0.5, 1.8, (0.8, 1.0, 0.9), 3), (3.2, 0.4, 0.3, 2.4, (0.9, 0.8, 0.3), 2)):
        p = K.bevel_box((x, -4.0, z), (w, 0.05, h), K.emit(col_, s), 0)
        p.visible_camera = False
    K.camera((1.5, -9.0, 0.3), (0, -0.2, 0.22), lens=100, fstop=0.6, focus=(0.3, -0.7, 0.5))
    K.render("portrait_syllith", bloom=0.55, threshold=0.66, vignette=0.5)


# =============================================================== Aethari: crystalline psion
def aethari():
    K.reset(PW, PH, 128)
    K.sky((0.1, 0.03, 0.34), (0.01, 0.13, 0.24), 0.9, 1.6, 0.7, seed=12, base=(0.006, 0.003, 0.018),
          density=(0.4, 0.77), c3=(0.22, 0.05, 0.3))
    R = random.Random(3)

    def crystal_mat(name, color, emis, strength, rough=0.08):
        m = K.pbr(name, color, 0.35, rough, emis=emis, strength=strength, coat=1.0)
        nt = K.NT(m.node_tree)
        tc = nt.node("ShaderNodeTexCoord").outputs["Object"]
        veil = nt.math("POWER", nt.remap(nt.noise(tc, 2.6, 6, 0.6, 1.5), 0.45, 0.75), 2.0)
        lw = nt.node("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        s = nt.math("ADD", nt.math("MULTIPLY", veil, strength * 4), nt.math("MULTIPLY", lw.outputs["Facing"], strength))
        nt.L.new(s, K.bsdf_of(m).inputs["Emission Strength"])
        return m
    face = crystal_mat("face", (0.2, 0.16, 0.48), (0.3, 0.25, 1.0), 0.2, 0.1)
    shard = crystal_mat("shard", (0.22, 0.1, 0.55), (0.4, 0.2, 1.0), 0.5, 0.06)
    cyan = crystal_mat("cyan", (0.15, 0.55, 0.75), (0.15, 0.85, 1.0), 1.1, 0.05)
    pearl = K.mottled(K.pbr("pearl", (0.6, 0.55, 0.7), 0.6, 0.22, coat=0.6), (0.42, 0.36, 0.55), (0.72, 0.68, 0.8), 2, 0.05)
    violet = K.pbr("violet", (0.06, 0.025, 0.18), 0.6, 0.28, coat=0.4)
    gold = K.pbr("gold", (0.85, 0.58, 0.2), 1.0, 0.24)
    light = K.emit((0.3, 0.85, 1.0), 8)
    soft = K.emit((0.45, 0.25, 1.0), 2.5)

    # faceted faceless head
    def head_fn(u, p):
        if u.z < -0.2:
            k = (-u.z - 0.2) / 0.8
            p.x *= 1 - 0.68 * k
            p.y *= 1 - 0.4 * k
            p.z *= 1 + 0.12 * k
        if u.z > 0.6:
            p.z *= 1 + 0.35 * (u.z - 0.6)
        ridge = max(0, 1 - abs(u.x) * 4) * max(0, -u.y)
        p.y -= 0.09 * ridge
        return p
    K.ellipsoid((0, 0, 0.55), (0.6, 0.62, 0.92), face, sub=3, fn=head_fn, smooth=False)
    # light seam and third eye
    K.tube([(0, -0.735, 0.55), (0, -0.722, 0.25), (0, -0.62, -0.02), (0, -0.46, -0.24)], [0.011, 0.017, 0.012, 0.004], light)
    K.ellipsoid((0, -0.755, 0.83), (0.06, 0.04, 0.17), light, sub=1, smooth=False)
    K.torus((0, -0.72, 0.83), 0.15, 0.012, gold, rot=(PI / 2, 0, 0))
    for sx in (-1, 1):
        K.tube(K.bez((sx * 0.1, -0.73, 0.64), (sx * 0.22, -0.71, 0.66), (sx * 0.35, -0.6, 0.66), (sx * 0.5, -0.4, 0.75), 16),
               [0.008 + 0.018 * math.sin(PI * i / 16) for i in range(17)], light)
        K.tube(K.bez((sx * 0.09, -0.79, 1.0), (sx * 0.3, -0.72, 1.16), (sx * 0.56, -0.4, 1.08), (sx * 0.62, 0.0, 0.7), 24),
               [0.02 + 0.02 * math.sin(PI * i / 24) for i in range(25)], gold, n=8)
        K.tube(K.bez((sx * 0.62, -0.05, 0.6), (sx * 0.5, -0.45, 0.2), (sx * 0.28, -0.6, -0.1), (sx * 0.05, -0.47, -0.3), 20),
               0.012, gold, n=8)
        # temple blades
        K.horn((sx * 0.58, 0.05, 0.75), (sx * 0.82, 0.15, 1.15), (sx * 0.85, 0.25, 1.6), (sx * 0.7, 0.2, 2.15), 0.11, pearl,
               n=20, flat=0.35, sides=6)
        K.horn((sx * 0.62, 0.05, 0.5), (sx * 0.95, 0.2, 0.7), (sx * 1.1, 0.3, 1.0), (sx * 1.15, 0.3, 1.45), 0.07, gold,
               n=20, flat=0.4, sides=6)
    # crown of crystals
    for a, L, r in ((0, 0.95, 0.13), (0.3, 0.7, 0.1), (0.6, 0.55, 0.085)):
        for sx in ((1,) if a == 0 else (1, -1)):
            d = V((math.sin(a) * sx, 0.1, math.cos(a)))
            base = V((0, 0.1, 0.55)) + d * 1.02
            gem(base, base + d * L, r, cyan)
    # neck: stacked floating rings of light
    for k in range(4):
        K.torus((0, 0.08, -0.42 - k * 0.14), 0.19 + 0.03 * k, 0.028, gold)
    K.tube([(0, 0.1, -0.35), (0, 0.1, -1.1)], [0.1, 0.16], soft)
    # mantle: layered crescent plates
    for sx in (-1, 1):
        for k, (x0, z0, x1, z1, x2, z2, x3, z3, r, m, y) in enumerate((
                (0.12, -1.2, 0.6, -0.85, 1.25, -0.6, 1.9, 0.15, 0.2, pearl, 0.0),
                (0.14, -1.5, 0.9, -1.25, 1.6, -1.05, 2.25, -0.4, 0.22, violet, 0.12),
                (0.1, -1.85, 1.0, -1.7, 1.9, -1.55, 2.5, -1.0, 0.25, pearl, 0.25))):
            pts = K.bez((sx * x0, -0.45 + y, z0), (sx * x1, -0.55 + y, z1), (sx * x2, -0.25 + y, z2), (sx * x3, 0.15 + y, z3), 40)
            K.tube(pts, [r * (0.35 + 0.65 * math.sin(PI * (i + 3) / 46)) * (1 - (i / 40) ** 4 * 0.9) for i in range(41)],
                   m, n=6, flat=0.45, smooth=False)
            K.tube([p + V((0, -r * 0.42, r * 0.55)) for p in pts[2:-2]], 0.016, gold, n=6)
        gem(V((sx * 0.72, -0.6, -1.32)), V((sx * 0.9, -0.62, -0.95)), 0.085, cyan)
    K.ellipsoid((0, 0.25, -2.3), (1.1, 0.6, 1.25), violet, sub=2, smooth=False)
    gem(V((0, -0.55, -1.75)), V((0, -0.62, -1.12)), 0.17, cyan)
    K.torus((0, -0.55, -1.46), 0.33, 0.022, gold, rot=(PI / 2, 0, 0))
    for sx in (-1, 1):
        K.tube([(sx * 0.1, -0.5, -1.85), (sx * 0.35, -0.42, -2.3), (sx * 0.5, -0.3, -2.9)], 0.02, gold)
    # halos behind the head
    c = (0, 0.75, 0.75)
    K.torus(c, 1.3, 0.035, gold, rot=(PI / 2, 0, 0))
    K.torus(c, 1.42, 0.012, gold, rot=(PI / 2, 0, 0))
    K.torus(c, 1.21, 0.014, light, rot=(PI / 2, 0, 0))
    K.torus((0, 0.95, 0.75), 1.75, 0.02, soft, rot=(PI / 2, 0, 0))
    for k in range(16):
        a = 2 * PI * k / 16
        d = V((math.sin(a), 0, math.cos(a)))
        if d.z < -0.6:
            continue
        L = 0.45 if k % 2 == 0 else 0.22
        gem(V(c) + d * 1.5, V(c) + d * (1.5 + L), 0.06 if k % 2 == 0 else 0.038, shard if k % 4 else cyan)
    # free floating shards
    for _ in range(34):
        sx = R.choice((-1, 1))
        p = V((sx * R.uniform(1.3, 2.6), R.uniform(-0.6, 3.0), R.uniform(-1.0, 2.8)))
        d = V((R.uniform(-0.25, 0.25) + sx * 0.15, R.uniform(-.2, .2), 1)).normalized()
        L = R.uniform(0.15, 0.55)
        gem(p, p + d * L, L * 0.14, R.choice((shard, shard, cyan)))
    bokeh([(0.3, 0.8, 1.0), (0.6, 0.35, 1.0)], 90, ((-3, 3), (1.5, 5), (-2.6, 3.2)), (0.004, 0.02), 16, seed=8)
    # soft aura behind the head
    def aura(nt):
        tc = nt.node("ShaderNodeTexCoord").outputs["Object"]
        d = nt.vmath("LENGTH", tc)
        f = nt.math("POWER", nt.remap(d, 0.0, 2.6, 1.0, 0.0), 2.4)
        return (0.25, 0.2, 1.0), nt.math("MULTIPLY", f, 0.22)
    q = K.obj("aura", [V((-2.6, 0, -2.6)), V((2.6, 0, -2.6)), V((2.6, 0, 2.6)), V((-2.6, 0, 2.6))], [(0, 1, 2, 3)],
              K.glow_mat(aura))
    q.location = (0, 1.4, 0.75)

    K.area((-3.2, -2.8, 2.2), (1.0, 0.85, 0.92), 80, 1.4, (0, -0.2, 0.2))
    K.area((3.2, 0.6, 1.0), (0.2, 0.8, 1.0), 320, 0.9, (0, 0, 0.2))
    K.area((-3.0, 1.0, -0.2), (0.6, 0.2, 1.0), 320, 0.9, (0, 0, 0))
    K.area((1.4, -3.0, -1.6), (0.3, 0.35, 0.9), 60, 1.4, (0, -0.4, -0.4))
    K.area((0, -1.4, 3.6), (1.0, 0.8, 0.55), 100, 0.7, (0, 0, 0.6))
    for x, z, w, h, col_, s in ((-2.6, 1.6, 0.14, 2.4, (0.9, 0.7, 1.0), 2), (3.0, 0.2, 0.12, 2.4, (0.3, 0.9, 1.0), 2),
                                (1.0, 3.4, 2.0, 0.08, (1.0, 0.8, 0.5), 2)):
        p = K.bevel_box((x, -4.0, z), (w, 0.05, h), K.emit(col_, s), 0)
        p.visible_camera = False
    K.camera((0.45, -9.6, 0.15), (0, 0, 0.2), lens=100, fstop=0.7, focus=(0, -0.75, 0.6))
    K.render("portrait_aethari", bloom=0.6, threshold=0.7, vignette=0.45)


def gem(p0, p1, r, mat, n=6):
    """Faceted elongated crystal."""
    p0, p1 = V(p0), V(p1)
    d = (p1 - p0).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    vs = [p0]
    for t in (0.28, 0.72):
        vs += [p0.lerp(p1, t) + (u * math.cos(2 * PI * i / n) + w * math.sin(2 * PI * i / n)) * r for i in range(n)]
    vs.append(p1)
    fs = []
    for i in range(n):
        j = (i + 1) % n
        fs += [(0, 1 + j, 1 + i), (1 + i, 1 + j, 1 + n + j, 1 + n + i), (1 + n + i, 1 + n + j, 2 * n + 1)]
    return K.obj("gem", vs, fs, mat, smooth=False)


PORTRAITS = {"portrait_terran": terran, "portrait_vrakh": vrakh, "portrait_syllith": syllith,
             "portrait_aethari": aethari}
