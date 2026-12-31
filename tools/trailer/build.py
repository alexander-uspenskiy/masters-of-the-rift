"""Cuts the trailer: frames from shots.py and capture.mjs, titles, music and effects.

  uv run --with numpy --with scipy python tools/trailer/build.py <3D frames dir> <game frames dir> <music dir> <out.mp4> [crf, or an earlier .mp4 whose picture to keep]
"""
import json, math, os, re, subprocess, sys, tempfile
import numpy as np
from scipy.io import wavfile

SHOTS, GAME, MUSIC, OUT = map(os.path.abspath, sys.argv[1:5])
CRF = sys.argv[5] if len(sys.argv) > 5 else "20"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, f"{ROOT}/tools/music")
from limit import limit
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FPS = 24

# (folder, first frame, frames)
CUTS = [("visor", 0, 60), ("desert", 0, 24), ("lava", 0, 20), ("colony", 0, 28), ("discovery", 0, 48), ("contact", 0, 72),
        ("vrakh", 0, 12), ("syllith", 0, 12), ("aethari", 0, 12), ("invasion", 0, 48),
        ("game/b17", 131, 36), ("game/b9", 148, 36), ("boom", 0, 20)]
END = 52                                                      # frames of end title
START, at = {}, 0
for n, _, c in CUTS:
    START[n] = at / FPS
    at += c
END_AT, TOTAL = at / FPS, (at + END) / FPS

# (text, start, end)
LINES = [("The Architects are gone.", .5, 2.35), ("Settle new worlds", START["desert"] + .15, START["discovery"] - .1),
         ("Uncover what they left", START["discovery"] + .25, START["contact"] - .1),
         ("Meet the other races", START["contact"] + .4, START["invasion"] - .1),
         ("Not all of them come to talk", START["invasion"] + .15, START["game/b17"] - .1),
         ("Command the fleets", START["game/b17"] + .15, START["boom"] - .1)]

# (piece, which of its starting seconds in pick.txt, start, end, fade in, fade out, loudness in LUFS)
SCORE = [("explore", 0, 0, 7.6, .05, .5, -16), ("contact", 0, 7.3, 12.05, .3, .15, -19),
         ("battle", 0, 11.95, END_AT + .1, .02, .1, -15), ("explore", 1, END_AT - .03, TOTAL, .01, 1.0, -14)]
PICK = {}                                                     # filled from music/pick.txt: "explore 2 31.5 64.0"
for l in open(f"{MUSIC}/pick.txt"):
    if l.strip():
        n, take, *secs = l.split()
        PICK[n] = (take, [float(s) for s in secs])

INV = START["invasion"]
# (sound, second, dB)
HITS = [("warp", START["desert"] - 1.18, -8), ("missile_launch", START["colony"], -15), ("warp", START["contact"] - 1.18, -9),
        ("shield_hit", START["vrakh"], -13), ("shield_hit", START["syllith"], -13), ("shield_hit", START["aethari"], -13),
        ("alert_war", INV, -6), ("explosion_small", INV + .55, -11), ("heavy_beam", INV + .8, -10), ("explosion_small_2", INV + 1.05, -10),
        ("explosion_small_3", INV + 1.5, -9), ("explosion_big", START["boom"] + .04, -2), ("explosion_big_2", END_AT - .02, -6)]
VARIANTS = dict(laser=3, heavy_beam=2, cannon=2, missile_launch=2, explosion_small=3, explosion_big=2, shield_hit=2)
for n, first, count in CUTS:                                  # the battles keep the sounds the game played, as capture.mjs logged them
    if n.startswith("game/"):
        for k, (frame, name, gain, _) in enumerate(json.load(open(f"{GAME}/{n[5:]}/sounds.json"))):
            if first - 1 <= frame < first + count:
                v = k % VARIANTS.get(name, 1)
                HITS.append((name + (f"_{v + 1}" if v else ""), START[n] + max(0, frame - first) / FPS, 20 * math.log10(gain) - 1))


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-3000:])


def level(path, start, length):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(length), "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def card(tmp, name, body):
    page = f"{tmp}/{name}.html"
    open(page, "w").write(f"""<meta charset=utf-8><style>body{{margin:0;width:1920px;height:1080px;position:relative;overflow:hidden;
color:#f0ebdf;font-family:'Avenir Next Condensed';text-align:center}}
.l{{position:absolute;left:0;right:0;bottom:120px;font-size:84px;font-weight:600;letter-spacing:.02em;text-shadow:0 0 28px #000,0 3px 10px #000,0 0 90px #000}}
h1{{position:absolute;left:0;right:0;top:330px;margin:0;font-size:176px;line-height:1;font-weight:700;color:#e8c27a;text-shadow:0 0 60px #000,0 4px 18px #000}}
p{{position:absolute;left:0;right:0;margin:0;text-shadow:0 0 24px #000,0 2px 8px #000}}</style>{body}""")
    run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000", "--window-size=1920,1080",
         f"--user-data-dir={tmp}/chrome", f"--screenshot={tmp}/{name}.png", "file://" + page])


