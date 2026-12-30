"""Contact sheet of .mrm files as the game would see them.
    blender -b -P tools/blender/preview.py -- out.png cols name [name ...] [--view top|side|q]
"""
import bpy, math, os, sys
sys.dont_write_bytecode = True
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import load_object, MODELS, V

args = sys.argv[sys.argv.index("--") + 1:]
view = "q"
if "--view" in args:
    i = args.index("--view")
    view = args[i + 1]
    args = args[:i] + args[i + 2:]
out, cols, names = args[0], int(args[1]), args[2:]
TEAM = {"terran": (50, 110, 210), "vrakh": (190, 40, 40), "syllith": (210, 150, 40), "aethari": (140, 90, 230)}

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
W, H = 640, 480
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.018, 0.024, 0.045, 1)


def sun(rot, e, col):
    l = bpy.data.lights.new("s", "SUN")
    l.energy, l.color = e, col
    o = bpy.data.objects.new("s", l)
    o.rotation_euler = rot
    sc.collection.objects.link(o)


sun((math.radians(35), math.radians(20), 0), 4.0, (1, 0.95, 0.88))
sun((math.radians(-60), math.radians(-50), 0), 1.6, (0.45, 0.6, 1.0))
sun((math.radians(100), 0, math.radians(140)), 2.5, (0.8, 0.85, 1.0))
cam = bpy.data.cameras.new("c")
cam.lens = 85
co = bpy.data.objects.new("c", cam)
sc.collection.objects.link(co)
sc.camera = co
tiles = []
for n in names:
    ob = load_object(os.path.join(MODELS, n + ".mrm"), team=TEAM.get(n.split("_")[0], (60, 140, 230)), emis=4.0,
                     detail=False)
    pts = [V(v.co) for v in ob.data.vertices]
    lo = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    d = {"q": V((0.85, -0.9, 0.62)), "top": V((0.001, -0.02, 1)), "side": V((0, -1, 0.02)),
         "rear": V((-0.9, -0.7, 0.45))}[view].normalized()
    f = -d
    right = f.cross(V((0, 0, 1))).normalized()
    up = right.cross(f)
    tx, ty = 18 / 85, 18 / 85 * H / W
    dist = max(max(abs((p - c).dot(right)) / tx, abs((p - c).dot(up)) / ty) + (p - c).dot(d) for p in pts) * 1.05
    co.location = c + d * dist
    co.rotation_euler = f.to_track_quat("-Z", "Y").to_euler()
    path = out + ".%s.png" % n
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    a = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    tiles.append(a)
    bpy.data.images.remove(img)
    os.remove(path)
    bpy.data.objects.remove(ob)
rows = (len(tiles) + cols - 1) // cols
sheet = np.zeros((rows * H, cols * W, 4), np.float32)
sheet[..., 3] = 1
for i, t in enumerate(tiles):
    r, c = i // cols, i % cols
    sheet[(rows - 1 - r) * H:(rows - r) * H, c * W:(c + 1) * W] = t
img = bpy.data.images.new("sheet", cols * W, rows * H, alpha=True)
img.pixels.foreach_set(sheet.ravel())
img.filepath_raw = out
img.file_format = "PNG"
img.save()
