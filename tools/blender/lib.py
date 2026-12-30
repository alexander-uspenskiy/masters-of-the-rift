"""Procedural hull kit and .mrm export/import.  Model axes: +X nose, +Y up, +Z starboard."""
import bpy, bmesh, json, math, random, struct, os
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS = os.path.join(ROOT, "web", "assets", "models")
V = Vector

# name: (rgb sRGB, emissive 0-1, metallic, roughness, team)
MATS = {}


def mat(name, rgb, emis=0.0, metal=0.3, rough=0.55, team=0.0):
    MATS[name] = (tuple(rgb), emis, metal, rough, team)
    return name


class Part:
    __slots__ = ("v", "f", "m", "n", "closed")

    def __init__(self, v, f, m, n):
        self.v, self.f, self.m, self.n = v, f, m, n


def _finish(bm, mats, bevel=0.0, smooth=35.0, closed=True, bevel_angle=30.0):
    """bmesh -> Part with per-corner normals.  Bevel faces take their neighbours' normals."""
    if closed:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    weak = set()
    if bevel > 0:
        edges = [e for e in bm.edges if len(e.link_faces) == 2
                 and e.calc_face_angle(0) > math.radians(bevel_angle)]
        if edges:
            res = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, profile=0.5,
                                  affect='EDGES', clamp_overlap=True)
            weak = set(res.get("faces", []))
            bm.normal_update()
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces, fm, norms = [], [], []
    cos_lim = math.cos(math.radians(smooth))
    areas = {f: max(f.calc_area(), 1e-12) for f in bm.faces}
    for f in bm.faces:
        ns = []
        for loop in f.loops:
            linked = loop.vert.link_faces
            strong = [g for g in linked if g not in weak]
            if f in weak and strong:
                ref = max(strong, key=lambda g: g.normal.dot(f.normal) * 10 + areas[g])
            else:
                ref = f
            pool = strong if (strong and ref not in weak) else linked
            n = Vector()
            for g in pool:
                if g.normal.dot(ref.normal) >= cos_lim:
                    n += g.normal * areas[g]
            ns.append(n.normalized() if n.length > 1e-12 else f.normal.copy())
        faces.append([l.vert.index for l in f.loops])
        fm.append(mats[f.material_index])
        norms.append(ns)
    bm.free()
    return Part(verts, faces, fm, norms)


def _bm(verts, faces, fmats=None):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for i, f in enumerate(faces):
        try:
            face = bm.faces.new([vs[j] for j in f])
        except ValueError:
            continue
        if fmats:
            face.material_index = fmats[i]
    return bm


