#!/usr/bin/env python3
"""Run AI-only games in parallel and summarise balance. usage: balance.py [games] [turns] [level]"""
import collections, os, statistics as st, subprocess, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
games, turns, level = (int(a) for a in (sys.argv[1:] + ["400", "300", "2"][len(sys.argv) - 1:]))
jobs = 6
per = games // jobs
ps = [subprocess.Popen([f"{root}/build/sim", str(1 + i * per), str(per), str(turns), str(level)], stdout=subprocess.PIPE, text=True) for i in range(jobs)]
rows = [dict(f.split("=") for f in line.split()) for p in ps for line in p.communicate()[0].splitlines()]
assert all(p.returncode == 0 for p in ps), "a simulation trapped"
R = ["terran", "vrakh", "syllith", "aethari"]
n = len(rows)
print(f"{n} games, level {level}; endings:", dict(collections.Counter(r["how"] for r in rows)),
      "median end", st.median(int(r["end"]) for r in rows), "first war", st.median(int(r["war"]) for r in rows))
print(f"{'race':9}{'win%':>6}{'score':>8}{'col':>6}{'tech':>6}{'dead%':>7}{'prize':>7}{'vet%':>6}" + "".join(f"{'out@'+str(t):>9}" for t in range(50, turns + 1, 50)))
for x in R:
    m = lambda k: st.mean(float(r[k]) for r in rows if k in r)
    outs = "".join(f"{m(f'out{t}_{x}'):9.0f}" if any(f"out{t}_{x}" in r for r in rows) else "" for t in range(50, turns + 1, 50))
    print(f"{x:9}{100*sum(r['win']==x for r in rows)/n:6.1f}{m('score_'+x):8.0f}{m('col_'+x):6.1f}{m('tech_'+x):6.1f}{100*sum(r['col_'+x]=='0' for r in rows)/n:7.1f}{m('prize_'+x):7.1f}{100*m('vet_'+x)/max(m('ships_'+x),1):6.0f}{outs}")
