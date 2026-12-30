"""Render the portraits, title and event illustrations.
    blender -b -P tools/blender/art.py -- [name ...]          (no names = all)
    ART_PREVIEW=0.5 ART_OUT=/some/dir  give quick low-res looks without touching web/assets/art
"""
import os, sys, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from portraits import PORTRAITS

try:
    from events import EVENTS
except ImportError:
    EVENTS = {}

SCENES = {**PORTRAITS, **EVENTS}


def main():
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for n in names or list(SCENES):
        t = time.time()
        SCENES[n]()
        print("DONE %s %.0fs" % (n, time.time() - t), flush=True)


main()
