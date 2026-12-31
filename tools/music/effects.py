"""Weapon, explosion and engine sounds, built in layers: a crack, a body, a deep thump and a wide echo.

  uv run --with numpy --with scipy python tools/music/effects.py web/assets/audio [name ...]

Only single layers are ever driven, and gently. Driving the finished mix makes the deep bass tear up everything above it.
No layer glides in pitch above 200 Hz: a falling whistle is what makes a laser go "pew".
"""
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, istft, sosfilt, stft
from limit import limit

R = 44100
rng = np.random.default_rng(1)


def T(s): return np.arange(int(s * R)) / R
def filt(x, kind, f, order=2): return sosfilt(butter(order, f, kind, fs=R, output="sos"), x, axis=0)
def drive(x, g): return np.tanh(x * g) / np.tanh(g)
def norm(x): return x / (np.abs(x).max() + 1e-9)


def shaped(s, gain, win=512):
    """Stereo noise whose loudness at each time and frequency is gain(t, f); left and right are independent, so it is wide."""
    n = int(s * R) + win * 2
    f, t, Z = stft(rng.standard_normal((2, n)), R, nperseg=win, noverlap=win * 3 // 4)
    g = gain(np.maximum(t - win / R / 2, 0)[None, :], np.maximum(f, 20)[:, None])
    return norm(istft(Z * g, R, nperseg=win, noverlap=win * 3 // 4)[1][:, :int(s * R)].T)


def crack(s=.03, low=1500, high=9000, fall=.006):
    t = T(s)
    return norm(filt(rng.standard_normal((len(t), 2)) * np.exp(-t / fall)[:, None], "bandpass", (low, high)))


def thump(s, f0, f1, fall, dive=.04, grit=1.1):
    """Deep hit. The grit adds overtones, so that small speakers show it too."""
    t = T(s)
    x = np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t / dive)) / R) * np.exp(-t / fall) * np.minimum(t / .002, 1)
    return np.repeat(drive(x, grit)[:, None], 2, 1)


def modes(s, freqs, falls, spread=.004):
    """Struck metal and force fields: fixed resonances, slightly apart on the left and right."""
    t = T(s)
    return norm(np.stack([sum(np.sin(2 * np.pi * f * (1 + side * spread) * t + rng.uniform(0, 6)) * np.exp(-t / d) / (1 + i * .35)
                              for i, (f, d) in enumerate(zip(freqs, falls))) for side in (-1, 1)], 1))


def flutter(n, rate, depth):
    """Uneven loudness, as in burning fuel."""
    x = filt(rng.standard_normal(n + R), "lowpass", rate)[R:]
    return np.clip(1 + depth * x / (x.std() + 1e-9), 0.05, 3)[:, None]


def mix(s, *layers):
    out = np.zeros((int(s * R), 2))
    for at, g, x in layers:
        i = int(at * R)
        n = min(len(x), len(out) - i)
        out[i:i + n] += x[:n] * g
    return out


def space(x, s, wet, dark=2500):
    """Echo of a huge place, different on each side, losing its highs first."""
    ir = shaped(s, lambda t, f: np.exp(-t / (s * .22 / (1 + f / dark))) / (1 + (f / dark) ** 2) * (f > 45))
    ir /= np.sqrt((ir ** 2).sum(0))
    tail = np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1)[:len(x)]
    d = int(.018 * R)
    return x + wet * np.r_[np.zeros((d, 2)), tail[:-d]]


def done(x, hot=1.3, peak=.8):
    x = filt(x, "highpass", 28)
    x = limit(norm(x), 1 / hot, R, .02, .25)[0]
    n = int(.12 * R)
    x[-n:] *= np.linspace(1, 0, n)[:, None] ** 2
    return norm(x) * peak


def boom(s, size, seed_falls=1.0):
    """The body of an explosion: highs die at once, lows roll on."""
    return shaped(s, lambda t, f: np.minimum(t / .003, 1) * np.exp(-t / (size * seed_falls * (90 / f) ** .42 + .02)) * (300 / (f + 300)) ** .45 * (f > 50), 1024)


def debris(s, count, size):
    x = np.zeros((int(s * R), 2))
    for _ in range(count):
        at = rng.uniform(0, 1) ** 1.8 * (s - .2)
        t = T(rng.uniform(.02, .09))
        g = filt(rng.standard_normal(len(t)) * np.exp(-t / (t[-1] * .25)), "bandpass", (rng.uniform(180, 500), rng.uniform(900, 2600)))
        p = rng.uniform(.15, .85)
        i = int(at * R)
        x[i:i + len(t)] += (g[:, None] * [1 - p, p]) * rng.uniform(.2, 1) * (1 - at / s) * size
    return norm(x)


