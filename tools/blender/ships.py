"""Build every .mrm model.
    blender -b -P tools/blender/ships.py -- [name ...]        (no names = all)
"""
import bpy, bmesh, math, os, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import Ship, mat, V, Matrix, noise, MODELS, write_mrm, validate, _bm, _finish

PI = math.pi

# --------------------------------------------------------------------------- materials
mat("t_hull", (208, 211, 208), metal=.35, rough=.48)
mat("t_hull_b", (178, 186, 192), metal=.4, rough=.45)
mat("t_blue", (92, 122, 158), metal=.5, rough=.42)
mat("t_navy", (38, 52, 82), metal=.55, rough=.4)
mat("t_metal", (122, 130, 142), metal=.85, rough=.35)
mat("t_dark", (34, 38, 48), metal=.6, rough=.55)
mat("t_team", (60, 105, 180), metal=.3, rough=.4, team=1)
mat("t_window", (255, 222, 160), emis=.8)
mat("t_engine", (140, 196, 255), emis=1.0)
mat("t_glow", (110, 190, 255), emis=.75)
mat("red", (255, 60, 40), emis=.9)

mat("v_bone", (196, 180, 148), metal=.15, rough=.5)
mat("v_bone_d", (150, 132, 104), metal=.2, rough=.55)
mat("v_gun", (78, 80, 88), metal=.85, rough=.38)
mat("v_crim", (112, 24, 28), metal=.55, rough=.38)
mat("v_dark", (32, 26, 28), metal=.6, rough=.55)
mat("v_team", (176, 40, 40), metal=.35, rough=.4, team=1)
mat("v_window", (255, 150, 50), emis=.8)
mat("v_engine", (255, 108, 32), emis=1.0)
mat("v_core", (255, 58, 20), emis=.7)

mat("s_chit", (56, 98, 66), metal=.45, rough=.32)
mat("s_chit_d", (32, 56, 44), metal=.45, rough=.34)
mat("s_amber", (188, 122, 30), metal=.55, rough=.3)
mat("s_dark", (20, 26, 20), metal=.3, rough=.6)
mat("s_horn", (146, 118, 62), metal=.35, rough=.4)
mat("s_team", (200, 140, 40), metal=.35, rough=.35, team=1)
mat("s_window", (206, 255, 80), emis=.75)
mat("s_engine", (130, 255, 50), emis=1.0)
mat("s_pod", (104, 176, 36), emis=.22, metal=.1, rough=.2)
mat("s_pod_b", (176, 236, 70), emis=.5, rough=.2)
mat("s_eye", (150, 232, 30), emis=.45, metal=.2, rough=.12)

mat("a_pearl", (226, 220, 236), metal=.45, rough=.22)
mat("a_violet", (112, 80, 178), metal=.6, rough=.25)
mat("a_deep", (58, 40, 104), metal=.6, rough=.3)
mat("a_gold", (236, 194, 102), metal=.8, rough=.28)
mat("a_team", (140, 100, 220), metal=.4, rough=.3, team=1)
mat("a_window", (150, 240, 255), emis=.8)
mat("a_engine", (158, 140, 255), emis=1.0)
mat("a_crystal", (150, 122, 240), emis=.22, metal=.3, rough=.08)
mat("a_crystal_c", (110, 214, 245), emis=.5, metal=.2, rough=.08)
mat("a_core", (140, 240, 255), emis=1.0)

RECT = [(1, .55), (.68, 1), (-.68, 1), (-1, .55), (-1, -.55), (-.68, -1), (.68, -1), (1, -.55)]
DIAMOND = [(1, 0), (.5, .7), (0, 1), (-.5, .7), (-1, 0), (-.5, -.6), (0, -.85), (.5, -.6)]


def bez(p0, p1, p2, p3, n):
    p0, p1, p2, p3 = V(p0), V(p1), V(p2), V(p3)
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3)
    return out


def taper(r0, r1, n, power=1.0):
    return [r0 + (r1 - r0) * (i / n) ** power for i in range(n + 1)]


def horn(s, p0, p1, p2, p3, r0, m, n=8, sides=6, flat=1.0, mirror=True, r1=None, up=(0, 1, 0)):
    s.tube(bez(p0, p1, p2, p3, n), taper(r0, r0 * .06 if r1 is None else r1, n, 1.3), m, n=sides,
           mirror=mirror, flat=flat, up=up, smooth=50)


def side_z(s, x, y):
    h = s.hit((x, y, 99), (0, 0, -1))
    return h[0].z if h else 0


# ============================================================================ TERRAN
def t_loft(s, secs, m="t_hull", sides=RECT, mirror=False, panels=.7, gap=.07, depth=.05,
           bevel=.07, jitter=("t_hull_b", "t_hull_b", "t_blue"), mfn=None):
    return s.loft(secs, m, sides=sides, mirror=mirror, panels=panels, plate_gap=gap, plate_depth=depth,
                  dark="t_metal", bevel=bevel, mfn=mfn, jitter=jitter, smooth=30)


def truss(s, x0, x1, w, h, bays, r=.09):
    for y, z in ((h, w), (-h, w)):
        s.cyl((x0, y, z), (x1, y, z), r * 1.5, m="t_metal", n=6, mirror=True)
    step = (x1 - x0) / bays
    for i in range(bays):
        a, b = x0 + i * step, x0 + (i + 1) * step
        s.cyl((a, -h, w), (b, h, w), r, m="t_metal", n=4, mirror=True, caps=False)
        s.cyl((a, h, -w), (a, h, w), r, m="t_metal", n=4, caps=False)
        s.cyl((a, -h, -w), (a, -h, w), r, m="t_metal", n=4, caps=False)
        s.cyl((a, h, w), (b, h, -w), r * .8, m="t_metal", n=4, caps=False)


def t_bridge(s, x, y, sc):
    s.box((x - .2 * sc, y + .3 * sc, 0), (1.5 * sc, .7 * sc, .9 * sc), "t_hull_b", bevel=.08 * sc,
          taper=(.75, .8), shear=(-.08 * sc, 0))
    s.box((x, y + .95 * sc, 0), (.7 * sc, .65 * sc, .5 * sc), "t_hull", bevel=.06 * sc, taper=(.8, .85))
    s.box((x + .12 * sc, y + 1.45 * sc, 0), (.95 * sc, .42 * sc, 1.45 * sc), "t_hull", bevel=.09 * sc,
          taper=(.6, .8))
    # window band
    w = .62 * sc
    s.box((x + .555 * sc, y + 1.48 * sc, 0), (.1 * sc, .1 * sc, 1.05 * sc), "t_window")
    s.box((x + .05 * sc, y + 1.48 * sc, .665 * sc), (.6 * sc, .09 * sc, .08 * sc), "t_window", mirror=True)
    s.antenna((x - .25 * sc, y + 1.6 * sc, .3 * sc), (x - .55 * sc, y + 2.7 * sc, .36 * sc), .035 * sc,
              "t_metal", mirror=True)
    s.antenna((x - .1 * sc, y + 1.6 * sc, 0), (x - .1 * sc, y + 2.25 * sc, 0), .05 * sc, "t_metal", tip="red")


def terran_small():
    s = Ship(11)
    t_loft(s, [(-3.6, .5, .75), (-2.2, .72, .95), (0, .66, .82), (2.4, .48, .62), (4.4, .28, .42, -.08),
               (5.4, .07, .2, -.14)], gap=.08, depth=.05, bevel=.06, panels=.8)
    # wings
    s.prism([(.9, .55), (-.9, 3.0), (-2.6, 3.0), (-2.9, .55)], -.08, .22, "t_hull", bevel=.06, mirror=True,
            top=.94, edge_m="t_metal")
    s.prism([(-.55, .9), (-1.45, 2.75), (-2.0, 2.75), (-1.75, .9)], .065, .05, "t_team", mirror=True)
    # wingtip engine pods
    s.loft([(-3.5, .38, .38, -.1, 3.05), (-2.6, .5, .5, -.1, 3.05), (-.9, .42, .42, -.1, 3.05),
            (0.0, .18, .18, -.1, 3.05)], "t_blue", sides=8, mirror=True, bevel=.04,
           mfn=lambda i, j: "t_team" if i == 1 and j in (0, 1, 2) else "t_blue")
    s.engine((-3.95, -.1, 3.05), .34, "t_metal", "t_engine", mirror=True, inner="t_dark")
    s.engine((-4.3, 0, 0), .55, "t_metal", "t_engine", inner="t_dark")
    # guns
    s.cyl((-1.0, -.12, 2.1), (2.3, -.12, 2.1), .09, m="t_dark", mirror=True)
    s.box((-.6, -.12, 2.1), (1.2, .34, .3), "t_metal", bevel=.05, mirror=True)
    s.gun((2.3, -.12, 2.1), mirror=True)
    # cockpit, intakes, fins
    s.ball((1.7, .5, 0), (1.0, .36, .36), "t_navy", seg=10, rings=7)
    s.box((2.05, .84, 0), (.55, .05, .12), "t_window")
    s.box((-.9, -.05, .95), (1.9, .62, .5), "t_blue", bevel=.08, mirror=True, taper=(.6, .5))
    s.box((.08, -.05, .95), (.08, .36, .26), "t_dark", mirror=True)
    s.prism([(-1.7, .4), (-2.9, 1.75), (-3.5, 1.75), (-3.3, .4)], .72, .14, "t_navy", plane="xy",
            bevel=.04, mirror=True)
    s.box((-1.7, .72, 0), (2.2, .32, .5), "t_hull_b", bevel=.07, taper=(.6, .6))
    s.box((-.6, -.78, 0), (2.6, .34, .6), "t_dark", bevel=.07, taper=(.6, .6))
    s.greeble(-3.2, -1.0, 0, .7, 10, .2, ["t_metal", "t_hull_b", "t_dark"])
    s.stripe(2.6, 5.0, .2, .12, "t_team", steps=4)
    s.windows(.4, 3.2, .1, 6, .12, .07, "t_window")
    return s


def terran_medium():
    s = Ship(12)
    # prow slab
    t_loft(s, [(1.6, .85, 1.15), (3.4, .95, 1.35), (6.2, .62, 1.05, -.1), (8.0, .28, .62, -.18)], gap=.09,
           depth=.06, bevel=.1)
    s.box((4.0, -1.0, 0), (3.6, .55, .9), "t_navy", bevel=.12, taper=(.55, .5), shear=(.12, 0))
    # truss neck and reactor spine
    truss(s, -1.6, 1.8, .7, .55, 3)
    s.cyl((-1.7, 0, 0), (1.8, 0, 0), .34, m="t_dark", n=10)
    for x in (-.7, .2, 1.0):
        s.cyl((x - .14, 0, 0), (x + .14, 0, 0), .5, m="t_navy", n=10, bevel=.03)
        s.cyl((x - .04, 0, 0), (x + .04, 0, 0), .53, m="t_glow", n=10, caps=False)
    # engineering block
    t_loft(s, [(-6.0, .9, 1.25), (-4.8, 1.15, 1.55), (-2.4, 1.0, 1.4), (-1.4, .7, .9)], gap=.09, depth=.06,
           bevel=.1)
    # side tanks / sponsons
    s.loft([(-5.4, .42, .42, -.15, 2.0), (-4.6, .58, .58, -.15, 2.0), (-2.2, .58, .58, -.15, 2.0),
            (-1.2, .24, .24, -.15, 2.0)], "t_blue", sides=8, mirror=True, bevel=.06,
           mfn=lambda i, j: "t_team" if i == 1 and j % 8 in (0, 1, 2) else ("t_metal" if i == 0 else "t_blue"))
    s.box((-3.6, -.1, 1.6), (1.4, .34, .7), "t_metal", bevel=.06, mirror=True)
    s.engine((-6.8, .05, .68), .55, "t_metal", "t_engine", mirror=True, inner="t_dark")
    s.engine((-6.55, -.15, 2.0), .38, "t_metal", "t_engine", mirror=True, inner="t_dark")
    s.box((-6.0, .05, 0), (.5, 1.2, 2.3), "t_dark", bevel=.08)
    t_bridge(s, -3.6, 1.0, .82)
    s.surface_turret(3.3, 0, .72, house="t_hull_b", m="t_metal", barrel="t_dark")
    s.surface_turret(5.5, 0, .58, house="t_hull_b", m="t_metal", barrel="t_dark")
    s.surface_turret(3.3, 0, .55, up=-1, house="t_navy", m="t_metal", barrel="t_dark")
    s.surface_turret(-2.0, .9, .5, house="t_hull_b", m="t_metal", barrel="t_dark")
    # fins
    s.prism([(-3.6, -.8), (-4.6, -2.3), (-5.4, -2.3), (-5.4, -.8)], 0, .2, "t_navy", plane="xy", bevel=.05)
    s.greeble(-5.6, -1.8, 0, 1.3, 22, .22, ["t_metal", "t_hull_b", "t_dark", "t_hull"])
    s.greeble(2.0, 6.0, .35, 1.0, 14, .2, ["t_metal", "t_hull_b", "t_hull"])
    s.stripe(1.9, 7.3, .62, .24, "t_team", steps=8, taper=.5)
    s.windows(2.0, 6.2, .12, 16, .12, .08, "t_window", rows=2, dy=-.27)
    s.windows(-5.4, -2.2, .22, 12, .13, .08, "t_window", rows=2, dy=-.34)
    return s