class Ship:
    def __init__(self, seed=1):
        self.parts = []
        self.engines = []
        self.guns = []
        self.rng = random.Random(seed)
        self._bvh = None

    # ------------------------------------------------------------------ core
    def add(self, part, mirror=False):
        self.parts.append(part)
        self._bvh = None
        if mirror:
            mv = [V((p.x, p.y, -p.z)) for p in part.v]
            mf = [f[::-1] for f in part.f]
            mn = [[V((n.x, n.y, -n.z)) for n in ns][::-1] for ns in part.n]
            self.parts.append(Part(mv, mf, list(part.m), mn))
        return part

    def mesh(self, verts, faces, m, bevel=0.0, smooth=35.0, mirror=False, closed=True, fmats=None, mats=None):
        bm = _bm(verts, faces, fmats)
        return self.add(_finish(bm, mats or [m], bevel, smooth, closed), mirror)

    # ------------------------------------------------------------------ primitives
    def box(self, c, size, m, bevel=0.0, mirror=False, taper=(1, 1), shear=(0, 0), rot=None):
        """taper: (y,z) scale of the +X end.  shear: (dy,dz) offset of the +X end."""
        c = V(c)
        hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
        vs = []
        for sx in (-1, 1):
            ty, tz = (taper if sx > 0 else (1, 1))
            oy, oz = (shear if sx > 0 else (0, 0))
            for sy, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = V((sx * hx, sy * hy * ty + oy, sz * hz * tz + oz))
                if rot:
                    p = rot @ p
                vs.append(c + p)
        fs = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
        return self.mesh(vs, fs, m, bevel, 35, mirror)

    def prism(self, pts, y, h, m, bevel=0.0, mirror=False, top=1.0, plane="xz", edge_m=None, m_fn=None):
        """Extrude a polygon drawn in plan view (x,z) by thickness h centred on y.
        plane="xy": polygon in side view, thickness along z centred on y(=z).  top scales the upper cap."""
        n = len(pts)
        cx = sum(p[0] for p in pts) / n
        cz = sum(p[1] for p in pts) / n
        vs = []
        for k, s in ((-0.5, 1.0), (0.5, top)):
            for a, b in pts:
                a2, b2 = cx + (a - cx) * s, cz + (b - cz) * s
                vs.append(V((a2, y + k * h, b2)) if plane == "xz" else V((a2, b2, y + k * h)))
        fs = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, j + n, i + n))
        fm = [0, 0] + [1 if edge_m else 0] * n
        return self.add(_finish(_bm(vs, fs, fm), [m, edge_m or m], bevel, 35), mirror)

    def loft(self, sections, m, sides=8, bevel=0.0, mirror=False, mfn=None, smooth=35.0,
             panels=0.0, plate_gap=0.0, plate_depth=0.0, dark=None, cap_m=None, jitter=()):
        """sections: (x, half_height, half_width[, y_off[, z_off]]) ; superellipse cross sections.
        sides may be an int or a list of unit (z,y) points.  mfn(i_segment, j_side)->material."""
        if isinstance(sides, int):
            sides = [(math.cos(a), math.sin(a)) for a in
                     [2 * math.pi * (j + 0.5) / sides for j in range(sides)]]
        n = len(sides)
        vs = []
        for s in sections:
            x, hh, hw = s[:3]
            yo = s[3] if len(s) > 3 else 0
            zo = s[4] if len(s) > 4 else 0
            vs += [V((x, yo + py * hh, zo + pz * hw)) for pz, py in sides]
        fs, names = [], []
        for i in range(len(sections) - 1):
            for j in range(n):
                k = (j + 1) % n
                a = i * n
                fs.append((a + j, a + k, a + n + k, a + n + j))
                names.append(mfn(i, j) if mfn else m)
        fs.append(tuple(range(n)))
        names.append(cap_m or m)
        fs.append(tuple(range((len(sections) - 1) * n, len(sections) * n))[::-1])
        names.append(cap_m or m)
        order = []
        for x in names + [dark or m] + list(jitter):
            if x not in order:
                order.append(x)
        bm = _bm(vs, fs, [order.index(x) for x in names])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        if panels > 0 and plate_gap > 0:
            cand = [f for f in bm.faces if len(f.verts) == 4 and
                    min(e.calc_length() for e in f.edges) > plate_gap * 3.5 and self.rng.random() < panels]
            if cand:
                dm = order.index(dark or m)
                before = set(bm.faces)
                orig = {f: f.material_index for f in cand}
                res = bmesh.ops.inset_individual(bm, faces=cand, thickness=plate_gap,
                                                 depth=0.0, use_even_offset=True)
                for f in res["faces"]:
                    f.material_index = dm
                bm.normal_update()
                for f in cand:
                    d = plate_depth * self.rng.choice((0.6, 1.0, 1.0, 1.8))
                    off = f.normal * d
                    for v in f.verts:
                        v.co += off
                    if jitter and orig[f] == order.index(m) and self.rng.random() < 0.45:
                        f.material_index = order.index(self.rng.choice(jitter))
                bm.normal_update()
                bevel = 0
        return self.add(_finish(bm, order, bevel, smooth), mirror)

    def cyl(self, p0, p1, r0, r1=None, m="hull", n=8, bevel=0.0, mirror=False, smooth=40, caps=True, cap_m=None):
        p0, p1 = V(p0), V(p1)
        r1 = r0 if r1 is None else r1
        d = (p1 - p0).normalized()
        u = d.orthogonal().normalized()
        w = d.cross(u)
        vs = []
        for p, r in ((p0, r0), (p1, r1)):
            vs += [p + (u * math.cos(t) + w * math.sin(t)) * r for t in
                   [2 * math.pi * (i + 0.5) / n for i in range(n)]]
        fs = [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        fm = [0] * n
        if caps:
            fs += [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
            fm += [1, 1]
        return self.add(_finish(_bm(vs, fs, fm), [m, cap_m or m], bevel, smooth), mirror)

    def tube(self, pts, radii, m, n=6, mirror=False, smooth=50, mfn=None, flat=1.0, up=(0, 1, 0)):
        """Swept tube along a polyline (claws, ribs, spines, tentacles).  flat squashes one axis."""
        pts = [V(p) for p in pts]
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * len(pts)
        rings, prev_u = [], None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if prev_u is None:
                u = V(up).cross(d)
                if u.length < 1e-4:
                    u = d.orthogonal()
            else:
                u = prev_u - d * prev_u.dot(d)
            u.normalize()
            prev_u = u
            w = d.cross(u)
            r = max(radii[i], 1e-4)
            rings.append([p + u * (math.cos(t) * r) + w * (math.sin(t) * r * flat) for t in
                          [2 * math.pi * (k + 0.5) / n for k in range(n)]])
        vs = [v for ring in rings for v in ring]
        fs, names = [], []
        for i in range(len(pts) - 1):
            for k in range(n):
                a, l = i * n, (k + 1) % n
                fs.append((a + k, a + l, a + n + l, a + n + k))
                names.append(mfn(i) if mfn else m)
        fs += [tuple(range(n))[::-1], tuple(range((len(pts) - 1) * n, len(pts) * n))]
        names += [names[0], names[-1]]
        order = []
        for x in names:
            if x not in order:
                order.append(x)
        return self.add(_finish(_bm(vs, fs, [order.index(x) for x in names]), order, 0, smooth), mirror)

    def ball(self, c, r, m, seg=12, rings=8, mirror=False, smooth=70, disp=0.0, freq=4.0, mfn=None, rot=None):
        """Ellipsoid with radii r=(x,y,z), optionally noise displaced."""
        c = V(c)
        vs = []

        def pt(u):
            p = V((u.x * r[0], u.y * r[1], u.z * r[2]))
            if disp:
                p *= 1 + disp * noise.noise(u * freq + c * 3.1)
            if rot:
                p = rot @ p
            return c + p

        vs.append(pt(V((1, 0, 0))))
        for i in range(1, rings):
            a = math.pi * i / rings
            for j in range(seg):
                b = 2 * math.pi * j / seg
                vs.append(pt(V((math.cos(a), math.sin(a) * math.sin(b), math.sin(a) * math.cos(b)))))
        vs.append(pt(V((-1, 0, 0))))
        fs, names = [], []
        for j in range(seg):
            fs.append((0, 1 + j, 1 + (j + 1) % seg))
            names.append(mfn(0, j) if mfn else m)
        for i in range(rings - 2):
            a = 1 + i * seg
            for j in range(seg):
                k = (j + 1) % seg
                fs.append((a + j, a + seg + j, a + seg + k, a + k))
                names.append(mfn(i + 1, j) if mfn else m)
        a = 1 + (rings - 2) * seg
        for j in range(seg):
            fs.append((a + (j + 1) % seg, a + j, len(vs) - 1))
            names.append(mfn(rings - 1, j) if mfn else m)
        order = []
        for x in names:
            if x not in order:
                order.append(x)
        return self.add(_finish(_bm(vs, fs, [order.index(x) for x in names]), order, 0, smooth), mirror)

    def ring(self, c, R, rw, rh, m, n=32, axis="x", arc=(0, 2 * math.pi), mirror=False, mfn=None, taper=0.0):
        """Torus / arc with rectangular chamfered cross section (radial width rw, axial rh)."""
        c = V(c)
        ax = {"x": (V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))),
              "y": (V((0, 1, 0)), V((1, 0, 0)), V((0, 0, 1))),
              "z": (V((0, 0, 1)), V((1, 0, 0)), V((0, 1, 0)))}[axis]
        a_, u, w = ax
        full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-4
        steps = n if full else n + 1
        prof = [(-.5, -.3), (-.3, -.5), (.3, -.5), (.5, -.3), (.5, .3), (.3, .5), (-.3, .5), (-.5, .3)]
        vs = []
        for i in range(steps):
            t = arc[0] + (arc[1] - arc[0]) * i / n
            d = u * math.cos(t) + w * math.sin(t)
            s = 1.0
            if taper and not full:
                s = 1 - taper * abs(i / n * 2 - 1)
            vs += [c + d * (R + pr * rw * s) + a_ * (pa * rh * s) for pr, pa in prof]
        fs, names = [], []
        for i in range(n):
            j = (i + 1) % steps
            for k in range(8):
                l = (k + 1) % 8
                fs.append((i * 8 + k, i * 8 + l, j * 8 + l, j * 8 + k))
                names.append(mfn(i, k) if mfn else m)
        if not full:
            fs += [tuple(range(8)), tuple(range(n * 8, n * 8 + 8))[::-1]]
            names += [m, m]
        order = []
        for x in names:
            if x not in order:
                order.append(x)
        return self.add(_finish(_bm(vs, fs, [order.index(x) for x in names]), order, 0, 50), mirror)

    def crystal(self, p0, p1, r, m, n=6, waist=0.45, mirror=False, m2=None, twist=0.0, flat=1.0):
        """Faceted bipyramid / shard from p0 (tail) to p1 (tip)."""
        p0, p1 = V(p0), V(p1)
        d = (p1 - p0).normalized()
        u = d.cross(V((0, 1, 0)))
        if u.length < 1e-3:
            u = d.orthogonal()
        u.normalize()
        w = d.cross(u)
        vs = [p0]
        for k, (t, s) in enumerate(((waist * 0.7, 0.86), (min(waist * 1.35, .92), 1.0))):
            for i in range(n):
                a = 2 * math.pi * (i + 0.5 * k * twist) / n
                vs.append(p0.lerp(p1, t) + (u * math.cos(a) + w * math.sin(a) * flat) * r * s)
        vs.append(p1)
        fs, fm = [], []
        for i in range(n):
            j = (i + 1) % n
            fs += [(0, 1 + j, 1 + i), (1 + i, 1 + j, 1 + n + j, 1 + n + i), (1 + n + i, 1 + n + j, len(vs) - 1)]
            alt = 1 if (m2 and i % 2) else 0
            fm += [alt] * 3
        return self.add(_finish(_bm(vs, fs, fm), [m, m2 or m], 0, 12), mirror)

    # ------------------------------------------------------------------ surface details
    def bvh(self):
        if self._bvh is None:
            vs, fs = [], []
            for p in self.parts:
                b = len(vs)
                vs += p.v
                fs += [[b + i for i in f] for f in p.f]
            self._bvh = BVHTree.FromPolygons(vs, fs)
        return self._bvh

    def hit(self, origin, direction, bvh=None):
        loc, n, _, _ = (bvh or self.bvh()).ray_cast(V(origin), V(direction).normalized())
        if loc is None:
            return None
        if n.dot(V(direction)) > 0:
            n = -n
        return loc, n

    def greeble(self, x0, x1, z0, z1, count, s, mats, side="top", mirror=True, long=2.5):
        """Scatter small boxes/pipes on the hull, rays cast from above (top), below or the side."""
        bvh = self.bvh()
        placed = 0
        out = []
        for _ in range(count * 4):
            if placed >= count:
                break
            x, z = self.rng.uniform(x0, x1), self.rng.uniform(z0, z1)
            if side == "top":
                h = self.hit((x, 99, z), (0, -1, 0), bvh)
            elif side == "bottom":
                h = self.hit((x, -99, z), (0, 1, 0), bvh)
            else:  # z0,z1 are a height range
                h = self.hit((x, z, 99), (0, 0, -1), bvh)
            if not h:
                continue
            p, n = h
            fwd = V((1, 0, 0)) - n * n.x
            if fwd.length < 0.3:
                continue
            fwd.normalize()
            rot = Matrix((fwd, n, fwd.cross(n))).transposed()
            lx = s * self.rng.uniform(0.7, long)
            ly = s * self.rng.uniform(0.25, 0.7)
            lz = s * self.rng.uniform(0.5, 1.3)
            if side != "side" and mirror and abs(p.z) < lz:
                p = V((p.x, p.y, 0))
            out.append((p + n * ly * 0.3, (lx, ly, lz), self.rng.choice(mats), rot, abs(p.z) < 1e-6))
            placed += 1
        for p, size, m, rot, centre in out:
            self.box(p, size, m, rot=rot, mirror=mirror and not centre, taper=(0.7, 0.85))

    def windows(self, x0, x1, y, n, w, h, m="window", keep=0.75, mirror=True, rows=1, dy=0.0, from_top=False):
        """Row of emissive quads laid on the side (or top, y = z coordinate) of the hull."""
        bvh = self.bvh()
        verts, faces = [], []
        for r in range(rows):
            for i in range(n):
                if self.rng.random() > keep:
                    continue
                x = x0 + (x1 - x0) * (i + 0.5) / n
                yy = y + r * dy
                hit = self.hit((x, 99, yy), (0, -1, 0), bvh) if from_top else self.hit((x, yy, 99), (0, 0, -1), bvh)
                if not hit:
                    continue
                p, nr = hit
                t = V((1, 0, 0)) - nr * nr.x
                if t.length < 0.5:
                    continue
                t.normalize()
                b = nr.cross(t)
                p = p + nr * (h * 0.22)
                k = len(verts)
                verts += [p - t * w / 2 - b * h / 2, p + t * w / 2 - b * h / 2,
                          p + t * w / 2 + b * h / 2, p - t * w / 2 + b * h / 2]
                faces.append((k, k + 1, k + 2, k + 3))
        if faces:
            self.quads(verts, faces, m, mirror)

    def quads(self, verts, faces, m, mirror=False):
        norms = []
        for f in faces:
            n = (verts[f[1]] - verts[f[0]]).cross(verts[f[2]] - verts[f[0]]).normalized()
            norms.append([n] * len(f))
        self.add(Part(verts, [list(f) for f in faces], [m] * len(faces), norms), mirror)

    def stripe(self, x0, x1, z, width, m="team", steps=8, lift=0.006, mirror=True, side=False, taper=1.0):
        """Ribbon draped over the hull from above (or from the side, z = height)."""
        bvh = self.bvh()
        rows = []
        for i in range(steps + 1):
            x = x0 + (x1 - x0) * i / steps
            w = width * (1 + (taper - 1) * i / steps)
            row = []
            for o in (-w / 2, w / 2):
                h = self.hit((x, z + o, 99), (0, 0, -1), bvh) if side else self.hit((x, 99, z + o), (0, -1, 0), bvh)
                row.append(h[0] + h[1] * lift if h else None)
            rows.append(row)
        verts, faces = [], []
        for a, b in zip(rows, rows[1:]):
            if None in a or None in b or max((a[0] - b[0]).length, (a[1] - b[1]).length) > abs(x1 - x0) / steps * 1.8:
                continue
            k = len(verts)
            quad = [a[0], b[0], b[1], a[1]]
            n = (quad[1] - quad[0]).cross(quad[2] - quad[0])
            ref = V((0, 0, 1)) if side else V((0, 1, 0))
            if n.dot(ref) < 0:
                quad.reverse()
            verts += quad
            faces.append((k, k + 1, k + 2, k + 3))
        if faces:
            self.quads(verts, faces, m, mirror)

    # ------------------------------------------------------------------ fittings
    def engine(self, c, r, m="nozzle", glow="engine", n=10, mirror=False, length=None, inner="dark"):
        """Nozzle whose exit is at c, exhaust toward -X."""
        c = V(c)
        length = length or r * 1.3
        X = V((1, 0, 0))
        # outer bell, lip and inner cone form one closed shell
        prof = [(length, r * 0.72, m), (length * .35, r * 0.9, m), (0, r * 1.08, m), (0, r * 0.86, m),
                (length * .45, r * 0.55, inner)]
        vs = []
        for x, rr, _ in prof:
            vs += [c + X * x + V((0, math.sin(t), math.cos(t))) * rr for t in
                   [2 * math.pi * i / n for i in range(n)]]
        fs, fm = [], []
        for k in range(len(prof) - 1):
            for i in range(n):
                j = (i + 1) % n
                fs.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
                fm.append(1 if k == 3 else 0)
        fs.append(tuple(range(4 * n, 5 * n)))
        fm.append(2)
        fs.append(tuple(range(n))[::-1])
        fm.append(0)
        self.add(_finish(_bm(vs, fs, fm), [m, inner, glow], 0, 40), mirror)
        # hot core disc just inside the bell
        disc = [c + X * length * 0.3 + V((0, math.sin(t), math.cos(t))) * r * 0.58 for t in
                [-2 * math.pi * i / n for i in range(n)]]
        self.quads(disc, [tuple(range(n))], glow, mirror)
        self.engines.append((c.x, c.y, c.z, r))
        if mirror:
            self.engines.append((c.x, c.y, -c.z, r))

    def turret(self, c, s, m="metal", barrel="dark", mirror=False, up=1, twin=True, gun=True, house=None):
        c = V(c)
        Y = V((0, up, 0))
        X = V((1, 0, 0))
        self.cyl(c - Y * s * .2, c + Y * s * .3, s * .62, s * .55, m, n=8, mirror=mirror)
        self.box(c + Y * s * .55 + X * s * .05, (s * 1.1, s * .5, s * .9), house or m, bevel=s * .08,
                 mirror=mirror, taper=(0.65, 0.75))
        for z in ((-.22, .22) if twin else (0,)):
            a = c + Y * s * .55 + V((s * .4, 0, z * s))
            self.cyl(a, a + X * s * 1.25, s * .09, s * .08, barrel, n=5, mirror=mirror)
        if gun:
            tip = c + Y * s * .55 + X * s * 1.65
            self.guns.append((tip.x, tip.y, tip.z))
            if mirror:
                self.guns.append((tip.x, tip.y, -tip.z))

    def gun(self, p, mirror=False):
        self.guns.append(tuple(p))
        if mirror:
            self.guns.append((p[0], p[1], -p[2]))

    def surface_turret(self, x, z, s, up=1, **kw):
        h = self.hit((x, 99 * up, z), (0, -up, 0))
        if h:
            self.turret((x, h[0].y + s * .1 * up, z), s, up=up, mirror=kw.pop("mirror", abs(z) > 1e-6), **kw)

    def antenna(self, p, q, r, m="metal", tip=None, mirror=False):
        self.cyl(p, q, r, r * .4, m, n=4, mirror=mirror)
        if tip:
            self.ball(q, (r * 2, r * 2, r * 2), tip, seg=6, rings=4, mirror=mirror)

    # ------------------------------------------------------------------ export
    def build(self, size, mode="x", ao_dist=0.11, ao_rays=28, seed=7):
        """Scale to size, centre, bake AO, weld.  Returns (verts, indices, meta)."""
        lo = V((1e9,) * 3)
        hi = V((-1e9,) * 3)
        for p in self.parts:
            for v in p.v:
                for i in range(3):
                    lo[i] = min(lo[i], v[i])
                    hi[i] = max(hi[i], v[i])
        ext = hi - lo
        scale = size / (ext.x if mode == "x" else max(ext))
        centre = (lo + hi) / 2
        centre.z = 0 if abs(centre.z) < 0.05 * max(ext.z, 1e-6) else centre.z

        def T(p):
            return (V(p) - centre) * scale

        world = [[T(v) for v in p.v] for p in self.parts]
        allv, allf = [], []
        for pv, p in zip(world, self.parts):
            b = len(allv)
            allv += pv
            allf += [[b + i for i in f] for f in p.f]
        bvh = BVHTree.FromPolygons(allv, allf)
        rng = random.Random(seed)
        dirs = []
        for i in range(ao_rays):
            u1, u2 = (i + rng.random()) / ao_rays, (i * 0.618034) % 1.0
            r, t = math.sqrt(u1), 2 * math.pi * u2
            dirs.append((r * math.cos(t), r * math.sin(t), math.sqrt(1 - u1)))
        maxd = size * ao_dist
        eps = size * 0.0015
        verts, keys, tris, aoacc = [], {}, [], []
        aocache = {}

        def ao(p, n):
            k = (round(p.x / size, 3), round(p.y / size, 3), round(p.z / size, 3),
                 round(n.x, 1), round(n.y, 1), round(n.z, 1))
            if k not in aocache:
                u = n.orthogonal().normalized()
                w = n.cross(u)
                occ = 0.0
                o = p + n * eps
                for dx, dy, dz in dirs:
                    d = bvh.ray_cast(o, u * dx + w * dy + n * dz, maxd)[3]
                    if d is not None:
                        occ += 1 - 0.55 * d / maxd
                aocache[k] = max(0.0, 1 - occ / ao_rays)
            return aocache[k]

        for pv, p in zip(world, self.parts):
            for f, m, ns in zip(p.f, p.m, p.n):
                rgb, emis, metal, rough, team = MATS[m]
                cen = V()
                for i in f:
                    cen += pv[i]
                cen /= len(f)
                idx = []
                for i, n in zip(f, ns):
                    P = pv[i]
                    key = (round(P.x * 2e4 / size), round(P.y * 2e4 / size), round(P.z * 2e4 / size),
                           round(n.x * 100), round(n.y * 100), round(n.z * 100), m)
                    a = 1.0 if emis > 0.3 else ao(P.lerp(cen, 0.18), n)
                    j = keys.get(key)
                    if j is None:
                        j = keys[key] = len(verts)
                        verts.append((P, n, rgb, emis, metal, rough, team))
                        aoacc.append([a, 1])
                    else:
                        aoacc[j][0] += a
                        aoacc[j][1] += 1
                    idx.append(j)
                for t in _triangulate(f, pv, ns):
                    a, b, c = (idx[k] for k in t)
                    if len({a, b, c}) == 3 and (verts[b][0] - verts[a][0]).cross(verts[c][0] - verts[a][0]).length > 1e-12 * size * size:
                        tris.append((a, b, c))
        out = []
        for (P, n, rgb, emis, metal, rough, team), (a, c) in zip(verts, aoacc):
            v = a / c
            out.append((P, n, rgb, emis, metal, rough, v ** 0.9, team))
        # drop unused vertices
        used = sorted({i for t in tris for i in t})
        remap = {o: k for k, o in enumerate(used)}
        out = [out[i] for i in used]
        indices = [remap[i] for t in tris for i in t]
        meta = {
            "engines": [[*(round(c, 4) for c in T(e[:3])), round(e[3] * scale, 4)] for e in self.engines],
            "guns": [[round(c, 4) for c in T(g)] for g in self.guns],
            "radius": round(max(v[0].length for v in out), 4),
        }
        return out, indices, meta