def laser(v):
    k = [1, .89, 1.12][v]
    t = T(.22)
    tear = filt(rng.standard_normal((len(t), 2)), "bandpass", (250 * k, 3200)) * (.35 + .65 * (.5 + .5 * np.sin(2 * np.pi * 86 * k * t)))[:, None] * np.exp(-t / .055)[:, None]
    body = modes(.4, np.array([118, 187, 291, 402, 640]) * k, [.09, .075, .055, .04, .025])
    x = mix(1.3, (0, 1, crack(fall=.007)), (0, 1.15, norm(tear)), (0, .8, drive(body, 1.2)), (0, .8, thump(.4, 150 * k, 46, .1)), (.004, .55, boom(.6, .07)))
    return done(space(x, 1.2, .3), 1.7)


def heavy_beam(v):
    k = [1, .87][v]
    t = T(1.15)
    env = np.minimum(t / .02, 1) * np.where(t < .75, 1, np.exp(-(t - .75) / .12))
    saw = lambda f: 2 * ((f * t + rng.uniform()) % 1) - 1
    core = np.stack([sum(saw(f * k * (1 + s * .003)) for f in (49, 49.4, 73.5, 98.3)) for s in (-1, 1)], 1)
    core = filt(drive(norm(core), 1), "lowpass", 620) * env[:, None]
    hiss = filt(rng.standard_normal((len(t), 2)), "bandpass", (300, 2600)) * flutter(len(t), 38, .5) * env[:, None]
    swell = shaped(.16, lambda t, f: (t / .16) ** 3 * (300 / (f + 300)))
    x = mix(2.6, (0, .3, swell), (.15, 1, crack(.05, 900, 7000, .012)), (.15, 1, norm(core)), (.15, .75, norm(hiss)), (.15, .85, thump(1, 120, 36, .3)), (.15, .6, boom(1.2, .16)))
    return done(space(x, 2.2, .35), 1.7)


def cannon(v):
    k = [1, .88][v]
    x = mix(1.9, (0, 1.2, crack(.04, 900, 8000, .009)), (0, 1.3, boom(1.1, .13 / k)), (0, .9, thump(.7, 170 * k, 40 * k, .16)), (.01, .3, modes(.5, np.array([141, 233, 377]) * k, [.12, .08, .05])))
    return done(space(x, 1.8, .34), 2)


def missile_launch(v):
    n = int(1.7 * R)
    roar = shaped(1.7, lambda t, f: np.minimum(t / .05, 1) * np.exp(-t / .5) * (350 / (f + 350)) ** .7 * np.exp(-f / (4500 * np.exp(-t / .7) + 300))) * flutter(n, 30, .35)
    x = mix(2.3, (0, .5, crack(.05, 500, 5000, .01)), (0, .7, thump(.5, 130, 44, .12)), (0, .6, boom(.7, .08)), (.02, 1.4, norm(roar)))
    return done(space(x, 1.8, .3), 1.5)


def torpedo(v):
    t = T(1.6)
    env = np.minimum(t / .06, 1) * np.exp(-t / .5)
    hum = np.stack([np.sin(2 * np.pi * 58 * t + s) + .6 * np.sin(2 * np.pi * 87.3 * t) + .35 * np.sin(2 * np.pi * 146 * t + 2 * s) for s in (0, .7)], 1)
    hum *= (.65 + .35 * np.sin(2 * np.pi * 13 * t))[:, None] * env[:, None]
    air = shaped(1.6, lambda t, f: np.minimum(t / .08, 1) * np.exp(-t / .4) * (450 / (f + 450)))
    x = mix(2.6, (0, .9, thump(.8, 110, 34, .22)), (0, .9, boom(.8, .13)), (.03, .8, drive(norm(hum), 1)), (.03, 1, air))
    return done(space(x, 2.2, .4), 1.5)


def explosion_small(v):
    k = [1, .85, 1.15][v]
    x = mix(2.6, (0, 1.1, crack(.05, 700, 8000, .011)), (0, 1.5, boom(1.9, .2 / k)), (0, .8, thump(.9, 120 * k, 36, .2)), (.05 + .03 * v, .45, boom(1.2, .1)), (.05, .5, debris(1.5, 45, 1)))
    return done(space(x, 2.2, .35), 2)