def terran_large():
    s = Ship(13)
    # armoured forward hull
    t_loft(s, [(3.0, 1.0, 1.5), (5.0, 1.35, 1.9), (9.0, 1.05, 1.65, -.05), (12.0, .55, 1.15, -.2),
               (13.4, .3, .8, -.25)], gap=.11, depth=.08, bevel=.13, panels=.85)
    t_loft(s, [(4.4, .4, 1.0, 1.35), (5.6, .55, 1.25, 1.4), (8.4, .4, .95, 1.25), (10.0, .15, .6, .9)],
           m="t_hull_b", gap=.09, depth=.05, jitter=("t_hull",))
    s.box((7.4, -1.45, 0), (5.6, .7, 1.4), "t_navy", bevel=.16, taper=(.55, .45), shear=(.18, 0))
    # forward side armour blades
    s.prism([(10.8, 1.1), (8.8, 2.55), (4.0, 2.55), (3.2, 1.5)], -.15, .55, "t_blue", bevel=.12, mirror=True,
            top=.92, edge_m="t_navy")
    s.prism([(9.3, 1.75), (8.4, 2.3), (4.8, 2.3), (4.4, 1.75)], .14, .06, "t_team", mirror=True)
    # spine
    truss(s, -3.4, 3.2, .8, .75, 6, .1)
    s.cyl((-3.6, 0, 0), (3.2, 0, 0), .5, m="t_dark", n=10)
    for x in (-2.6, 2.4):
        s.cyl((x - .28, 0, 0), (x + .28, 0, 0), .75, m="t_navy", n=12, bevel=.05)
        s.cyl((x - .05, 0, 0), (x + .05, 0, 0), .8, m="t_glow", n=12, caps=False)
    # habitat ring
    s.ring((0, 0, 0), 3.0, .62, 1.05, "t_hull", n=40,
           mfn=lambda i, k: "t_team" if (k in (1, 2, 3) and i % 10 < 3) else
           ("t_window" if k == 0 and i % 2 == 0 and i % 10 > 3 else ("t_hull_b" if i % 5 == 0 else "t_hull")))
    s.ring((0, 0, 0), 3.36, .18, .4, "t_metal", n=40)
    for a in (PI / 4, 3 * PI / 4, 5 * PI / 4, 7 * PI / 4):
        d = V((0, math.sin(a), math.cos(a)))
        s.cyl(d * .5, d * 2.75, .2, .16, m="t_metal", n=8)
        s.box(tuple(d * 3.35), (1.3, .42, .5), "t_navy", bevel=.08,
              rot=Matrix.Rotation(-a + PI / 2, 3, 'X'))
    # engineering
    t_loft(s, [(-9.6, 1.3, 1.9), (-8.0, 1.75, 2.35), (-4.8, 1.55, 2.1), (-3.2, .9, 1.2)], gap=.12, depth=.08,
           bevel=.14, panels=.85)
    for y in (.85, -.85):
        s.engine((-11.0, y, 1.05), .78, "t_metal", "t_engine", mirror=True, inner="t_dark", n=12)
        s.cyl((-9.7, y, 1.05), (-9.2, y, 1.05), .86, m="t_dark", n=12, mirror=True)
    s.box((-7.0, 0, 2.55), (3.6, 1.0, .85), "t_blue", bevel=.14, mirror=True, taper=(.6, .5))
    s.box((-6.0, .0, 3.0), (1.6, .5, .1), "t_team", mirror=True, bevel=.02)
    s.box((-6.6, -1.85, 0), (3.6, .7, 1.2), "t_navy", bevel=.14, taper=(.6, .6))
    t_bridge(s, -6.0, 1.5, 1.2)
    for x, z, sz, up in ((6.6, 0, .95, 1), (8.9, 0, .8, 1), (11.0, 0, .62, 1), (4.6, 1.5, .55, 1),
                         (-4.0, 1.35, .65, 1), (-8.4, 1.6, .65, 1), (6.0, .9, .6, -1), (-4.6, 1.2, .65, -1)):
        s.surface_turret(x, z, sz, up=up, house="t_hull_b", m="t_metal", barrel="t_dark")
    s.greeble(-9.0, -3.8, 0, 2.0, 42, .28, ["t_metal", "t_hull_b", "t_dark", "t_hull"])
    s.greeble(3.4, 10.0, .3, 1.6, 34, .24, ["t_metal", "t_hull_b", "t_hull"])
    s.greeble(3.4, 9.0, -.8, .6, 16, .24, ["t_metal", "t_dark"], side="side")
    s.stripe(3.4, 12.8, .75, .3, "t_team", steps=10, taper=.45)
    s.windows(3.6, 11.0, .1, 30, .13, .09, "t_window", rows=3, dy=-.3)
    s.windows(-9.0, -3.8, .45, 20, .13, .09, "t_window", rows=3, dy=-.38)
    return s


def terran_huge():
    s = Ship(14)
    hull = dict(gap=.15, depth=.11, bevel=.18, panels=.9)
    # spinal gun rails
    t_loft(s, [(7.0, 1.2, .85, 0, 1.75), (13.0, 1.0, .72, 0, 1.55), (19.0, .55, .5, 0, 1.25),
               (21.0, .22, .3, 0, 1.1)], mirror=True, gap=.11, depth=.08, bevel=.12, panels=.85)
    s.box((12.4, .0, .72), (9.6, .5, .34), "t_dark", mirror=True, bevel=.08)
    for i in range(9):
        x = 8.4 + i * 1.12
        s.box((x, 0, .56), (.24, .72, .12), "t_glow", mirror=True)
        s.box((x + .52, 0, 0), (.32, .3, 1.3), "t_metal", bevel=.05)
    s.cyl((7.0, 0, 0), (17.6, 0, 0), .26, .2, m="t_dark", n=10)
    s.cyl((17.4, 0, 0), (18.4, 0, 0), .42, .3, m="t_glow", n=10)
    s.gun((18.6, 0, 0))
    # main hull
    t_loft(s, [(-7.5, 1.9, 2.9), (-2.0, 2.2, 3.5), (3.5, 1.9, 3.3), (7.6, 1.35, 2.75), (9.0, .9, 2.2)], **hull)
    t_loft(s, [(-6.6, .6, 1.8, 2.1), (-3.0, .8, 2.1, 2.3), (2.0, .65, 1.8, 2.0), (5.6, .25, 1.1, 1.65)],
           m="t_hull_b", gap=.12, depth=.08, jitter=("t_hull", "t_blue"))
    s.box((0, -2.5, 0), (11.0, 1.1, 2.6), "t_navy", bevel=.25, taper=(.6, .55), shear=(.2, 0))
    # flight deck sponsons with lit bays
    s.loft([(-6.0, .9, 1.1, -.25, 4.9), (-4.8, 1.15, 1.35, -.25, 4.9), (3.2, 1.0, 1.25, -.25, 4.9),
            (5.6, .42, .6, -.25, 4.6)], "t_blue", sides=RECT, mirror=True, panels=.85, plate_gap=.12,
           plate_depth=.08, dark="t_navy", bevel=.14, jitter=("t_hull_b",))
    s.box((-1.0, -.3, 4.0), (3.4, .65, 1.4), "t_metal", bevel=.1, mirror=True)
    for x in (-3.2, -.6, 2.0):
        s.box((x, -.35, 6.17), (1.9, .75, .14), "t_dark", mirror=True, bevel=.05)
        s.box((x, -.35, 6.25), (1.55, .42, .04), "t_glow", mirror=True)
        s.box((x, .06, 6.25), (1.9, .12, .12), "t_hull", mirror=True)
    s.prism([(3.0, 4.2), (2.0, 5.6), (-4.2, 5.6), (-4.6, 4.2)], .92, .09, "t_team", mirror=True)
    # engine block
    t_loft(s, [(-13.4, 1.7, 3.3), (-12.0, 2.3, 4.0), (-8.2, 2.1, 3.6), (-7.2, 1.4, 2.4)], **hull)
    s.ring((-7.7, 0, 0), 3.9, .5, .8, "t_navy", n=36, mfn=lambda i, k: "t_window" if k == 0 and i % 3 == 0 else
           ("t_team" if i % 9 < 2 else "t_navy"))
    for y, z, r in ((0, 1.0, .95), (1.15, 2.6, .72), (-1.15, 2.6, .72)):
        s.engine((-15.0, y, z), r, "t_metal", "t_engine", mirror=True, inner="t_dark", n=12)
        s.cyl((-13.55, y, z), (-13.1, y, z), r * 1.14, m="t_dark", n=12, mirror=True)
    s.box((-11.0, 0, 4.2), (3.8, 1.3, .9), "t_blue", bevel=.18, mirror=True, taper=(.6, .5))
    # tower
    s.box((-5.6, 3.1, 0), (4.4, .8, 2.2), "t_hull", bevel=.18, taper=(.75, .75), shear=(-.1, 0))
    t_bridge(s, -5.6, 3.2, 1.65)
    s.prism([(-9.4, 2.0), (-11.6, 5.2), (-12.8, 5.2), (-12.4, 2.0)], 0, .3, "t_navy", plane="xy", bevel=.08)
    s.prism([(-11.0, 3.9), (-11.8, 5.0), (-12.5, 5.0), (-12.2, 3.9)], 0, .34, "t_team", plane="xy")
    s.prism([(-9.4, -2.0), (-11.0, -4.2), (-12.2, -4.2), (-12.4, -2.0)], 0, .3, "t_navy", plane="xy", bevel=.08)
    for x, z, sz, up in ((5.8, .8, 1.15, 1), (2.6, 2.4, 1.05, 1), (-1.2, 2.6, 1.05, 1), (8.0, 1.8, .7, 1),
                         (0.6, 0, 1.2, 1), (-9.4, 1.6, 1.0, 1), (-9.6, 3.2, .7, 1), (2.6, 4.9, .7, 1),
                         (-1.6, 4.9, .7, 1), (11.0, 1.65, .65, 1), (15.0, 1.45, .55, 1),
                         (4.0, 1.8, .95, -1), (-4.0, 2.4, .95, -1), (1.0, 4.9, .7, -1), (-10.0, 2.0, .8, -1)):
        s.surface_turret(x, z, sz, up=up, house="t_hull_b", m="t_metal", barrel="t_dark")
    s.greeble(-13.0, -7.8, 0, 3.4, 55, .36, ["t_metal", "t_hull_b", "t_dark", "t_hull"])
    s.greeble(-7.0, 7.0, .4, 3.0, 80, .34, ["t_metal", "t_hull_b", "t_hull", "t_dark"])
    s.greeble(8.0, 18.0, 1.0, 1.9, 24, .24, ["t_metal", "t_hull_b"])
    s.greeble(-6.0, 7.0, -1.6, .9, 30, .32, ["t_metal", "t_dark", "t_hull_b"], side="side")
    s.stripe(3.0, 8.4, 1.9, .45, "t_team", steps=6)
    s.stripe(9.0, 20.0, 1.55, .25, "t_team", steps=8, taper=.6)
    s.windows(-6.8, 8.4, .5, 44, .15, .1, "t_window", rows=3, dy=-.4)
    s.windows(-12.8, -8.4, .6, 16, .15, .1, "t_window", rows=4, dy=-.45)
    s.windows(8.0, 18.0, .35, 24, .13, .09, "t_window", rows=2, dy=-.3)
    return s


# ============================================================================ VRAKH
def v_loft(s, secs, m="v_gun", sides=DIAMOND, mirror=False, panels=.7, gap=.08, depth=.08,
           jitter=("v_dark", "v_crim", "v_crim"), mfn=None, bevel=.06):
    return s.loft(secs, m, sides=sides, mirror=mirror, panels=panels, plate_gap=gap, plate_depth=depth,
                  dark="v_dark", jitter=jitter, mfn=mfn, bevel=bevel, smooth=30)


def blade(s, pts, y, h, m="v_crim", mirror=True, edge="v_bone", plane="xz", bevel=0.0):
    """Wing blade: thin extrusion with a tapered top, bone cutting edge."""
    s.prism(pts, y, h, m, mirror=mirror, plane=plane, top=.86, edge_m=edge, bevel=bevel)


def scales(s, x0, x1, n, w, h, m="v_bone", spike=.0, lift=0.0):
    """Overlapping dorsal plates following the spine."""
    step = (x1 - x0) / n
    bvh = s.bvh()  # hull only: plates must not stack on each other
    for i in range(n):
        x = x0 + step * (i + .5)
        hit = s.hit((x, 99, .01), (0, -1, 0), bvh)
        if not hit:
            continue
        y = hit[0].y + lift
        ww = w * (.75 + .25 * math.sin(PI * (i + .5) / n))
        s.mesh([(x + step * .75, y - .02, 0), (x - step * .45, y - .05, -ww), (x - step * .25, y - .05, ww),
                (x - step * .75, y + h, 0), (x - step * .2, y + h * .35, -ww * .45),
                (x - step * .2, y + h * .35, ww * .45)],
               [(0, 4, 3, 5), (0, 1, 4), (0, 5, 2), (4, 1, 3), (5, 3, 2), (1, 0, 2), (1, 2, 3)], m, smooth=25)


def rib(s, x, w, h, r, m="v_bone", y0=0.0, sweep=.6, mirror=True):
    pts = [(x + sweep * .3, y0 + h, .12), (x, y0 + h * .9, w * .7), (x - sweep * .35, y0 + h * .2, w),
           (x - sweep * .2, y0 - h * .6, w * .8), (x + sweep * .4, y0 - h * .9, w * .2)]
    path = bez(pts[0], (x, y0 + h * 1.15, w * .9), (x - sweep * .9, y0, w * 1.25), pts[4], 10)
    rad = [r * (.45 + .75 * math.sin(PI * (i + .8) / 11.6)) for i in range(11)]
    s.tube(path, rad, m, n=6, mirror=mirror, flat=.75, up=(1, 0, 0))


def v_engine(s, p, r, mirror=False):
    s.engine(p, r, "v_gun", "v_engine", mirror=mirror, inner="v_dark", n=10)


def v_tip_gun(s, p, mirror=True):
    s.gun(p, mirror=mirror)


def vrakh_small():
    s = Ship(21)
    v_loft(s, [(-3.2, .45, .7), (-1.6, .8, 1.05), (.8, .6, .75), (2.6, .34, .44), (3.6, .06, .1)],
           gap=.08, depth=.05)
    # forward claws
    horn(s, (-1.0, -.05, .7), (1.2, -.1, 2.5), (3.6, -.1, 2.3), (5.8, -.1, .75), .42, "v_bone", n=10, flat=.6)
    horn(s, (1.7, -.05, 1.9), (2.6, -.05, 1.6), (3.2, -.1, 1.3), (3.6, -.15, .9), .13, "v_bone_d", n=5)
    blade(s, [(.3, .8), (-2.0, 2.6), (-4.6, 3.3), (-2.8, 1.5), (-2.6, .7)], -.1, .16)
    s.prism([(-.9, 1.0), (-2.5, 2.3), (-2.9, 2.1), (-1.9, 1.0)], .0, .07, "v_team", mirror=True)
    scales(s, -2.4, 2.0, 6, .42, .3)
    blade(s, [(.2, .5), (-2.2, 1.9), (-3.6, 2.2), (-2.6, .5)], 0, .13, plane="xy", mirror=False)
    v_engine(s, (-3.9, 0, 0), .5)
    v_engine(s, (-3.6, -.1, .85), .28, mirror=True)
    s.cyl((-.5, -.3, .9), (2.0, -.3, .9), .09, m="v_dark", mirror=True)
    v_tip_gun(s, (5.8, -.1, .75))
    s.gun((2.0, -.3, .9), mirror=True)
    s.box((1.55, .55, .2), (.6, .09, .12), "v_window", mirror=True, taper=(.3, .5),
          rot=Matrix.Rotation(-.14, 3, 'Z'))
    s.greeble(-2.6, 0, .35, .9, 8, .2, ["v_gun", "v_dark"])
    s.stripe(.2, 2.6, .34, .11, "v_team", steps=4)
    return s