def _triangulate(f, pv, ns):
    if len(f) == 3:
        return [(0, 1, 2)]
    if len(f) == 4:
        return [(0, 1, 2), (0, 2, 3)]
    from mathutils.geometry import tessellate_polygon
    pts = [pv[i] for i in f]
    n = V()
    for i in range(len(pts)):
        n += pts[i].cross(pts[(i + 1) % len(pts)])
    out = []
    for a, b, c in tessellate_polygon([pts]):
        if (pts[b] - pts[a]).cross(pts[c] - pts[a]).dot(n) < 0:
            b, c = c, b
        out.append((a, b, c))
    return out


def _b(x):
    return max(0, min(255, int(round(x * 255))))


def write_mrm(path, verts, indices, meta):
    js = json.dumps(meta, separators=(",", ":")).encode()
    buf = bytearray(b"MRM1" + struct.pack("<III", len(verts), len(indices), len(js)))
    for P, n, rgb, emis, metal, rough, ao, team in verts:
        buf += struct.pack("<6f8B", P.x, P.y, P.z, n.x, n.y, n.z, *rgb, _b(emis),
                           _b(metal), _b(rough), _b(ao), _b(team))
    buf += struct.pack("<%dI" % len(indices), *indices)
    buf += js
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(buf)


def read_mrm(path):
    data = open(path, "rb").read()
    assert data[:4] == b"MRM1", "bad magic"
    nv, ni, nj = struct.unpack_from("<III", data, 4)
    assert len(data) == 16 + nv * 32 + ni * 4 + nj, "size mismatch"
    verts = [struct.unpack_from("<6f8B", data, 16 + 32 * i) for i in range(nv)]
    idx = struct.unpack_from("<%dI" % ni, data, 16 + 32 * nv)
    meta = json.loads(data[16 + 32 * nv + 4 * ni:].decode())
    return verts, idx, meta