def explosion_big(v):
    k = [1, .86][v]
    x = mix(6, (0, 1.2, crack(.07, 500, 8000, .016)), (0, 1.8, boom(4.2, .5 / k)), (0, 1.05, thump(2.6, 100 * k, 26, .75, .09)), (.17, .9, boom(2.6, .24)), (.2, .7, thump(1.4, 80, 30, .35)),
            (.46 + .07 * v, .5, boom(3, .3)), (.5, .5, thump(1.6, 64, 27, .45)), (.1, .5, debris(3.4, 130, 1)))
    return done(space(x, 4.5, .42, 1800), 2.2)


def shield_hit(v):
    k = [1, .9][v]
    ring = modes(1.4, np.array([82, 123, 191, 287, 431, 655]) * k, [.42, .36, .28, .2, .13, .08], .006)
    fizz = shaped(.7, lambda t, f: np.exp(-t / .1) * np.exp(-((np.log(f / 1500)) ** 2) / .9)) * flutter(int(.7 * R), 70, .7)
    x = mix(2, (0, 1, ring), (0, .6, thump(.5, 105, 42, .13)), (0, .7, norm(fizz)), (0, .5, crack(.03, 700, 4000, .006)))
    return done(space(x, 1.8, .42), 1.4)


def warp(v):
    rise = shaped(1.12, lambda t, f: (t / 1.12) ** 2.6 * np.exp(-((np.log(f / (110 + 900 * (t / 1.12) ** 2))) ** 2) / 1.1), 1024)
    t = T(1.12)
    rumble = np.repeat((np.sin(2 * np.pi * 41 * t) + .5 * np.sin(2 * np.pi * 61.7 * t))[:, None], 2, 1) * ((t / 1.12) ** 2)[:, None]
    x = mix(4, (0, 1, rise), (0, .6, drive(norm(rumble), 1)), (1.18, 1, crack(.05, 600, 6000, .014)), (1.18, 1.6, boom(2, .3)), (1.18, 1, thump(1.8, 105, 28, .5, .07)))
    return done(space(x, 3.2, .4, 1800), 1.7)


def alert_war(v):
    """A low brass blast: detuned stacks an octave and a tritone apart, opening and closing."""
    s = 3.2
    t = T(s)
    env = np.minimum(t / .05, 1) * np.exp(-t / 1.25)
    saw = lambda f: 2 * ((f * t + rng.uniform()) % 1) - 1
    stack = np.stack([sum(saw(f * (1 + rng.uniform(-.004, .004))) * a for f, a in ((36.7, 1), (36.7, 1), (73.4, 1), (73.4, .9), (110, .6), (146.8, .5), (155.6, .3))) for _ in (0, 1)], 1)
    parts = [filt(stack, "lowpass", c) for c in (180, 420, 900, 1900)]
    x = sum(p * (np.clip(env * 4 - i, 0, 1))[:, None] for i, p in enumerate(parts)) * env[:, None]
    x = mix(4.6, (0, 1, drive(norm(x), 1)), (0, .8, thump(1.6, 90, 30, .45, .06)), (0, .5, boom(1.6, .22)))
    return done(space(x, 3.8, .45, 1800), 1.6)


def ui_click(v):
    return done(mix(.16, (0, .5, crack(.012, 900, 3800, .002)), (0, .9, modes(.12, [210, 340], [.014, .009])))[:int(.16 * R)], 1.1, .5)


def ui_error(v):
    hit = mix(.25, (0, 1, modes(.2, [98, 147, 156], [.06, .05, .05])), (0, .7, thump(.2, 110, 70, .05)))
    return done(mix(.6, (0, 1, hit), (.14, .9, hit)), 1.4, .7)


TAKES = dict(laser=3, heavy_beam=2, cannon=2, missile_launch=2, torpedo=1, explosion_small=3, explosion_big=2, shield_hit=2, warp=1, alert_war=1, ui_click=1, ui_error=1)

if __name__ == "__main__":
    for name in sys.argv[2:] or TAKES:
        for v in range(TAKES[name]):
            rng = np.random.default_rng(sum(map(ord, name)) * 10 + v)
            wavfile.write(f"{sys.argv[1]}/{name}{'_' + str(v + 1) if v else ''}.wav", R, (globals()[name](v) * 32767).astype(np.int16))