def vrakh_medium():
    s = Ship(22)
    # skull prow
    v_loft(s, [(1.6, .75, .85), (3.0, 1.05, 1.25), (4.8, .66, .85, -.05), (6.8, .22, .32, -.22)])
    s.loft([(2.0, .3, .9, .8), (3.2, .45, 1.15, .75), (5.0, .22, .6, .5), (6.6, .05, .16, .12)], "v_bone",
           sides=DIAMOND, bevel=.08)
    s.box((4.1, .55, .86), (.75, .2, .12), "v_window", mirror=True, taper=(.4, .5))
    # brow horns
    horn(s, (3.2, .85, .7), (2.0, 1.9, 1.3), (.6, 2.0, 1.55), (-1.2, 2.3, 1.7), .34, "v_bone", n=9)
    # lower claws
    horn(s, (1.8, -.5, .9), (4.0, -.9, 2.7), (6.4, -.8, 2.3), (8.4, -.45, .8), .5, "v_bone", n=11, flat=.6)
    horn(s, (4.4, -.75, 2.2), (5.2, -.7, 1.8), (5.8, -.65, 1.4), (6.2, -.6, 1.0), .14, "v_bone_d", n=5)
    # ribbed reactor
    s.loft([(-2.2, .36, .42), (1.8, .36, .42)], "v_dark", sides=10)
    for x in (-1.5, -.6, .3, 1.1):
        s.ball((x, 0, 0), (.3, .52, .6), "v_core", seg=10, rings=6)
    for x in (-1.75, -.85, .05, .95, 1.75):
        rib(s, x, 1.15, .95, .17)
    s.tube([(-2.4, 1.0, 0), (-.4, 1.12, 0), (2.2, .95, 0)], .2, "v_gun", n=6)
    # aft body
    v_loft(s, [(-5.6, .65, 1.0), (-4.2, 1.15, 1.5), (-2.4, 1.0, 1.25), (-1.8, .6, .7)])
    blade(s, [(-1.6, 1.0), (-2.8, 2.6), (-6.4, 4.4), (-5.0, 2.3), (-5.6, 1.9), (-4.4, 1.0)], -.1, .26,
          bevel=.03)
    s.prism([(-2.9, 1.8), (-4.4, 3.1), (-5.0, 3.35), (-4.3, 2.3)], .06, .08, "v_team", mirror=True)
    scales(s, -5.2, -1.8, 5, .6, .55)
    blade(s, [(-2.6, .8), (-4.6, 2.7), (-6.2, 3.1), (-4.8, .8)], 0, .2, plane="xy", mirror=False)
    v_engine(s, (-6.5, .05, 0), .72)
    v_engine(s, (-6.3, -.2, 1.15), .45, mirror=True)
    for x, z, sz in ((-3.4, .85, .55), (3.0, 0, .0)):
        if sz:
            s.surface_turret(x, z, sz, house="v_crim", m="v_gun", barrel="v_dark")
    s.cyl((2.0, -.85, .45), (5.2, -.85, .45), .13, m="v_dark", mirror=True)
    s.gun((5.2, -.85, .45), mirror=True)
    v_tip_gun(s, (8.4, -.45, .8))
    s.greeble(-4.8, -2.2, .4, 1.3, 18, .24, ["v_gun", "v_dark", "v_crim"])
    s.stripe(2.0, 4.6, 1.0, .2, "v_team", steps=5)
    s.windows(-5.0, -2.4, .1, 10, .14, .09, "v_window", keep=.6)
    s.windows(2.2, 5.0, -.15, 9, .14, .09, "v_window", keep=.6)
    return s


def vrakh_large():
    s = Ship(23)
    # head
    v_loft(s, [(5.0, 1.0, 1.1), (6.8, 1.55, 1.75), (9.2, 1.05, 1.3, -.05), (12.0, .35, .5, -.3)],
           gap=.1, depth=.09)
    s.loft([(5.4, .35, 1.25, 1.2), (7.0, .65, 1.6, 1.15), (9.4, .4, 1.0, .75), (11.8, .08, .26, .12)],
           "v_bone", sides=DIAMOND, bevel=.1, panels=.8, plate_gap=.1, plate_depth=.07, dark="v_bone_d")
    s.box((8.2, .9, 1.2), (1.2, .28, .16), "v_window", mirror=True, taper=(.35, .5))
    horn(s, (6.6, 1.5, 1.0), (4.8, 3.2, 1.8), (2.4, 3.4, 2.2), (-.2, 3.7, 2.4), .55, "v_bone", n=11)
    horn(s, (5.8, .6, 1.6), (4.6, 1.2, 3.0), (3.0, 1.3, 3.5), (1.2, 1.6, 3.8), .32, "v_bone_d", n=8)
    # upper and lower claws
    horn(s, (5.2, -.4, 1.4), (8.0, -.6, 4.4), (11.8, -.6, 3.9), (15.2, -.35, 1.4), .8, "v_bone", n=13, flat=.55)
    horn(s, (8.6, -.6, 3.6), (9.6, -.55, 3.0), (10.6, -.5, 2.4), (11.4, -.5, 1.7), .24, "v_bone_d", n=6)
    horn(s, (7.0, -1.0, .7), (8.8, -2.6, 1.4), (11.0, -2.5, 1.0), (13.0, -1.3, .35), .46, "v_bone", n=10, flat=.7)
    # spine + rib cage
    s.loft([(-3.8, .55, .6), (5.4, .55, .6)], "v_dark", sides=10)
    for i in range(7):
        x = -3.0 + i * 1.25
        s.ball((x, -.1, 0), (.42, .78 + .1 * (i % 2), .9), "v_core", seg=10, rings=6)
        rib(s, x + .55, 1.85, 1.5, .25, sweep=.9)
    rib(s, -3.6, 1.85, 1.5, .28, m="v_bone_d", sweep=.9)
    s.tube([(-4.4, 1.55, 0), (-1.0, 1.75, 0), (2.5, 1.75, 0), (5.6, 1.45, 0)], .34, "v_gun", n=8)
    s.tube([(-4.4, -1.45, 0), (1.0, -1.6, 0), (5.6, -1.0, 0)], .26, "v_gun", n=8)
    # haunches
    v_loft(s, [(-10.2, 1.0, 1.6), (-8.2, 1.9, 2.5), (-5.2, 1.65, 2.2), (-3.6, .9, 1.1)], gap=.11, depth=.1)
    blade(s, [(-4.0, 1.7), (-4.8, 4.0), (-7.0, 5.6), (-12.6, 6.8), (-9.4, 4.6), (-10.6, 4.0), (-8.4, 3.1),
              (-8.8, 1.8)], -.2, .42, bevel=.06)
    s.prism([(-5.2, 3.2), (-7.4, 4.9), (-9.6, 5.6), (-7.6, 3.9)], .08, .12, "v_team", mirror=True)
    for z in (2.6, 3.6, 4.6):
        s.cyl((-8.0, -.2, z), (-3.8 - z * .15, -.2, z), .17, .12, m="v_dark", mirror=True)
        s.box((-7.0, -.2, z), (1.7, .7, .42), "v_gun", bevel=.08, mirror=True)
        s.gun((-3.8 - z * .15, -.2, z), mirror=True)
    scales(s, -9.6, -3.8, 6, 1.0, .9)
    scales(s, -3.4, 5.0, 8, .5, .65, lift=.05)
    blade(s, [(-4.6, 1.4), (-7.6, 4.4), (-10.6, 5.2), (-9.0, 3.3), (-9.8, 1.4)], 0, .34, plane="xy",
          mirror=False, bevel=.05)
    blade(s, [(-5.6, -1.4), (-8.0, -3.4), (-10.0, -3.8), (-9.0, -1.4)], 0, .3, plane="xy", mirror=False)
    v_engine(s, (-11.6, .2, 0), 1.0)
    v_engine(s, (-11.3, .1, 1.7), .7, mirror=True)
    v_engine(s, (-10.9, -1.0, .85), .45, mirror=True)
    for x, z, sz, up in ((-6.4, 1.3, .8, 1), (-8.6, 1.6, .65, 1), (6.4, 1.1, .7, 1), (-6.6, 1.3, .7, -1),
                         (7.0, .8, .65, -1)):
        s.surface_turret(x, z, sz, up=up, house="v_crim", m="v_gun", barrel="v_dark")
    v_tip_gun(s, (15.2, -.35, 1.4))
    v_tip_gun(s, (13.0, -1.3, .35))
    s.greeble(-9.6, -4.0, .5, 2.2, 40, .3, ["v_gun", "v_dark", "v_crim", "v_bone_d"])
    s.greeble(5.4, 7.8, 1.0, 1.6, 10, .26, ["v_gun", "v_dark"])
    s.stripe(5.6, 10.0, 1.15, .3, "v_team", steps=7, taper=.4)
    s.windows(-9.0, -4.0, .15, 18, .18, .11, "v_window", keep=.6, rows=2, dy=-.55)
    s.windows(5.6, 9.8, -.25, 14, .17, .1, "v_window", keep=.6, rows=2, dy=-.4)
    return s


def vrakh_huge():
    s = Ship(24)
    # ---- jaws
    v_loft(s, [(6.0, 1.3, 2.3, 1.1), (9.0, 1.7, 2.8, 1.3), (13.5, 1.05, 1.9, 1.15), (19.0, .45, .8, .7),
               (20.6, .14, .3, .4)], gap=.14, depth=.12)
    s.loft([(6.4, .5, 2.4, 2.4), (9.2, .85, 2.7, 2.7), (13.5, .55, 1.6, 2.1), (18.8, .14, .5, 1.1)],
           "v_bone", sides=DIAMOND, bevel=.14, panels=.85, plate_gap=.15, plate_depth=.11, dark="v_bone_d")
    v_loft(s, [(6.0, .9, 1.9, -1.7), (10.0, .85, 1.9, -2.2), (15.0, .48, 1.1, -2.1), (18.2, .15, .4, -1.7)],
           jitter=("v_dark", "v_crim"), gap=.13, depth=.1)
    # teeth
    for i in range(8):
        x = 10.0 + i * 1.1
        z = 1.75 - i * .17
        horn(s, (x, .45, z), (x + .15, -.1, z), (x + .3, -.5, z - .05), (x + .55, -.95, z - .1),
             .25 - i * .012, "v_bone", n=4, sides=5)
        if x < 17:
            horn(s, (x + .55, -1.55 - i * .0, z * .72), (x + .65, -1.1, z * .72), (x + .75, -.8, z * .72),
                 (x + .9, -.45, z * .72), .2 - i * .01, "v_bone", n=4, sides=5)
    s.ball((9.0, -.3, 0), (2.3, .7, 1.1), "v_core", seg=14, rings=9, disp=.15)
    s.gun((18.5, -.6, 0))
    s.box((11.6, 2.0, 2.05), (1.9, .4, .24), "v_window", mirror=True, taper=(.35, .5))
    # ---- horns and tusks
    horn(s, (9.0, 2.6, 2.0), (6.0, 5.4, 3.4), (2.0, 5.6, 4.4), (-3.2, 6.6, 4.6), .95, "v_bone", n=14)
    horn(s, (7.6, 1.3, 2.8), (6.0, 2.6, 5.4), (3.2, 2.8, 6.2), (0.0, 3.6, 6.6), .6, "v_bone_d", n=11)
    horn(s, (7.0, -1.4, 2.1), (10.0, -3.0, 6.0), (15.0, -2.6, 5.4), (20.0, -1.6, 2.2), 1.0, "v_bone", n=15, flat=.55)
    horn(s, (12.6, -2.6, 4.9), (13.8, -2.3, 4.2), (15.0, -2.1, 3.4), (16.0, -2.0, 2.5), .32, "v_bone_d", n=6)
    # ---- rib cage
    s.loft([(-5.5, .9, 1.0), (6.6, .9, 1.0)], "v_dark", sides=10)
    for i in range(7):
        x = -4.6 + i * 1.75
        s.ball((x, -.2, 0), (.6, 1.25 + .15 * (i % 2), 1.45), "v_core", seg=10, rings=6)
        rib(s, x + .8, 2.9, 2.35, .38, sweep=1.3)
    rib(s, -5.4, 3.0, 2.4, .42, m="v_bone_d", sweep=1.3)
    s.tube([(-6.5, 2.4, 0), (-2.0, 2.7, 0), (3.0, 2.75, 0), (7.6, 2.35, 0)], .55, "v_gun", n=8)
    s.tube([(-6.5, -2.2, 0), (1.0, -2.5, 0), (7.0, -1.7, 0)], .42, "v_gun", n=8)
    s.tube([(-5.8, .2, 2.5), (0, .1, 2.85), (6.4, -.2, 2.4)], .24, "v_gun", n=6, mirror=True)
    # ---- haunches
    v_loft(s, [(-15.0, 1.5, 2.6), (-12.0, 3.0, 4.0), (-7.6, 2.6, 3.5), (-5.0, 1.3, 1.8)], gap=.17, depth=.15,
           panels=.85)
    s.loft([(-12.8, .5, 2.2, 2.9), (-10.0, .85, 2.6, 2.9), (-6.6, .3, 1.4, 2.5)], "v_bone", sides=DIAMOND,
           bevel=.12, panels=.8, plate_gap=.15, plate_depth=.1, dark="v_bone_d")
    # scythe wings
    blade(s, [(-6.0, 2.8), (-5.6, 6.4), (-7.0, 9.2), (-3.0, 11.2), (-9.0, 11.0), (-18.0, 9.4), (-13.4, 7.6),
              (-15.0, 6.4), (-11.6, 5.2), (-12.6, 3.0)], -.4, .7, bevel=.1)
    s.prism([(-7.6, 7.0), (-9.4, 9.4), (-13.6, 9.2), (-11.0, 7.0)], .02, .2, "v_team", mirror=True)
    horn(s, (-5.8, -.2, 5.0), (-7.6, -.1, 9.6), (-3.0, -.3, 11.6), (3.4, -.4, 10.0), .6, "v_bone", n=14, flat=.5)
    for z in (4.4, 5.9, 7.4):
        x1 = -3.6 - (z - 4) * .25
        s.cyl((-10.0, -.4, z), (x1, -.4, z), .26, .18, m="v_dark", mirror=True)
        s.box((-8.8, -.4, z), (2.6, 1.15, .7), "v_gun", bevel=.14, mirror=True, taper=(.7, .8))
        s.box((-7.4, -.4, z), (.2, .8, .82), "v_core", mirror=True)
        s.gun((x1, -.4, z), mirror=True)
    scales(s, -14.4, -5.0, 7, 1.7, 1.45)
    scales(s, -4.8, 6.2, 9, .8, 1.0, lift=.05)
    scales(s, 6.4, 13.0, 5, .65, .8)
    blade(s, [(-7.0, 2.4), (-10.8, 7.0), (-15.6, 8.2), (-13.0, 5.4), (-14.6, 4.6), (-13.6, 2.2)], 0, .55,
          plane="xy", mirror=False, bevel=.08)
    blade(s, [(-8.0, -2.4), (-11.4, -5.4), (-14.4, -5.8), (-13.0, -2.2)], 0, .5, plane="xy", mirror=False)
    v_engine(s, (-17.0, .4, 0), 1.45)
    v_engine(s, (-16.6, .3, 2.7), 1.0, mirror=True)
    v_engine(s, (-16.0, -1.5, 1.4), .7, mirror=True)
    for x, z, sz, up in ((-9.0, 1.9, 1.2, 1), (-12.6, 2.4, 1.0, 1), (10.6, 1.9, 1.0, 1), (-9.6, 2.3, 1.1, -1),
                         (-13.0, 2.0, .9, -1), (12.0, 1.0, .85, -1), (-7.6, 3.0, .9, -1)):
        s.surface_turret(x, z, sz, up=up, house="v_crim", m="v_gun", barrel="v_dark")
    v_tip_gun(s, (20.0, -1.6, 2.2))
    s.greeble(-14.4, -5.4, .8, 3.6, 80, .44, ["v_gun", "v_dark", "v_crim", "v_bone_d"])
    s.greeble(7.0, 12.0, 1.6, 2.6, 22, .36, ["v_gun", "v_dark"])
    s.greeble(-13.0, -6.0, -1.8, 1.2, 30, .4, ["v_gun", "v_dark"], side="side")
    s.stripe(14.0, 18.6, .5, .3, "v_team", steps=6)
    s.windows(-14.0, -6.0, .5, 28, .22, .13, "v_window", keep=.6, rows=3, dy=-.65)
    s.windows(6.6, 14.0, 1.0, 24, .2, .12, "v_window", keep=.6, rows=2, dy=-.5)
    s.windows(7.0, 14.0, -2.1, 16, .2, .12, "v_window", keep=.55)
    return s