def validate(path, size=None, mode="x"):
    verts, idx, meta = read_mrm(path)
    nv = len(verts)
    errs = []
    if not all(math.isfinite(c) for v in verts for c in v[:6]):
        errs.append("non-finite")
    if len(idx) % 3 or (idx and max(idx) >= nv):
        errs.append("index range")
    bad = 0
    vol = 0.0
    for t in range(0, len(idx), 3):
        a, b, c = (verts[i] for i in idx[t:t + 3])
        pa, pb, pc = V(a[:3]), V(b[:3]), V(c[:3])
        fn = (pb - pa).cross(pc - pa)
        vn = V(a[3:6]) + V(b[3:6]) + V(c[3:6])
        if fn.dot(vn) < 0:
            bad += 1
        vol += pa.dot(pb.cross(pc)) / 6
    if bad > len(idx) / 3 * 0.01:
        errs.append("winding/normal mismatch %d" % bad)
    if vol <= 0:
        errs.append("inside-out volume")
    if any(abs(V(v[3:6]).length - 1) > 0.01 for v in verts):
        errs.append("normal length")
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    ext = [hi[i] - lo[i] for i in range(3)]
    if size:
        got = ext[0] if mode == "x" else max(ext)
        if abs(got - size) > size * 0.01:
            errs.append("size %.3f != %.3f" % (got, size))
    for e in meta["engines"]:
        if e[0] > 0:
            errs.append("engine forward of centre (nose not +X?)")
    if meta["radius"] <= 0:
        errs.append("radius")
    return {"tris": len(idx) // 3, "verts": nv, "kb": os.path.getsize(path) // 1024, "ext": [round(e, 2) for e in ext],
            "engines": len(meta["engines"]), "guns": len(meta["guns"]), "bad_tris": bad, "errors": errs}


