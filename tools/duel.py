#!/usr/bin/env python3
"""Battle lab: equal budgets, one difference at a time. Needs `./build.sh all`.
Each cell is win% / own value lost% / enemy value destroyed%, then +captured% of the enemy's ships."""
import os, subprocess
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows, cols = {}, []
for line in subprocess.run([f"{root}/build/sim", "duel"], capture_output=True, text=True, check=True).stdout.splitlines():
    f = dict(x.split("=") for x in line.split())
    c = f"tech{f['tier']} {['S','M','L','H'][int(f['hull'])]}"
    if c not in cols: cols.append(c)
    rows.setdefault(f["name"], {})[c] = f"{f['win']}/{f['lost']}/{f['slain']}" + (f"+{f['taken']}" if f["taken"] != "0" else "")
print(" " * 10 + "".join(f"{c:>15}" for c in cols))
for n, r in rows.items(): print(f"{n:10}" + "".join(f"{r[c]:>15}" for c in cols))