# ============================================================================ SYLLITH
def oval(n, squash=.8):
    out = []
    for i in range(n):
        a = 2 * PI * (i + .5) / n
        c, sn = math.cos(a), math.sin(a)
        out.append((c, sn if sn > 0 else sn * squash))
    return out


def seg(s, x0, x1, hw, hh, y=0.0, sides=14, m="s_chit", band="s_amber", flare=1.0, mirror=False, z=0.0,
        ridge=True):
    """Chitin segment: narrow front tucked under the previous one, flared rear lip with an amber rim."""
    L = x1 - x0
    secs = [(x0, hh * .9 * flare, hw * .9 * flare, y, z), (x0 + L * .07, hh * 1.04 * flare, hw * 1.04 * flare, y, z),
            (x0 + L * .15, hh * .98 * flare, hw * .98 * flare, y, z), (x0 + L * .55, hh, hw, y, z),
            (x1 - L * .12, hh * .82, hw * .82, y, z), (x1, hh * .6, hw * .6, y, z)]
    top = sides // 4 - 1

    def mfn(i, j):
        if i == 0:
            return band
        if ridge and j in (top, top + 1) and i >= 2:
            return "s_chit_d"
        if j >= sides // 2:
            return "s_chit_d"
        return m
    s.loft(secs, m, sides=oval(sides), mfn=mfn, smooth=42, mirror=mirror, cap_m="s_dark")


def core(s, x0, x1, hw, hh, y=0.0):
    s.loft([(x0, hh * .55, hw * .55, y), ((x0 + x1) / 2, hh * .68, hw * .68, y), (x1, hh * .55, hw * .55, y)],
           "s_dark", sides=10, smooth=60)


def pod(s, c, r, mirror=True, veins=3, glow="s_pod", res=14):
    s.ball(c, r, glow, seg=res, rings=res - 4 if res > 11 else 7, mirror=mirror, disp=.12, freq=3.0,
           mfn=lambda i, j: "s_pod_b" if (i * 5 + j * 3) % 11 == 0 else glow)
    cx, cy, cz = c
    for k in range(veins):
        a = -.2 + PI * (k / max(veins - 1, 1)) * 1.15 - .25
        pts = [(cx + r[0] * 1.03 * math.cos(t), cy + r[1] * 1.05 * math.sin(t) * math.sin(a),
                cz + r[2] * 1.05 * math.sin(t) * math.cos(a)) for t in [PI * i / 10 for i in range(11)]]
        s.tube(pts, [r[1] * .09] * 11, "s_chit_d", n=5, mirror=mirror)


def spine(s, base, length, r, back=1.0, out=.0, m="s_horn", mirror=True):
    b = V(base)
    horn(s, b, b + V((0, length * .5, out * .3)), b + V((-length * back * .4, length * .8, out * .7)),
         b + V((-length * back, length * .85, out)), r, m, n=6, sides=5, mirror=mirror)


def leg(s, a, b, c, r, mirror=True):
    s.tube([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + r, (a[2] + b[2]) / 2), b], [r, r * .95, r * .85],
           "s_chit_d", n=6, mirror=mirror)
    s.ball(b, (r * 1.15,) * 3, "s_amber", seg=8, rings=6, mirror=mirror)
    s.tube(bez(b, (b[0] - (b[0] - c[0]) * .3, b[1], b[2] + (c[2] - b[2]) * .6), (c[0] + 1, c[1], c[2]), c, 6),
           taper(r * .8, r * .08, 6), "s_chit", n=6, mirror=mirror)


def s_engine(s, p, r, mirror=False):
    s.engine(p, r, "s_chit_d", "s_engine", mirror=mirror, inner="s_dark", n=9)
    x, y, z = p
    for k in range(6):
        a = 2 * PI * k / 6 + .3
        d = V((0, math.sin(a), math.cos(a)))
        horn(s, V((x + r * 1.1, y, z)) + d * r * .85, V((x + r * .4, y, z)) + d * r * 1.3,
             V((x - r * .1, y, z)) + d * r * 1.25, V((x - r * .55, y, z)) + d * r * .95, r * .15, "s_horn",
             n=4, sides=4, mirror=mirror)


def dorsal_spines(s, x0, x1, n, length, r, z=.25):
    bvh = s.bvh()
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        h = s.hit((x, 99, z), (0, -1, 0), bvh)
        if h:
            spine(s, (x, h[0].y - r, z), length * (.7 + .3 * math.sin(PI * (i + .5) / n)), r, 1.1, z * .8)


def eyes(s, x, y, z, r):
    s.ball((x, y, z), (r * 1.5, r * .85, r), "s_eye", seg=10, rings=7, mirror=True)


def syllith_small():
    s = Ship(31)
    core(s, -3.0, 2.0, .8, .6)
    seg(s, 1.0, 3.6, .9, .62, sides=10)
    seg(s, -.7, 1.5, 1.15, .82, sides=10)
    seg(s, -2.2, -.2, .85, .65, sides=10)
    seg(s, -3.6, -1.7, .65, .52, sides=10)
    eyes(s, 2.55, .34, .58, .28)
    # mandibles
    horn(s, (2.9, -.25, .45), (4.4, -.35, 1.7), (5.8, -.35, 1.2), (6.4, -.25, .2), .28, "s_horn", n=9)
    s.gun((6.4, -.25, .2), mirror=True)
    # wing blades
    s.prism([(.3, .9), (-2.4, 3.2), (-4.6, 3.9), (-3.4, 2.5), (-1.6, .9)], .3, .09, "s_amber", mirror=True,
            top=.92, edge_m="s_chit_d")
    horn(s, (.4, .35, .85), (-.8, .5, 2.6), (-2.4, .45, 3.3), (-4.9, .35, 4.1), .2, "s_chit", n=8)
    s.prism([(-1.0, 1.6), (-2.6, 2.95), (-3.3, 3.2), (-2.4, 2.0)], .36, .04, "s_team", mirror=True)
    horn(s, (-.9, -.2, .85), (-1.8, -.6, 2.0), (-3.0, -.8, 2.0), (-4.4, -.8, 1.7), .22, "s_chit", n=7)
    pod(s, (-.9, -.55, .75), (.95, .4, .42), veins=2, res=10)
    dorsal_spines(s, -2.8, 1.0, 3, 1.1, .15)
    s_engine(s, (-4.2, 0, 0), .46)
    s_engine(s, (-3.6, -.15, .72), .26, mirror=True)
    s.antenna((2.7, .55, .28), (4.0, 1.5, .85), .06, "s_horn", tip="s_window", mirror=True)
    s.stripe(-.3, 1.2, .75, .22, "s_team", steps=4, lift=.02)
    s.windows(1.3, 3.0, -.08, 4, .12, .1, "s_window")
    s.gun((3.5, -.35, 0))
    return s


def syllith_medium():
    s = Ship(32)
    core(s, -4.6, 4.0, 1.4, 1.0)
    # head
    seg(s, 2.6, 5.6, 1.35, .85, sides=14)
    eyes(s, 4.55, .45, .9, .42)
    horn(s, (4.6, -.4, .7), (6.4, -.55, 2.7), (8.6, -.55, 2.1), (9.4, -.4, .35), .46, "s_horn", n=11)
    horn(s, (6.9, -.55, 1.9), (7.4, -.55, 1.45), (7.8, -.55, 1.1), (8.0, -.55, .8), .13, "s_horn", n=4)
    horn(s, (5.0, -.7, .25), (5.9, -1.0, .8), (6.8, -.95, .6), (7.4, -.8, .1), .18, "s_horn", n=6)
    s.gun((9.4, -.4, .35), mirror=True)
    # carapace
    seg(s, .4, 3.3, 2.0, 1.4, y=.1, sides=16)
    seg(s, -1.9, 1.0, 2.3, 1.55, y=.1, sides=16)
    seg(s, -3.7, -1.2, 1.7, 1.2, sides=14)
    seg(s, -5.2, -3.1, 1.25, .92, sides=14)
    seg(s, -6.3, -4.7, .85, .68, sides=12)
    pod(s, (-2.0, -.5, 1.85), (1.7, .72, .8))
    leg(s, (1.6, -.7, 1.5), (.6, -1.3, 3.3), (3.6, -1.6, 2.9), .26)
    leg(s, (-.4, -.8, 1.9), (-2.2, -1.1, 3.8), (-4.6, -1.7, 3.2), .27)
    horn(s, (.2, .6, 1.8), (-1.4, 1.0, 3.6), (-3.4, 1.1, 4.0), (-6.2, .8, 3.6), .34, "s_chit", n=10, flat=.5)
    s.surface_turret(1.6, .9, .55, house="s_chit", m="s_chit_d", barrel="s_horn")
    s.surface_turret(-2.6, .7, .5, house="s_chit", m="s_chit_d", barrel="s_horn")
    dorsal_spines(s, -4.6, 2.4, 4, 1.4, .22, z=.4)
    s_engine(s, (-7.1, 0, 0), .66)
    s_engine(s, (-6.2, -.25, 1.15), .4, mirror=True)
    s.antenna((4.9, .7, .4), (6.7, 2.2, 1.3), .08, "s_horn", tip="s_window", mirror=True)
    s.stripe(-1.2, .9, 1.35, .34, "s_team", steps=5, lift=.03)
    s.stripe(1.2, 2.8, 1.2, .3, "s_team", steps=4, lift=.03)
    s.windows(-3.4, 2.8, .05, 16, .14, .13, "s_window", keep=.6)
    s.windows(-3.0, 2.0, .5, 10, .12, .12, "s_window", keep=.5)
    return s


def syllith_large():
    s = Ship(33)
    core(s, -9.0, 8.0, 1.8, 1.3)
    seg(s, 6.2, 10.0, 1.7, 1.05, sides=16)
    eyes(s, 8.6, .55, 1.15, .52)
    s.ball((7.6, .85, .95), (.45, .3, .35), "s_eye", seg=8, rings=6, mirror=True)
    horn(s, (8.6, -.4, 1.0), (11.4, -.7, 4.2), (14.8, -.7, 3.4), (16.2, -.45, .55), .72, "s_horn", n=13)
    horn(s, (12.2, -.7, 3.0), (12.8, -.7, 2.4), (13.4, -.7, 1.9), (13.8, -.7, 1.3), .2, "s_horn", n=5)
    horn(s, (9.2, -.8, .4), (10.6, -1.3, 1.4), (12.2, -1.25, 1.0), (13.2, -1.0, .2), .3, "s_horn", n=8)
    s.gun((16.2, -.45, .55), mirror=True)
    s.gun((13.2, -1.0, .2), mirror=True)
    # segmented body, widening to mid
    for x0, x1, w, h in ((4.0, 7.2, 2.0, 1.4), (1.8, 4.9, 2.55, 1.75), (-.6, 2.7, 2.95, 1.95),
                         (-3.0, .3, 2.8, 1.9), (-5.2, -2.1, 2.45, 1.7), (-7.3, -4.3, 2.0, 1.45),
                         (-9.2, -6.5, 1.55, 1.15), (-10.8, -8.6, 1.1, .85)):
        seg(s, x0, x1, w, h, sides=16)
    # pods under the flanks
    pod(s, (1.2, -.85, 2.7), (1.75, .9, .95))
    pod(s, (-2.5, -.95, 2.65), (1.9, 1.0, 1.0))
    pod(s, (-5.9, -.7, 1.95), (1.35, .75, .8))
    # legs and wing scythes
    leg(s, (5.0, -.9, 1.7), (4.4, -2.0, 4.2), (8.6, -2.4, 3.2), .34)
    leg(s, (.0, -1.1, 2.5), (-1.2, -2.0, 5.6), (2.0, -2.6, 5.0), .38)
    leg(s, (-3.8, -1.0, 2.2), (-6.4, -1.6, 4.8), (-10.6, -2.4, 3.6), .36)
    horn(s, (3.0, .9, 2.2), (1.0, 1.7, 5.4), (-3.4, 1.8, 6.2), (-9.6, 1.0, 5.4), .62, "s_chit", n=13, flat=.4)
    horn(s, (.6, 1.3, 2.3), (-1.4, 2.4, 4.0), (-4.6, 2.6, 4.4), (-8.6, 2.2, 3.8), .36, "s_chit", n=10, flat=.5)
    s.prism([(1.4, 2.6), (-2.6, 5.4), (-8.6, 5.4), (-5.0, 3.6), (-2.6, 2.4)], 1.15, .1, "s_amber", mirror=True,
            top=.9, edge_m="s_chit_d")
    s.prism([(-2.0, 4.4), (-4.4, 5.2), (-7.0, 5.1), (-4.6, 4.2)], 1.23, .06, "s_team", mirror=True)
    for x, z, sz, up in ((3.4, 1.3, .75, 1), (-.6, 1.6, .85, 1), (-4.6, 1.3, .75, 1), (4.6, .9, .65, -1),
                         (-.8, 1.0, .75, -1)):
        s.surface_turret(x, z, sz, up=up, house="s_chit", m="s_chit_d", barrel="s_horn")
    dorsal_spines(s, -8.8, 5.6, 6, 2.2, .34, z=.55)
    dorsal_spines(s, -6.0, 3.0, 5, 1.5, .22, z=1.8)
    s_engine(s, (-12.0, 0, 0), .92)
    s_engine(s, (-10.6, -.3, 1.6), .6, mirror=True)
    s_engine(s, (-9.6, .6, 1.95), .4, mirror=True)
    s.antenna((8.9, .9, .5), (11.6, 3.2, 2.0), .11, "s_horn", tip="s_window", mirror=True)
    for a, b, z in ((4.6, 6.4, 1.35), (.0, 1.8, 1.9), (-4.4, -2.6, 1.6)):
        s.stripe(a, b, z, .45, "s_team", steps=4, lift=.04)
    s.windows(-7.0, 6.4, .15, 34, .17, .16, "s_window", keep=.55)
    s.windows(-6.0, 4.0, .75, 22, .14, .14, "s_window", keep=.45)
    s.greeble(-8.0, 5.0, .8, 1.8, 20, .3, ["s_horn", "s_chit_d", "s_amber"], long=1.6)
    return s