# ---------------------------------------------------------------------- Blender import (previews / art)
def srgb_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def ship_material(team_rgb, emis_strength=6.0, detail=True, scale=1.0):
    m = bpy.data.materials.new("mrm")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")

    def attr(name):
        a = N.new("ShaderNodeAttribute")
        a.attribute_name = name
        return a

    col, mr, em = attr("col"), attr("mr"), attr("em")
    sep = N.new("ShaderNodeSeparateColor")
    L.new(mr.outputs["Color"], sep.inputs[0])

    def mix(blend, fac, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        for sock, val in ((0, fac), (6, a), (7, b)):
            if isinstance(val, (int, float, tuple, list)):
                n.inputs[sock].default_value = val
            else:
                L.new(val, n.inputs[sock])
        return n.outputs[2]

    team = mix("MIX", mr.outputs["Alpha"], col.outputs["Color"], (*[srgb_lin(c / 255) for c in team_rgb], 1))
    ao = mix("MIX", sep.outputs[2], (0.12, 0.12, 0.14, 1), (1, 1, 1, 1))
    base = mix("MULTIPLY", 1.0, team, ao)
    if detail:
        tc = N.new("ShaderNodeTexCoord")
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale * 2.2, scale * 2.2)
        L.new(tc.outputs["Object"], mp.inputs[0])
        vor = N.new("ShaderNodeTexVoronoi")
        vor.distance = "CHEBYCHEV"
        vor.inputs["Scale"].default_value = 7
        L.new(mp.outputs[0], vor.inputs["Vector"])
        sc = N.new("ShaderNodeSeparateColor")
        L.new(vor.outputs["Color"], sc.inputs[0])
        rng = N.new("ShaderNodeMapRange")
        rng.inputs["To Min"].default_value = 0.72
        rng.inputs["To Max"].default_value = 1.12
        L.new(sc.outputs[0], rng.inputs["Value"])
        cmb = N.new("ShaderNodeCombineColor")
        for i in range(3):
            L.new(rng.outputs[0], cmb.inputs[i])
        base = mix("MULTIPLY", 1.0, base, cmb.outputs[0])
        bump = N.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.02 / scale
        L.new(sc.outputs[1], bump.inputs["Height"])
        L.new(bump.outputs[0], bsdf.inputs["Normal"])
    L.new(base, bsdf.inputs["Base Color"])
    L.new(sep.outputs[0], bsdf.inputs["Metallic"])
    L.new(sep.outputs[1], bsdf.inputs["Roughness"])
    L.new(team, bsdf.inputs["Emission Color"])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = emis_strength
    L.new(em.outputs["Fac"], mul.inputs[0])
    L.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    return m


def B(p):
    """model axes -> Blender (Z up)"""
    return V((p[0], -p[2], p[1]))


def load_object(path, team=(70, 120, 220), emis=6.0, name=None, material=None, detail=True):
    verts, idx, meta = read_mrm(path)
    me = bpy.data.meshes.new(name or os.path.basename(path))
    co = [B(v[:3]) for v in verts]
    faces = [idx[i:i + 3] for i in range(0, len(idx), 3)]
    me.from_pydata(co, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.normals_split_custom_set_from_vertices([B(v[3:6]) for v in verts])
    col = me.attributes.new("col", "FLOAT_COLOR", "POINT")
    mr = me.attributes.new("mr", "FLOAT_COLOR", "POINT")
    em = me.attributes.new("em", "FLOAT", "POINT")
    for i, v in enumerate(verts):
        col.data[i].color = (*[srgb_lin(c / 255) for c in v[6:9]], 1)
        mr.data[i].color = tuple(c / 255 for c in v[10:14])
        em.data[i].value = v[9] / 255
    me.materials.append(material or ship_material(team, emis, detail, 2.0 / max(meta["radius"], 0.2)))
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["meta"] = json.dumps(meta)
    return ob
