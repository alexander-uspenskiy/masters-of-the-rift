"""Turns one take from compose.py into a seamless game loop.

  uv run --with numpy --with scipy python tools/music/loop.py <take.wav> <opening s> <start s> <end s> <fade s> <out.mp3>

Finds the end point near <end s> where the rhythm best matches the start, fades the two into each other, levels the result,
and writes the opening, the loop, then half a second of the loop again. Prints the two numbers web/js/audio.js needs.
"""
import json, os, re, subprocess, sys
import numpy as np
from scipy.io import wavfile

src, o, a, b, fade, out = sys.argv[1], *map(float, sys.argv[2:6]), sys.argv[6]
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-ac", "2", "-ar", "44100", "-f", "f32le", "-"], capture_output=True, check=True).stdout
x = np.frombuffer(raw, "<f4").reshape(-1, 2).astype(np.float64)
R, F, E = 44100, int(44100 * fade), 44100 // 2                # rate, crossfade, edge
i = int(a * R)
assert a - o >= fade, "the opening must be at least as long as the fade"
# where notes begin, 200 times a second, then the end whose rhythm over the next bars is most like the rhythm at the start
H, W = R // 200, 2048
S = np.log1p(30 * np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x.mean(1), W)[::H] * np.hanning(W), axis=1)[:, :400]))
beat = np.maximum(0, S[2:] - S[:-2]).sum(1)
beat = np.convolve(beat - np.convolve(beat, np.ones(200) / 200, "same"), np.hanning(9) / 4, "same")
at, back, ahead = i // H, 300, 1000
ref = beat[at - back:at + ahead]
ends = [k for k in range(int((b - 4) * R) // H, int((b + 4) * R) // H) if k + ahead <= len(beat)]
score = [np.corrcoef(ref, beat[k - back:k + ahead])[0, 1] for k in ends]
j = i + (ends[int(np.argmax(score))] - at) * H
p, q = x[i - F:i].mean(1), x[j - F:j].mean(1)
c = float(np.clip((p * q).sum() / (np.sqrt((p ** 2).sum() * (q ** 2).sum()) + 1e-9), 0, 1))
t = np.linspace(0, 1, F)[:, None]
g1, g0 = np.sin(t * np.pi / 2), np.cos(t * np.pi / 2)
g = np.sqrt(g1 ** 2 + g0 ** 2 + 2 * c * g1 * g0)             # equal loudness however alike the two are
L = x[i:j].copy(); L[-F:] = (x[j - F:j] * g0 + x[i - F:i] * g1) / g
full = np.r_[x[int(o * R):i], L, L[:E]]
n = min(R // 50, i - int(o * R)); full[:n] *= np.linspace(0, 1, n)[:, None]
wavfile.write(out + ".wav", R, full.astype(np.float32))
m = subprocess.run(["ffmpeg", "-hide_banner", "-i", out + ".wav", "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
q = json.loads(re.findall(r"\{[^{}]*\}", m)[-1])
gain = min(-18 - float(q["input_i"]), -1.5 - float(q["input_tp"]))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + ".wav", "-af", f"volume={gain}dB", "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "160k", out], check=True)
os.remove(out + ".wav")
print(f"{out}: [{(i - int(o * R)) / R:.4f}, {len(L) / R:.4f}], rhythm match {max(score):.2f}, gain {gain:+.1f} dB")