def syllith_huge():
    s = Ship(34)
    core(s, -8.0, 14.0, 2.4, 1.8)
    # head
    seg(s, 11.6, 17.0, 2.5, 1.5, sides=18)
    eyes(s, 14.9, .85, 1.7, .75)
    s.ball((13.4, 1.3, 1.4), (.65, .4, .5), "s_eye", seg=8, rings=6, mirror=True)
    s.ball((15.9, .55, 1.35), (.45, .3, .32), "s_eye", seg=8, rings=6, mirror=True)
    horn(s, (14.6, -.6, 1.5), (19.0, -1.0, 6.4), (23.8, -1.0, 5.2), (26.0, -.7, .9), 1.1, "s_horn", n=15)
    horn(s, (19.8, -1.0, 4.7), (20.8, -1.0, 3.7), (21.6, -1.0, 2.9), (22.4, -1.0, 2.0), .3, "s_horn", n=6)
    horn(s, (15.8, -1.2, .6), (18.0, -2.0, 2.2), (20.4, -1.9, 1.6), (22.0, -1.5, .3), .45, "s_horn", n=10)
    horn(s, (12.6, -.9, 2.3), (15.4, -1.8, 5.4), (18.4, -1.9, 5.0), (20.4, -1.7, 3.4), .42, "s_horn", n=10)
    s.gun((26.0, -.7, .9), mirror=True)
    s.gun((22.0, -1.5, .3), mirror=True)
    # thorax
    for x0, x1, w, h in ((8.6, 12.8, 3.0, 2.0), (5.4, 9.8, 4.0, 2.6), (2.0, 6.6, 4.6, 2.95), (-1.0, 3.2, 3.9, 2.55)):
        seg(s, x0, x1, w, h, y=.2, sides=20)
    seg(s, -3.0, .0, 2.4, 1.7, sides=16)
    # colossal brood abdomen
    for x0, x1, w, h in ((-6.4, -2.0, 3.8, 2.6), (-10.0, -5.0, 5.2, 3.5), (-13.4, -8.6, 5.6, 3.7),
                         (-16.4, -12.0, 4.8, 3.2), (-18.8, -15.2, 3.4, 2.4), (-20.6, -17.8, 2.0, 1.5)):
        seg(s, x0, x1, w, h, y=.4, sides=20)
    core(s, -19.5, -3.0, 4.0, 2.8, y=.4)
    for x, y, z, rx, ry, rz in ((-4.6, -1.5, 3.7, 1.9, 1.4, 1.3), (-8.0, -1.7, 4.9, 2.4, 1.8, 1.6),
                                (-12.0, -1.6, 5.2, 2.6, 1.9, 1.7), (-15.8, -1.1, 4.2, 2.1, 1.5, 1.4),
                                (-9.6, -3.0, 2.2, 2.4, 1.3, 1.5), (-14.0, -2.6, 1.8, 2.1, 1.2, 1.4),
                                (4.0, -1.8, 3.7, 2.1, 1.2, 1.2)):
        pod(s, (x, y, z), (rx, ry, rz), veins=4)
    # legs
    leg(s, (9.4, -1.3, 2.5), (8.8, -3.2, 6.4), (15.0, -3.8, 4.8), .52)
    leg(s, (4.6, -1.6, 3.9), (3.4, -3.4, 9.0), (8.6, -4.4, 8.2), .6)
    leg(s, (.4, -1.5, 3.0), (-2.4, -3.2, 9.2), (-9.0, -4.2, 8.6), .58)
    leg(s, (-6.0, -2.0, 4.6), (-10.0, -3.6, 9.4), (-19.0, -4.4, 7.4), .54)
    # great sweeping carapace blades
    horn(s, (6.0, 1.6, 3.6), (3.0, 3.4, 10.2), (-4.6, 3.6, 11.6), (-16.0, 2.4, 9.8), 1.15, "s_chit", n=16, flat=.35)
    horn(s, (4.0, 2.4, 3.2), (.6, 5.0, 7.4), (-5.6, 5.4, 8.2), (-13.0, 4.8, 7.2), .7, "s_chit", n=13, flat=.45)
    s.prism([(4.6, 4.6), (-1.6, 10.0), (-13.0, 10.0), (-8.0, 6.6), (-3.0, 4.2)], 2.6, .22, "s_amber",
            mirror=True, top=.9, edge_m="s_chit_d")
    s.prism([(-2.0, 8.2), (-5.4, 9.6), (-10.6, 9.4), (-6.0, 7.6)], 2.76, .1, "s_team", mirror=True)
    for x, z, sz, up in ((9.8, 1.7, 1.1, 1), (5.4, 2.4, 1.3, 1), (.8, 2.0, 1.0, 1), (-7.6, 2.6, 1.2, 1),
                         (-12.0, 2.8, 1.2, 1), (7.0, 1.8, 1.0, -1), (-1.6, 1.4, 1.0, -1), (-11.4, 1.2, 1.0, -1)):
        s.surface_turret(x, z, sz, up=up, house="s_chit", m="s_chit_d", barrel="s_horn")
    dorsal_spines(s, -18.6, -4.0, 6, 4.2, .72, z=.9)
    dorsal_spines(s, 1.0, 11.0, 4, 3.0, .5, z=.9)
    dorsal_spines(s, -16.0, -5.0, 4, 2.4, .36, z=3.4)
    dorsal_spines(s, 2.6, 8.6, 4, 2.0, .3, z=2.9)
    s_engine(s, (-22.6, .4, 0), 1.6)
    s_engine(s, (-20.2, .0, 2.7), 1.05, mirror=True)
    s_engine(s, (-17.8, 1.4, 3.9), .75, mirror=True)
    s.antenna((15.4, 1.3, .8), (19.8, 5.2, 3.4), .17, "s_horn", tip="s_window", mirror=True)
    for a, b, z in ((9.4, 11.4, 2.1), (3.0, 5.4, 3.2), (-9.0, -6.4, 3.7), (-12.4, -10.0, 4.0)):
        s.stripe(a, b, z, .75, "s_team", steps=4, lift=.06)
    s.windows(-18.0, 11.0, .5, 70, .24, .22, "s_window", keep=.5)
    s.windows(-16.0, 9.0, 1.5, 48, .2, .2, "s_window", keep=.4)
    s.windows(12.4, 16.0, -.3, 8, .2, .16, "s_window")
    s.greeble(-18.0, 10.0, 1.2, 3.2, 50, .48, ["s_horn", "s_chit_d", "s_amber"], long=1.6)
    return s


# ============================================================================ AETHARI
def shard(s, p0, p1, r, m="a_pearl", mirror=True, m2=None, n=6, flat=1.0, waist=.4):
    s.crystal(p0, p1, r, m, n=n, mirror=mirror, m2=m2, flat=flat, waist=waist)


def spire(s, x0, x1, r, waist=.5, sides=10, m="a_pearl", m2="a_violet", gap=.07):
    """Panelled faceted hull: a bipyramid profile whose seams are inlaid gold."""
    L = x1 - x0
    prof = [(0, .02), (waist * .3, .5), (waist * .62, .8), (waist * .86, .95), (waist * 1.08, 1.0),
            (waist + (1 - waist) * .3, .8), (waist + (1 - waist) * .52, .57),
            (waist + (1 - waist) * .76, .3), (1, .012)]
    s.loft([(x0 + L * t, r * k, r * k) for t, k in prof], m, sides=sides, smooth=14, panels=1.0,
           plate_gap=gap * r, plate_depth=gap * r * .7, dark="a_gold",
           mfn=lambda i, j: m2 if (j % 5 in (0, 3)) else m)


def halo(s, x, R, rw, rh, m="a_gold", axis="x", n=36, arc=(0, 2 * PI), tap=0.0, y=0.0, glow=True, mirror=False):
    s.ring((x, y, 0), R, rw, rh, m, n=n, axis=axis, arc=arc, taper=tap, mirror=mirror)
    if glow:
        s.ring((x, y, 0), R - rw * .56, rw * .14, rh * .3, "a_core", n=n, axis=axis, arc=arc, taper=tap,
               mirror=mirror)


def crescent(s, c, R, rw, rh, a0, a1, m="a_pearl", n=18, mirror=True):
    s.ring(c, R, rw, rh, m, n=n, axis="y", arc=(a0, a1), taper=.92, mirror=mirror,
           mfn=lambda i, k: "a_gold" if k in (2,) else ("a_violet" if k in (0, 6, 7) else m))


def a_engine(s, p, r, mirror=False):
    s.engine(p, r, "a_gold", "a_engine", mirror=mirror, inner="a_deep", n=12, length=r * 1.1)


def bands(s, x, r, w=.16):
    s.ring((x, 0, 0), r, w * 1.2, w * 1.6, "a_gold", n=16)


def aethari_small():
    s = Ship(41)
    spire(s, -3.4, 5.6, .78, sides=10, gap=.08)
    s.ball((.5, .55, 0), (1.25, .38, .34), "a_core", seg=12, rings=8)
    bands(s, -.9, .76)
    bands(s, 2.0, .7, .12)
    # floating blade wings
    shard(s, (-3.6, 0, 2.6), (2.6, -.1, 1.45), .42, "a_violet", m2="a_pearl", flat=.35, waist=.35)
    shard(s, (-3.0, -.02, 2.35), (.2, -.04, 2.1), .12, "a_gold", flat=1.0)
    shard(s, (-3.8, .1, 3.5), (-1.2, .1, 3.0), .18, "a_crystal_c")
    s.prism([(-.3, 1.75), (-2.3, 2.65), (-2.8, 2.45), (-1.6, 1.85)], .13, .04, "a_team", mirror=True)
    shard(s, (-1.0, .55, 0), (-3.8, 2.1, 0), .24, "a_crystal", mirror=False, flat=.5)
    halo(s, -2.5, 1.45, .2, .2, n=28)
    shard(s, (-2.2, .0, .6), (-1.0, -.05, 1.5), .1, "a_gold")
    a_engine(s, (-4.0, 0, 0), .46)
    a_engine(s, (-3.8, 0, 2.5), .2, mirror=True)
    s.gun((5.6, 0, 0))
    s.gun((2.6, -.1, 1.45), mirror=True)
    s.stripe(1.6, 3.8, .14, .14, "a_team", steps=5, lift=.015)
    return s


def aethari_medium():
    s = Ship(42)
    spire(s, -5.0, 8.2, 1.15, waist=.52)
    s.crystal((-3.0, .75, 0), (4.6, .55, 0), .55, "a_violet", n=6, m2="a_pearl")
    s.crystal((-3.0, -.85, 0), (3.6, -.6, 0), .5, "a_deep", n=6, m2="a_violet")
    s.ball((2.2, .95, 0), (1.3, .42, .46), "a_core", seg=14, rings=9)
    for x, r in ((-2.4, 1.1), (.4, 1.22), (4.2, .96)):
        bands(s, x, r, .18)
    crescent(s, (0, 0, .2), 3.2, 1.05, .34, -.1, 2.75)
    s.prism([(-.4, 3.0), (-1.9, 2.7), (-2.6, 2.1), (-.9, 2.45)], .21, .05, "a_team", mirror=True)
    halo(s, -3.0, 2.35, .3, .3, n=36)
    halo(s, -3.0, 2.9, .09, .14, n=36, glow=False)
    shard(s, (-2.2, 0, 3.7), (3.6, 0, 3.0), .3, "a_crystal", m2="a_violet", flat=.6)
    shard(s, (-4.2, 1.5, 1.9), (-1.6, 1.2, 1.5), .24, "a_crystal_c")
    shard(s, (-4.2, -1.5, 1.9), (-1.6, -1.2, 1.5), .24, "a_crystal")
    shard(s, (-1.0, 1.1, 0), (-4.6, 3.6, 0), .34, "a_violet", mirror=False, m2="a_gold", flat=.45)
    shard(s, (-1.4, -1.1, 0), (-4.0, -2.9, 0), .26, "a_violet", mirror=False, flat=.45)
    for x in (-4.0,):
        shard(s, (x, 0, 1.3), (x + 2.6, 0, 1.7), .16, "a_gold")
    a_engine(s, (-5.9, 0, 0), .66)
    a_engine(s, (-4.6, 0, 2.55), .34, mirror=True)
    s.cyl((-4.1, 0, 2.55), (-2.6, 0, 2.7), .2, .12, m="a_violet", mirror=True)
    s.gun((8.2, 0, 0))
    s.gun((3.6, 0, 3.0), mirror=True)
    s.gun((2.2, 0, 3.05), mirror=True)
    s.stripe(2.8, 5.8, .22, .2, "a_team", steps=6, lift=.02)
    s.windows(-2.6, 3.4, -.05, 14, .13, .09, "a_window", keep=.65)
    return s


def aethari_large():
    s = Ship(43)
    spire(s, -8.0, 13.0, 1.7, waist=.52, sides=15, gap=.06)
    s.crystal((-5.0, 1.2, 0), (7.6, .85, 0), .8, "a_violet", n=8, m2="a_pearl")
    s.crystal((-6.0, -1.3, 0), (6.0, -.9, 0), .75, "a_deep", n=8, m2="a_violet")
    shard(s, (-5.0, 0, 1.45), (6.4, 0, 1.15), .55, "a_violet", m2="a_pearl")
    s.ball((3.8, 1.45, 0), (1.9, .62, .66), "a_core", seg=16, rings=10)
    s.ball((3.8, -1.45, 0), (1.1, .34, .44), "a_core", seg=12, rings=8)
    for x, r in ((-4.6, 1.56), (-1.2, 1.78), (1.4, 1.82), (7.2, 1.4), (9.6, .96)):
        bands(s, x, r, .22)
    # great crescents reaching forward
    crescent(s, (1.6, 0, .9), 5.0, 1.5, .5, -.2, 2.7, n=24)
    crescent(s, (-1.6, 1.3, .7), 3.3, .7, .26, .1, 2.6, m="a_violet", n=18)
    crescent(s, (-1.6, -1.3, .7), 3.3, .7, .26, .1, 2.6, m="a_violet", n=18)
    s.prism([(1.6, 5.9), (-.8, 5.55), (-2.2, 4.7), (.1, 5.1)], .3, .07, "a_team", mirror=True)
    halo(s, -5.0, 4.1, .46, .46, n=44)
    halo(s, 5.6, 2.55, .24, .26, n=36)
    halo(s, -5.0, 4.95, .12, .2, n=44, glow=False)
    for k, a in enumerate((PI / 2, PI / 2 - 1.05, PI / 2 - 2.1, PI / 2 + PI)):
        d = V((0, math.sin(a), math.cos(a)))
        shard(s, tuple(V((-7.2, 0, 0)) + d * 4.5), tuple(V((-2.0, 0, 0)) + d * 4.6), .34,
              "a_crystal" if k % 2 else "a_crystal_c", mirror=abs(d.z) > .1)
    shard(s, (-1.0, 0, 7.0), (8.4, 0, 5.4), .46, "a_violet", m2="a_gold", flat=.55)
    shard(s, (-6.8, 0, 6.6), (-2.6, 0, 6.2), .34, "a_crystal")
    shard(s, (-.6, 1.6, 0), (-7.4, 6.4, 0), .55, "a_violet", mirror=False, m2="a_gold", flat=.45)
    shard(s, (-3.4, 1.8, 0), (-8.2, 4.4, 0), .3, "a_pearl", mirror=False, flat=.45)
    shard(s, (-1.6, -1.7, 0), (-6.8, -5.2, 0), .44, "a_violet", mirror=False, m2="a_gold", flat=.45)
    for x in (-6.0, -3.6):
        shard(s, (x, 2.0, 1.3), (x + 2.0, 1.75, 1.15), .16, "a_gold")
        shard(s, (x, -2.0, 1.3), (x + 2.0, -1.75, 1.15), .16, "a_gold")
    a_engine(s, (-9.3, 0, 0), 1.0)
    a_engine(s, (-6.6, 0, 4.1), .55, mirror=True)
    a_engine(s, (-7.4, 1.0, 1.0), .38, mirror=True)
    a_engine(s, (-7.4, -1.0, 1.0), .38, mirror=True)
    for x, z, sz, up in ((1.0, .7, .55, 1), (-2.8, .8, .6, 1), (1.2, .6, .55, -1)):
        s.surface_turret(x, z, sz, up=up, house="a_pearl", m="a_gold", barrel="a_violet")
    s.gun((13.0, 0, 0))
    s.gun((8.4, 0, 5.4), mirror=True)
    s.gun((6.4, 0, 1.15), mirror=True)
    s.stripe(6.0, 10.5, .4, .34, "a_team", steps=8, lift=.03)
    s.windows(-5.0, 6.4, .32, 30, .16, .11, "a_window", keep=.6)
    s.windows(-4.6, 5.0, -.3, 24, .14, .1, "a_window", keep=.55)
    return s