def picture(tmp):
    for i, (text, _, _) in enumerate(LINES):
        card(tmp, f"l{i}", f"<div class=l>{text}</div>")
    card(tmp, "end", "<h1>Masters of the Rift</h1><p style='top:560px;font-size:68px;font-weight:500'>Play free in your browser</p>"
                     "<p style='top:668px;font-size:52px;font-weight:500;color:#e8c27a'>1antares.itch.io/masters-of-the-rift</p>")
    inp, f = [], []
    for i, (n, first, count) in enumerate(CUTS):
        d = f"{GAME}/{n[5:]}/%04d.jpg" if n.startswith("game/") else f"{SHOTS}/{n}/%04d.png"
        inp += ["-framerate", str(FPS), "-start_number", str(first), "-t", str(count / FPS), "-i", d]
        # the 3D frames get the bloom and grade that the game already gives its own picture
        look = "" if n.startswith("game/") else (",split[a{0}][b{0}];[b{0}]curves=all='0/0 0.62/0 1/0.8',gblur=sigma=26[c{0}];[a{0}][c{0}]blend=all_mode=screen,"
                                                "eq=gamma=1.06:saturation=1.08,format=gbrp").format(i)
        f.append(f"[{i}:v]scale=1920:1080:flags=lanczos,setsar=1,format=gbrp{look}[v{i}]")
    k = len(CUTS)
    inp += ["-loop", "1", "-framerate", str(FPS), "-t", str(END / FPS), "-i", f"{ROOT}/web/assets/art/title.jpg"]
    f.append(f"[{k}:v]scale=2112:1188:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080:x='(iw-1920)/2+t*18':y='(ih-1080)/2',"
             f"eq=brightness=-0.13:saturation=0.9,setsar=1,format=gbrp,fade=t=in:st=0:d=0.7:color=white[v{k}]")
    f.append("".join(f"[v{i}]" for i in range(k + 1)) + f"concat=n={k + 1}:v=1:a=0,vignette=PI/10,noise=alls=5:allf=t,fade=t=in:st=0:d=0.35[base]")
    prev, j = "base", k + 1
    for i, (name, a, b) in enumerate([(f"l{i}", a, b) for i, (_, a, b) in enumerate(LINES)] + [("end", END_AT + .2, TOTAL)]):
        inp += ["-loop", "1", "-framerate", str(FPS), "-t", str(b - a), "-i", f"{tmp}/{name}.png"]
        out = "" if name == "end" else f",fade=t=out:st={b - a - .2}:d=0.2:alpha=1"
        f.append(f"[{j}:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1{out},setpts=PTS+{a}/TB[t{i}]")
        f.append(f"[{prev}][t{i}]overlay=eof_action=pass:format=auto[o{i}]")
        prev, j = f"o{i}", j + 1
    f.append(f"[{prev}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[vout]")
    run(["ffmpeg", "-hide_banner", "-y", *inp, "-filter_complex", ";".join(f), "-map", "[vout]", "-r", str(FPS), "-t", str(TOTAL),
         "-c:v", "libx264", "-preset", "slow", "-crf", CRF, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", f"{tmp}/picture.mp4"])
    return f"{tmp}/picture.mp4"


def sound(tmp):
    inp, f, mix, j = [], [], [], 0
    for n, which, a, b, fi, fo, lufs in SCORE:
        take, secs = PICK[n]
        path, sec = f"{MUSIC}/{n}_{take}.wav", secs[which]
        gain = lufs - level(path, sec, b - a)
        inp += ["-ss", str(sec), "-t", str(b - a), "-i", path]
        f.append(f"[{j}:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain}dB,"
                 f"afade=t=in:d={fi},afade=t=out:st={b - a - fo}:d={fo},adelay={int(a * 1000)}:all=1[m{j}]")
        mix.append(f"[m{j}]")
        j += 1
    for n, a, db in HITS:
        inp += ["-i", f"{ROOT}/web/assets/audio/{n}.wav"]
        f.append(f"[{j}:a]aresample=48000,aformat=channel_layouts=stereo,volume={db}dB,adelay={int(a * 1000)}:all=1[m{j}]")
        mix.append(f"[m{j}]")
        j += 1
    f.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,apad,atrim=0:{TOTAL}[aout]")
    run(["ffmpeg", "-hide_banner", "-y", *inp, "-filter_complex", ";".join(f), "-map", "[aout]", "-c:a", "pcm_f32le", f"{tmp}/mix.wav"])
    rate, x = wavfile.read(f"{tmp}/mix.wav")
    y, gain = limit(x.astype(float), .8, rate)
    n = rate // 2
    y[-n:] *= np.linspace(1, 0, n)[:, None]
    wavfile.write(f"{tmp}/sound.wav", rate, y.astype(np.float32))
    print(f"sound: peak {np.abs(x).max():.2f} before the limiter, turned down by at most {-20 * np.log10(gain.min()):.1f} dB")
    return f"{tmp}/sound.wav"


def main():
    tmp = tempfile.mkdtemp(prefix="trailer")
    a, v = sound(tmp), CRF if CRF.endswith(".mp4") else picture(tmp)
    run(["ffmpeg", "-hide_banner", "-y", "-i", v, "-i", a, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-t", str(TOTAL),
         "-movflags", "+faststart", OUT])
    print(OUT, f"{TOTAL:.2f}s", tmp)


main()