def aethari_huge():
    s = Ship(44)
    # cathedral core
    spire(s, -12.0, 23.0, 2.6, sides=20, gap=.055)
    s.crystal((-9.0, 2.0, 0), (13.0, 1.35, 0), 1.3, "a_violet", n=10, m2="a_pearl")
    s.crystal((-10.0, -2.1, 0), (10.0, -1.4, 0), 1.15, "a_deep", n=10, m2="a_violet")
    shard(s, (-10.0, .2, 2.5), (13.0, .1, 1.9), .95, "a_violet", m2="a_pearl", n=8)
    shard(s, (-6.0, .1, 3.7), (8.0, .1, 3.0), .5, "a_deep", m2="a_violet")
    s.ball((6.0, 2.55, 0), (3.0, 1.0, 1.05), "a_core", seg=18, rings=12)
    s.ball((6.0, -2.5, 0), (1.9, .6, .7), "a_core", seg=12, rings=8)
    for x, r in ((-8.0, 2.2), (-3.6, 2.72), (.6, 2.8), (3.6, 2.7), (11.4, 2.2), (15.0, 1.6), (18.2, 1.0)):
        bands(s, x, r, .32)
    # spires
    for x, h, r in ((-1.0, 9.6, .8), (-4.4, 7.4, .62), (2.6, 6.2, .5), (-7.6, 5.2, .42)):
        shard(s, (x + 1.2, 2.2, 0), (x - h * .42, h, 0), r, "a_violet", mirror=False, m2="a_gold", flat=.55,
              waist=.25)
        shard(s, (x + 1.0, -2.2, 0), (x - h * .3, -h * .66, 0), r * .75, "a_deep", mirror=False, m2="a_violet",
              flat=.55, waist=.25)
        shard(s, (x + 1.4, 1.9, .8), (x - h * .22, h * .62, 1.7), r * .42, "a_pearl", flat=.8)
    # wings of light: nested crescents
    crescent(s, (2.4, 0, 1.6), 8.6, 2.4, .8, -.25, 2.75, n=30)
    crescent(s, (-1.0, 1.9, 1.2), 5.8, 1.2, .45, .05, 2.65, m="a_violet", n=24)
    crescent(s, (-1.0, -1.9, 1.2), 5.8, 1.2, .45, .05, 2.65, m="a_violet", n=24)
    s.prism([(3.8, 10.1), (-.2, 9.6), (-2.6, 8.2), (1.2, 8.8)], .5, .1, "a_team", mirror=True)
    # three halos
    halo(s, -8.6, 7.2, .72, .72, n=56)
    halo(s, -8.6, 8.55, .18, .32, n=56, glow=False)
    halo(s, 1.8, 5.0, .34, .4, n=44)
    halo(s, 12.6, 3.3, .26, .3, n=36)
    for k in range(8):
        a = 2 * PI * (k + .5) / 8
        d = V((0, math.sin(a), math.cos(a)))
        if d.z > 0:
            shard(s, tuple(V((-12.6, 0, 0)) + d * 7.9), tuple(V((-3.6, 0, 0)) + d * 8.0), .52,
                  "a_crystal" if k % 2 else "a_crystal_c")
            shard(s, tuple(V((-8.6, 0, 0)) + d * 2.6), tuple(V((-8.6, 0, 0)) + d * 6.7), .14, "a_gold")
    shard(s, (-2.0, 0, 12.4), (13.0, 0, 9.6), .85, "a_violet", m2="a_gold", flat=.55)
    shard(s, (-10.0, 0, 11.6), (-3.0, 0, 11.0), .55, "a_crystal")
    shard(s, (8.0, 2.6, 5.6), (16.0, 1.8, 3.8), .4, "a_crystal_c")
    shard(s, (8.0, -2.6, 5.6), (16.0, -1.8, 3.8), .4, "a_crystal")
    a_engine(s, (-14.0, 0, 0), 1.7)
    a_engine(s, (-10.6, 0, 7.2), .95, mirror=True)
    a_engine(s, (-11.2, 1.9, 1.9), .65, mirror=True)
    a_engine(s, (-11.2, -1.9, 1.9), .65, mirror=True)
    for x, z, sz, up in ((9.6, .9, .85, 1), (1.6, 1.2, 1.0, 1), (-5.2, 1.3, 1.0, 1), (9.0, .9, .85, -1),
                         (0, 1.2, 1.0, -1), (-6.0, 1.1, .9, -1)):
        s.surface_turret(x, z, sz, up=up, house="a_pearl", m="a_gold", barrel="a_violet")
    s.gun((23.0, 0, 0))
    s.gun((13.0, 0, 9.6), mirror=True)
    s.gun((13.0, .1, 1.9), mirror=True)
    s.gun((8.0, .1, 3.0), mirror=True)
    s.stripe(10.0, 18.0, .6, .5, "a_team", steps=10, lift=.05)
    s.windows(-9.0, 12.0, .5, 60, .2, .14, "a_window", keep=.6, rows=2, dy=-1.0)
    s.windows(-7.0, 10.0, 1.9, 30, .18, .12, "a_window", keep=.5)
    s.greeble(-8.0, 9.0, .3, 1.6, 30, .34, ["a_gold", "a_pearl", "a_violet"])
    return s


# ============================================================================ NEUTRAL
mat("n_hull", (196, 198, 196), metal=.4, rough=.5)
mat("n_dull", (128, 134, 140), metal=.55, rough=.48)
mat("n_cargo", (164, 118, 62), metal=.35, rough=.55)
mat("n_cargo_b", (84, 112, 96), metal=.35, rough=.55)
mat("n_solar", (26, 40, 86), metal=.8, rough=.22)
mat("n_green", (120, 235, 150), emis=.6)


def colony():
    s = Ship(51)
    H = dict(sides=12, panels=.75, plate_gap=.08, plate_depth=.06, dark="t_dark", bevel=.05)
    # forward dome and command
    s.ball((5.4, 0, 0), (1.5, 1.6, 1.6), "n_hull", seg=16, rings=10,
           mfn=lambda i, j: "n_green" if i in (2, 3) and j % 2 else ("t_window" if i == 4 else
                                                                      ("t_team" if i == 5 else "n_hull")))
    s.loft([(2.6, 1.25, 1.25), (3.4, 1.55, 1.55), (5.4, 1.62, 1.62)], "n_hull", jitter=("n_dull",), **H)
    s.cyl((-6.0, 0, 0), (2.8, 0, 0), .55, m="n_dull", n=10)
    # habitat drums
    for x in (1.2, -.9):
        s.loft([(x - .7, 1.55, 1.55), (x - .55, 1.9, 1.9), (x + .55, 1.9, 1.9), (x + .7, 1.55, 1.55)],
               "n_hull", sides=16, bevel=.04,
               mfn=lambda i, j: "t_team" if i == 1 and j % 8 == 0 else "n_hull")
        for k in range(16):
            a = 2 * PI * (k + .5) / 16
            if k % 8 == 0:
                continue
            for dx in (-.25, .15):
                s.box((x + dx, math.sin(a) * 1.875, math.cos(a) * 1.875), (.16, .06, .3), "t_window",
                      rot=Matrix.Rotation(PI / 2 - a, 3, 'X'))
    s.ring((.15, 0, 0), 2.8, .34, .5, "n_dull", n=32, mfn=lambda i, k: "t_window" if k == 0 and i % 2 else "n_dull")
    for k in range(4):
        a = PI / 4 + k * PI / 2
        d = V((0, math.sin(a), math.cos(a)))
        s.cyl(d * .5 + V((.15, 0, 0)), d * 2.7 + V((.15, 0, 0)), .12, m="n_dull", n=6)
    # cargo pods
    for x in (-2.6, -4.2):
        for y, z, m in ((.95, .85, "n_cargo"), (-.95, .85, "n_cargo_b")):
            s.box((x, y, z), (1.45, 1.0, 1.0), m, bevel=.14, mirror=True)
            for dx in (-.4, .4):
                s.box((x + dx, y, z), (.14, 1.08, 1.08), "n_dull", mirror=True)
    # solar vanes
    s.cyl((-5.1, 0, 0), (-5.1, 0, 3.4), .1, m="n_dull", n=6, mirror=True)
    for z in (2.4, 3.5):
        s.box((-5.1, 0, z), (1.5, .08, .95), "n_solar", mirror=True)
        s.box((-5.1, .06, z), (1.55, .05, .07), "n_dull", mirror=True)
    s.loft([(-7.2, 1.0, 1.3), (-6.4, 1.25, 1.55), (-5.4, .9, 1.1)], "n_dull", jitter=("n_hull",), **H)
    s.engine((-7.9, 0, .75), .55, "t_metal", "t_engine", mirror=True, inner="t_dark")
    s.engine((-7.7, .85, 0), .34, "t_metal", "t_engine", inner="t_dark")
    s.engine((-7.7, -.85, 0), .34, "t_metal", "t_engine", inner="t_dark")
    s.antenna((3.6, 1.5, 0), (3.2, 3.2, 0), .07, "n_dull", tip="red")
    s.cyl((1.9, 1.9, 0), (1.9, 2.5, 0), .08, m="n_dull", n=6)
    s.cyl((1.9, 2.5, 0), (2.0, 2.65, 0), .7, .75, m="n_hull", n=12)
    s.greeble(-6.8, -5.6, 0, 1.0, 12, .24, ["n_dull", "t_dark", "n_hull"])
    s.windows(2.8, 5.0, .25, 10, .14, .1, "t_window", rows=2, dy=-.45)
    s.gun((6.9, 0, 0))
    return s


def transport():
    s = Ship(52)
    s.loft([(3.0, .8, .9), (4.2, .85, 1.0), (5.6, .4, .65, -.15), (6.0, .2, .4, -.22)], "n_hull", sides=RECT,
           panels=.8, plate_gap=.08, plate_depth=.05, dark="t_dark", bevel=.1, jitter=("n_dull",))
    s.box((4.9, .42, 0), (.5, .26, 1.2), "t_window", taper=(.5, .8), shear=(-.1, 0))
    s.box((-.6, .7, 0), (8.0, .5, .7), "n_dull", bevel=.1)
    s.box((-.6, -.75, 0), (8.0, .4, .5), "t_dark", bevel=.08)
    # containers / troop modules
    for i, x in enumerate((1.9, -.1, -2.1)):
        m = ("n_cargo", "n_cargo_b", "n_cargo")[i]
        s.box((x, -.1, 1.15), (1.75, 1.45, 1.3), m, bevel=.16, mirror=True)
        for dx in (-.5, 0, .5):
            s.box((x + dx, -.1, 1.82), (.12, 1.3, .08), "n_dull", mirror=True)
        s.box((x, .66, 1.15), (1.2, .08, .7), "t_team" if i == 1 else "n_dull", mirror=True)
        s.box((x, -.1, .35), (.5, .6, .6), "t_dark", mirror=True)
    s.loft([(-5.4, .95, 1.6), (-4.6, 1.15, 1.9), (-3.2, .9, 1.5)], "n_hull", sides=RECT, panels=.8,
           plate_gap=.08, plate_depth=.06, dark="t_dark", bevel=.12, jitter=("n_dull",))
    s.box((-4.4, 1.4, 0), (1.3, .7, 1.1), "n_hull", bevel=.1, taper=(.7, .8))
    s.box((-3.8, 1.55, 0), (.12, .16, .85), "t_window")
    s.engine((-6.2, 0, 1.15), .55, "t_metal", "t_engine", mirror=True, inner="t_dark")
    s.engine((-5.9, -.1, 0), .4, "t_metal", "t_engine", inner="t_dark")
    s.antenna((-4.6, 1.7, .3), (-5.2, 2.9, .35), .05, "n_dull", mirror=True)
    s.surface_turret(3.7, 0, .55, house="n_hull", m="n_dull", barrel="t_dark")
    s.greeble(-3.2, 3.0, 0, .3, 16, .2, ["n_dull", "t_dark", "n_hull"])
    s.windows(3.2, 5.0, -.15, 7, .14, .1, "t_window")
    s.stripe(3.2, 4.8, .55, .18, "t_team", steps=4)
    return s


def starbase():
    """Ring station in the X-Z plane (axis Y); +X is the main dock."""
    s = Ship(53)
    Y = lambda y, r: (y, r)
    # central spindle built from stacked drums
    for y0, y1, r0, r1, m in ((-3.6, -2.6, .5, 1.1, "t_navy"), (-2.6, -1.0, 1.3, 1.6, "n_dull"),
                              (-1.0, 1.0, 2.2, 2.2, "n_hull"), (1.0, 1.5, 2.45, 2.0, "t_navy"),
                              (1.5, 2.6, 1.5, 1.2, "n_hull"), (2.6, 3.4, .8, .55, "n_dull"),
                              (3.4, 3.7, 1.05, 1.05, "n_hull")):
        s.cyl((0, y0, 0), (0, y1, 0), r0, r1, m, n=16, bevel=.08)
    for y, r in ((-.45, 2.22), (.45, 2.22), (2.0, 1.4), (-1.8, 1.5)):
        for k in range(32):
            a = 2 * PI * (k + .5) / 32
            if (k * 7) % 5 == 0:
                continue
            s.box((math.cos(a) * r, y, math.sin(a) * r), (.08, .16, .2), "t_window", rot=Matrix.Rotation(-a, 3, 'Y'))
    s.cyl((0, -.06, 0), (0, .06, 0), 2.32, m="t_team", n=16, caps=False)
    s.cyl((0, 3.7, 0), (0, 5.6, 0), .12, .04, "n_dull", n=6)
    s.ball((0, 5.6, 0), (.16, .16, .16), "red", seg=8, rings=6)
    s.cyl((0, -5.2, 0), (0, -3.6, 0), .08, .2, "n_dull", n=6)
    s.ball((0, -3.55, 0), (.6, .4, .6), "t_glow", seg=12, rings=8)
    # main ring
    s.ring((0, 0, 0), 7.0, 1.3, 1.15, "n_hull", n=56, axis="y",
           mfn=lambda i, k: "t_window" if k in (0, 4) and i % 2 and i % 7 else
           ("t_team" if k in (2, 6) and i % 14 < 3 else ("n_dull" if i % 7 == 0 else "n_hull")))
    s.ring((0, 0, 0), 7.8, .26, .5, "t_navy", n=56, axis="y")
    s.ring((0, 2.0, 0), 3.6, .34, .34, "n_dull", n=40, axis="y")
    for k in range(4):
        a = PI / 4 + k * PI / 2
        d = V((math.cos(a), 0, math.sin(a)))
        side = V((-d.z, 0, d.x))
        s.cyl(d * 2.0, d * 6.5, .42, m="n_dull", n=8)
        for o in (-.55, .55):
            s.cyl(d * 2.1 + side * o, d * 6.4 + side * o, .1, m="t_navy", n=5)
        s.cyl(d * 3.6 + V((0, 2.0, 0)), d * 2.0 + V((0, 1.0, 0)), .12, m="n_dull", n=5)
        # weapon platforms on the ring
        p = d * 7.0
        s.box((p.x, .7, p.z), (1.9, .5, 1.9), "t_navy", bevel=.15, rot=Matrix.Rotation(-a, 3, 'Y'))
        s.box((p.x, -.75, p.z), (1.5, .5, 1.5), "n_dull", bevel=.15, rot=Matrix.Rotation(-a, 3, 'Y'))
        for up, yy in ((1, 1.2), (-1, -1.25)):
            s.turret((p.x, yy, p.z), .9, m="n_dull", barrel="t_dark", up=up, house="n_hull", gun=False)
            s.gun((p.x + 1.5, yy + up * .5, p.z))
    # docking arms along +-X
    for d in (1, -1):
        s.box((d * 8.8, 0, 0), (2.6, .5, .9), "n_dull", bevel=.12)
        s.box((d * 10.2, 0, 0), (.5, .7, 3.4), "n_hull", bevel=.12)
        for z in (-1.5, 1.5):
            s.box((d * 11.1, 0, z), (1.8, .45, .4), "n_hull", bevel=.1)
        s.box((d * 10.48, 0, 0), (.08, .28, 2.2), "t_glow")
    # solar/radiator panels along +-Z
    s.cyl((0, 0, 7.7), (0, 0, 10.6), .16, m="n_dull", n=6, mirror=True)
    for z in (8.7, 10.0):
        s.box((0, 0, z), (3.4, .1, 1.05), "n_solar", mirror=True)
        for x in (-1.1, 0, 1.1):
            s.box((x, .08, z), (.07, .05, 1.1), "n_dull", mirror=True)
    s.greeble(-1.4, 1.4, 0, 1.4, 14, .3, ["n_dull", "t_navy", "n_hull"])
    for k in range(80):
        a = 2 * PI * k / 80
        if math.sin(a) < -1e-3:
            continue
        r = 7.0 + s.rng.uniform(-.45, .45)
        s.box((math.cos(a) * r, .66, math.sin(a) * r), (s.rng.uniform(.2, .6), s.rng.uniform(.1, .3),
              s.rng.uniform(.2, .5)), s.rng.choice(["n_dull", "t_navy", "n_hull"]),
              rot=Matrix.Rotation(-a, 3, 'Y'), mirror=math.sin(a) > 1e-3)
    return s


mat("w_black", (54, 50, 60), metal=.85, rough=.28)
mat("w_black_b", (78, 70, 74), metal=.8, rough=.38)
mat("w_gold", (214, 164, 62), metal=1.0, rough=.3)
mat("w_glow", (255, 190, 60), emis=1.0)
mat("w_glow_d", (255, 140, 30), emis=.55)
mat("w_team", (214, 164, 62), metal=.9, rough=.3, team=1)


def warden():
    """Ancient black-gold guardian: a great eye set in a monolithic crown of prongs."""
    s = Ship(61)
    hexa = [(1, 0), (.55, 1), (-.55, 1), (-1, 0), (-.55, -1), (.55, -1)]
    W = dict(sides=hexa, panels=.9, plate_gap=.2, plate_depth=.14, dark="w_gold", bevel=.16,
             jitter=("w_black_b", "w_black_b"))
    s.loft([(-14.0, 1.0, 1.4), (-10.0, 3.0, 3.6), (-3.0, 4.0, 4.6), (2.0, 3.6, 4.2), (4.6, 3.0, 3.4)],
           "w_black", **W)
    # the eye
    s.ring((5.0, 0, 0), 3.0, .9, 1.1, "w_gold", n=40)
    s.ring((5.5, 0, 0), 2.2, .42, .5, "w_black_b", n=36)
    s.ball((4.7, 0, 0), (1.4, 1.95, 1.95), "w_glow_d", seg=20, rings=14,
           mfn=lambda i, j: "w_glow" if i < 4 else ("w_black" if i == 4 else "w_glow_d"))
    s.ball((6.05, 0, 0), (.22, .95, .3), "w_black", seg=10, rings=8)
    for k in range(12):
        a = 2 * PI * k / 12 + PI / 12
        d = V((0, math.sin(a), math.cos(a)))
        s.crystal(d * 3.4 + V((4.8, 0, 0)), d * 4.9 + V((6.6, 0, 0)), .42, "w_gold", n=4)
    s.gun((7.0, 0, 0))
    # crown prongs: two lateral, one dorsal, one ventral
    def prong(pts, r, mirror, glow_side=(0, 0, 0)):
        path = bez(*pts, 14)
        rad = [r * (1 - (i / 14) ** 2 * .93) for i in range(15)]
        s.tube(path, rad, "w_black", n=6, mirror=mirror, smooth=30, up=(0, 1, 0),
               mfn=lambda i: "w_gold" if i in (3, 8, 13) else "w_black")
        off = V(glow_side)
        s.tube([p + off * rad[i] * .92 for i, p in enumerate(path)], [max(x * .14, .03) for x in rad],
               "w_glow", n=4, mirror=mirror, up=(0, 1, 0))
    prong(((-4, 0, 3.6), (1, 0, 10.5), (10, 0, 10.8), (19, 0, 4.6)), 2.0, True, (0, 0, -1))
    prong(((-6, 3.0, 0), (-1, 9.8, 0), (7, 10.4, 0), (15, 4.8, 0)), 1.7, False, (0, -1, 0))
    prong(((-6, -3.0, 0), (-1, -9.0, 0), (6, -9.6, 0), (13, -4.6, 0)), 1.5, False, (0, 1, 0))
    for p in ((19, 0, 4.6),):
        s.gun(p, mirror=True)
    s.gun((15, 4.8, 0))
    s.gun((13, -4.6, 0))
    # swept rear blades
    s.prism([(-4.0, 3.6), (-9.0, 8.6), (-19.0, 10.6), (-13.0, 6.4), (-12.0, 2.8)], 0, .9, "w_black",
            mirror=True, top=.86, edge_m="w_gold", bevel=.12)
    s.prism([(-7.4, 5.6), (-10.8, 8.4), (-15.0, 9.3), (-11.6, 6.0)], .52, .14, "w_team", mirror=True)
    s.prism([(-5.0, 3.4), (-12.0, 8.6), (-17.0, 9.0), (-12.6, 3.0)], 0, .7, "w_black_b", plane="xy",
            edge_m="w_gold", bevel=.1)
    # concentric aft halo + floating obelisks
    s.ring((-9.0, 0, 0), 6.8, .7, .9, "w_black_b", n=48,
           mfn=lambda i, k: "w_gold" if i % 6 == 0 else ("w_glow_d" if k == 0 and i % 6 == 3 else "w_black_b"))
    s.ring((-9.0, 0, 0), 5.95, .16, .3, "w_glow", n=48)
    for k in range(8):
        a = 2 * PI * k / 8 + PI / 8
        d = V((0, math.sin(a), math.cos(a)))
        if d.z > -1e-4:
            m = d.z > .01
            s.crystal(d * 8.6 + V((-12.0, 0, 0)), d * 9.6 + V((-5.6, 0, 0)), .7, "w_black", n=4,
                      m2="w_gold", mirror=m, waist=.3)
            s.ball(tuple(d * 9.05 + V((-9.0, 0, 0))), (.34, .34, .34), "w_glow", seg=8, rings=6, mirror=m)
    # dorsal obelisk spires
    for x, h in ((-8.0, 5.2), (-4.0, 6.4), (0, 5.0)):
        s.box((x, 3.6 + h / 4, 0), (1.3, h / 2, .7), "w_black", bevel=.14, taper=(.6, .6), shear=(h * .1, 0))
        s.box((x + h * .03, 3.6 + h / 4, .37), (.12, h / 2.6, .06), "w_glow", mirror=True)
    for x in (-8.5, -5.0, -1.5, 1.5):
        s.stripe(x, x + .35, 2.0, 2.4, "w_glow_d", steps=2, lift=.05)
    s.engine((-16.2, 0, 0), 1.7, "w_gold", "w_glow", inner="w_black", n=14)
    s.engine((-13.4, 1.6, 2.4), .75, "w_gold", "w_glow", inner="w_black", mirror=True)
    s.engine((-13.4, -1.6, 2.4), .75, "w_gold", "w_glow", inner="w_black", mirror=True)
    s.greeble(-10.0, 2.0, .6, 3.0, 70, .55, ["w_gold", "w_black_b", "w_black"])
    s.greeble(-10.0, 2.0, -2.2, 2.2, 36, .5, ["w_gold", "w_black_b"], side="side")
    for x, z, sz, up in ((-2.0, 2.6, 1.2, 1), (-7.0, 2.2, 1.2, 1), (-2.0, 2.6, 1.2, -1)):
        s.surface_turret(x, z, sz, up=up, house="w_gold", m="w_black_b", barrel="w_gold")
    s.windows(-10.0, 2.0, .8, 36, .3, .12, "w_glow", keep=.7)
    s.windows(-10.0, 2.0, -1.2, 36, .24, .1, "w_glow_d", keep=.6)
    return s


mat("p_rust", (130, 70, 38), metal=.55, rough=.62)
mat("p_iron", (72, 68, 66), metal=.75, rough=.5)
mat("p_paint", (112, 104, 74), metal=.35, rough=.6)
mat("p_black", (32, 28, 26), metal=.5, rough=.6)
mat("p_steel", (150, 146, 140), metal=.85, rough=.42)
mat("p_team", (170, 40, 30), metal=.3, rough=.55, team=1)
mat("p_window", (255, 190, 90), emis=.8)
mat("p_engine", (255, 70, 160), emis=1.0)


def pirate():
    s = Ship(71)
    J = ("p_rust", "p_iron", "p_black", "p_paint")
    P = dict(panels=.95, plate_gap=.07, plate_depth=.1, dark="p_black", bevel=.06)
    s.loft([(-3.6, .7, .9), (-1.0, 1.0, 1.2), (2.0, .75, .95), (3.8, .4, .55, -.1)], "p_paint", sides=RECT,
           jitter=J, **P)
    # ram prow
    s.crystal((3.4, -.15, 0), (6.6, -.3, 0), .55, "p_steel", n=4)
    horn(s, (2.4, -.5, .7), (3.8, -.8, 1.9), (5.0, -.8, 1.6), (6.0, -.7, .7), .24, "p_steel", n=7)
    horn(s, (2.6, .5, .6), (3.6, 1.0, 1.2), (4.4, 1.0, 1.0), (5.2, .7, .5), .16, "p_steel", n=6)
    # bolted-on outrigger hulls
    s.loft([(-4.0, .55, .55, -.2, 2.3), (-2.0, .65, .65, -.2, 2.3), (1.0, .45, .45, -.2, 2.3),
            (2.0, .15, .15, -.2, 2.3)], "p_rust", sides=8, mirror=True, jitter=("p_iron", "p_paint"), **P)
    for x in (-2.8, -.4):
        s.box((x, -.15, 1.5), (.55, .3, 1.5), "p_iron", bevel=.05, mirror=True)
        s.cyl((x - .5, .2, .9), (x + .3, -.1, 2.2), .08, m="p_black", n=5, mirror=True)
    s.cyl((.2, -.2, 2.75), (4.2, -.2, 2.75), .16, .12, "p_black", n=8, mirror=True)
    s.box((.6, -.2, 2.75), (1.4, .55, .4), "p_iron", bevel=.08, mirror=True)
    s.gun((4.2, -.2, 2.75), mirror=True)
    # ragged armour plates and fins
    s.prism([(.2, 1.1), (-1.0, 2.2), (-1.3, 1.7), (-2.4, 2.1), (-2.3, 1.1)], .55, .16, "p_iron", mirror=True,
            edge_m="p_rust")
    s.prism([(-2.2, 2.6), (-3.6, 4.0), (-3.7, 3.3), (-4.6, 3.6), (-3.8, 2.6)], -.2, .14, "p_rust", mirror=True,
            edge_m="p_black")
    s.prism([(-.8, .9), (-2.6, 2.6), (-3.0, 2.0), (-3.6, 2.2), (-3.2, .9)], 0, .18, "p_paint", plane="xy",
            edge_m="p_steel")
    s.box((-.6, 1.2, 0), (1.6, .6, .9), "p_iron", bevel=.1, taper=(.6, .7))
    s.box((.15, 1.35, 0), (.14, .16, .6), "p_window")
    s.surface_turret(1.8, 0, .65, house="p_rust", m="p_iron", barrel="p_black")
    for x in (-3.0, -1.6):
        s.cyl((x, .9, .65), (x + 1.3, .9, .65), .26, m="p_rust", n=8, mirror=True, bevel=.04)
    s.cyl((-3.4, -.95, .4), (2.0, -.8, .4), .14, m="p_black", n=6, mirror=True)
    s.engine((-4.7, 0, 0), .72, "p_iron", "p_engine", inner="p_black")
    s.engine((-4.9, -.2, 2.3), .45, "p_iron", "p_engine", inner="p_black", mirror=True)
    s.antenna((-1.4, 1.4, .3), (-2.6, 2.8, .7), .05, "p_steel", mirror=True)
    s.greeble(-3.2, 1.8, 0, 1.0, 36, .26, ["p_iron", "p_black", "p_rust", "p_steel"])
    s.greeble(-3.0, 1.6, -.6, .5, 16, .24, ["p_iron", "p_black", "p_rust"], side="side")
    s.stripe(-2.6, -.4, .75, .28, "p_team", steps=6, lift=.02)
    s.stripe(.4, 3.0, .45, .18, "p_team", steps=6, lift=.02)
    s.windows(-2.6, 2.6, .1, 14, .14, .1, "p_window", keep=.5)
    return s


mat("l_skin", (52, 74, 92), metal=.15, rough=.42)
mat("l_skin_d", (26, 36, 52), metal=.15, rough=.5)
mat("l_belly", (120, 104, 128), metal=.1, rough=.45)
mat("l_bone", (182, 176, 160), metal=.1, rough=.5)
mat("l_glow", (80, 240, 220), emis=.85)
mat("l_maw", (235, 70, 160), emis=.6)
mat("l_fin", (86, 70, 130), emis=.1, metal=.1, rough=.35)


def leviathan():
    s = Ship(81)

    def organic(secs, m, sides, mfn=None, disp=.07):
        p = s.loft(secs, m, sides=sides, mfn=mfn, smooth=60)
        for i, v in enumerate(p.v):
            k = noise.noise(V((v.x * .6, v.y * .9, abs(v.z) * .9)))
            v.x += 0
            v.y *= 1 + disp * k
            v.z *= 1 + disp * k
        return p
    # body: long, humped, tail rising
    X = [-15, -13, -11, -9, -7, -5, -3, -1, 1, 3, 5, 6.6, 8.0, 9.0]
    H = [.14, .3, .55, .9, 1.35, 1.85, 2.3, 2.65, 2.8, 2.7, 2.35, 2.0, 1.7, 1.1]
    W = [.16, .38, .7, 1.15, 1.75, 2.45, 3.1, 3.6, 3.75, 3.4, 2.85, 2.4, 2.0, 1.2]
    Y = [1.4, .9, .4, .0, -.15, -.1, .1, .3, .45, .45, .3, .2, .15, .1]
    top = 6

    def skin(i, j):
        if j >= 14:
            return "l_belly" if j in range(16, 22) else "l_skin"
        if j in (top - 1, top, top + 1):
            return "l_skin_d"
        return "l_skin_d" if (i % 3 == 0) else "l_skin"
    secs, mids = [], []
    for i in range(len(X)):
        secs.append((X[i], H[i], W[i], Y[i]))
        if i + 1 < len(X):
            mids.append(None)
            secs.append(((X[i] + X[i + 1]) / 2, (H[i] + H[i + 1]) / 2 * 1.05, (W[i] + W[i + 1]) / 2 * 1.05,
                         (Y[i] + Y[i + 1]) / 2))
    organic(secs, "l_skin", oval(28, .75), skin)
    # armoured head shield and jaws
    organic([(4.2, .7, 2.7, 1.9), (6.4, .9, 2.5, 1.6), (9.0, .6, 1.7, 1.15), (11.6, .16, .5, .55)], "l_skin_d",
            oval(16, .4), disp=.14)
    organic([(6.0, .45, 1.9, -1.35), (8.4, .48, 1.55, -1.75), (10.8, .14, .55, -1.75)], "l_belly", oval(14, .7))
    s.ball((8.3, -.45, 0), (1.3, .6, 1.15), "l_maw", seg=14, rings=10, disp=.2)
    for i in range(7):
        x, z = 7.4 + i * .6, 1.55 - i * .17
        horn(s, (x, .5, z), (x + .2, .05, z), (x + .35, -.3, z), (x + .5, -.7, z - .05), .2 - i * .014,
             "l_bone", n=4, sides=5)
        horn(s, (x + .3, -1.55, z * .85), (x + .45, -1.15, z * .85), (x + .55, -.95, z * .85),
             (x + .65, -.65, z * .85), .14 - i * .01, "l_bone", n=4, sides=5)
    horn(s, (7.4, -1.0, 1.7), (10.0, -1.8, 3.8), (12.6, -1.6, 2.6), (13.4, -.9, .7), .48, "l_bone", n=12)
    horn(s, (7.0, 2.1, 1.4), (6.0, 3.8, 2.4), (3.6, 4.2, 3.0), (1.0, 4.3, 3.2), .45, "l_bone", n=10)
    for k, (x, y, z, r) in enumerate(((8.9, 1.25, 1.42, .36), (7.8, 1.55, 1.95, .3), (9.9, .95, 1.0, .24))):
        s.ball((x, y, z), (r * 1.3, r, r), "l_glow", seg=10, rings=8, mirror=True)
    # great fins
    def fin(pts, y, droop, m="l_fin"):
        ribs = len(pts)
        for i in range(ribs):
            root, tip = V(pts[i][0]), V(pts[i][1])
            mid = root.lerp(tip, .55) + V((.6, .5, 0))
            s.tube(bez(root, root.lerp(mid, .7), mid, tip, 10), taper(.3 - i * .025, .04, 10), "l_skin_d",
                   n=6, mirror=True)
            s.ball(tuple(tip), (.17, .17, .17), "l_glow", seg=8, rings=6, mirror=True)
        for i in range(ribs - 1):
            verts, faces = [], []
            r0, t0 = V(pts[i][0]), V(pts[i][1])
            r1, t1 = V(pts[i + 1][0]), V(pts[i + 1][1])
            m0 = r0.lerp(t0, .55) + V((.6, .5, 0))
            m1 = r1.lerp(t1, .55) + V((.6, .5, 0))
            a = bez(r0, r0.lerp(m0, .7), m0, t0, 8)
            b = bez(r1, r1.lerp(m1, .7), m1, t1, 8)
            for j in range(9):
                f = j / 8
                inner = a[j].lerp(b[j], .5)
                inner = inner.lerp(a[j].lerp(b[j], .5) + (r0 - a[j]) * .22, f * f)  # scalloped edge
                verts += [a[j], inner, b[j]]
            for j in range(8):
                q = j * 3
                faces += [(q, q + 3, q + 4, q + 1), (q + 1, q + 4, q + 5, q + 2)]
            n = len(verts)
            verts2 = [v + V((0, -.04, 0)) for v in verts]
            s.mesh(verts + verts2, faces + [tuple(n + i_ for i_ in f[::-1]) for f in faces], m,
                   smooth=50, mirror=True, closed=False)
    fin([((3.6, -.4, 3.0), (2.0, -.2, 9.4)), ((2.0, -.6, 3.3), (-2.4, -.9, 10.0)),
         ((.4, -.7, 3.3), (-5.4, -1.4, 8.8)), ((-1.4, -.7, 3.0), (-6.6, -1.6, 6.2)),
         ((-3.0, -.5, 2.4), (-6.0, -1.1, 3.6))], 0, 0)
    fin([((-8.0, 0, 1.2), (-10.6, -.4, 4.2)), ((-9.4, .1, .8), (-13.0, -.3, 3.4)),
         ((-10.6, .3, .6), (-13.4, .2, 1.7))], 0, 0)
    fin([((-13.0, 1.2, .2), (-17.6, 1.6, 3.2)), ((-13.8, 1.3, .15), (-18.6, 1.6, 1.3)),
         ((-14.6, 1.4, .1), (-17.0, 1.6, .25))], 0, 0)
    # dorsal ridge of spines and glow spots
    ridge = s.bvh()
    for i in range(12):
        x = 3.6 - i * 1.3
        h = s.hit((x, 99, .02), (0, -1, 0), ridge)
        if h:
            sz = 1.5 * math.sin(PI * (i + 1.5) / 15)
            horn(s, (x, h[0].y - .15, 0), (x - .1, h[0].y + sz * .6, 0), (x - .7, h[0].y + sz, 0),
                 (x - 1.5, h[0].y + sz * 1.05, 0), .28 * sz + .05, "l_bone", n=6, mirror=False)
    for row, (yy, n_, r) in enumerate(((.15, 16, .17), (-.55, 11, .12), (1.0, 8, .1))):
        for i in range(n_):
            x = -11 + (16.5 / n_) * (i + .5 * row)
            h = s.hit((x, yy + .1, 99), (0, 0, -1))
            if h:
                s.ball(tuple(h[0]), (r * 1.7, r, r * .5), "l_glow", seg=8, rings=5, mirror=True)
    # trailing tendrils
    for k, (x, y, z, L, r) in enumerate(((5.5, -1.7, 1.6, 9.0, .28), (3.0, -2.1, 2.0, 12.0, .34),
                                         (0.0, -2.2, 1.7, 11.0, .3), (7.0, -1.9, .8, 8.0, .2))):
        pts = bez((x, y, z), (x - L * .15, y - 2.4, z + 1.4), (x - L * .6, y - 1.4, z + .4 + k * .2),
                  (x - L, y - 2.6, z + 1.2), 16)
        for i, p in enumerate(pts):
            p.y += .25 * math.sin(i * .8 + k)
        s.tube(pts, taper(r, .03, 16), "l_belly", n=6, mirror=True)
        s.ball(tuple(pts[-1]), (.22, .14, .14), "l_glow", seg=8, rings=5, mirror=True)
        s.gun(tuple(pts[-1]), mirror=True)
    s.gun((9.6, -.5, 0))
    for p, r in (((-15.0, 1.4, 0), .3), ((-5.5, -.4, 2.0), .35), ((-5.5, -.4, -2.0), .35)):
        s.engines.append((*p, r))
    return s


def missile():
    s = Ship(91)
    s.loft([(-1.5, .26, .26), (-1.2, .34, .34), (.9, .34, .34), (1.8, .03, .03)], "t_hull", sides=6,
           mfn=lambda i, j: "red" if i == 2 else ("t_team" if i == 0 else "t_hull"), smooth=35)
    for ang in (0, PI / 2, PI, 3 * PI / 2):
        c, sn = math.cos(ang), math.sin(ang)
        vs = []
        for off in (-.025, .025):
            for x, r in ((-.4, .3), (-1.15, .95), (-1.5, .95), (-1.4, .3)):
                vs.append((x, sn * r + c * off, c * r - sn * off))
        s.mesh(vs, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "t_navy")
    s.engine((-1.75, 0, 0), .24, "t_metal", "t_engine", inner="t_dark", n=6)
    s.gun((1.8, 0, 0))
    return s


mat("r_rock", (112, 100, 90), metal=.05, rough=.92)
mat("r_rock_d", (96, 86, 80), metal=.05, rough=.95)
mat("r_rock_l", (130, 118, 103), metal=.1, rough=.85)


def rock(seed):
    s = Ship(seed)
    rng = s.rng
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    axes = V((1.0, rng.uniform(.6, .85), rng.uniform(.65, .95)))
    off = V((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    craters = []
    for _ in range(9):
        d = V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        craters.append((d, rng.uniform(.18, .55)))
    cuts = [(V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized(), rng.uniform(.72, .95))
            for _ in range(7)]
    for v in bm.verts:
        d = v.co.normalized()
        r = 1 + .34 * noise.noise(d * 1.5 + off) + .17 * noise.noise(d * 3.6 + off) + .07 * noise.noise(d * 8 + off)
        for c, w in craters:
            a = (d - c).length / w
            if a < 1.3:
                r -= w * .28 * max(0, 1 - a * a) - w * .07 * max(0, 1 - abs(a - 1) * 3.3)
        p = d * r
        for n, k in cuts:
            e = p.dot(n) - k
            if e > 0:
                p -= n * e * .85
        v.co = V((p.x * axes.x, p.y * axes.y, p.z * axes.z))
    # decimate to stay within budget
    for f in bm.faces:
        k = noise.noise(f.calc_center_median() * 2.6 + off)
        f.material_index = 1 if k < -.18 else (2 if k > .28 else 0)
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    fm = [f.material_index for f in bm.faces]
    bm.free()
    ob_me = bpy.data.meshes.new("rk")
    ob_me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("rk", ob_me)
    bpy.context.scene.collection.objects.link(ob)
    for p, m in zip(ob_me.polygons, fm):
        p.material_index = m
    for i in range(3):
        ob_me.materials.append(bpy.data.materials.new("m%d" % i))
    mod = ob.modifiers.new("d", "DECIMATE")
    mod.ratio = 1450 / len(faces)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    verts = [v.co.copy() for v in ev.vertices]
    faces = [list(p.vertices) for p in ev.polygons]
    fm = [p.material_index for p in ev.polygons]
    bpy.data.objects.remove(ob)
    s.mesh(verts, faces, "r_rock", smooth=38, fmats=fm, mats=["r_rock", "r_rock_d", "r_rock_l"])
    return s


# ============================================================================ registry
MODEL_SPECS = {
    "terran_small": (terran_small, 1.0, "x", 4000), "terran_medium": (terran_medium, 2.0, "x", 9000),
    "terran_large": (terran_large, 4.0, "x", 18000), "terran_huge": (terran_huge, 7.0, "x", 32000),
    "vrakh_small": (vrakh_small, 1.0, "x", 4000), "vrakh_medium": (vrakh_medium, 2.0, "x", 9000),
    "vrakh_large": (vrakh_large, 4.0, "x", 18000), "vrakh_huge": (vrakh_huge, 7.0, "x", 32000),
    "syllith_small": (syllith_small, 1.0, "x", 4000), "syllith_medium": (syllith_medium, 2.0, "x", 9000),
    "syllith_large": (syllith_large, 4.0, "x", 18000), "syllith_huge": (syllith_huge, 7.0, "x", 32000),
    "aethari_small": (aethari_small, 1.0, "x", 4000), "aethari_medium": (aethari_medium, 2.0, "x", 9000),
    "aethari_large": (aethari_large, 4.0, "x", 18000), "aethari_huge": (aethari_huge, 7.0, "x", 32000),
    "colony": (colony, 3.0, "x", 18000), "transport": (transport, 2.0, "x", 12000),
    "starbase": (starbase, 3.0, "max", 30000), "warden": (warden, 12.0, "x", 45000),
    "pirate": (pirate, 2.0, "x", 12000), "leviathan": (leviathan, 8.0, "x", 40000),
    "missile": (missile, 0.3, "x", 300),
    "rock1": (lambda: rock(101), 1.0, "max", 1500), "rock2": (lambda: rock(202), 1.0, "max", 1500),
    "rock3": (lambda: rock(303), 1.0, "max", 1500),
}


def main():
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bad = []
    for name in names or list(MODEL_SPECS):
        fn, size, mode, budget = MODEL_SPECS[name]
        t = time.time()
        ship = fn()
        verts, idx, meta = ship.build(size, mode, ao_rays=24 if len(ship.parts) < 1200 else 20)
        path = os.path.join(MODELS, name + ".mrm")
        write_mrm(path, verts, idx, meta)
        r = validate(path, size, mode)
        if r["tris"] > budget:
            r["errors"].append("over budget %d" % budget)
        if r["errors"]:
            bad.append(name)
        print("MODEL %-15s tris=%-6d/%-6d verts=%-6d kb=%-5d ext=%s eng=%d gun=%d badn=%d %.1fs %s" % (
            name, r["tris"], budget, r["verts"], r["kb"], r["ext"], r["engines"], r["guns"], r["bad_tris"],
            time.time() - t, "ERR " + str(r["errors"]) if r["errors"] else "ok"), flush=True)
    print("FAILED:" if bad else "ALL OK", bad if bad else "")


if __name__ == "__main__":
    main()
